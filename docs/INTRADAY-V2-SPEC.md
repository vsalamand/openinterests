# Intraday v2 — spec (session product, decorrelated)

**Status: FOR VINCENT'S VALIDATION, 2026-08-10** (plan approved
2026-08-09 with: slot 13:00 kept + a 14:30 check when needed, BTC
only; the two setup families below are the part he asked to see to
validate/amend). Parent: docs/INTRADAY-V2-PLAN.md. Builds Mon–Wed,
target launch Thursday 2026-08-14 as ruleset **intraday-2.0**.

## Session clock (UTC, fixed)

| Window | Name | Used for |
|---|---|---|
| 00:00–07:00 | Asia | Asia high/low (sweep reference) |
| 07:00–12:00 | London | London high/low (sweep reference) |
| 13:00 | Brief | frames the day: levels armed, scenarios |
| 13:30–14:30 | Initial Balance (IB) | NYSE first hour: IB high/low |
| 14:30 | Check ($0) | IB known: arms/updates setup 2, silent if quiet |
| 21:00 | NY close | card expiry — the session thesis dies with the session |

Prior-day levels (00:00–00:00 UTC of D-1): high, low, POC/VAH/VAL of
the day's volume profile, close. Session VWAP: volume-weighted from
00:00 UTC, plus the NY-anchored VWAP from 13:30. All computed from 5m
candles + taker volume already fetched — no new vendor.

## Setup family 1 — SWEEP-RECLAIM (mean reversion)

The thesis: the tape runs the resting stops beyond an obvious session
extreme, fails to find continuation, and rotates back through value.

- **Reference levels** (the "obvious extremes"): prior-day high/low,
  Asia high/low, London high/low. Nearest qualifying only.
- **Sweep**: a 5m candle trades ≥ 0.05% beyond the reference level.
- **Reclaim (trigger)**: within 45 minutes of the sweep's start, a 5m
  candle CLOSES back on the inside of the level. No reclaim in 45 min
  → the move is a breakout, not a sweep: no setup, ever (this family
  never chases).
- **Confirmation filter**: 5m CVD divergence — the sweep extreme makes
  a lower low (high) in CVD terms, or CVD is net opposite the sweep
  direction over the sweep window. Divergence absent → grade capped C.
- **Entry**: the reclaim close (the card's entry zone = that close).
- **Stop**: the sweep extreme ± 0.05% buffer.
- **Target**: session VWAP; if that pays < 2R net (0.2R friction),
  extend to prior-day POC; still < 2R → observation only, no card.
- **Validity**: setups detected 13:00–20:00 UTC only; expiry 21:00.
- **Cap**: one card per direction per day for the family.

## Setup family 2 — IB BREAK-RETEST (continuation)

The thesis: when the NY first hour's range breaks and the break HOLDS
its retest, the session trends in the break's direction.

- **IB**: high/low of 13:30–14:30 UTC (5m candles).
- **Break**: first 5m close beyond the IB high (long) / low (short)
  after 14:30.
- **Retest (trigger)**: price returns to within 0.1% of the broken
  edge, then a 15m candle CLOSES back beyond the edge (the hold).
  No retest by 19:00 → no card (an unretested break is a chase).
- **Confirmation filter**: the break candle's 5m volume ≥ 1.5× the
  session's 5m median AND CVD aligned with the break direction.
  Absent → grade capped C.
- **Entry**: the retest-hold 15m close.
- **Stop**: IB midpoint (break of it = the breakout failed).
- **Target**: 1× IB width projected from the broken edge; net R:R ≥ 2
  enforced (IB too wide relative to the projection → observation only).
- **Cap**: one card per direction per day; long and short IB cards are
  mutually exclusive (first triggered wins the day).

## What the products share and never share

- Shared: R-denominated management (whatever swing-2.2 validates —
  intraday-2.0 launches WITHOUT management, aligned with the swing
  suspension), the R:R ≥ 2 net minimum, grades rubric, card schema,
  resolver machinery, dedupe, the bot channel (one bot per asset).
- Never shared: emission rules and levels. Weekly VA / AVWAP / gamma
  flip are FORBIDDEN as intraday triggers (context only, in the brief
  prose). The decorrelation is testable: an intraday trigger equal to
  a swing trigger (±0.1%) is an integrity-gate rejection.

## Delivery

13:00 brief (unchanged slot): session inventory (prior-day levels,
Asia/London extremes, VWAPs), the armed scenarios in Decision-Box
form, chart with session furniture. **14:30 check ($0, deterministic,
NEW)**: once the IB is known — if a setup armed (sweep detected, IB
break in progress), 3 lines on the agent pattern; a quiet IB sends
nothing. Detection runs on the VPS 5m loop that already resolves
cards; the LLM writes the 13:00 narrative only — **setup detection is
code, never the model**.

## Measurement

Ruleset intraday-2.0 pre-registered in RULESET.md at launch: 5m-close
fill semantics from birth (the card's entry IS a close, so "touch"
never applies), expiry 21:00 UTC, friction 0.20R, stop rule −15R,
cohort restarts at the bump (new emission logic). The intraday-1.0
brief retires the day 2.0 goes live. Setup family rides
`context.setup_type` (`sweep_reclaim` / `ib_break_retest`) — the
first hypothesis of the round is H-I1: sweep-reclaims outperform IB
breaks in ranging regimes and the reverse in trending (the session
version of H-R, pre-registered at launch).

## Open parameters (Vincent may amend before the build freezes them)

1. Sweep depth 0.05% and reclaim window 45 min.
2. IB retest tolerance 0.1%; retest deadline 19:00.
3. Volume filter 1.5× median; CVD divergence as grade cap (vs hard
   requirement).
4. One card per direction per family per day (vs one per family).
