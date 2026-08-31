# VALIDATION — intraday (Day Trade Brief) cohort

**Pre-registered 2026-08-02, before the first intraday card was emitted.**
This file is the protocol of record for judging the intraday product. It is
written BEFORE the data exists, precisely because the mechanical backtests
(V1–V5) taught us what post-hoc thresholds are worth: V2's in-sample "edge"
died out-of-sample, and the false-discovery count compounds silently. The
swing cohort keeps its own (deferred) protocol; this one is separate.

## Cohort under test

- Key: (lexicon v0.6, claude-opus-4-8, timeframe "intraday", asset "BTC").
- Instrument: setup cards emitted by the 13:00 UTC Day Trade Brief —
  touch-fill, 12h expiry, 5m resolution, immutable and hashed at emission.
- Friction constant: **0.20R per filled trade** (hypotheses documented in
  `analysis/cost_per_trade.py`). Fixed for the whole round — not revisable
  after data.

## Hypotheses

- **H0**: net expectancy per filled card ≤ 0 at 0.20R friction.
- **H1**: net expectancy per filled card > 0 at 0.20R friction.

Primary metric: mean realized R per **filled** card (no_fill excluded),
minus 0.20R, under the `touch` policy (the card's own semantics). The paper
executor's other policies (retest0/retest38/morning) are descriptive
context, not the decision metric.

## Decision rule — evaluated ONCE at N = 40 filled cards

At current cadence (1 brief/day on weekdays — 7/7 for the first two days,
weekdays-only from 2026-08-03, reader decision — 0–2 cards/day) N=40 is
expected in roughly 5–10 weeks.

- **Net expectancy ≤ 0** → H0 stands. The selection layer has no intraday
  edge in its current form. Outcome: iterate the selection layer (grades,
  context features) and open a NEW pre-registered round — or kill the
  product. No silent continuation.
- **Net > 0, bootstrap 90% CI on the mean includes 0** → inconclusive.
  Continue, re-evaluate once at N = 80. One extension only.
- **Net > 0, CI lower bound > 0** → H1. Promote: ETH tactical cohort
  (generalization test), and session expansion IF the fill-session slices
  show fills clustering outside the covered window.

Interim looks before N=40 are DESCRIPTIVE ONLY (weekly report, cohort
slices). No parameter, threshold or emission-logic change may be justified
by an interim look.

## Secondary observables (non-decisional)

Grade ordering (does A ≥ B ≥ C order outcomes?), fill-session slices
(asia/london/ny/late, weekend/us_holiday), MFE/MAE medians, declared vs
effective grade gap, alternative executor policies. These inform the NEXT
round's selection hypotheses; they never rescue this round.

## Contamination clauses

- A lexicon or generation-model bump opens a new cohort → the count
  restarts. The lexicon stays frozen during the round.
- Any change to card emission or selection logic (grades rubric, R:R
  minimum, dedupe, expiry, resolution) mid-round marks the round
  contaminated → the count restarts from the change.
- Renderer/copywriting changes do NOT contaminate (cards are derived from
  the read's structured endpoints, not from prose).
- If this file is edited after data exists, the diff itself is the record
  of protocol deviation — git history is the audit trail.

## Protocol notes

- 2026-08-08 — **ROUND 1 CLOSED EARLY, before N=40 (Vincent: "Clos")**.
  The reader closed the round on product grounds after the swing journal
  showed −0.53R over 17 resolutions ("on sait déjà que ça ne fonctionne
  pas en l'état"). Consequence under this protocol: the N=40 decision
  rule was never reached, so NO H0/H1 verdict is claimed — the closure
  readout (`analysis/round1_readout.py`) is descriptive only, the same
  honesty class as the interim looks. Round 2 opens ONLY after its
  conditions are discussed and pre-registered (a successor to this file
  and to ROUND-1-HYPOTHESES.md); until then production runs unchanged
  and interim cards belong to no decision count. This early stop is
  itself a recorded protocol deviation: the protocol said "evaluated
  ONCE at N=40", the product decided otherwise, and this note is the
  audit trail rather than a silent rewrite.

- 2026-08-05 — **ROUND-1 GEOMETRY FREEZE** (Vincent's go, "go sur tout"):
  one final batch of plan-geometry changes ships together, and the count
  RESTARTS from this date (cards before it stay journaled, out of the
  N=40 decision count). The batch: (1) placement discipline — targets in
  front of observed liquidation zones/walls, sequenced paths, crossings
  named; (2) target selection — nearest meaningful sourced level, farther
  sourced level when the nearest fails the minimum; (3) the 2:1 minimum,
  grades and entry cap evaluated NET of the product friction (0.2R
  intraday / 0.1R swing, constants in `read.FRICTION_R`). Excluded BY
  DESIGN: any emission filtering (momentum/grade/regime/crowding) — those
  are round-1 hypotheses and must keep both comparison arms. AFTER this
  batch the plan geometry is FROZEN until the round-1 verdict: further
  panel findings queue for round 2, whatever they say.
- 2026-08-03 (N=2 emitted, 0 boundary looks): the audit found the intraday
  gold exemplar predates setup grades, so intraday branches omitted them
  and every intraday card fell back to confidence "mod" — H-G and the
  grade-ordering observable were structurally unevaluable. The
  INTRADAY_OVERRIDE prompt now requires grades. This touches the grades
  rubric's reach → per the clause above the filled-card count RESTARTS
  from this change (cost: the 2 pre-change cards drop out of the N=40
  decision count; they stay journaled).
