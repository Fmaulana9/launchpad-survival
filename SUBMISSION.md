# Submission draft — Long Tail: CoinGecko API Hackathon on Solana

Track: **Analytics, Data & Media**
Team X handle: **@Kholismajid93**

## Project name

Launchpad Survival

## One-line pitch

Do Solana launchpad tokens live past a week? Launchpad Survival measures, per
launchpad, how many tokens still hold real liquidity and trading at ~7 and ~30
days old — so a trader knows which venues' tokens are worth watching after
launch day, and which are gone within 24 hours.

## CoinGecko API role

CoinGecko onchain pool data is the entire product — there is no other data
source. The pipeline queries the CoinGecko Pro API Pools Megafilter endpoint
(`GET /onchain/pools/megafilter`, Analyst plan) with `networks=solana`,
per-launchpad `dexes` filters (pump-fun, letsbonk-fun, raydium-launchlab,
boop-fun, moonshot, bags-fm, meteora-dbc — ids verified against
`/onchain/networks/solana/dexes`) and `pool_created_hour_min/max` age windows to
pull complete launch cohorts at 0–2, ~7 and ~30 days old. From each pool's
`pool_created_at`, `reserve_in_usd`, `volume_usd.h24` and `transactions.h24` it
computes survival rates (share of cohort still holding ≥$1k / ≥$10k reserve,
share still trading), median liquidity retention and volume decay by launchpad.
Without a key it falls back to the public GeckoTerminal API (CoinGecko's
onchain product, same pool schema) top-pools listing and clearly labels the
result a visible sample rather than a cohort — the bundled 12 Dec 2026 snapshot
(1,208 real pools) already shows Pump.fun's visible volume is 96.2% sub-24h
pools while Moonshot's median visible pool is 8.5 days old.

## Solana use

All data is Solana onchain activity: liquidity pools created on Solana
launchpad venues, indexed by CoinGecko/GeckoTerminal from Solana DEX trading.
Pool creation timestamps give each token's launch moment; reserves and volume
give its survival state. The analysis is specific to Solana's launchpad
ecosystem — including the graduation nuance (pump.fun → PumpSwap pools are
excluded so pool age always means time since launch, and the methodology notes
where graduation biases launchpad-pool reserves down).

## Demo video script (3 minutes)

- **0:00–0:25 — Hook.** "Every day thousands of tokens launch on Solana. A week
  later, how many are still alive — and does it depend on the launchpad?"
  Dashboard header + headline findings on screen.
- **0:25–1:05 — The finding.** Walk the findings: Pump.fun 96.2% of visible
  volume from pools under 24h old, median visible pool 8.6 hours old; Moonshot
  the exception (median 8.5 days); Boop.fun abandoned ($4/day). "If you watch
  Pump.fun tokens a week later, you're watching almost nothing."
- **1:05–1:45 — Charts.** Volume-by-age stacked bars per launchpad; median
  liquidity by age bucket. Point at where each venue's activity dies.
- **1:45–2:20 — How it works.** Show the one-command pipeline
  (`python3 pipeline/fetch_snapshot.py`), the Megafilter cohort query
  (networks/dexes/pool_created_hour filters), and the survival thresholds.
  Show the scoreboard + oldest-survivor table.
- **2:20–2:45 — Honesty.** Methodology panel: cross-sectional cohorts,
  graduation caveat, free-tier sample labeling. "No fabricated numbers —
  snapshot is dated, source endpoint is printed in the footer."
- **2:45–3:00 — Close.** Who it's for (trader/researcher picking a watchlist),
  repo link, @Kholismajid93.

## Links (fill in before submitting)

- GitHub repo: _TBD (push pending)_
- Demo video: _TBD_
- Live dashboard: _TBD (static — can be hosted anywhere, or run from README)_
