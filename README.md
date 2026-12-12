# Launchpad Survival

**Only 0.21% of indexed Pump.fun pools still trade > $100/day one week after
launch.** Launchpad Survival measures how fast Solana launchpad tokens die —
per venue, by age cohort — so a trader knows which launchpads' tokens are
worth watching after launch day, and which are gone within 24 hours.

**Live demo:** https://fmaulana9.github.io/launchpad-survival/
**Demo video:** see SUBMISSION.md (YouTube, unlisted)

Built for the **Long Tail: CoinGecko API Hackathon on Solana** (Superteam Earn),
**Analytics, Data & Media** track. Project built 12 Dec 2026. Every number
below comes from CoinGecko onchain pool data; snapshots are dated and the
methodology section states exactly what the numbers can and cannot claim.

![Decay curve: share of indexed pools still trading > $100/24h collapses from ~1 day to ~3 days of age on every launchpad](assets/decay-curve.png)

## Who it's for

A Solana trader or researcher deciding which launchpad's tokens are worth
watching a week after launch — and which venues' activity is gone within a day.
Headline findings first, then charts, then methodology. From the bundled
CoinGecko Pro cohort snapshot (12 Dec 2026 10:42 UTC; Megafilter returns pools
CoinGecko still indexes, so these are upper bounds — see Methodology):

- **The decay curve is a cliff, not a slope.** Share of indexed Pump.fun pools
  still trading > $100/24h by cohort age: 80.25% at ~1d (n=952) → 0.83% at
  ~3d (n=969) → 0.21% at ~7d (n=956) → 6.1% at ~14d (n=1,000, index attrition
  — see below). Same shape everywhere: Raydium LaunchLab 49.33% → 0.71% →
  1.89%, Meteora DBC 23.76% → 0.1% → 0.1%, Bags.fm 60.0% → 3.23% → 0%,
  letsbonk.fun 40.0% → 2.5% → 0% (small n). If you watch launchpad tokens a
  week later, you are watching almost nothing.
- **Almost nothing still trades at ~7 days.** Share of indexed 6–8d-old pools
  that traded > $100 in 24h: Pump.fun 0.21% (n=956, newest slice truncated at
  page cap), Meteora DBC 0.1% (n=1,000, truncated), Raydium LaunchLab 1.89%
  (n=371), Moonshot 3.45% (n=29), letsbonk.fun 0% (n=28), Bags.fm 0% (n=91).
  Boop.fun has no indexed pools in any cohort window (n=0).
- **≥$10k reserve at ~7 days is rare too:** Pump.fun 0.63%, Meteora DBC 4.2%,
  Raydium LaunchLab 5.39%, Bags.fm 15.38% (but median reserve $0 — bimodal),
  letsbonk.fun and Moonshot 0%.
- **Reserve ≥$1k is not survival.** Median reserve is ~$1.3k for Pump.fun
  pools at birth, at ~7d and with zero volume (63.28% of its ~7d cohort holds
  ≥$1k while 0.21% still trades) — that threshold mostly measures the bonding
  curve's starting reserve.
- **Older cohorts look "more alive" because of index attrition**, not revival:
  Pump.fun still-trading rises to 6.1% at ~14d and 9.0% at ~30d (n=1,000,
  truncated) as dead pools drop out of the index. Small-n venues at ~30d:
  Raydium LaunchLab 17.39% trading / 34.78% ≥$10k (n=23), Meteora DBC 20% /
  20% (n=10), Bags.fm 0% / 33.33% (n=3), Moonshot 0% / 0% (n=2),
  letsbonk.fun n=0.

![Bar chart: share of indexed pools still trading > $100/24h at ~7 days, by launchpad — Moonshot 3.45% (n=29), Raydium LaunchLab 1.89% (n=371), Pump.fun 0.21% (n=956), Meteora DBC 0.1% (n=1,000), letsbonk.fun and Bags.fm 0%](assets/still-trading-7d.png)

Earlier free-tier visible sample (12 Dec 2026, top-200 pools per venue by 24h
volume, 1,208 pools) told the same story from the other side: 96.2% of
Pump.fun's visible volume came from pools under 24h old, median visible pool
8.6 hours old, only 2 of 200 visible pools older than 7 days; Moonshot was the
exception (26.6% sub-24h volume, median visible pool 8.5 days old); Boop.fun
had 8 pools and $4 of 24h volume.

## Run it (zero setup)

Live demo: https://fmaulana9.github.io/launchpad-survival/

Or run it locally — the dashboard renders from a bundled data snapshot, no API
key, no build step:

```bash
# Option A: just open the file
open index.html            # macOS; on Linux: xdg-open index.html

# Option B: tiny static server
python3 -m http.server 8000
# then visit http://localhost:8000
```

## Refresh the data

```bash
python3 pipeline/fetch_snapshot.py
```

One command; Python 3 standard library only, no dependencies to install. It
rewrites `data/snapshot.json` / `data/snapshot.js` with a fresh dated snapshot
and prints the headline findings. Two modes, chosen automatically:

| Mode | When | What it measures |
|---|---|---|
| **CoinGecko Pro cohorts** | `COINGECKO_API_KEY` set in `.env` (Analyst plan or above) | Age cohorts per launchpad via the Pools Megafilter endpoint (`sort=pool_created_at_desc`): pools aged 0–2d, ~1d (20–28h), ~3d (60–84h), ~7d (6–8d), ~14d (13–15d) and ~30d (28–32d), up to 50 pages / 1,000 pools per cohort, duplicate addresses removed. Megafilter only returns pools CoinGecko still indexes, so survival is measured among indexed pools (an upper bound), and a truncated cohort is the newest time slice of its window. Computes % still trading >$100/24h, % holding ≥$1k / ≥$10k reserve, median reserve and volume, with n and truncation flagged. |
| **Free visible sample** | no key | Top ~200 pools per launchpad by 24h volume from the public GeckoTerminal API (CoinGecko's onchain product). Measures where visible activity/liquidity sits by pool age. The snapshot and dashboard label this mode clearly — dead pools are invisible in the free tier, so it is **not** a survival rate. |

To enable Pro mode:

```bash
cp .env.example .env
# edit .env and set COINGECKO_API_KEY=<your Analyst+ key>
python3 pipeline/fetch_snapshot.py
```

Force a mode with `--pro` or `--free`. The dashboard never needs the key — only
the pipeline does, and the key lives only in `.env` (gitignored, never committed).

## CoinGecko API role

CoinGecko onchain pool data **is** the product; there is no other data source.

- **Pro mode:** `GET https://pro-api.coingecko.com/api/v3/onchain/pools/megafilter`
  with `networks=solana`, `dexes=<launchpad>`,
  `pool_created_hour_min/max` set to each cohort's age window, and
  `sort=pool_created_at_desc` so the pagination cap takes the newest pools in
  the window rather than the most trending (Analyst plan or above). Fields used: `pool_created_at`, `reserve_in_usd`, `volume_usd.h24`,
  `fdv_usd`, `transactions.h24`, `name`, `address`.
- **Free mode:** `GET https://api.geckoterminal.com/api/v2/networks/solana/dexes/{dex}/pools`
  (GeckoTerminal is CoinGecko's onchain data product; identical pool schema).
- Launchpad DEX ids were taken from `GET /onchain/networks/solana/dexes`
  (verified 12 Dec 2026): `pump-fun`, `letsbonk-fun`, `raydium-launchlab`,
  `boop-fun`, `moonshot`, `bags-fm`, `meteora-dbc`.

## Solana use

Everything is Solana onchain data: liquidity pools created on Solana launchpad
venues, their on-chain creation timestamps, reserves and trading volume, via
CoinGecko's onchain (GeckoTerminal) indexing of Solana DEX activity. PumpSwap is
deliberately excluded — it is pump.fun's graduation AMM, so pool age there
measures time since graduation, not since launch.

## Methodology & limitations

- **Indexed pools only (Pro mode).** Megafilter returns pools CoinGecko still
  indexes. Pools that died and dropped out of the index are not counted, and
  the endpoint does not report how many were created in each window, so
  survival here is survival among indexed pools — an upper bound on true
  launch survival.
- **Selection strengthens with age.** Dead pools drop out of the index over
  time, so older cohorts can look more alive than younger ones (Pump.fun
  still-trading: 0.21% at ~7d, 6.1% at ~14d, 9.0% at ~30d). That is index
  attrition, not tokens coming back to life. Do not compare age cohorts as if
  they were the same pools tracked over time; cohorts are cross-sectional.
- **24h volume window.** Still-trading uses trailing 24h volume. For ~1d
  cohorts that window includes the launch frenzy, and for the 0–2d
  launch-window slice (newest pools can be minutes old) it is truncated by
  pool age — read the ~1d → ~3d drop as activity after launch day.
- **Pagination cap / newest slice (Pro mode).** 50 pages × 20 = 1,000 pools
  per cohort, sorted newest-first (`sort=pool_created_at_desc`; without it the
  endpoint defaults to trending, which would bias survival up). A truncated
  cohort is the newest time slice of its window — Pump.fun's ~7d slice spans
  45 minutes of creation time, its ~30d slice 3.7 days. Truncated cohorts are
  flagged and each cohort records the creation-time range actually fetched.
  Duplicate pool addresses across pages are removed before counting (Pump.fun
  cohorts had 14–48 duplicates per ~1,000 rows).
- **Reserve floor.** Bonding-curve pools report ~$1.3k median reserve at
  birth and keep it with zero volume, so "reserve ≥ $1k" mostly measures the
  curve's starting reserve. Still-trading share (24h volume > $100) and
  "≥ $10k reserve" are the survival signals.
- **Free mode is a visible sample, not a cohort.** The public API caps
  pagination at the top ~200 pools per DEX by 24h volume (deeper pages return
  HTTP 401, verified 12 Dec 2026). Dead pools don't appear, so free-mode
  numbers describe visible activity by age — an upper bound on survival, never
  presented as a survival rate.
- **Graduation/migration:** a token that graduates (e.g. pump.fun → PumpSwap)
  leaves its launchpad pool behind; that pool's reserve then understates the
  token's total liquidity. This biases launchpad-pool survival *down* for
  successful tokens.
- Reserve/volume are as reported by CoinGecko/GeckoTerminal at fetch time.
  Snapshots are dated in the dashboard header; nothing is fabricated or
  interpolated.

## Layout

```
index.html                  dashboard (static, renders data/snapshot.js)
pipeline/fetch_snapshot.py  data pipeline (stdlib only, one command)
data/snapshot.json          bundled dated snapshot (real data)
data/snapshot.js            same snapshot as JS so index.html works from file://
assets/                     README chart images rendered from the snapshot
vendor/chart.umd.min.js     Chart.js 4.4.1 (vendored, MIT)
.env.example                API key template (.env itself is gitignored)
SUBMISSION.md               hackathon submission draft + demo script
```
