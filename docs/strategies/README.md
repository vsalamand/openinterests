# Six candidate swing strategies — comparable fiches

*Lot 2 of the swing product mandate (`docs/machine/SWING-PRODUCT-MANDATE.md`, revision 4,
§0, §0bis, §1bis, Annexe A). Written 2026-10-13; status updated 2026-10-15 against `main`
64337d79 (release #950, render #952). Documentary, no capital. No backtest, no replay, no
performance claim, no preselection: the six stay candidates. Creating a version in the
Builder of the VPS, observing it and activating it are Vincent's gestures, one at a time;
nothing here does them.*

## Status, 2026-10-15

« Composable now » = every criterion, role, plan module and rule after the fill of the
proposed configuration exists on `main` and passes the version's checks; what remains is
Vincent's choice of the open values. « Needs » = a function the code does not have. The
twelve « composable now » configurations of the fiches (§17) were built as documents and
passed the code's own checks on 2026-10-15 — `document.py::validate` (editable, roles and
rule after the fill included), `store.py::contradiction`, `store.py::cadence`,
`after_fill.py::at_activation` — in a local script, nothing written to any store; the
refusals the fiches cite (an abstention on a range or an EMA, `c` with the stop beyond C,
the signal candle with the signal-candle stop, a 1h entry) were checked refused the same way.
An abstention is written with the comparison whose complement the element accepts: Price
change takes « > » or « < » (stored « at most » / « at least »), ADX and Funding « ≥ » or
« ≤ » (stored « below » / « above »).

| # | Candidate | Fiche | Versions | Proposed configuration | Status | What is missing |
|---|---|---|---|---|---|---|
| 1 | Breakout after consolidation | [fiche](breakout-after-consolidation.md) | Long, Short | composable now (consolidation by proxy) | to complete — decisions only | thresholds, entry Daily or 4h, rule after the fill; a true range-width measure is optional (D6) |
| 2 | Expansion after compression | [fiche](expansion-after-compression.md) | Long, Short | needs a contraction criterion | undefined | the contraction criterion (lot 6c) and its definition; the retest stays out (4h clock) |
| 3 | Pullback in a trend | [fiche](pullback-in-a-trend.md) | Long, Short | composable now without the BTC/ETH context; that context needs a criterion | to complete — its own thesis to choose | the thesis (EMA stack, depth), the BTC/ETH context criterion if wanted (lot 6c) |
| 4 | Rejected breakout (swing failure) | [fiche](rejected-breakout.md) | Long, Short | composable now | to complete — decisions only | levels (pivot or period), unit, Target, rule after the fill |
| 5 | Reversal after capitulation | [fiche](reversal-after-capitulation.md) | Long | composable now | to complete — decisions only | thresholds, Current or Previous Weekly low, unit, rule after the fill |
| 6 | Deleveraging of an overloaded long | [fiche](long-deleveraging.md) | Short A (breakdown), Short B (sweep) | composable now | to complete — decisions only | thresholds, A and/or B, rule after the fill |

## Decisions for Vincent, in one pass

Each line: the question, the recommendation, why. A threshold stays a hypothesis whatever
its value; a later change is a new version.

| # | Decision | Recommendation |
|---|---|---|
| D1 | Which versions to prepare | All listed sides: 1 Long + Short, 3 Long + Short, 4 Long + Short, 5 Long, 6 Short A + B. Mirrors (5 Short blow-off, 6 Long squeeze) not now: they overlap 6 and 1 |
| D2 | Start values of the thresholds | Accept the fiches' values as written, marked hypotheses, chosen before any reading of results; never tuned on recorded data |
| D3 | Gesture after creation | Observe before activating: an observed version produces records only, no recommendation, no order (lot 3) |
| D4 | Rule after the fill, per candidate | `structural_exit` where the thesis names its own level — 1 `broken`, 4 `swept`, 5 `swept`, 6A `broken`, 6B `swept`; `hold` for 3 (C is one step from the stop, refused as a level). No `time_exit` by default: any N would be a guess |
| D5 | Entry unit | 1 Daily signal candle (a swing breakout), 3 the 4h structure (fixed), 4 4H sweep, 5 Daily sweep (a multi-day flush), 6 4h. Exits read the same unit (4h or Daily only) |
| D6 | Build one range-width criterion (lot 6c) | Yes, one function: the high–low band of the last N candles over the close. It qualifies 1's consolidation, is 2's core, and is a volatility abstention for all |
| D7 | Pullback's own thesis | Daily EMA stack (21 > 50 and 50 > 200) as context, ADX abstention; no depth criterion in v1. Build the BTC/ETH trend criterion (lot 6c) only if you want 3 to abstain on BTC |
| D8 | Rejected breakout's level | Swing pivot, strength 3, on 4H, again `yes`, life 12 (your default). Period levels as a later version |
| D9 | Capitulation's level | Weekly · Previous Low (a current-week low is swept again at every new low of a falling week) |
| D10 | Deleveraging's « no new high » | Prepare both: A without it (breakdown), B with it (sweep of a swing high) |
| D11 | Expansion after compression | Waits for D6; no 1h clock, no retest entry |

## The plan every fiche follows

1. Situation and mechanism · 2. Context and **abstention rule** (trend, range, high
volatility) · 3. Trigger · 4. Invalidation · 5. Stop · 6. Exit · 7. **When the thesis
ages** · 8. Horizon · 9. Failure modes · 10. **Posture facing a concurrent signal** ·
11. Data needed · 12. Composable today · 13. Missing functions · 14. Open definitions ·
15. Thresholds, all hypotheses · 16. Entry into the Builder · 17. Proposed configurations.

## Facts every fiche relies on (verified on `main` 64337d79)

Paths are under `src/openinterests/research/strategies/`.

| Fact | Where |
|---|---|
| A version is judged at each 4h close only; a criterion on `15m`, `1h` or a `1H` level, or a signal candle on `1h`, is refused at activation and at observation (« needs a clock faster than the 4h close ») | `engine.py` docstring (CADENCE) · `store.py::FAST`, `cadence`, `_checked` |
| Every active criterion must pass, in order; no « or », no « not » | `evaluate.py::evaluate` |
| A composition carries ONE direction; a criterion whose side contradicts it is refused: Breakout and A–B–C are Long, Breakdown and A′–B′–C′ are Short, Swept below Long, Swept above Short, a bullish divergence Long, a bearish one Short | `composition.py::DIRECTIONS` · `store.py::_SIDE_OF`, `contradiction` · `sweep.py::SIDE` |
| Composer modules: entry `structure` or `signal_candle` (1h, 4h, Daily; worst entry 0–20 % beyond the close); stop `c`, `signal_extreme`, `extreme_n` (1–299), `level`, `share`; Target `key_level` (Long only outside the A′–B′–C′ plan), `r_multiple`, `level`; validity `hours` or `candles` | `composition.py::ENTRIES`, `STOPS`, `TARGETS`, `VALIDITIES`, `check` · `composer.py::_plan` |
| **Roles (lot 6a)**: `context`, `trigger`, `abstain`, all or none in a version. An event (breakout, breakdown, structure, sweep, crossing, divergence, candle shape) is the trigger; a condition is context, or abstain when its comparison is above, below, at most or at least. Not abstain: a range (`between`), a close against an EMA, EMA against EMA, strength, a level close. The author writes the abstention (« ADX ≥ 25 »), the version stores its exact complement (« below 25 »); the evaluation ignores roles | `roles.py::role`, `allowed`, `check`, `COMPLEMENT`, `flip` · `evaluate.py::_role` |
| **Rule after the fill (lot 6b)**, optional, in the fingerprint: `hold` (absent = hold), `time_exit` N closes 1–500, `structural_exit` on a close beyond `signal_candle`, `c`, `swept`, `broken` or `matrix` (name, period). Exits read 4h or Daily closes only. A level one price step from the stop is refused: `c` with stop `c`, `signal_candle` with stop `signal_extreme`, the stop's own matrix level | `after_fill.py::KINDS`, `LEVELS`, `check`, `at_activation`, `resolve`, `SAME_AS_STOP` |
| **Observed state (lot 3)**: Vincent observes a saved version from the Builder; it is judged with the active ones, its records apart, never a recommendation | `store.py::observe`, `unobserve`, `states` · `research/observed.py` |
| Strength shows the 7-day gaps to BTC and ETH beside the verdict, never judged | `evaluate.py::relative_gaps` |
| The net R of an executed trade counts the funding really paid or received (`userFunding`) | `momentum_breakout/testnet.py::funding_between`, `net_result` · `momentum_breakout/trades.py::funding` |
| Spot data (Binance, Coinbase) are collected; no criterion reads them | `research/spot/` · `document.py::CATALOGUE` |
| The trader refuses a stop farther than 10 % from the worst entry and sizes at 1 % risk | `limits.py::EXECUTION` |
| 4h candles are read 40 days deep (≈ 240 candles), Daily 800 days; at most 300 closed candles are used | `preview.py::readings` · `momentum_breakout/indicators.py::WINDOW` |
| Open interest from 5-minute captures kept 7 days: windows 1h, 4h, 24h, 72h | `registry.py::ALIASES`, `DIRECT`, `UNAVAILABLE` |
| Still absent: a volatility or range-width criterion, a lower-wick criterion, a criterion reading BTC's or ETH's own trend, an entry at a retest | `document.py::CATALOGUE` · `composition.py::ENTRIES` |

## Rule of entry into the Builder (same for all six)

A candidate enters the Builder of the VPS when its rules are defined — open definitions
closed by Vincent, thresholds chosen and marked hypotheses — and its indispensable data are
present. Roles (lot 6a) and the rule after the fill (lot 6b) now exist, so they no longer
block. Entry, observation and activation stay three acts of Vincent, one candidate at a time.
