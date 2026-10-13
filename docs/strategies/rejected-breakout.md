# Rejected breakout (swing failure)

*Candidate 4 of 6 · lot 2 of the swing product mandate · `main` 04d3e268 · inactive, no Builder
draft. Common facts and the entry rule: [README](README.md). Code paths are under
`src/openinterests/research/strategies/`. Every number below is a **hypothesis** unless it is
a decision of Vincent, said as such.*

**Versions.** **Long** (Swept below: a low taken then closed back above) and **Short** (Swept
above) are two versions, one document per side (`sweep.py::SIDE`, `store.py::contradiction`).

**Decided by Vincent, 2026-10-12** (`sweep.py` docstring): a composed strategy, not a
criterion; the level is a period level of the matrix or a confirmed, untouched swing pivot,
never interchangeable; one rejection is one signal, identified by its candle; the rejection
fires at its close and lives 12 candles of its own unit by default, adjustable; a close back
beyond the level ends it; the stop sits beyond the rejection's wick; a 1H sweep is not
activable while the engine judges 4h closes only.

| # | Section | Content |
|---|---|---|
| 1 | Situation and mechanism | Price runs the stops beyond a known level but cannot close beyond it: the breakout traders are trapped, their exits push price back through the range. |
| 2 | Context where it applies | A level the market respects — a period high/low or a confirmed swing pivot — at a range edge or the end of a leg. |
| 2a | **Abstains when — trend** | A strong trend against the rejection: Long abstains when Trend · Daily · close below EMA 50 → `m.close_vs_ema` · 1D · `closes_above` 50; Short mirrors (hypothesis). Not writable as « ADX over 30 **and** trend against »: the evaluator has no « or » (`evaluate.py::evaluate`). |
| 2b | **Abstains when — range** | None: a range edge is the native context (explicit choice, hypothesis). |
| 2c | **Abstains when — high volatility** | Price change · 24h · beyond ±12 % (a cascade breaks the level on the next candle) → `m.change` · 24h · `between` −0.12 and 0.12 (hypothesis). |
| 3 | Trigger | Level · 4H or Daily · Swept below (Long) / Swept above (Short) — wick beyond, close back inside; level = period level (e.g. Weekly · Previous Low) or swing pivot (strength 2, 3 or 5); life 12 candles; fires again `yes` or `no`. |
| 4 | Invalidation | A close of the rejection's unit back beyond the level (`sweep.py::judge`: « level broken »). |
| 5 | Stop | One price step beyond the rejection candle's wick (`composer.py::_plan`, the sweep's anchor). |
| 6 | Exit | 2 R (hypothesis), or the opposite level of the same period (e.g. Weekly · Current Mid / Previous High). |
| 7 | **When the thesis ages** | Default **`hold`**. Option for Vincent: `structural_exit` on a close of the entry unit beyond the swept level — a named matrix level for a period sweep, expressible as lot 6b is written; for a pivot sweep the pivot is not a matrix level and the wick stop already covers it. Option `time_exit` after 12 4h candles (hypothesis). |
| 8 | Horizon | 1 to 5 days (hypothesis). |
| 9 | Failure modes | The level breaks on the next candles (a real breakout, candidate 1's side); a rejection dated before the strategy's activation issues nothing (« rejection of … before the strategy's activation », `engine.py`); a long wick gives a stop beyond 10 % → not executable; the 1H rejection, often the cleanest, is not judged. |
| 10 | **Posture facing a concurrent signal** | Breakout (1) on the same level, opposite side: exclusive at one close (a close beyond is « breakout … not a failure »), possible on different closes. Reversal after capitulation (5) on a Weekly low: same side, often the same candle — cumulative exposure, one trade per market at Approve. Deleveraging (6) Short with a swing-high sweep: same side, near-identical trigger. No priority; the trader decides on the conflict mark (lot 4). |
| 11 | Data needed | Hyperliquid 4h and Daily candles (the matrix and the pivots). Spot (lot 5): informs whether the sweep was taken on spot or only on perps — **never a filter by default**. |

## 12 · Composable today

| Element | Code |
|---|---|
| Level · Swept above / Swept below · kind `period` (level × period) or `pivot` (side, strength 2/3/5) · life 1–100, default 12 · again yes/no | `document.py::CATALOGUE["level.condition"]`, `FREE[("level.condition","life")]`, `OPTIONAL` · `sweep.py::judge`, `sweep.py::check` |
| Candle 4H (`registry.py::ALIASES`) or 1D (`registry.py::DIRECT`); 1H refused at activation | `store.py::cadence` |
| Trend · Daily · close vs EMA | `registry.py::ALIASES[("m.close_vs_ema","1D")]` |
| Price change · 24h | `registry.py::DIRECT` |
| Entry signal candle 4h or Daily · stop `signal_extreme` (beyond the rejection's wick) · Target `r_multiple` / `level` · validity `candles` | `composition.py` · `composer.py::plan` (anchor) |

## 13 · Missing functions

| Missing | Why it matters | Mandate lot |
|---|---|---|
| Criterion roles; the rule after the fill | abstention lines; `structural_exit` option | 6a, 6b |
| A lower-wick criterion | a Long's « closed near its high » exists, a Short's « closed near its low » does not | not in the mandate (reported) |
| A 1h clock | a 1H rejection | 6c, only if Vincent decides a 1h cadence |

## 14 · Open definitions

The levels retained (which periods and elements, period or pivot, which strength) · the unit
4H or Daily · `again` · the Target (R multiple or level) · the trend abstention.

## 15 · Thresholds — all hypotheses

EMA 50 · 24h change within ±12 % · Target 2 R · time exit 12 4h candles · horizon 1–5
days. The life of 12 candles is Vincent's default, adjustable.

## 16 · Entry into the Builder

**Not yet.** Data: present. Missing: the open definitions (§14, Vincent), criterion roles
(lot 6a), the rule after the fill (lot 6b).
