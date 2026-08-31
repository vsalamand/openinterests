# Round 2 — proposal v2: versioned iteration (framework agreed)

Status: **ARBITRATED AND SUPERSEDED 2026-08-09** — Vincent ruled on the
remaining decisions (filter `ranging` alone; partial 50% at +0.5R + BE;
launch Monday 2026-08-11) and the pre-registration of record is now
**docs/RULESET.md** (swing-2.0). On the swing/intraday question this
file left open, the panel consultation and comex recommended freezing
intraday; Vincent ruled the other way — the rebuild plan is
**docs/INTRADAY-V2-PLAN.md**. This file stays as the design rationale
behind those two documents.

## What changed from v1 (Vincent's two objections, both upheld)

1. *"Pourquoi choisir une seule variable ?"* — the one-lever-at-a-time
   rule protected before/after attribution, but our design affords
   better: **every change carries its own internal counterfactual**
   (filtered-out cards still journaled and resolved; every management
   policy computed on every fill from MFE/MAE; fill-semantics variants
   computed on the same touches). So the filter AND the management rule
   enter the product together, and attribution survives.
2. *"8 semaines c'est trop long… on en a pour des années."* — frozen
   rounds are replaced by **versioned continuous iteration**: the
   journal never restarts, rules may change any week, and honesty
   moves from "nothing changes during the window" to "nothing changes
   without a version stamp".

## The versioned model (replaces frozen rounds)

- **Every card is stamped with the ruleset version** that produced it
  (alongside the existing cohort key). A rule change = version bump +
  dated changelog line (docs/RULESET.md, created at v2.0). The one
  remaining sin is silent drift: a rule change without a bump.
- **Evidence accumulates across versions**: slicing is by version, and
  a rule unchanged across versions keeps its whole history. Weekly
  looks steer ("continue / adjust"); verdicts come from cumulative N —
  a number at N=6 is a hint and is labeled as such.
- **Late-edge guarantee** (the "round 10" question): the full market
  fingerprint of every card and every day has been archived since day
  one (`market_history`, card contexts), so an idea born later is
  testable retroactively on everything already collected, and every
  card emitted under compatible rules counts toward its N. Time
  invested capitalizes; it does not expire.
- **Stop rule, pre-registered**: a version whose product cards reach
  **−15R cumulative (pooled)** stops itself — roll back or version
  forward, no discussion needed. VICTORY-CONDITIONS (two-H0-rounds
  sunk-cost guard) stands above the whole mechanism.

## Ruleset v2.0 — what enters the product

1. **Emission filter on breakout cards** (all 5 round-1 breakout fills
   died at the full stop): a breakout-class branch is demoted to
   observation-only — the rendered line names the filter — when the
   filter condition holds. The filtered card is journaled silently in a
   `filtered` arm and resolved identically: published vs filtered is
   the comparison, at full N.
2. **Trade management on filled cards**: partial 50% off at +XR, stop
   to break-even (Vincent's ask; replay Δ +0.45R to +0.50R on round-1
   fills). The plan renders the rule (deterministic Execution block),
   the resolver applies it to v2 cards, post-mortems and track record
   report managed outcomes. Caveats carried from the replay: winners'
   BE wick-outs invisible at candle granularity (optimistic bound);
   one extra exit leg of friction per partial.
3. **Virtual policy set, computed on every fill** (pre-registered,
   frozen at v2.0): unmanaged baseline (the counterfactual for #2);
   BE@+1R no partial; 50%@+0.5R; 50%@+0.7R; 50%@+1R; 33%@+1R;
   time-scratch (exit if MFE < 0.3R after 12h intraday / 2 days
   swing); ATR-chandelier trail as the falsification arm (expected to
   lose — Davey). Plus fill-semantics variants on the same touches:
   touch (current), 15m-close confirm, 5m-close confirm (Vincent's
   carry-over). The winner on cumulative data graduates to a later
   version's product rule — measured before adopted.

## Hypotheses at v2.0 (sign-checks on cumulative N, per cohort)

- **H-C** (product vs shadow) and **H-G** (grades order outcomes,
  currently failing in sign) carry from round 1 unchanged.
- **H-S / H-R** fold into the filter's two arms (published vs
  filtered IS the setup×regime comparison, now with an intervention).
- **H-F** (crowding) drops — no signal, no thesis.
- **H-M** (new): the round-1 excursion profile persists —
  P(MFE ≥ 0.5R | filled) ≥ 50%. This is the premise the management
  lever rests on; if it fails, the partial rule loses its footing and
  the management version rolls back.
- Managed-vs-unmanaged on v2 fills is the product's own arm (#2 vs its
  virtual baseline).

## Swing vs intraday under this model

No separate "rounds" anymore — ONE versioned ruleset, TWO measurement
cohorts that differ only by their physics:

| | Swing (BTC+ETH) | Intraday (BTC) |
|---|---|---|
| Briefs feeding cards | Mon/Thu + event regens | weekdays 13:00 UTC |
| Fill/resolution | touch, 1h candles | touch, 5m candles |
| Expiry | days (horizon bounds) | 12h |
| Friction constant | 0.10R | 0.20R |
| Round-1 base rate | 17 fills, few clusters (N effectif ~5) | 5 fills, 62% no_fill |
| Time-scratch param | 2 days | 12h |

Same filter, same management rule, same virtual set — thresholds are in
R, so they are timeframe-agnostic by construction; only the time-based
parameters differ (table). Cohorts accumulate N at different speeds:
intraday produces independent fills faster in calendar time (one brief
per weekday, no overnight overlap), swing fills cluster (the round-1
11-card cluster), so the intraday cohort will usually answer a
hypothesis first and the swing cohort confirms or contradicts it on
slower, less independent data. Verdicts are read per cohort, never
pooled across the friction boundary except where pre-registered
(H-G pooled, as in round 1).

## Remaining decisions (then v2.0 is written and stamped)

1. **Filter condition**: `ranging` alone (recommended — covers all 5
   round-1 deaths, one moving part, gamma stays a measured axis) or
   `ranging AND gex > 0` (narrower, keeps more breakouts published).
2. **Management threshold X**: +0.5R (recommended — conventional
   practitioner mark, avoids adopting the in-sample-tuned 0.7R) or
   +0.7R (best in replay, but it IS the round-1 MFE median).
3. **Launch date**: the v2.0 pre-registration commit; a Monday
   preferred so week slices stay clean.
