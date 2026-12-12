# Launchpad Survival

**Do Solana launchpad tokens live past a week?** A dashboard + data pipeline that
measures how long tokens launched on Solana launchpads (Pump.fun, letsbonk.fun,
Raydium LaunchLab, Boop.fun, Moonshot, Bags.fm, Meteora DBC) keep real liquidity
and trading — at ~7 days and ~30 days old, broken down by launchpad.

Built for the **Long Tail: CoinGecko API Hackathon on Solana** (Superteam Earn),
**Analytics, Data & Media** track. Project built 12 Dec 2026.

## Who it's for

A Solana trader or researcher deciding which launchpad's tokens are worth
watching a week after launch — and which venues' activity is gone within a day.
Headline findings first, then charts, then methodology. Example from the bundled
12 Dec 2026 snapshot (1,208 real pools):

- **Pump.fun:** 96.2% of the 24h volume in its top-200 visible pools comes from
  pools less than 24 hours old; the median visible pool is 8.6 hours old and
  only 2 of 200 visible pools are older than 7 days.
- **Moonshot is the exception:** only 26.6% of visible volume is from sub-24h
  pools; its median visible pool is 8.5 days old.
- **Boop.fun looks abandoned:** 8 pools listed, $4 of 24h volume in total.

## Run it (zero setup)

The dashboard renders from a bundled data snapshot — no API key, no build step:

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
| **CoinGecko Pro cohorts** | `COINGECKO_API_KEY` set in `.env` (Analyst plan or above) | Full age cohorts per launchpad via the Pools Megafilter endpoint: pools aged 0–2d, ~7d (6–8d) and ~30d (28–32d). Computes true survival: % of cohort still holding ≥$1k / ≥$10k reserve, % still trading, median reserve and volume. |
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
  with `networks=solana`, `dexes=<launchpad>`, and
  `pool_created_hour_min/max` set to each cohort's age window (Analyst plan or
  above). Fields used: `pool_created_at`, `reserve_in_usd`, `volume_usd.h24`,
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

- **Cohorts are cross-sectional** (Pro mode): pools that are 6–8 / 28–32 days
  old *today*, measured at current reserve and 24h volume. Survival thresholds:
  reserve ≥ $1,000 and ≥ $10,000; "still trading" = 24h volume > $100.
- **Pagination cap** (Pro mode): 25 pages × 20 = 500 pools per cohort;
  truncated cohorts are flagged in the snapshot and dashboard.
- **Free mode is a visible sample, not a cohort.** The public API caps
  pagination at the top ~200 pools per DEX by 24h volume (deeper pages return
  HTTP 401, verified 12 Dec 2026). Dead pools don't appear, so free-mode
  numbers describe visible activity by age — an upper bound on survival, never
  presented as a survival rate.
- **Graduation/migration:** a token that graduates (e.g. pump.fun → PumpSwap)
  leaves its launchpad pool behind; that pool's reserve then understates the
  token's total liquidity. This biases launchpad-pool survival *down* for
  successful tokens and is the main known caveat.
- Reserve/volume are as reported by CoinGecko/GeckoTerminal at fetch time.
  Snapshots are dated in the dashboard header; nothing is fabricated or
  interpolated.

## Layout

```
index.html                  dashboard (static, renders data/snapshot.js)
pipeline/fetch_snapshot.py  data pipeline (stdlib only, one command)
data/snapshot.json          bundled dated snapshot (real data)
data/snapshot.js            same snapshot as JS so index.html works from file://
vendor/chart.umd.min.js     Chart.js 4.4.1 (vendored, MIT)
.env.example                API key template (.env itself is gitignored)
SUBMISSION.md               hackathon submission draft + demo script
```
