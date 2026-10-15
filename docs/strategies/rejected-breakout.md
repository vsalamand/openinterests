# Rejected breakout (swing failure)

*Candidate 4 of 6 · lot 2 of the swing product mandate · written 2026-10-13, updated
2026-10-15 against `main` 64337d79 · no Builder version. Common facts, decisions and the
entry rule: [README](README.md). Code paths are under `src/openinterests/research/strategies/`.
Every number below is a **hypothesis** unless it is a decision of Vincent, said as such.*

**Versions.** **Long** (Swept below) and **Short** (Swept above), one document per side
(`sweep.py::SIDE`, `store.py::contradiction`).

**Decided by Vincent, 2026-10-12** (`sweep.py` docstring): a composed strategy, not a
criterion; the level is a period level of the matrix or a confirmed, untouched swing pivot;
one rejection is one signal; it fires at its close and lives 12 candles of its own unit by
default, adjustable; a close back beyond the level ends it; the stop sits beyond the
rejection's wick; a 1H sweep is not activable while the engine judges 4h closes only.

| # | Section | Content |
|---|---|---|
| 1 | Situation and mechanism | Price runs the stops beyond a known level but cannot close beyond it: the breakout traders are trapped, their exits push price back through the range. |
| 2 | Context where it applies | A level the market respects — a period high/low or a confirmed swing pivot — at a range edge or the end of a leg. |
| 2a | **Abstains when — trend** | A strong trend against the rejection: ADX 14 · Daily ≥ 30 → `abstain`, stored `m.adx` · 1D · `below` 30. The side: Trend · Daily · close above EMA 50 (Long) / below (Short) → `context`. |
| 2b | **Abstains when — range** | None: a range edge is the native context (explicit choice). |
| 2c | **Abstains when — high volatility** | Price change · 24h > +12 % and < −12 % (a cascade breaks the level next candle) → two `abstain`, stored `m.change` · 24h · `at_most` 0.12 and `at_least` −0.12. |
| 3 | Trigger | Level · 4H · swing low (Long) / high (Short), strength 3 · Swept below / Swept above · life 12 · again `yes`. |
| 4 | Invalidation | A 4h close back beyond the swept level (`sweep.py::judge`: « level broken »). |
| 5 | Stop | One price step beyond the rejection candle's wick (`composer.py::_plan`). |
| 6 | Exit | 2 R. |
| 7 | **When the thesis ages** | `structural_exit` on a 4h close beyond the **swept** level, recommended (D4) — the thesis's own invalidation, above the wick stop. `time_exit` 12 4h candles possible, not recommended. |
| 8 | Horizon | 1 to 5 days. |
| 9 | Failure modes | The level breaks on the next candles (a real breakout); a rejection dated before the strategy's activation issues nothing (`engine.py`); a long wick gives a stop beyond 10 % → not executable; the 1H rejection is not judged. |
| 10 | **Posture facing a concurrent signal** | Breakout (1) on the same level, opposite side: exclusive at one close, possible on different closes. Capitulation (5) on a Weekly low: same side, often the same candle — cumulative exposure. Deleveraging (6) B: same side, near-identical trigger. No priority and no conflict mark (Vincent, 2026-10-14): both recommendations are listed, the trader decides; once a trade holds the market, the second order is refused at Approve with the rule named, « one trade per market · #n open on X ». |
| 11 | Data needed | Hyperliquid 4h and Daily candles. Spot (collected): informs whether the sweep was taken on spot or only on perps — **never a filter by default**. |

## 12 · Composable today

| Element | Code |
|---|---|
| Level · Swept above / below · `period` or `pivot` (strength 2/3/5) · life 1–100 · again · trigger | `document.py::CATALOGUE["level.condition"]` · `sweep.py::judge`, `check` · `roles.py::LEVEL_EVENTS` |
| Candle 4H or 1D (1H refused) | `registry.py::ALIASES`, `DIRECT` · `store.py::cadence` |
| ADX · abstain; Trend · context; Price change · abstain | `registry.py` · `roles.py::allowed` |
| Signal candle 4h · stop `signal_extreme` (beyond the wick) · Target `r_multiple` / `level` · `structural_exit` `swept` | `composition.py` · `composer.py::plan` · `after_fill.py::check`, `resolve` |

## 13 · Missing functions

| Missing | Effect | Lot |
|---|---|---|
| A lower-wick criterion | the Short's rejection candle cannot require « closed near its low » | not in the mandate |
| A 1h clock | a 1H rejection | only if Vincent decides |

## 14 · Open definitions

Pivot or period level, strength · 4H or Daily · again · Target · rule after the fill.

## 15 · Thresholds — all hypotheses

Strength 3 · ADX 30 · EMA 50 · 24h change ±12 % · Target 2 R · validity 3 candles · horizon
1–5 days. Life 12 is Vincent's default.

## 16 · Entry into the Builder

**Ready once Vincent decides** (D1, D4, D5, D8): both versions are composable now.

## 17 · Proposed configurations

| Version | Criteria (role) | Plan | After the fill | Status |
|---|---|---|---|---|
| **4-L Long, 4H pivot** | Level · 4H · swing low, strength 3 · Swept below · life 12 · again yes (trigger) · Trend · Daily · close above EMA 50 (context) · abstains when ADX 14 · Daily ≥ 30 · abstains when Price change · 24h > +12 % · abstains when < −12 % | long · signal candle 4h, worst entry +0.5 % · stop `signal_extreme` · Target 2 R · validity 3 candles | `structural_exit` `swept` | composable now |
| **4-S Short, 4H pivot** | Level · 4H · swing high, strength 3 · Swept above (trigger) · Trend · Daily · close below EMA 50 (context) · same abstentions | short · signal candle 4h, worst entry −0.5 % · stop `signal_extreme` · Target 2 R · validity 3 candles | `structural_exit` `swept` | composable now |
| 4-L″ / 4-S″ period level | the trigger on Level · 4H · Daily · Previous Low / Previous High, swept | same | `structural_exit` `swept` | composable now (later version, D8) |
