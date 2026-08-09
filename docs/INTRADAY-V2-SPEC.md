# Intraday v2 — spec (session product, decorrelated)

**Status: GATE FAILED, 2026-08-09 — intraday-2.0 does NOT launch.**
Both families failed the pre-registered launch gate on the corrected
instrument (see "GATE VERDICT" at the bottom; the pre-registration
says failure = family dead, no re-parametering). The current
intraday-1.0 brief keeps running unchanged. Any successor is a NEW
pre-registration on Vincent's decision, carrying the acknowledged
false-discovery count of having seen this replay.

Original status, kept for the record: FOR VINCENT'S VALIDATION,
2026-08-10 (plan approved 2026-08-09 with: slot 13:00 kept + a 14:30
check when needed, BTC only). Parent: docs/INTRADAY-V2-PLAN.md.
Build was Mon–Wed, target launch Thursday 2026-08-14.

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


## Round-1 scoring amendments (2026-08-10, panel 2.6/5 · comex 3.0/5)

The panel's verdict was "not launchable as-is" — the amendments below
are ADOPTED into intraday-2.0 and are launch CONDITIONS:

- **Historical replay is a LAUNCH GATE** (4 voices, strongest theme):
  both detectors replay deterministically on Binance 5m history
  (months of depth; the detector code is the product code) BEFORE any
  live card. Acceptance: ≥3 setups/week on average AND stability
  across a threshold-sensitivity grid (sweep 0.03–0.08%, reclaim
  30–60 min, retest 0.05–0.15%, volume 1.2–2.0×). Unstable → the
  family stays unlaunched (Setup A alone may launch if only B fails).
- **Sweep depth in volatility units** (Fable): max(0.05%,
  0.3 × ATR(5m,14)) — a fixed % is noise in high vol, unreachable in
  low vol.
- **Gross R:R ≥ 2.5 at emission** (Gemini +1.5pt, Fable): absorbs the
  0.20R friction with margin; VWAP targets that cannot pay 2.5R gross
  emit nothing.
- **Management from birth, aligned with swing-2.2** (Gemini, Grok):
  BE-only — stop to entry +0.1R on a 5m CLOSE at/beyond entry +1R;
  time-scratch — exit at market if no 5m close ≥ +0.5R within 3h of
  the fill. (The swing validation resolved the management question;
  intraday inherits the validated rule at its own granularity.)
- **IB cutoff 17:00 UTC** (Gemini, Grok): no retest by 17:00 → no
  card (the 17–21h tape cannot pay 2R); expiry stays 21:00.
- **Regime router** (ChatGPT, both lenses): Setup B (a breakout) is
  FORBIDDEN in ranging intraday regime — the session mirror of the
  swing filter; the intraday regime is deterministic from 5m only
  (IB range vs 20-day median IB, VWAP slope). Setup A allowed in all
  regimes (it IS the range trade).
- **Grade C = witness arm** (3 voices): a setup failing its
  confirmation (CVD/volume) is journaled in the witness arm, never
  published — the reader sees only confirmed setups; H-I2 (grade
  ordering) is pre-registered on the two arms.
- **US-news blackout** (Gemini): no emission 12:30–15:00 UTC on
  CPI / NFP / FOMC days (the macro calendar is already in state).
- **Stop rule per family** (Fable comex): −8R cumulative per setup
  family kills that family alone; the −15R version rule stands above.

Refused, with reasons: a 6-month mandatory backtest window (the gate
uses all available Binance 5m depth — the requirement is stability,
not an arbitrary duration); an order-book spread guard (no book
snapshot at resolution time — a 5m-range execution-quality flag joins
the measured set instead).


## Round-2 scoring amendments (2026-08-10, expert 3.1 · comex 3.7)

Adopted into intraday-2.0 (several are GATE hardenings):

- **Management requalified as intraday-experimental** (strongest
  convergence): BE +0.1R and the 3h scratch carry their OWN kill
  criteria at N=30 INTRADAY fills; BE-only and partial-at-+1R run as
  parallel virtual arms from birth. Nothing is "inherited as
  validated" across the friction boundary.
- **Gate hardened**: in-sample/out-of-sample split; stability metrics
  named (setup rate, expectancy sign, per-threshold consistency) with
  acceptance thresholds; CVD gets an EXACT definition (source,
  window, normalization) and an ablation pass (with/without) before
  it may gate anything; the regime router is backtested inside the
  same gate, with B-in-range cards journaled to the witness arm.
- **Expiry chosen by the gate**: 19:30 vs 21:00 pre-registered as a
  gate output (time-of-exit distribution decides, not taste).
- **Per-family stop −12R** (−8R died in ~12 fills of noise); the
  −15R version stop stands above.
- **News blackout narrowed**: [release −30min, +60min] around the
  actual CPI/NFP/FOMC timestamp (the 12:30–15:00 block killed whole
  days).
- **Resolution priority rule**: targets resolve on the 5m high/low
  touch; VWAP and POC in the same candle → nearest-first — the replay
  and live must share one rule or the gate lies.

Noted, not adopted: purging Setup B outright (Gemini) — B's launch is
already conditional on passing the hardened gate OOS; failing that it
stays unlaunched, which IS the purge, earned rather than assumed.
Contradictory asks recorded: CVD as hard block (Gemini) vs ablation
first (ChatGPT) — ablation wins until data speaks.


## Round-3 amendments — VALIDATION LOOP CLOSED (2026-08-10, 3.75/5)

Scores: expert 4/4/4/2, comex 3.5/4/4.5/4. Consensus: the PLAN is
sound and intraday-2.0 launches ONLY behind its gate — and the gate
itself is now quantified (the round's one real demand):

- **Numeric gate acceptance, per family**: OOS segment(s) spanning at
  least one trending and one ranging stretch (labeled by the router
  itself); N ≥ 20 detected setups OOS; NET expectancy (frozen 0.20R
  friction) > 0 on the OOS segment; ≥ 70% of sensitivity-grid cells
  with positive-sign OOS expectancy. **Failure = the family is dead —
  no re-parametering**, written before the first replay runs.
- **Simplicity cap** (ChatGPT): ≤ 2 free parameters per setup beyond
  the frozen session definitions; the current specs comply (A: sweep
  depth in ATR units, reclaim window; B: retest tolerance, cutoff —
  volume/CVD are confirmations with their own ablation).
- **IB minimum width** (Gemini): Setup B invalid when the IB is
  narrower than 0.5 × daily ATR (a micro-IB's "break" is noise and
  its 1× projection cannot pay 2.5R gross).
- **Intrabar resolution order fixed** (Fable): within one 5m candle —
  stop, then BE, then scratch, then target (conservative, identical
  in replay and live; the gate lies if they differ).
- **Session spec immutability** (ChatGPT): session timestamps, DST
  handling and holiday rules ship as constants with unit tests before
  the gate runs.
- **Gate transparency** (Fable comex): the gate's pass/fail figures
  publish (dashboard + build conversation) BEFORE any live card.

Recorded dissent: one voice wants Setup A alone at ≥8 setups/week OOS
— the gate's numbers will answer it; if B fails OOS, A-alone IS the
outcome.


## Build-time amendment (2026-08-09, FOR VINCENT'S VALIDATION)

Found while writing the geometry test, before the first replay ran:
**Setup B's mid-IB stop is arithmetically incompatible with its own
R:R ≥ 2.5 bar.** With stop = IB midpoint and target = 1×IB from the
edge, the best possible gross ratio — entry exactly at the edge — is
(1×W)/(0.5×W) = **2.0**. As written, B could never emit a card and the
gate would kill the family for arithmetic, not market, reasons.

Amended in code (`detect.B_PARAMS["stop_frac_ib"] = 0.25`, a CONSTANT,
not a grid axis — the simplicity cap keeps B's free parameters at
retest_tol + vol_mult): **stop = broken edge −/+ 0.25 × IB width**. The
thesis is unchanged — a hold that gives back a quarter of the IB has
failed — and the geometry can clear its bar (R:R 4.0 at the edge,
≥ 2.5 up to ~0.1×IB of entry slippage). Guarded by
`test_setup_b_geometry_can_actually_clear_its_own_rr_bar`. The
alternative (keep mid-IB, drop B's bar to 2.0 gross) is Vincent's to
pick; one constant flips either way. The gate runs with 0.25 until his
arbitrage.


## GATE VERDICT (2026-08-09, replay v2 — instrument code-reviewed and
## fixed before this reading; full figures in probe job 31314688983)

Binance spot 5m, 131 weekday sessions 2026-02-06 → 2026-08-07, OOS =
last 40% (from 2026-05-27; 35 ranging + 18 trending days by the
router). Friction 0.20R frozen. The FIRST replay (job 31313906476) was
discarded: a code-review pass found 10 instrument defects (multi-candle
sweeps never detected, 15m retest buckets truncated, one candle holed
per cache page, criterion 1 structurally unpassable for B…) — a family
must die for market reasons, not arithmetic. Verdict on the CORRECTED
instrument:

- **Setup A — sweep-reclaim: FAIL on N_oos alone.** 23 product + 62
  witness setups; OOS n=7 (0.7/week, criterion needs ≥20) at
  **+0.38R net/fill**, grid **9/9 cells positive**, both regimes
  present, positive at both expiries. Descriptively: everything that
  fired was net-positive out-of-sample with full grid consistency —
  the family died of FLOW, not expectancy. The 2.5R-gross bar plus
  the CVD confirmation reject ~90% of candidates.
- **Setup B — IB break-retest: FAIL on everything.** 2 product setups
  in 131 sessions (0.1/week); the IB structure at these thresholds
  essentially never completes a retest-hold that pays. Dead by any
  reading, even under the favorable amended stop.
- **The confirmation filter carries real signal**: A's witness arm
  (CVD-unconfirmed) ran **−0.36R net/fill over n=62** against the
  confirmed arm's +0.38R — H-I2's answer in replay, and the single
  strongest fact this gate produced.

Per the pre-registration these families are dead as parameterized —
no re-parametering. What this does NOT decide (Vincent's arbitrage):
whether a NEW pre-registration (e.g. sweep-reclaim with a different
flow/selectivity trade-off) is worth a fresh gate, knowing the
false-discovery count now includes this replay.
