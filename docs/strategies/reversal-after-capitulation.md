# Reversal after capitulation

*Candidate 5 of 6 · lot 2 of the swing product mandate · written 2026-10-13, updated
2026-10-15 against `main` 64337d79 · no Builder version. Common facts, decisions and the
entry rule: [README](README.md). Code paths are under `src/openinterests/research/strategies/`.
Every number below is a **hypothesis**.*

**Versions.** **Long** only. The mirror — a blow-off top read Short — overlaps candidate 6;
not proposed now (D1).

| # | Section | Content |
|---|---|---|
| 1 | Situation and mechanism | A sharp fall flushes leveraged longs: open interest drops, funding turns negative, a Weekly low is taken and closed back above. Forced sellers are gone; shorts now pay and fuel the rebound. |
| 2 | Context where it applies | After a fall of several days, with liquidation (OI down) and crowded shorts (funding under zero). |
| 2a | **Abstains when — trend** | A collapse, not a capitulation: Price change · 30d < −50 % (delisting, hack, unlock) → `abstain`, stored `m.change` · 30d · `at_least` −0.50. |
| 2b | **Abstains when — range** | No capitulation: Price change · 7d > −20 % → `abstain`, stored `m.change` · 7d · `at_most` −0.20. |
| 2c | **Abstains when — high volatility** | The crash still running: Price change · 24h < −20 % → `abstain`, stored `m.change` · 24h · `at_least` −0.20 — never buy the crash candle itself. |
| 3 | Trigger | Level · Daily · Weekly · Previous Low · Swept below (trigger); Open interest · 24h ≤ −10 % (context); Funding · 24h avg < 0 (context). |
| 4 | Invalidation | A Daily close back under the swept Weekly low. |
| 5 | Stop | One price step under the rejection candle's wick. |
| 6 | Exit | Weekly · Previous Mid; else 2 R. |
| 7 | **When the thesis ages** | `structural_exit` on a Daily close under the **swept** level, recommended (D4). Annexe A reserved the time exit: `time_exit` 5 Daily candles is possible, not recommended without a reason for N. |
| 8 | Horizon | 2 to 7 days. |
| 9 | Failure modes | A second leg down after a dead-cat bounce; funding stays negative because the decline is fundamental; OI falls because longs leave a dying market; the Weekly Mid under the entry → no plan. |
| 10 | **Posture facing a concurrent signal** | Rejected breakout (4) Long on the same low: same side, often the same candle — cumulative exposure, one trade per market at Approve. Any Short on the same market (6, 1-S): opposite theses. No priority and no conflict mark (Vincent, 2026-10-14): both recommendations are listed, the trader decides; once a trade holds the market, the second order is refused at Approve with the rule named, « one trade per market · #n open on X ». |
| 11 | Data needed | Hyperliquid Daily and 4h candles; 5-minute captures (OI 24h, funding 24h average). The Long receives negative funding; the net R of an executed trade counts it. Spot (collected): informs whether spot absorbed the flush — **never a filter by default**. |

## 12 · Composable today

| Element | Code |
|---|---|
| Level · 1D · Weekly · Previous Low / Current Low · Swept below · trigger | `document.py::CATALOGUE["level.condition"]` · `sweep.py::judge` · `levels.py::matrix` |
| Price change · 7d, 24h, 30d · abstain | `registry.py::DIRECT`, `WINDOW_SOURCE` · `roles.py::COMPLEMENT` |
| Open interest · 24h · at most · context (abstain possible) | `registry.py::ALIASES[("m.oi_change","24h")]` |
| Funding · 24h avg · below · context | `registry.py::DIRECT` (m.funding, 24h avg) · `preview.py::funding_averages` |
| Signal candle Daily · stop `signal_extreme` · Target `level` Weekly `prev_mid` / `r_multiple` · `structural_exit` `swept` | `composition.py` · `composer.py::_plan` · `after_fill.py` |
| Funding in the net R of an executed trade | `momentum_breakout/testnet.py::net_result` |

## 13 · Missing functions

None for the proposed configuration.

## 14 · Open definitions

Thresholds · Current or Previous Weekly low · Daily or 4H sweep · rule after the fill.

## 15 · Thresholds — all hypotheses

7-day change −20 % · 30-day change −50 % · 24h change −20 % · OI 24h −10 % · funding 0 ·
Target Weekly Mid · validity 2 candles · horizon 2–7 days.

## 16 · Entry into the Builder

**Ready once Vincent decides** (D2, D4, D5, D9): composable now.

## 17 · Proposed configurations

| Version | Criteria (role) | Plan | After the fill | Status |
|---|---|---|---|---|
| **5-L Long, Daily** | Level · 1D · Weekly · Previous Low · Swept below · life 3 · again yes (trigger) · Open interest · 24h ≤ −10 % (context) · Funding · 24h avg < 0 (context) · abstains when Price change · 7d > −20 % · abstains when Price change · 30d < −50 % · abstains when Price change · 24h < −20 % | long · signal candle Daily, worst entry +1 % · stop `signal_extreme` · Target Weekly · Previous Mid · validity 2 candles | `structural_exit` `swept` | composable now |
| 5-L′ Long, 4H | the same on Level · 4H, life 12 | signal candle 4h | `structural_exit` `swept` | composable now (if D5 chooses 4H) |
