# Six candidate swing strategies — comparable fiches

*Lot 2 of the swing product mandate (`docs/machine/SWING-PRODUCT-MANDATE.md`, revision 4,
§0, §0bis, §1bis, Annexe A). Written 2026-10-13 against `main` 04d3e268. Documentary, no
capital. No backtest, no replay, no performance claim, no preselection: the six stay
candidates, all inactive, none drafted in the Builder of the VPS.*

| # | Candidate | Fiche | Versions | Entry into the Builder |
|---|---|---|---|---|
| 1 | Breakout after consolidation | [breakout-after-consolidation.md](breakout-after-consolidation.md) | Long, Short | not yet |
| 2 | Expansion after compression | [expansion-after-compression.md](expansion-after-compression.md) | Long, Short | not yet |
| 3 | Pullback in a trend | [pullback-in-a-trend.md](pullback-in-a-trend.md) | Long, Short | not yet |
| 4 | Rejected breakout (swing failure) | [rejected-breakout.md](rejected-breakout.md) | Long, Short | not yet |
| 5 | Reversal after capitulation | [reversal-after-capitulation.md](reversal-after-capitulation.md) | Long | not yet |
| 6 | Deleveraging of an overloaded long | [long-deleveraging.md](long-deleveraging.md) | Short | not yet |

## The plan every fiche follows

1. Situation and mechanism · 2. Context and **abstention rule** (trend, range, high
volatility) · 3. Trigger · 4. Invalidation · 5. Stop · 6. Exit · 7. **When the thesis
ages** · 8. Horizon · 9. Failure modes · 10. **Posture facing a concurrent signal** ·
11. Data needed · 12. Composable today · 13. Missing functions · 14. Open definitions ·
15. Thresholds, all hypotheses · 16. Entry into the Builder.

## Facts every fiche relies on (verified on `main` 04d3e268)

Paths are under `src/openinterests/research/strategies/`.

| Fact | Where |
|---|---|
| A version is judged at each 4h close only; a criterion on `15m`, `1h` or a `1H` level, or a signal candle on `1h`, is refused at activation (« needs a clock faster than the 4h close ») | `engine.py` docstring (CADENCE) · `store.py::FAST`, `store.py::cadence` |
| Every active criterion must pass, in order; no « or », no « not ». An abstention is written as the criterion that must pass (« abstains when ADX 14 Daily over 25 » = « ADX 14 · Daily · under 25 ») | `evaluate.py::evaluate` |
| A composition carries ONE direction; a criterion whose side contradicts it is refused at activation: Breakout and A–B–C are Long, Breakdown and A′–B′–C′ are Short, Swept below is Long, Swept above is Short, a bullish divergence Long, a bearish one Short | `composition.py::DIRECTIONS` · `store.py::_SIDE_OF`, `store.py::contradiction` · `sweep.py::SIDE` |
| Composer modules: entry `structure` or `signal_candle` (1h, 4h, Daily; worst entry 0–20 % beyond the close); stop `c`, `signal_extreme`, `extreme_n` (1–299), `level`, `share`; Target `key_level` (Long only outside the A′–B′–C′ plan), `r_multiple`, `level`; validity `hours` or `candles` | `composition.py::ENTRIES`, `STOPS`, `TARGETS`, `VALIDITIES`, `check` · `composer.py::_plan` |
| No module after the fill: a composition is exactly {direction, entry, stop, target, validity}. Today every position is held to its stop or Target — `hold` is the only behaviour, and the mandate's default (§0bis 8) | `composition.py::check` |
| A criterion may carry a `role` (lot 6a): `context`, `trigger` or `abstain`, all or none in a version, absent on every version written before (fingerprints unchanged). A trigger is an event; context and abstain are conditions; `abstain` only on above, below, at most, at least (each the exact complement of another; not on a level, a range, a close against an EMA). The author sets the abstention condition itself (« 24h change > 30 % »); the version stores its exact complement (« ≤ 30 % »), the criterion that must pass, so the evaluation ignores roles; failing it says « abstains · ADX D ≥ 25 » | `roles.py::allowed`, `check`, `COMPLEMENT`, `flip` · `document.py::validate` · `evaluate.py::_role` |
| The trader refuses a stop farther than 10 % from the worst entry and sizes at 1 % risk | `limits.py::EXECUTION` · `momentum_breakout/plans.py::MAX_STOP_DISTANCE`, `RISK_FRACTION_V3` |
| 4h candles are read 40 days deep (≈ 240 candles), Daily 800 days; at most the last 300 closed candles of a timeframe are used | `preview.py::readings` (`candles(coin, "4h", 40)`, `DAILY_DAYS`) · `momentum_breakout/indicators.py::WINDOW` |
| Open interest comes from 5-minute captures kept 7 days: windows 1h, 4h, 24h, 72h; 7d and 30d are « Needs longer history » | `registry.py::ALIASES`, `DIRECT`, `UNAVAILABLE` |
| No volatility or range-width criterion (no ATR share, no high–low width); ATR 14 exists only inside the A′–B′–C′ leg rule | `document.py::CATALOGUE` · `short_abc.py` docstring |
| No lower-wick criterion: « Closed near its high » (upper wick, at most) has no mirror | `document.py::CATALOGUE["m.upper_wick"]` |
| No criterion reads BTC's or ETH's own trend; « Strength » compares the market's change with theirs | `document.py::CATALOGUE["m.relative_strength"]` |
| Spot data from Binance or Coinbase are not collected yet (lot 5); when they are, they inform a reading and are never a criterion by themselves | mandate §0, §1bis, lot 5 |

## Rule of entry into the Builder (same for all six)

A candidate enters the Builder of the VPS only when (a) its rules are defined — every open
definition closed by Vincent, every threshold chosen and still marked a hypothesis; (b) its
indispensable data are present in production; (c) the role of each criterion can be written
(lot 6a) and the rule after the fill can be declared in the version (lot 6b) — the mandate
makes both an entry condition for every candidate. Entry, observation and activation are
three acts of Vincent, one candidate at a time. Today all six read « not yet ».
