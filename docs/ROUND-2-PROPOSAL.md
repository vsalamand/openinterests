# Round 2 — proposal for discussion (NOT a pre-registration)

Status: **DRAFT for Vincent's arbitration, 2026-08-09.** Round 1 closed
2026-08-08 ("Clos"). Nothing here is active: once the choices below are
arbitrated, the agreed design gets its own pre-registration files
(successors to VALIDATION-intraday.md and ROUND-1-HYPOTHESES.md) and the
cohort restart date is set by that commit. Until then production runs
unchanged and interim cards belong to no decision count.

Inputs: the round-1 closure readout (`analysis/round1_readout.py`, VPS
run 2026-08-08), the trade-management replay (`analysis/
management_replay.py`, VPS run 2026-08-09), and a sourced review of
practitioner trade-management doctrine (session research 2026-08-09;
positions attributed below were partly reconstructed from search
extracts where source sites were egress-blocked — verify before quoting).

## 1. What round 1 measured (the constraints on round 2)

- 22 filled cards, −0.55R/fill gross pooled; BTC swing effectively ~3
  independent episodes (11 of 13 fills in one overlap cluster).
- **The dominant failure mode is the round trip**: 16 losing fills, of
  which 8 reached +0.5R and 8 reached +0.7R before dying (MFE median
  +0.70R vs MAE median −1.00R). The read finds levels that produce
  favorable excursion; the system captures none of it.
- Every filled breakout died at the full stop (5/5), all emitted in
  ranging regime, 4/5 under positive GEX — gate premise plausible, but
  "gamma" and "ranging" are confounded at this N.
- Grades did not order outcomes (B −0.80R < C −0.55R); the intraday
  mechanical shadow lost less than the product (−0.22R vs −0.81R).
- Backtests V1–V5: no mechanical family carries edge net of costs. The
  edge burden is on selection + management, forward only.

## 2. The three candidate levers

### Lever A — emission gate (gamma/regime) on breakout cards

Block (or demote to observation-only) breakout-class cards when the
regime is ranging AND net GEX is positive. Round-1 evidence: the 5/5
breakout stop-outs above. Measurement design that keeps both arms at
full N: the gate is applied to the PUBLISHED plan, but the gated-out
card is still journaled silently in a `gated` cohort and resolved
identically — arm A (published) vs arm B (gated-out) compare directly,
nothing is lost to the counterfactual.

### Lever B — trade management on filled cards

Vincent's ask ("on prend 50% au break even") + the replay:

| Policy (on 22 round-1 fills) | mean R | Δ vs actual |
|---|---|---|
| actual (touch → target/stop) | −0.55R | — |
| BE stop at +1R, no partial | −0.37R | +0.18R |
| 50% off at +0.5R, stop → BE | −0.11R | +0.45R |
| **50% off at +0.7R, stop → BE** | **−0.05R** | **+0.50R** |
| 50% off at +1R, stop → BE | −0.26R | +0.29R |
| 33% off at +1R, stop → BE | −0.30R | +0.25R |

Honesty box: (a) +0.7R is the observed MFE median — tuned in-sample on
22 fills, the exact V2 trap; the result is robust across 0.5R/1R but
the specific number must not be treated as found; (b) winners keep
their actual exit in the replay (optimistic bound — a BE wick-out
before target is invisible at candle granularity); (c) each partial
adds an unmodeled exit leg (~0.02–0.05R); (d) management IMPROVED every
cohort but flipped none decisively positive — it is a salvage/variance
lever, the edge burden stays on selection.

Doctrine check (attributed): partial-at-1R as variance control is
Grimes's beginner advice and the prop default (SMB tiers, Minervini
sells half at ~2R then BE); the expectancy critique (partials hold full
size in losers, half size in winners) is Tharp/trend-following
doctrine; quant sweeps (Davey's exit study; Polakow's 2M-backtest null)
say simple exits ≥ clever exits and most exit tuning ≈ random. Our
MFE/MAE profile (half the losers reach +0.7R) is precisely the profile
where partial+BE pays — that is what the replay shows, and why it is
worth a forward test rather than adoption on faith. Perp-specific:
funding drag argues FOR partials on multi-day swing holds; stop-hunt
wicks argue AGAINST entry-anchored BE stops (structure-anchored beats
entry-anchored — a round-3 refinement).

### Lever C — entry/exit timeframe at 15m or 5m (Vincent, carried)

Cards currently fill on TOUCH. The 15m/5m form: entry (and/or exit)
requires a 15m or 5m candle CLOSE beyond the level — filters pure wick
fills, prices a realistic execution latency, and changes the fill rate
(some round-1 fills were wick-only touches). This changes card
semantics, so it restarts whatever cohort adopts it.

## 3. Proposed design (my recommendation)

**One lever changes the product; everything else is measured
virtually.** The round-1 lesson is that we cannot attribute an
improvement if two things change at once (CAPITAL-RULES: one lever at
a time).

- **Product lever: A (the gate)** — it attacks emission, where the
  losses originate, and its arm design loses no data. The brief prose
  is unchanged; a gated branch renders observation-only with the gate
  named (reader-visible honesty).
- **B and C run as pre-registered VIRTUAL policies** on every filled
  card of round 2 (paper-executor style, exact rules frozen at
  pre-registration): the management family (BE@1R; 50%@0.5R+BE;
  50%@1R+BE; time-scratch if MFE < 0.3R after 12h intraday / 2d swing;
  ATR-trail as falsification arm) and the 15m/5m close-to-fill variants.
  Whichever wins on round-2 data graduates to the product lever of
  round 3 — measured before adopted, the agent's learning loop.
- **Hypotheses re-registered**: H-C (product vs shadow) and H-G
  (grades) carry; H-S/H-R fold into the gate's arm comparison; H-F
  drops (no signal, no thesis). New: H-M (the round-1 MFE profile
  persists: P(MFE ≥ 0.5R | filled) ≥ 50%) — the premise the management
  lever rests on, cheap to falsify.
- **Cadence/N/duration**: unchanged cadence; round runs **8 weeks
  hard-capped** from restart, decision at min(N=30 pooled fills,
  8 weeks). N=40 per cohort was a 6-month promise at swing cadence —
  the round-1 mistake we do not repeat.
- **Stop rule (pre-registered this time)**: the round also ends early
  if the pooled product cohort reaches **−15R cumulative** — no
  discussion needed, the rule fires by itself. VICTORY-CONDITIONS'
  two-H0-rounds sunk-cost guard stands above all of this.

## 4. Decisions needed from Vincent

1. **Which lever goes to the product** — the gate (my recommendation),
   the management rule, or the 15m/5m fill? (The other two run virtual.)
2. Gate form if chosen: block breakouts on `ranging AND gex>0`, or the
   broader `ranging` alone? (Confounded in round 1; the arm design
   measures whichever we pick.)
3. Management family in the virtual set: confirm the 5 policies above
   (incl. the "50% au break-even" family) or amend thresholds NOW —
   after pre-registration they freeze.
4. N=30-pooled / 8-week cap / −15R early stop: agree or amend.
5. Restart date = the pre-registration commit date (a normal Monday
   preferred, so week slices stay clean).
