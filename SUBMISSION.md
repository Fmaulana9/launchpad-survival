# Submission draft — Long Tail: CoinGecko API Hackathon on Solana

Track: **Analytics, Data & Media**
Team X handle: **@Kholismajid93**

## Project name

Launchpad Survival

## One-line pitch

Only 0.21% of indexed Pump.fun pools still trade > $100/day one week after
launch. Launchpad Survival measures the survival decay curve across 7 Solana
launchpads (6 age cohorts, CoinGecko Megafilter data) so a trader knows which
venues' tokens are worth watching after launch day — and which are gone
within 24 hours.

## CoinGecko API role

CoinGecko onchain pool data is the entire product — there is no other data
source. The pipeline queries the CoinGecko Pro API Pools Megafilter endpoint
(`GET /onchain/pools/megafilter`, Analyst plan) with `networks=solana`,
per-launchpad `dexes` filters (pump-fun, letsbonk-fun, raydium-launchlab,
boop-fun, moonshot, bags-fm, meteora-dbc — ids verified against
`/onchain/networks/solana/dexes`), `pool_created_hour_min/max` age windows
(0–2d, ~1d, ~3d, ~7d, ~14d, ~30d) and `sort=pool_created_at_desc` (so the
50-page / 1,000-pool cap takes the newest pools in each window, not the most
trending), deduplicated by pool address. From each pool's `pool_created_at`,
`reserve_in_usd`, `volume_usd.h24` and `transactions.h24` it computes the
still-trading decay curve (> $100/24h), reserve survival (≥$1k / ≥$10k),
median reserve and volume by launchpad, with n and truncation flagged.
Megafilter only returns pools CoinGecko still indexes, so survival is measured
among indexed pools — an upper bound, stated everywhere the numbers appear.
Bundled snapshot (12 Dec 2026 10:42 UTC): Pump.fun still-trading share decays
80.25% at ~1d (n=952) → 0.83% at ~3d (n=969) → 0.21% at ~7d (n=956, newest
slice truncated), with 0.63% holding ≥$10k reserve at ~7d while 63.28% holds
≥$1k — median reserve sits ~$1.3k even for newborn/zero-volume bonding-curve
pools, so ≥$1k mostly measures the curve's starting reserve, not survival.
At ~7 days: Meteora DBC 0.1% still trading (n=1,000, truncated), Raydium
LaunchLab 1.89% (n=371), Moonshot 3.45% (n=29), letsbonk.fun and Bags.fm 0%
(n=28 / n=91), Boop.fun no indexed pools (n=0). Without a key the pipeline
falls back to the public GeckoTerminal API (CoinGecko's onchain product, same
pool schema) top-pools listing and labels the result a visible sample rather
than a cohort.

## Solana use

All data is Solana onchain activity: liquidity pools created on Solana
launchpad venues, indexed by CoinGecko/GeckoTerminal from Solana DEX trading.
Pool creation timestamps give each token's launch moment; reserves and volume
give its survival state. The analysis is specific to Solana's launchpad
ecosystem — including the graduation nuance (pump.fun → PumpSwap pools are
excluded so pool age always means time since launch, and the methodology notes
where graduation biases launchpad-pool reserves down).

## Anything else (live demo)

Live dashboard (no setup, renders the bundled cohort snapshot):
https://fmaulana9.github.io/launchpad-survival/ — headline stat, decay curve,
cohort table with n/truncation/slice ranges, and full methodology &
limitations on the page. Repo: https://github.com/Fmaulana9/launchpad-survival
(one command refreshes the data: `python3 pipeline/fetch_snapshot.py`).

## API feedback (Megafilter)

Genuine feedback from building cohort analytics on Megafilter:
(1) The default sort is `h6_trending` — for any age-cohort or sampling work
that silently biases results toward survivors; `sort=pool_created_at_desc`
fixed it, but a docs warning would save others. (2) The response does not
report total pools matching the filters or how many created pools have
dropped out of the index, so true survival denominators are unknowable from
the API — even an approximate total would help. (3) Duplicate pool addresses
appear across pages (14–48 per ~1,000 rows in Pump.fun cohorts); clients must
dedupe by address. (4) What worked great: `pool_created_hour_min/max` +
`dexes` filters made per-venue age cohorts a single query, and the pool
schema matches GeckoTerminal exactly, so the free fallback shares one parser.

## Demo video script (under 3 minutes, re-rendered from cohort snapshot)

- **Hook.** "Every day, thousands of tokens launch on Solana. A week later,
  how many are still alive? … only 0.21% of indexed Pump.fun pools still
  trade > $100/day, one week after launch."
- **Decay curve.** Pump.fun 80.25% still trading at ~1d → 0.83% at ~3d →
  0.21% at ~7d; same cliff on Raydium LaunchLab, Meteora, Bags, letsbonk.
- **One week.** Every venue near zero: Moonshot 3.45% (n=29), Raydium
  LaunchLab 1.89%, Pump.fun 0.21%, Meteora 0.1%, letsbonk/Bags 0%, Boop.fun
  no indexed pools.
- **The $1k trap.** 63.28% of Pump.fun's ~7d cohort holds ≥$1k reserve while
  0.21% trades — bonding-curve starting reserve, not survival.
- **How it works.** Megafilter filters, newest-first sort, 6 cohorts × 7
  launchpads, dedupe, n/truncation flagged, one-command refresh, free
  fallback labeled.
- **Honesty.** Indexed pools only = upper bound; cross-sectional cohorts;
  ~30d "revival" is index attrition; dated snapshot, no fabricated numbers.
- **Close.** "Watch the first day, or don't watch at all." Live demo + repo.

## Links

- GitHub repo: https://github.com/Fmaulana9/launchpad-survival
- Live dashboard: https://fmaulana9.github.io/launchpad-survival/
- Demo video: TBD — re-rendered from the cohort snapshot, pending upload
  (previous free-sample cut: https://youtu.be/K90Z5FaUgyM)
