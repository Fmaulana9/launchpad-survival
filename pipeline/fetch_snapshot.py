#!/usr/bin/env python3
"""Launchpad Survival — data pipeline.

Fetches real Solana launchpad pool data and writes a dated snapshot the
dashboard renders from (data/snapshot.json + data/snapshot.js).

Two modes, chosen automatically:

1. CoinGecko Pro mode (COINGECKO_API_KEY set in .env or environment):
   Uses the CoinGecko Pro API Pools Megafilter endpoint
   (GET https://pro-api.coingecko.com/api/v3/onchain/pools/megafilter,
   Analyst plan or above) to pull complete age cohorts per launchpad:
   pools aged 0-48h, ~1d, ~3d, ~7d, ~14d and ~30d, forming a survival
   decay curve. Survival = share of the cohort still trading > $100/24h
   (and holding >= $1k / >= $10k reserve) at that age.

2. Free fallback mode (no key):
   Uses the public GeckoTerminal API (CoinGecko's onchain product, same
   pool data) top-pools-by-DEX listing. The free tier caps pagination
   (top ~200 pools per DEX by 24h volume), so this is a *visible sample*
   of pools still being traded, NOT a full launch cohort. The snapshot
   labels itself accordingly; survival rates are only computed in Pro mode.

Standard library only. Usage:
    python3 pipeline/fetch_snapshot.py            # auto mode
    python3 pipeline/fetch_snapshot.py --free     # force free fallback
    python3 pipeline/fetch_snapshot.py --pro      # force Pro (needs key)
"""

import argparse
import json
import os
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NETWORK = "solana"

# Solana launchpad venues as listed by GET /onchain/networks/solana/dexes
# (verified 2026-12-12). PumpSwap is excluded: it is pump.fun's graduation
# AMM, so pool age there measures time since graduation, not since launch.
LAUNCHPADS = [
    ("pump-fun", "Pump.fun"),
    ("letsbonk-fun", "letsbonk.fun"),
    ("raydium-launchlab", "Raydium LaunchLab"),
    ("boop-fun", "Boop.fun"),
    ("moonshot", "Moonshot"),
    ("bags-fm", "Bags.fm"),
    ("meteora-dbc", "Meteora DBC"),
]

# Age buckets in hours: [min, max)
AGE_BUCKETS = [
    (0, 6, "<6h"),
    (6, 24, "6-24h"),
    (24, 72, "1-3d"),
    (72, 168, "3-7d"),
    (168, 336, "7-14d"),
    (336, 720, "14-30d"),
    (720, float("inf"), "30d+"),
]

# Pro-mode cohorts: (label, min_age_hours, max_age_hours). The ~1d/~3d/~14d
# windows fill in the survival decay curve between launch and ~30d.
COHORTS = [
    ("0-2d (launch window)", 0, 48),
    ("~1d (20-28h old)", 20, 28),
    ("~3d (60-84h old)", 60, 84),
    ("~7d (6-8d old)", 144, 192),
    ("~14d (13-15d old)", 312, 360),
    ("~30d (28-32d old)", 672, 768),
]

FREE_MAX_PAGES = 10       # free tier rejects deeper pages (HTTP 401)
PRO_MAX_PAGES = 50        # 50 * 20 = 1000 pools per cohort, truncation flagged
SURVIVAL_THRESHOLDS_USD = [1000, 10000]


def load_env():
    """Minimal .env loader (KEY=value lines), real environment wins."""
    env_path = ROOT / ".env"
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def http_get_json(url, headers=None, retries=3):
    req = urllib.request.Request(
        url,
        headers={"Accept": "application/json",
                 "User-Agent": "launchpad-survival/1.0 (hackathon entry)",
                 **(headers or {})},
    )
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.status, json.load(resp)
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < retries - 1:
                wait = 10 * (attempt + 1)
                print(f"  rate limited, waiting {wait}s...", flush=True)
                time.sleep(wait)
                continue
            return e.code, None
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt < retries - 1:
                time.sleep(5)
                continue
            print(f"  network error: {e}", file=sys.stderr)
            return 0, None
    return 0, None


def parse_pool(item, now):
    """Normalize one pool object (same shape in both APIs)."""
    a = item.get("attributes", {})
    def num(v):
        try:
            return float(v) if v is not None else None
        except (TypeError, ValueError):
            return None
    created = a.get("pool_created_at")
    age_hours = None
    if created:
        try:
            dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
            age_hours = (now - dt).total_seconds() / 3600
        except ValueError:
            pass
    vol = a.get("volume_usd") or {}
    tx = (a.get("transactions") or {}).get("h24") or {}
    return {
        "name": a.get("name"),
        "address": a.get("address"),
        "pool_created_at": created,
        "age_hours": round(age_hours, 2) if age_hours is not None else None,
        "reserve_usd": num(a.get("reserve_in_usd")),
        "volume_h24_usd": num(vol.get("h24")),
        "fdv_usd": num(a.get("fdv_usd")),
        "tx_h24": (tx.get("buys") or 0) + (tx.get("sells") or 0),
    }


def median(values):
    vals = [v for v in values if v is not None]
    return round(statistics.median(vals), 2) if vals else None


def dedupe(pools):
    """Drop duplicate pool addresses, keep first occurrence.

    Returns (unique_pools, duplicates_removed). Pools without an address
    are kept (cannot be matched)."""
    seen, out, removed = set(), [], 0
    for p in pools:
        addr = p.get("address")
        if addr and addr in seen:
            removed += 1
            continue
        if addr:
            seen.add(addr)
        out.append(p)
    return out, removed


def bucket_stats(pools):
    out = []
    total_vol = sum(p["volume_h24_usd"] or 0 for p in pools)
    for lo, hi, label in AGE_BUCKETS:
        members = [p for p in pools
                   if p["age_hours"] is not None and lo <= p["age_hours"] < hi]
        vol = sum(p["volume_h24_usd"] or 0 for p in members)
        out.append({
            "label": label,
            "count": len(members),
            "share_of_sample_pct": round(100 * len(members) / len(pools), 1) if pools else 0,
            "volume_h24_usd": round(vol, 2),
            "volume_share_pct": round(100 * vol / total_vol, 1) if total_vol else 0,
            "median_reserve_usd": median([p["reserve_usd"] for p in members]),
            "median_volume_h24_usd": median([p["volume_h24_usd"] for p in members]),
            "total_reserve_usd": round(sum(p["reserve_usd"] or 0 for p in members), 2),
        })
    return out


def summarize_launchpad(dex_id, name, pools, extra):
    pools_sorted = sorted(pools, key=lambda p: p["volume_h24_usd"] or 0, reverse=True)
    ages = [p["age_hours"] for p in pools if p["age_hours"] is not None]
    total_vol = sum(p["volume_h24_usd"] or 0 for p in pools)
    young_vol = sum(p["volume_h24_usd"] or 0 for p in pools
                    if p["age_hours"] is not None and p["age_hours"] < 24)
    oldest = max(pools, key=lambda p: p["age_hours"] or 0) if pools else None
    summary = {
        "dex_id": dex_id,
        "name": name,
        "sample_size": len(pools),
        "total_reserve_usd": round(sum(p["reserve_usd"] or 0 for p in pools), 2),
        "total_volume_h24_usd": round(total_vol, 2),
        "median_age_hours": median(ages),
        "median_reserve_usd": median([p["reserve_usd"] for p in pools]),
        "volume_from_under_24h_pct": round(100 * young_vol / total_vol, 1) if total_vol else None,
        "pools_older_than_7d": sum(1 for a in ages if a >= 168),
        "oldest_visible_pool": oldest,
        "age_buckets": bucket_stats(pools),
        "top_pools": pools_sorted[:10],
    }
    summary.update(extra)
    return summary


def fetch_free(now):
    """Visible-sample mode via public GeckoTerminal API."""
    launchpads = []
    for dex_id, name in LAUNCHPADS:
        pools, pages = [], 0
        for page in range(1, FREE_MAX_PAGES + 1):
            url = (f"https://api.geckoterminal.com/api/v2/networks/{NETWORK}"
                   f"/dexes/{dex_id}/pools?page={page}")
            status, data = http_get_json(url)
            if status != 200 or not data or not data.get("data"):
                print(f"  {dex_id} page {page}: HTTP {status}, stopping")
                break
            pages = page
            pools.extend(parse_pool(item, now) for item in data["data"])
            if len(data["data"]) < 20:
                break
            time.sleep(2.2)  # free tier ~30 req/min
        pools, _ = dedupe(pools)
        vols = [p["volume_h24_usd"] for p in pools if p["volume_h24_usd"] is not None]
        print(f"{name}: {len(pools)} pools from {pages} page(s)")
        launchpads.append(summarize_launchpad(dex_id, name, pools, {
            "pages_fetched": pages,
            "visibility_floor_volume_h24_usd": round(min(vols), 2) if vols else None,
        }))
        time.sleep(2.2)
    return launchpads


def fetch_pro(now, api_key):
    """Full age cohorts via CoinGecko Pro Pools Megafilter (Analyst+)."""
    headers = {"x-cg-pro-api-key": api_key}
    launchpads = []
    for dex_id, name in LAUNCHPADS:
        cohorts = []
        all_pools = []
        for label, lo, hi in COHORTS:
            pools, truncated = [], False
            for page in range(1, PRO_MAX_PAGES + 1):
                params = urllib.parse.urlencode({
                    "networks": NETWORK,
                    "dexes": dex_id,
                    "pool_created_hour_min": lo,
                    "pool_created_hour_max": hi,
                    "sort": "pool_created_at_desc",
                    "page": page,
                })
                url = f"https://pro-api.coingecko.com/api/v3/onchain/pools/megafilter?{params}"
                status, data = http_get_json(url, headers=headers)
                if status != 200 or not data:
                    raise SystemExit(
                        f"Megafilter failed for {dex_id} cohort {label}: HTTP {status}. "
                        "Check the API key and that the plan is Analyst or above.")
                items = data.get("data", [])
                pools.extend(parse_pool(item, now) for item in items)
                if len(items) < 20:
                    break
                if page == PRO_MAX_PAGES:
                    truncated = True
                time.sleep(0.6)
            pools, dup_removed = dedupe(pools)
            n = len(pools)
            created = sorted(p["pool_created_at"] for p in pools
                             if p["pool_created_at"])
            cohorts.append({
                "label": label,
                "age_window_hours": [lo, hi],
                "pool_count": n,
                "truncated_at_page_cap": truncated,
                "duplicates_removed": dup_removed,
                "fetched_created_range_utc": (
                    [created[0], created[-1]] if created else None),
                "survival": {
                    f"reserve_gte_{t}_usd_pct": (
                        round(100 * sum(1 for p in pools
                                        if (p["reserve_usd"] or 0) >= t) / n, 2)
                        if n else None)
                    for t in SURVIVAL_THRESHOLDS_USD
                },
                "still_trading_pct": (
                    round(100 * sum(1 for p in pools
                                    if (p["volume_h24_usd"] or 0) > 100) / n, 2)
                    if n else None),
                "median_reserve_usd": median([p["reserve_usd"] for p in pools]),
                "median_volume_h24_usd": median([p["volume_h24_usd"] for p in pools]),
            })
            all_pools.extend(pools)
            print(f"{name} cohort {label}: {n} pools"
                  f"{' (truncated)' if truncated else ''}")
        all_pools, _ = dedupe(all_pools)
        launchpads.append(summarize_launchpad(dex_id, name, all_pools,
                                              {"cohorts": cohorts}))
    return launchpads


def build_headlines(mode, launchpads):
    headlines = []
    active = [lp for lp in launchpads if lp["sample_size"] > 0]
    if not active:
        return headlines
    if mode == "coingecko-pro-megafilter-cohorts":
        # Reserve >= $1k is NOT the headline metric: bonding-curve pools
        # report ~$1.3k median reserve at birth and keep it with zero
        # volume, so that threshold mostly measures the curve's starting
        # reserve. Still-trading and >= $10k are the survival signals.
        # Decay headline for the largest venue: still-trading share across
        # the cohort age curve. Cross-sectional, indexed pools only.
        pump = next((lp for lp in launchpads if lp["dex_id"] == "pump-fun"),
                    None)
        if pump:
            by_label = {c["label"]: c for c in pump.get("cohorts", [])}
            curve = [(lbl, by_label[lbl]) for lbl in
                     ("~1d (20-28h old)", "~3d (60-84h old)",
                      "~7d (6-8d old)", "~14d (13-15d old)")
                     if lbl in by_label and by_label[lbl]["pool_count"]]
            if len(curve) >= 3:
                pts = " → ".join(
                    f"{c['still_trading_pct']}% at {lbl.split(' ')[0]} "
                    f"(n={c['pool_count']:,})" for lbl, c in curve)
                headlines.append(
                    f"The decay curve (Pump.fun, share of indexed pools "
                    f"still trading > $100/24h by cohort age): {pts}. "
                    f"Trading activity collapses within days of launch; "
                    f"the ~30d figure is not comparable — see index "
                    f"attrition in the limitations.")
        for lp in launchpads:
            by_label = {c["label"]: c for c in lp.get("cohorts", [])}
            c7 = by_label.get("~7d (6-8d old)")
            c30 = by_label.get("~30d (28-32d old)")
            if c7 and c7["pool_count"]:
                trunc = (", newest slice truncated at page cap"
                         if c7["truncated_at_page_cap"] else "")
                headlines.append(
                    f"{lp['name']} at ~7 days: only "
                    f"{c7['still_trading_pct']}% of indexed pools still traded "
                    f"> $100 in 24h, and "
                    f"{c7['survival']['reserve_gte_10000_usd_pct']}% hold "
                    f">= $10k reserve (n={c7['pool_count']}{trunc}).")
            elif c7 is not None:
                headlines.append(
                    f"{lp['name']}: no indexed pools aged 6-8 days in "
                    f"Megafilter at fetch time (n=0).")
            if c30 and c30["pool_count"]:
                trunc = (", newest slice truncated at page cap"
                         if c30["truncated_at_page_cap"] else "")
                headlines.append(
                    f"{lp['name']} at ~30 days: "
                    f"{c30['still_trading_pct']}% still trading > $100/24h, "
                    f"{c30['survival']['reserve_gte_10000_usd_pct']}% hold "
                    f">= $10k, median reserve "
                    f"${c30['median_reserve_usd']:,.0f} "
                    f"(n={c30['pool_count']}{trunc}).")
        headlines.append(
            "Reserve >= $1k is not survival on bonding-curve venues: median "
            "reserve sits around $1.3k even for newborn and zero-volume "
            "pools, so that threshold mostly measures the curve's starting "
            "reserve. Still-trading share and >= $10k reserve are the "
            "meaningful survival signals above.")
    else:
        ranked = sorted(
            [lp for lp in active
             if lp["volume_from_under_24h_pct"] is not None
             and lp["total_volume_h24_usd"] >= 1000],
            key=lambda lp: lp["volume_from_under_24h_pct"], reverse=True)
        for lp in ranked[:3]:
            headlines.append(
                f"{lp['name']}: {lp['volume_from_under_24h_pct']}% of the 24h volume "
                f"in its top-{lp['sample_size']} visible pools comes from pools "
                f"less than 24 hours old.")
        if len(ranked) > 3:
            lp = ranked[-1]
            headlines.append(
                f"{lp['name']} is the exception: only "
                f"{lp['volume_from_under_24h_pct']}% of its visible 24h volume is "
                f"from pools under 24h old — its activity sits in older pools "
                f"(median visible pool age {lp['median_age_hours'] / 24:.1f} days).")
        youngest = min(active, key=lambda lp: lp["median_age_hours"] or 1e9)
        headlines.append(
            f"The median pool in {youngest['name']}'s visible top-"
            f"{youngest['sample_size']} is just {youngest['median_age_hours']:.1f} "
            f"hours old; only {youngest['pools_older_than_7d']} of its visible "
            f"pools are older than 7 days.")
        dead = [lp for lp in active if lp["total_volume_h24_usd"] < 1000]
        for lp in dead:
            headlines.append(
                f"{lp['name']} looks abandoned: {lp['sample_size']} pools in its "
                f"listing and ${lp['total_volume_h24_usd']:,.0f} of 24h volume "
                f"across all of them.")
        oldest_lp = max(active, key=lambda lp: (lp["oldest_visible_pool"] or {})
                        .get("age_hours") or 0)
        op = oldest_lp["oldest_visible_pool"]
        if op:
            headlines.append(
                f"The oldest pool still trading visibly on any launchpad is "
                f"{op['name']} on {oldest_lp['name']}, created "
                f"{op['pool_created_at'][:10]} "
                f"({op['age_hours'] / 24:.0f} days old, "
                f"${op['reserve_usd']:,.0f} reserve).")
        total = sum(lp["sample_size"] for lp in active)
        older = sum(lp["pools_older_than_7d"] for lp in active)
        headlines.append(
            f"Across all launchpads, only {older} of {total} visible pools "
            f"({100 * older / total:.1f}%) are older than 7 days — visible "
            f"activity is overwhelmingly newborn pools.")
    return headlines


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--free", action="store_true", help="force free fallback mode")
    ap.add_argument("--pro", action="store_true", help="force CoinGecko Pro mode")
    args = ap.parse_args()

    load_env()
    api_key = os.environ.get("COINGECKO_API_KEY", "").strip()
    use_pro = args.pro or (api_key and not args.free)
    if args.pro and not api_key:
        raise SystemExit("--pro needs COINGECKO_API_KEY in .env or environment.")

    now = datetime.now(timezone.utc)
    if use_pro:
        mode = "coingecko-pro-megafilter-cohorts"
        print("Mode: CoinGecko Pro megafilter cohorts")
        launchpads = fetch_pro(now, api_key)
        source = {
            "api": "CoinGecko Pro API",
            "endpoint": "GET https://pro-api.coingecko.com/api/v3/onchain/pools/megafilter",
            "network": NETWORK,
            "filters": "networks=solana, dexes=<launchpad>, pool_created_hour_min/max per cohort, sort=pool_created_at_desc",
        }
        limitations = [
            "INDEXED POOLS ONLY: Megafilter returns pools CoinGecko still "
            "indexes. Pools that died and dropped out of the index are not "
            "counted, and the total number created in each window is not "
            "reported by the endpoint, so survival here is survival among "
            "indexed pools — an upper bound on true launch survival.",
            "Selection strengthens with age: dead pools drop out of "
            "the index over time, so a ~30d cohort can look more alive "
            "than a ~7d cohort (e.g. still-trading share rising with age). "
            "That is index attrition, not tokens coming back to life.",
            "Cohorts are cross-sectional: pools aged ~1d / ~3d / ~7d / "
            "~14d / ~30d today, measured at their current reserve and 24h "
            "volume. They are not the same pools tracked over time, so the "
            "decay curve compares different launch days, not one cohort "
            "aging. Still-trading uses trailing 24h volume: for ~1d "
            "cohorts that window includes the launch frenzy, and for the "
            "0-2d launch-window slice (newest pools can be minutes old) it "
            "is truncated by pool age — read the ~1d to ~3d drop as "
            "activity after launch day.",
            f"Pagination capped at {PRO_MAX_PAGES} pages "
            f"({PRO_MAX_PAGES * 20} pools) per cohort, sorted newest-first "
            "(sort=pool_created_at_desc). A truncated cohort is therefore "
            "the newest time slice of its age window, not the whole "
            "window — for high-volume venues that slice can be minutes to "
            "hours wide. Truncated cohorts are flagged, and each cohort "
            "records the creation-time range actually fetched.",
            "RESERVE FLOOR: bonding-curve pools report roughly $1.3k "
            "median reserve at birth and keep it with zero trading volume, "
            "so 'reserve >= $1k' mostly measures the curve's starting "
            "reserve, not survival. Read still-trading share and "
            "'>= $10k reserve' as the survival signals.",
            "A token that graduated/migrated to another venue (e.g. "
            "pump.fun -> PumpSwap) leaves its launchpad pool behind; the "
            "launchpad pool's reserve then understates the token's total "
            "liquidity.",
            "Reserve is the pool's total USD reserve as reported by "
            "CoinGecko/GeckoTerminal at fetch time. Duplicate pool "
            "addresses returned across pages are removed before counting.",
        ]
    else:
        mode = "geckoterminal-free-visible-sample"
        print("Mode: GeckoTerminal free visible sample (no API key)")
        launchpads = fetch_free(now)
        source = {
            "api": "GeckoTerminal public API (CoinGecko onchain data)",
            "endpoint": "GET https://api.geckoterminal.com/api/v2/networks/solana/dexes/{dex}/pools",
            "network": NETWORK,
            "filters": "top pools per launchpad DEX by 24h volume, free-tier page cap",
        }
        limitations = [
            "FREE-TIER SAMPLE, NOT A FULL COHORT: the public API only exposes "
            "the top ~200 pools per launchpad by 24h volume. Dead pools are "
            "invisible, so this snapshot measures where visible activity and "
            "liquidity sit by pool age — it cannot by itself give true "
            "survival rates.",
            "Run the pipeline with a CoinGecko Analyst API key "
            "(COINGECKO_API_KEY in .env) to switch to full age cohorts via "
            "the Pools Megafilter endpoint and compute real 7d/30d survival.",
            "A token that graduated/migrated to another venue (e.g. pump.fun "
            "-> PumpSwap) leaves its launchpad pool behind; the launchpad "
            "pool's reserve then understates the token's total liquidity.",
        ]

    snapshot = {
        "project": "Launchpad Survival",
        "generated_at": now.isoformat().replace("+00:00", "Z"),
        "mode": mode,
        "source": source,
        "limitations": limitations,
        "age_buckets": [label for _, _, label in AGE_BUCKETS],
        "launchpads": launchpads,
        "headlines": build_headlines(mode, launchpads),
    }

    data_dir = ROOT / "data"
    data_dir.mkdir(exist_ok=True)
    (data_dir / "snapshot.json").write_text(json.dumps(snapshot, indent=2))
    (data_dir / "snapshot.js").write_text(
        "window.SNAPSHOT = " + json.dumps(snapshot) + ";\n")
    print(f"\nWrote data/snapshot.json and data/snapshot.js "
          f"({snapshot['generated_at']}, mode={mode})")
    for h in snapshot["headlines"]:
        print(" -", h)


if __name__ == "__main__":
    main()
