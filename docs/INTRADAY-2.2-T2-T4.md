# Intraday-2.2 — extension: the T2 (range) and T4 (momentum) families

**Status: FROZEN AFTER TWO SCORED ROUNDS — awaiting the veto pass,
2026-08-10.** Vincent's order after the T1 veto left the lab
mono-family: *"je veux au moins 1 setup par régime… Ok go pour
concevoir les 2 familles."*

Round-1 scores (probe 31376761772; 3/4 voices — the Anthropic voice
died on exhausted API credit, both rounds, recorded): T2 3/3/2,
T4 3/2/2. Convergent amendments FOLDED (marked ✦ below).

Round-2 scores on the amended spec (probe 31377524382): **T2 3/3/3,
T4 4/4/2.** The round-1 blocker — a momentum family anti-selected by
fade axes — is resolved for both voices that raised it (ChatGPT Risk:
"mesure nettement assainie… bonne intégrité expérimentale"; Gemini
Risk: "le miroir d'axes isole parfaitement la mesure"). Grok reversed
its own round-1 ask (round 1: "créer des axes momentum-only"; round 2:
"supprimer le doublon momentum") — the taste-oscillation convergence
signal, recorded as in the swing-2.2 loop. Round-2 folds: T2 stop cap
1.5% (aberrant wicks, Gemini), T4 `episode_ts` audit key (ChatGPT),
T2/T3 co-fire overlap tag journaled in context (Gemini — measured,
never deduped). Round-2 refusals: hard regime guard on T2's selected
twin (the frozen fade layer already carries regime as an axis; a hard
fork re-opens the 90-day freeze); resumption-candle range-position
filter, in-zone expiry, 12h window (single-voice parameter taste);
"remove the momentum twin" (contradicts the round-1 tri-voice Risk
finding and Grok's own round-1 ask). Deterministic glossary (ChatGPT's
MUST): §Glossary below.

The spec is now FROZEN. One veto pass (same line that killed T1)
decides wiring; results recorded here and in RULESET.md.

## VETO PASS RESULT (2026-08-10, probe 31378021135 — final)

131 weekday sessions, BTC, unmanaged, frozen params, per-trade
friction; line: mean net < −0.15R at n ≥ 20 → frozen out.

- **T2 absorption-at-structure: VETOED** — −0.213R net n=24 (win 33%,
  median −1.20R), negative even GROSS (−0.014R). The range family's
  SECOND death (2.1 Bollinger form's replay was negative too) —
  search-ledger death #8. Detector and tests stay in the tree as the
  record; the family needs a new pre-registration to ever re-enter.
  The lab keeps NO dedicated range family: empirically, T3 fires on
  ranging days too (its raw arm journals regime-agnostically) — the
  regime coverage question is answered by measurement, not by quota.
- **T4 impulse-pullback: NOT VETOED — wired** — −0.082R net n=97
  (gross +0.111R; exits: 54 stop / 36 target / 7 expiry). Read
  honestly: raw T4 ≈ the null arm (−0.081R) after friction — the
  entire question is whether the momentum selection layer lifts it,
  which is exactly what the paired twin measures forward. Its
  prior-regime split leans the right way for that bet: trending
  +0.049R net (n=44) vs ranging −0.209R (n=51), aligned with the
  momentum mirror's regime axis. A non-veto proves nothing; the lab
  measures forward.

Lab arms after this batch: T3 capitulation fade + T4 impulse-pullback
× BTC/ETH × raw/selected (each family against its own axis list) +
the null arm. All witness, nothing publishes.

## Context (what the comex must know)

The 2.2 lab (comex-scored 4/4/3, running since 2026-08-09) journals
ALL-WITNESS pairs: every trigger journals RAW, a SELECTED twin only at
confluence ≥ 4/6 frozen axes, plus a hash-seeded null arm. Nothing
publishes; promotion = pre-registered read + Vincent's go. Geometry is
shared: 8h expiry, no adds, stop floors 0.60%, min gross R:R 1.2,
fill at the signal close, Binance-5m resolution, unmanaged.

Current arms after the veto pass: **T3 capitulation fade only** (T1
hold-hours vetoed at −0.166R net n=85, below the null arm; T2
absorption frozen by comex amendment 1 as "least-defined"). The
doctrine: backtests VETO (one pass, frozen params, no grid iteration),
validation is FORWARD. Regime coverage is the product goal — T3 is
mean-reversal-shaped; range and momentum have no live family.

Search-ledger deaths so far (the denominator): 7, including every
trend-following family tried (2.0 IB break-retest, 2.1 vwap families)
and the 2.1 Bollinger-absorption whose replay was negative. Both specs
below must therefore say WHY they are not the dead form re-armed.

## T2 — absorption at structure (range family, redefined)

Why not the dead form: 2.1's F1 anchored on a Bollinger BAND (a
mid-range touch qualified — no structure), targeted session VWAP
(tiny, decaying target), on a ~4h horizon. T2 anchors on FROZEN
STRUCTURE levels, targets the prior-day POC (a stationary magnet),
holds hours.

- **Location ✦ (round 1: no wick-graze ambiguity)**: the candle's
  extreme PIERCES a frozen level — prior-day high/low, prior-day
  VAH/VAL — by at least 0.05%, AND the candle closes back at least
  0.05% on the inside. Levels above spot are fade-short anchors,
  below are fade-long.
- **Signal (effort-vs-result, one candle)**: the candle's taker delta
  is beyond the 95th percentile of the trailing 14d 5m distribution,
  PRESSING INTO the level (buyers at a high, sellers at a low) — the
  aggressors were absorbed at structure.
- **Entry**: that candle's close (the close back inside IS the
  confirmation; no second-candle demand — the 2.1 funnel lesson).
- **Stop**: beyond the absorption extreme + 0.10% buffer, floored to
  0.60% of entry.
- **Target ✦ (round 1, Gemini)**: the prior-day POC; when the POC
  cannot pay R:R ≥ 1.2, the OPPOSITE value edge (VAL for a short at
  the high, VAH for a long at the low); only then is the setup
  unpayable and dropped. POC/VAH/VAL are the session builder's
  volume-at-price profile (price-proportional bins, `auto_bucket` —
  the same deterministic profile every other surface uses).
- One setup per side per day; 8h expiry; raw + selected twin (the
  frozen fade axes — coherent here: T2 IS a fade).

Frozen params: `{"delta_pct": 95, "break_min_pct": 0.05,
"reclaim_min_pct": 0.05, "stop_buffer_pct": 0.10, "min_stop_pct":
0.60, "min_rr": 1.2}`.

## T4 — impulse-pullback continuation (momentum family)

Why not the dead form: 2.0's B family bought BREAKS (entry into the
move — chasing); 2.1's vwap families traded a vwap CROSS (no impulse
evidence, no pullback discount). T4 requires a flow-driven impulse,
then buys the RETRACE at a measured discount, resuming with flow —
the one continuation shape the dead families never tested. The HL
profitable cohort holds winners for hours; the losing cohort's
chase-and-add is excluded by construction (one entry, no adds).

- **Impulse ✦ (round 1, ChatGPT + Gemini: vol-normalize)**: 6
  consecutive candles whose move clears max(0.8%, the trailing-14d
  90th percentile of absolute 6-candle moves — `move6_p90`, computed
  in the shared state builder) AND whose summed taker delta is beyond
  the 95th percentile WITH the move (aggressive flow drives it, not a
  drift). The same 1% means nothing at 20% vol and everything at 60%.
- **Pullback**: within the next 24 candles (2h), price retraces into
  the 38–62% zone of the impulse height. A retrace beyond 62% kills
  the episode (impulse failed). The pullback's cumulative counter-flow
  must stay under 50% of the impulse's delta magnitude (a passive
  pullback, not a counter-attack).
- **Resumption (entry) ✦ (round 1, ChatGPT + Grok: less noise)**:
  after the zone is touched, the first candle whose own delta is WITH
  the impulse and whose close breaks the prior candle's EXTREME (high
  for longs, low for shorts — a close merely above the prior close is
  chop). Entry at that close.
- **Stop**: beyond the pullback extreme + 0.15% buffer, floored 0.60%.
- **Target**: measured move — impulse height projected from the
  pullback extreme. Gross R:R < 1.2 → the episode is spent.
- One setup per side per day; 8h expiry; raw + selected twin.
- **Selected twin ✦ (round 1, ALL THREE Risk seats — the dominant
  convergent finding)**: T4's twin scores against a MOMENTUM axis
  list (`confluence_momentum`), the exact mirror of the frozen fade
  list — regime_prior trending; structure unchanged; funding NOT
  stretched with the trade (un-crowded continuation); 1h OI rising
  (new money joins); entry WITH the 1h perp delta; spot flow
  confirming. Same SELECT_MIN 4, same unjudgeable=unfavorable bias,
  frozen on the same 90-day clock. TWO selection layers now exist,
  each measured against its OWN raw arm, never against each other's;
  the original pooled fade-lift read is unchanged (T3+T2), and T4's
  lift is a separate pre-registered read at the same per-arm floor.

Frozen params: `{"move_floor_pct": 0.8, "move_n": 6, "flow_pct": 95,
"retr_lo": 0.38, "retr_hi": 0.62, "window_n": 24, "passive_frac": 0.5,
"stop_buffer_pct": 0.15, "min_stop_pct": 0.60, "min_rr": 1.2}`.

## Round-1 refusals (recorded, with reasons)

- **Delta percentile 14d→30d / same-hour seasonality** (ChatGPT): the
  14d distribution is SHARED state — T3's veto pass of record ran on
  it; forking or widening it now would silently re-parameter a family
  whose pass is closed. Revisit at the 90-day axis review.
- **Expiry 8h→16h for T4** (Gemini): the 8h expiry is the lab's shared
  hold-hours geometry; per-family expiries fragment the paired
  comparison. Longer-expiry variants are computable as VIRTUAL arms at
  readout from the archived candles — measured, not launched.
- **Window 24→18 candles / mid-impulse close** (Grok): single-voice
  parameter taste against two-voice-adopted forms; frozen as specified.
- **Macro-news filter ±30min** (Grok): no news data axis exists in the
  system; a new data axis is out of this batch's scope (scope freeze
  discipline). Ledgered as a round-boundary candidate.
- **One-per-side-per-day → per-episode** (ChatGPT tension): kept
  per-day for journal-dedupe integrity this quarter; if T4's fill
  count starves at the first read, the episode-keyed dedupe is the
  pre-named fix.
- **Drop the pdc fallback for POC** (ChatGPT): folded differently —
  the fallback chain is now POC → opposite value edge → drop; pdc
  only ever substitutes when the profile itself is missing.

## Standing tensions (restated for round 2)

1. **Arm count**: T2+T4 × BTC/ETH × raw/selected doubles the lab to
   ~14 arms vs the "six arms max at launch" amendment. Vincent
   arbitrated regime coverage over concentration; per-arm N≥15
   promotion floors and the PRIMARY pooled read are unchanged.
2. **Veto next**: both families get ONE veto pass (frozen params, no
   re-parametering) on the 200d BTC cache before wiring — the line
   that killed T1 (−0.15R net at n≥20, null arm as the floor).
3. **T2/T3 overlap** (Grok round 1): a capitulation into the prior-day
   low can fire BOTH T2 and T3. Families journal separately by design
   (the readout dedupes nothing — overlap is measured, and the
   fill-overlap independence disclosure already covers clustered
   fills).

## Glossary (deterministic — ChatGPT round-2 MUST; what the code does)

- **pierce**: the signal candle's extreme exceeds the level by ≥
  `break_min_pct` of the level (strict wicks under the buffer are NOT
  events).
- **reclaim**: the same candle's CLOSE is back on the inside of the
  level by ≥ `reclaim_min_pct` (equality counts as reclaimed).
- **level priority**: when one candle pierces several anchors, the
  NEAREST level to the extreme wins (implemented as min |ext − level|).
- **pressing into**: the candle's own taker delta beyond the p95/p5 of
  the trailing-14d 5m distribution, signed TOWARD the level (buyers at
  an upper level, sellers at a lower one).
- **zone touch (T4)**: the pullback WICK reaches the 38% line
  (equality touches); the episode dies when the wick goes strictly
  beyond the 62% line (equality survives).
- **extreme break (T4 resumption)**: close strictly beyond the prior
  candle's high (long) / low (short).
- **move6_p90**: per asset, the 90th percentile of |6-candle
  close-vs-open moves| pooled over the prior 14 calendar days of that
  asset's own 5m candles; rolling, no winsorization; missing history →
  the 0.8% floor alone.
- **unjudgeable axis**: any confluence input that is None at signal
  time scores unfavorable (bias toward the raw arm) — this IS the
  degradation path for a stale/latent flow feed (Gemini round 2).

## Questions for the comex — round 2 (NOTE: x/5 each family + one
## line per seat) — ANSWERED, see Status

1. T2 with buffered pierce/reclaim and the POC→opposite-edge target
   chain: launch-ready as a witness family?
2. T4 with the vol-normalized impulse, extreme-break resumption and
   its OWN momentum axis mirror: is the paired measurement now sound?
3. Any remaining amendment that must land BEFORE the freeze (one veto
   pass, no iteration afterward)?
