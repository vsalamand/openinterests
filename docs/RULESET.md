# RULESET — the versioned rules of record

Created 2026-08-09 (versioned iteration replaces frozen rounds —
CLAUDE.md decision of the same day). **Every card is stamped with the
ruleset version that produced it** (`card.ruleset`, hashed). Rules may
change any week; a change REQUIRES a version bump here with a dated
line. The one remaining sin is silent drift: a rule change without a
bump. Constants live in `src/openinterests/cards/ruleset.py`; the tests
in `tests/test_ruleset_v2.py` are this file's guards.

## Reading rules (fixed, all versions)

- **Forward-only**: a version's numbers start at its own first card.
  Retroactive replays over older cards are legitimate analysis but are
  always labeled COUNTERFACTUAL — never mixed into a version's record.
  (Risk seat condition, comex 2026-08-09.)
- **Verdicts come from cumulative N**; weekly looks steer. A slice
  under SLICE_MIN (8) per side is a hint, labeled as such.
- **Stop rule**: a version whose pooled product cards reach **−15R
  cumulative** stops itself — roll back or version forward, no
  discussion needed. VICTORY-CONDITIONS stands above everything here.
- The cohort key (lexicon, model, timeframe, asset) is unchanged; the
  ruleset version is a slicing axis inside it.

## swing — active version: **swing-2.1**

### swing-2.1 (2026-08-10; what Monday actually launches)

Vincent, reviewing swing-2.0 before its first card: *"Gestion : la
règle n'est pas bonne. 50% à 0.5R n'est pas efficace… je ne vois pas
la règle [du break-even]."* The MANAGEMENT half of swing-2.0 is
**suspended pre-launch** — no card ever carried it, so no cohort is
touched. swing-2.1 = the emission filter alone; fills stay v1
semantics (touch, hold to target-or-stop). The management redesign
(explicit BE rule at +1R on a 15m close, 15m entry semantics,
re-trigger) is docs/SWING-V2-RULES-REVIEW.md, and ships as swing-2.2
once validated.

## swing — superseded: swing-2.0 (never emitted a card)

### swing-2.0 (2026-08-09; first scheduled brief Monday 2026-08-11)

Vincent's arbitration 2026-08-09 ("Ok go" + "2, 3 et 4. Ok pour ta
reco"). Changes vs swing-1.x (hold-to-target-or-stop, no filter):

1. **Emission filter**: a breakout-class card (setup_type `breakout`)
   in `ranging` regime (Kaufman-ER at emission) is NOT published — the
   branch renders "observation only: filtered by rule (breakout in
   ranging regime)" and the card is journaled in the **filtered arm**
   (`data/filtered_cards.jsonl`), resolved identically, never in
   product stats. Published-vs-filtered is the filter's comparison at
   full N. Basis: 5/5 round-1 breakout fills died at the full stop,
   all emitted in ranging.
2. **Trade management**: filled cards take **50% off at +0.5R** and
   move the stop to **break-even** (`card.management`, hashed; the
   resolver applies it). Threshold +0.5R chosen over the replay's best
   +0.7R because 0.7R IS the round-1 MFE median (in-sample); 0.5R is
   the practitioner mark. Resolution semantics (candle-granularity,
   conservative, mirrors SPEC §5.6):
   - the partial fires on the first post-fill candle whose favorable
     extreme reaches entry + 0.5R (never the fill candle: its
     favorable side may pre-date the fill). One exception: when the
     TARGET resolves on a candle, the partial banks in passing —
     partial_px lies on the path to the target — and only then; a
     target closer than +0.5R never banks a partial (no fill at a
     price never traded);
   - the stop moves to BE at the partial candle's CLOSE — that
     candle's own retreat to entry is not an exit (the stop did not
     yet exist mid-candle);
   - afterwards BE beats target in the same candle (unfavorable
     ordering assumed); the original stop is subsumed by BE;
   - realized R = 0.25R banked + 0.5 × remainder R; `mfe_r`/`mae_r`
     stay the RAW unmanaged excursions (the virtual policies feed on
     them); the resolution event carries `managed`, `partial_ts`, and
     `r_unmanaged` (the internal counterfactual) when the unmanaged
     walk resolves in the same candle window, else `unmanaged_open`.
3. **Virtual policy set** (computed at readout from journalled MFE/MAE
   and, where needed, the candle archive — no runtime): unmanaged
   baseline; BE@+1R no partial; 50%@+0.5R; 50%@+0.7R; 50%@+1R;
   33%@+1R; time-scratch (exit if MFE < 0.3R after 2 days swing /
   12h intraday); ATR-chandelier trail (falsification arm). Fill
   variants (15m/5m close confirm) are measured on the same touches;
   5m granularity ages out of the candle API in ~17 days, so those
   readouts run at least fortnightly.

Not changed by swing-2.0: shadow control rules (SHADOW-CARDS.md —
unmanaged by design, its count continues), dedupe, expiry, R:R
minimum, grades, friction constants.

## intraday — active version: **intraday-1.0**

The launch ruleset (touch fill, 12h expiry, no filter, no management),
kept while the decorrelated session product is built
(docs/INTRADAY-V2-PLAN.md). The current 13:00 brief keeps running and
journaling under this version until the new product replaces it —
its interim cards belong to no decision count (round-1 closure note).

## Changelog

- 2026-08-10 — **swing-2.1**: management suspended pre-launch (reader
  review: the 50%@+0.5R rule is a salvage patch, not a trading rule —
  the math is in SWING-V2-RULES-REVIEW.md); filter unchanged; Monday
  launches filter-only. swing-2.0 never emitted a card.
- 2026-08-09 — file created; swing-2.0 registered (filter + management
  + virtual set); intraday-1.0 named as the standing launch ruleset.
