# Deleveraging of an overloaded long

*Candidate 6 of 6 · lot 2 of the swing product mandate · written 2026-10-13, updated
2026-10-15 against `main` 64337d79 · no Builder version. Common facts, decisions and the
entry rule: [README](README.md). Code paths are under `src/openinterests/research/strategies/`.
Every number below is a **hypothesis**.*

**Versions.** **Short** only, in two versions since the evaluator has no « or »
(`evaluate.py::evaluate`): **A** a 4h breakdown, **B** a sweep of a 4h swing high (« no new
high »). The mirror — a short squeeze read Long — is not proposed now (D1).

| # | Section | Content |
|---|---|---|
| 1 | Situation and mechanism | Longs pile in: open interest rises for days, funding stays high. When price stops making new highs and breaks down, the overloaded longs exit together; their selling is the move, and the Short collects their funding while it waits. |
| 2 | Context where it applies | After a rise with rising OI and a high 24h funding average. |
| 2a | **Abstains when — trend** | A runaway trend that absorbs more leverage: ADX 14 · Daily ≥ 40 → `abstain`, stored `m.adx` · 1D · `below` 40. |
| 2b | **Abstains when — range** | No overloaded long: Price change · 7d < +10 % (high funding in a range is carry) → `abstain`, stored `m.change` · 7d · `at_least` 0.10. |
| 2c | **Abstains when — high volatility** | Price change · 24h > +15 % and < −15 % → two `abstain`, stored `at_most` 0.15 and `at_least` −0.15. |
| 3 | Trigger | Context: Funding · 24h avg > 0.03 %/h; Open interest · 72h ≥ +10 %. A: Breakdown · 4h · close below the low of the 6 candles before. B: Level · 4H · swing high, strength 2 · Swept above. |
| 4 | Invalidation | A: a 4h close back above the broken low. B: a 4h close above the swept high. |
| 5 | Stop | One price step above the signal candle (A) or above the rejection's wick (B). |
| 6 | Exit | 2 R, or Daily · Previous Low. |
| 7 | **When the thesis ages** | `structural_exit` on a 4h close beyond the **broken** low (A) or the **swept** high (B), recommended (D4); else `hold`. The Short receives funding while it waits; the net R of an executed trade counts it. |
| 8 | Horizon | 1 to 4 days. |
| 9 | Failure modes | Funding stays high because demand is real; OI rises because shorts add; the breakdown is a one-candle dip (candidate 4's Long); A fires inside a still-rising market. |
| 10 | **Posture facing a concurrent signal** | Any Long on the same market (1-L, 3-L, 4-L, 5-L): opposite theses, often at once when a trend is crowded. Rejected breakout (4-S): same side, B is close to it — cumulative exposure. No priority and no conflict mark (Vincent, 2026-10-14): both recommendations are listed, the trader decides; once a trade holds the market, the second order is refused at Approve with the rule named, « one trade per market · #n open on X ». |
| 11 | Data needed | Hyperliquid 4h and Daily candles; 5-minute captures (funding 24h average, OI 72h). Spot (collected): informs « perps-led » — **never a filter by default**. |

## 12 · Composable today

| Element | Code |
|---|---|
| Funding · 24h avg · above · context | `registry.py::DIRECT` (m.funding, 24h avg) · `preview.py::funding_averages` |
| Open interest · 72h · at least · context | `registry.py::ALIASES[("m.oi_change","72h")]` |
| A: Breakdown · 4h · trigger; B: Level · 4H · pivot high · Swept above · trigger | `document.py::CATALOGUE["m.breakdown_low"]`, `["level.condition"]` · `sweep.py::judge` |
| ADX, Price change · abstain | `registry.py` · `roles.py::COMPLEMENT` |
| Short · signal candle 4h · stop `signal_extreme` · Target `r_multiple` / `level` Daily `prev_low` · `structural_exit` `broken` (A) / `swept` (B) | `composition.py` · `composer.py::_plan` · `after_fill.py::BREAKOUTS`, `check` |
| Funding in the net R of an executed trade | `momentum_breakout/testnet.py::net_result` |

## 13 · Missing functions

| Missing | Effect | Lot |
|---|---|---|
| A lower-wick criterion | A cannot require the breakdown candle « closed near its low » | not in the mandate |

## 14 · Open definitions

A and/or B · thresholds · N · rule after the fill.

## 15 · Thresholds — all hypotheses

Funding 0.03 %/h · OI 72h +10 % · N 6 · strength 2 · ADX 40 · 7-day change +10 % · 24h
change ±15 % · Target 2 R · validity 3 candles · horizon 1–4 days.

## 16 · Entry into the Builder

**Ready once Vincent decides** (D1, D4, D10): both versions are composable now.

## 17 · Proposed configurations

| Version | Criteria (role) | Plan | After the fill | Status |
|---|---|---|---|---|
| **6-A Short, breakdown** | Breakdown · 4h · below 6-candle low (trigger) · Funding · 24h avg > 0.03 %/h (context) · Open interest · 72h ≥ +10 % (context) · abstains when ADX 14 · Daily ≥ 40 · abstains when Price change · 7d < +10 % · abstains when Price change · 24h > +15 % · abstains when < −15 % | short · signal candle 4h, worst entry −0.5 % · stop `signal_extreme` · Target 2 R · validity 3 candles | `structural_exit` `broken` | composable now |
| **6-B Short, sweep** | Level · 4H · swing high, strength 2 · Swept above · life 12 (trigger) · same context and abstentions | same | `structural_exit` `swept` | composable now |
