# Reversal after capitulation

*Candidate 5 of 6 · lot 2 of the swing product mandate · `main` 04d3e268 · inactive, no Builder
draft. Common facts and the entry rule: [README](README.md). Code paths are under
`src/openinterests/research/strategies/`. Every number below is a **hypothesis**.*

**Versions.** **Long** only as Annexe A describes it. The mirror — a blow-off top read Short —
would be a second version and overlaps candidate 6; whether it exists is an open definition.

| # | Section | Content |
|---|---|---|
| 1 | Situation and mechanism | A sharp fall flushes leveraged longs: open interest drops, funding turns negative, a Weekly low is taken and closed back above. Forced sellers are gone; shorts now pay and are the fuel of the rebound. |
| 2 | Context where it applies | After a fall of several days, with evidence of liquidation (OI down) and of crowded shorts (funding under zero). |
| 2a | **Abstains when — trend** | A collapse, not a capitulation: Price change · 30d · under −50 % (delisting, hack, unlock risk) → `m.change` · 30d · `at_least` −0.50 (hypothesis). |
| 2b | **Abstains when — range** | No capitulation: Price change · 7d · above −20 % → `m.change` · 7d · `at_most` −0.20 (hypothesis) — the same line is the context condition. |
| 2c | **Abstains when — high volatility** | The crash is still running: Price change · 24h · under −20 % → `m.change` · 24h · `at_least` −0.20 (hypothesis): never buy the crash candle itself. |
| 3 | Trigger | Open interest · 24h · lower than 24h before (`falling`) or at most −10 % (hypothesis); Funding · now (or 24h avg) · under 0 (hypothesis); Level · 4H or Daily · Weekly · Current Low (or Previous Low) · Swept below — wick under, close back above. |
| 4 | Invalidation | A close of the rejection's unit back under the swept Weekly low. |
| 5 | Stop | One price step under the rejection candle's wick (`composer.py::_plan`, the sweep's anchor). Wide wicks: refused beyond 10 % from the worst entry. |
| 6 | Exit | Weekly · Current Mid (or Previous Mid) (hypothesis); else 2 R. |
| 7 | **When the thesis ages** | Default **`hold`**. Annexe A reserves the time exit for Vincent. Options: `time_exit` after 5 Daily candles (hypothesis) — a capitulation rebound that does not come quickly is a continuation; `structural_exit` on a close under the swept Weekly low — a named matrix level, expressible as lot 6b is written. |
| 8 | Horizon | 2 to 7 days (hypothesis). |
| 9 | Failure modes | A second leg down after a dead-cat bounce; funding stays negative because the decline is fundamental; OI falls because longs are exiting a dying market; the Weekly Mid already under the entry → no plan; negative funding is received by the Long and is not counted in the result today. |
| 10 | **Posture facing a concurrent signal** | Rejected breakout (4) Long on the same Weekly low: same side, often the same candle — cumulative exposure, one trade per market at Approve. Any Short on the same market (6, a Breakdown version of 1 or 2): opposite theses. No priority; the trader decides on the conflict mark (lot 4). |
| 11 | Data needed | Hyperliquid Daily and 4h candles; 5-minute captures for open interest (24h window, kept 7 days) and funding (now, 24h average). Spot (lot 5): informs whether spot buyers absorbed the flush while perps sold — **never a filter by default**. |

## 12 · Composable today

| Element | Code |
|---|---|
| Price change · 7d, 24h (from 4h closes), 30d (Daily) | `registry.py::DIRECT`, `WINDOW_SOURCE[("m.change","30d")]` · `evaluate.py::_generic` |
| Open interest · 24h · falling / at most | `registry.py::ALIASES[("m.oi_change","24h")]` → `ctx.oi_vs_24h` |
| Funding · now · below; · 24h avg · below | `registry.py::ALIASES[("m.funding","now")]`, `registry.py::DIRECT` (m.funding, 24h avg) · `preview.py::funding_averages` |
| Level · 4H or 1D · Weekly · Current Low / Previous Low · Swept below | `document.py::CATALOGUE["level.condition"]` · `sweep.py::judge` · `levels.py::matrix` |
| Entry signal candle 4h or Daily · stop `signal_extreme` · Target `level` Weekly `cur_mid` / `prev_mid`, or `r_multiple` · validity `candles` | `composition.py` · `composer.py::_plan` |

## 13 · Missing functions

| Missing | Why it matters | Mandate lot |
|---|---|---|
| The rule after the fill (the time exit) | the thesis is short-lived; reserved by Annexe A | 6b |
| Funding counted in the result | the Long receives funding while it waits | 4 |
| Criterion roles | abstention lines | 6a |
| Spot reading | an informing line, never a criterion | 5, then UX |

## 14 · Open definitions

The thresholds (7-day fall, OI drop, funding) · the sweep's unit 4H or Daily · Current or
Previous Weekly low · the time exit · whether a Short mirror exists.

## 15 · Thresholds — all hypotheses

7-day change ≤ −20 % · 30-day change ≥ −50 % · 24h change ≥ −20 % · OI 24h ≤ −10 % ·
funding < 0 · Target Weekly Mid or 2 R · time exit 5 Daily candles · horizon 2–7 days.

## 16 · Entry into the Builder

**Not yet.** Data: present (candles, captures). Missing: the thresholds, unit and time exit
(Vincent), criterion roles (lot 6a), the rule after the fill (lot 6b).
