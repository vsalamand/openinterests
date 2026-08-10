# Intraday-2.2 — extension: the T2 (range) and T4 (momentum) families

**Status: FOR COMEX SCORING, 2026-08-09.** Vincent's order after the
T1 veto left the lab mono-family: *"je veux au moins 1 setup par
régime… Ok go pour concevoir les 2 familles."* This doc is the
standalone spec the comex scores; on adoption it folds into
docs/INTRADAY-2.2-SELECTION.md and the params freeze.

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

- **Location**: the candle's extreme reaches within 0.3% of — or
  beyond — a frozen level: prior-day high/low, prior-day VAH/VAL.
  Levels above spot are fade-short anchors, below are fade-long.
- **Signal (effort-vs-result, one candle)**: the candle's taker delta
  is beyond the 95th percentile of the trailing 14d 5m distribution,
  PRESSING INTO the level (buyers at a high, sellers at a low), and
  the candle CLOSES back on the inside of the level — the aggressors
  were absorbed at structure.
- **Entry**: that candle's close (the close back inside IS the
  confirmation; no second-candle demand — the 2.1 funnel lesson).
- **Stop**: beyond the absorption extreme + 0.10% buffer, floored to
  0.60% of entry.
- **Target**: the prior-day POC (fallback prior-day close when no
  profile). A setup whose gross R:R < 1.2 does not exist (unpayable).
- One setup per side per day; 8h expiry; raw + selected twin.

Frozen params: `{"delta_pct": 95, "level_tol_pct": 0.3,
"stop_buffer_pct": 0.10, "min_stop_pct": 0.60, "min_rr": 1.2}`.

## T4 — impulse-pullback continuation (momentum family)

Why not the dead form: 2.0's B family bought BREAKS (entry into the
move — chasing); 2.1's vwap families traded a vwap CROSS (no impulse
evidence, no pullback discount). T4 requires a flow-driven impulse,
then buys the RETRACE at a measured discount, resuming with flow —
the one continuation shape the dead families never tested. The HL
profitable cohort holds winners for hours; the losing cohort's
chase-and-add is excluded by construction (one entry, no adds).

- **Impulse**: 6 consecutive candles moving ≥ 1.0% whose summed taker
  delta is beyond the 95th percentile WITH the move (aggressive flow
  drives it, not a drift).
- **Pullback**: within the next 24 candles (2h), price retraces into
  the 38–62% zone of the impulse height. A retrace beyond 62% kills
  the episode (impulse failed). The pullback's cumulative counter-flow
  must stay under 50% of the impulse's delta magnitude (a passive
  pullback, not a counter-attack).
- **Resumption (entry)**: after the zone is touched, the first candle
  whose own delta is WITH the impulse and whose close crosses above
  the prior close (mirror of T3's flip). Entry at that close.
- **Stop**: beyond the pullback extreme + 0.15% buffer, floored 0.60%.
- **Target**: measured move — impulse height projected from the
  pullback extreme. Gross R:R < 1.2 → the episode is spent.
- One setup per side per day; 8h expiry; raw + selected twin.

Frozen params: `{"move_pct": 1.0, "move_n": 6, "flow_pct": 95,
"retr_lo": 0.38, "retr_hi": 0.62, "window_n": 24, "passive_frac": 0.5,
"stop_buffer_pct": 0.15, "min_stop_pct": 0.60, "min_rr": 1.2}`.

## Known tensions (say them before the comex does)

1. **The frozen confluence axes are mean-reversion-flavored** (funding
   against, OI falling, entry against 1h perp delta). T4's selected
   twin will be RARE by construction. The axis list is frozen 90 days
   (comex amendment 6) — we do NOT fork a per-family axis list; the
   per-family paired read at its N floor is the instrument that shows
   whether the selection layer anti-selects momentum. That finding
   would itself be the round's most valuable output.
2. **Arm count**: adding T2+T4 × BTC/ETH × raw/selected doubles the
   lab to ~14 arms vs the "six arms max at launch" amendment. Vincent
   arbitrated regime coverage over concentration (2026-08-09); the
   per-arm N≥15 promotion floor and the PRIMARY pooled read are
   unchanged, so multiplicity control stands.
3. **Veto next**: both families get ONE veto pass (frozen params, no
   re-parametering) on the 200d BTC cache before wiring — the same
   line that killed T1 (−0.15R net at n≥20, and the null arm as the
   floor to beat).

## Questions for the comex (NOTE: x/5 each family + one line per seat)

1. T2 as specified: does the structure-anchor + POC-target redefinition
   escape the dead Bollinger form, or is it the same trade renamed?
2. T4 as specified: is impulse-pullback-resumption genuinely distinct
   from the dead break/cross families, and are the 38–62% zone and
   passive-pullback conditions the right frozen form?
3. Any parameter you would change BEFORE the freeze (one veto pass,
   no iteration afterward)?
4. Any tension we missed?
