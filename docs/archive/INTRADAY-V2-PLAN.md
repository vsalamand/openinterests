# Intraday v2 — the decorrelated session product (plan)

**Status: PLAN for Vincent's review, 2026-08-09.** Vincent rejected the
panel's freeze recommendation ("je n'ai pas le temps d'attendre des
semaines") and ordered the opposite path: launch swing round 2 Monday,
and IN PARALLEL develop and launch an intraday product **decorrelated
from the swing product**, going back through the product frameworks
(superpowers spec cycle — the recorded method decision reserved it for
exactly this class of design work). This file is the plan; the spec
follows once the plan is approved.

The 4/4 panel consultation (2026-08-09) is the cahier des charges: the
current intraday is degraded swing; a real one lives on session
structure and orderflow, with its own levels and its own emission rules.

## Thesis (what the swing product cannot capture)

Intraday BTC edge lives in the SESSION, not the weekly auction: the
liquidity taken and returned around session opens. Concretely — the
overnight/Asia range gets swept before or at the New York open, and
price then rotates back through the session VWAP toward the prior
day's value. The swing brief cannot see any of this: its levels are
weekly, its candle is daily.

## Decorrelation constraints (hard rules, testable)

1. **No swing levels as triggers**: weekly/30d value areas, AVWAP and
   gamma flip are FORBIDDEN as intraday triggers (they may appear as
   context). Triggers come from the session inventory only.
2. **Own setups**: v2 launches with TWO setup families, not a free
   LLM read — (a) *sweep-reclaim*: prior-day or Asia-session extreme
   swept, then reclaimed with a 5m close back inside — target session
   VWAP / prior-day POC; (b) *IB break-retest*: first NY hour's range
   (Initial Balance) broken, retested and held on a 15m close —
   target a measured IB extension. The LLM reads the tape and writes
   the brief; the setup DETECTION is deterministic.
3. **Own fill semantics from birth**: entries confirm on a 5m candle
   CLOSE beyond the level, never a touch (the wick-fill critique,
   pre-registered as this product's rule, not retrofitted).
4. **Shared in R only**: the swing-2.0 management rule (50% at +0.5R,
   BE) applies — management is R-normalized and shareable; emission
   rules are NOT shared in either direction (comex/panel condition).

## Data axes needed (all computable from sources we already fetch)

| Axis | Source | Status |
|---|---|---|
| Session VWAP (from 00:00 UTC and NY open) | 5m candles + volume | compute at assemble |
| Prior-day OHLC, POC/VAH/VAL | existing 5m/1h candles | compute |
| Asia / London / NY session high-low | existing candles + session clock | compute |
| Initial Balance (13:30–14:30 UTC) | 5m candles | compute |
| Intra-day CVD 5m/15m | Binance klines taker-buy volume | compute (new fetch field) |
| Sweep detection (extreme taken + reclaimed) | derived | compute |

No new vendor, no new cost: everything derives from candle endpoints
already used. The one new fetch field is taker-buy volume per kline.

## Measurement (own round, per Vincent: "des rounds par produit")

- Ruleset **intraday-2.0**, its own pre-registration in RULESET.md at
  launch; the journal timeframe stays "intraday" — the ruleset stamp
  separates v2 cards from the v1 interim ones.
- Cohort restarts at the ruleset bump (new emission logic = new count,
  per the standing contamination clause).
- Cadence 13:00 UTC weekdays (unchanged slot); expiry at the NY close
  (21:00 UTC, ~8h) instead of 12h — the session thesis dies with the
  session. Stop rule −15R like every version.
- The current intraday-1.0 brief keeps running until v2 replaces it
  (no product gap; its cards are journaled, decision-count-free).

## Build plan (superpowers cycle, compressed)

1. **Spec** (Sunday 2026-08-10): docs/superpowers spec — session state
   block schema, the two setup detectors with exact parameters, the
   INTRADAY_V2 prompt, card wiring, render surface. Vincent reviews.
2. **Build** (Mon–Wed, mostly Sonnet-class work): assemble-state
   session block + CVD; setup detectors + tests; prompt + exemplar;
   5m-close fill in the resolver (a fill-semantics flag on the card,
   like management); brief renderer; smoke assertions.
3. **Dry runs** (Wed–Thu): preview rounds on live state, panel review,
   fix. The chart pipeline is reused as-is.
4. **Launch** (target Thursday 2026-08-14, Friday at the latest):
   ruleset intraday-2.0 registered, first live brief, cohort starts.

## Open questions for Vincent (with the spec)

1. Does the 13:00 slot stay, or move to 13:25 (just before the IB
   completes, so the brief frames the open rather than lagging it)?
2. Keep BTC-only for v2, or BTC+ETH from birth? (Recommendation:
   BTC-only — the generalization test comes after the thesis holds.)
3. The two setup families above, or amend before the spec freezes?
