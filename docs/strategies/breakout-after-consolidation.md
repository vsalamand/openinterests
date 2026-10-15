# Breakout after consolidation

*Candidate 1 of 6 · lot 2 of the swing product mandate · written 2026-10-13, updated
2026-10-15 against `main` 64337d79 · no Builder version. Common facts, decisions and the
entry rule: [README](README.md). Code paths are under `src/openinterests/research/strategies/`.
Every number below is a **hypothesis**.*

**Versions.** One direction per composition: **Long** (close above the high of the N candles
before) and **Short** (close below their low) are two versions.

| # | Section | Content |
|---|---|---|
| 1 | Situation and mechanism | Price has held inside a range for N candles; a close beyond its edge shows one side has absorbed the other, and the stops resting beyond the edge feed the move. |
| 2 | Context where it applies | A range that is a pause, not a reversal: the market is not already in a strong directional move, and not in a news spike. |
| 2a | **Abstains when — trend** | ADX 14 · Daily ≥ 25: already trending, the « range » is not a base → role `abstain`, stored `m.adx` · 1D · `below` 25. The Long's side of the market: Trend · Daily · close above EMA 200 → role `context` (a close against an EMA cannot be an abstention); the Short mirrors with `closes_below`. |
| 2b | **Abstains when — range** | The base is not a consolidation. Proxy until a range-width criterion exists: Price change · 30d > +15 % and < −15 % → two `abstain` criteria, stored `m.change` · 30d · `at_most` 0.15 and `at_least` −0.15. |
| 2c | **Abstains when — high volatility** | Price change · 24h > +15 % and < −15 % (a spike, not a breakout) → two `abstain` criteria, stored `at_most` 0.15 and `at_least` −0.15. |
| 3 | Trigger | Long: Breakout · Daily · close above the high of the 20 candles before. Short: Breakdown · Daily · below their low. With them: Decisive candle · Daily · body ≥ 60 % (an event, a second trigger). Volume change · 24h > +50 % as context. |
| 4 | Invalidation | A close of the entry unit back beyond the broken high (Long) / low (Short). |
| 5 | Stop | One price step beyond the extreme of the last 5 candles of the entry unit. Refused by the trader beyond 10 % from the worst entry. |
| 6 | Exit | Target 2 R, or Weekly · Previous High (Long) / Previous Low (Short). |
| 7 | **When the thesis ages** | `structural_exit` on a Daily close back beyond the **broken** high/low (`after_fill.py::LEVELS["broken"]`), recommended (D4); else `hold`. A `time_exit` of 5 Daily candles is possible, not recommended without a reason for N. |
| 8 | Horizon | 3 to 10 days. |
| 9 | Failure modes | The close beyond fails the next candle (the setup of candidate 4); breakout on thin volume; the Weekly Target already under the entry → no plan (`composer.py::_plan`); a long base gives a stop beyond 10 % → not executable; at a 4h close « Volume change · 24h » reads the last closed Daily candle against the one before. |
| 10 | **Posture facing a concurrent signal** | Rejected breakout (4) on the same level, opposite side: exclusive at one close (`sweep.py::judge`: « breakout … not a failure »), possible on different closes. Deleveraging (6) Short against this Long: opposite theses. Pullback (3) on the same side: cumulative exposure, one trade per market at Approve. No priority: the conflict mark names both, the trader decides. |
| 11 | Data needed | Hyperliquid Daily and 4h candles, 24h notional. Spot (collected): informs whether the breakout is spot-led or perps-led — **never a filter by default**. |

## 12 · Composable today

| Element | Code |
|---|---|
| Breakout / Breakdown · Daily or 4h · N free 2–299 | `document.py::CATALOGUE["m.breakout_high"]`, `["m.breakdown_low"]`, `FREE` · `registry.py::ALIASES`, `DIRECT` |
| ADX 14 · Daily · abstain | `registry.py::ALIASES[("m.adx","1D")]` · `roles.py::COMPLEMENT` |
| Price change · 24h, 30d · abstain | `registry.py::DIRECT`, `WINDOW_SOURCE` |
| Trend · Daily · close vs EMA · context | `registry.py::ALIASES[("m.close_vs_ema","1D")]` |
| Volume change · 24h · context; Decisive candle · trigger | `registry.py::WINDOW_SOURCE` · `roles.py::ELEMENTS` |
| Signal candle Daily · stop `extreme_n` · Target `r_multiple` / `level` · validity `candles` · after the fill `structural_exit` `broken` | `composition.py` · `after_fill.py::check`, `resolve` |

## 13 · Missing functions

| Missing | Effect | Lot |
|---|---|---|
| A range-width criterion | the consolidation is qualified by a proxy (30-day change), not measured | 6c (D6) |
| A lower-wick criterion | the Short cannot require « closed near its low » | not in the mandate |

## 14 · Open definitions

Thresholds · Daily or 4h entry · Target R or Weekly level · rule after the fill.

## 15 · Thresholds — all hypotheses

N 20 · ADX 25 · EMA 200 · 30-day change ±15 % · 24h change ±15 % · volume +50 % · body 60 % ·
stop over 5 candles · Target 2 R · validity 2 candles · horizon 3–10 days.

## 16 · Entry into the Builder

**Decided 2026-10-15**: the range width replaces the 30-day proxy (Vincent's precision (a)); both versions
are written in [`configs/`](configs/) and are composable once the range width criterion is merged.

## 17 · Proposed configurations

| Version | Criteria (role) | Plan | After the fill | Status |
|---|---|---|---|---|
| **1-L Long, Daily** | Breakout · Daily · above 20-candle high (trigger) · Decisive candle · Daily · body ≥ 60 % (trigger) · Trend · Daily · close above EMA 200 (context) · Volume change · 24h > +50 % (context) · abstains when ADX 14 · Daily ≥ 25 · abstains when Price change · 30d > +15 % · abstains when < −15 % · abstains when Price change · 24h > +15 % · abstains when < −15 % | long · signal candle Daily, worst entry +1 % · stop `extreme_n` 5 · Target 2 R · validity 2 candles | `structural_exit` `broken` | composable now |
| **1-S Short, Daily** | Breakdown · Daily · below 20-candle low (trigger) · Decisive candle · Daily · body ≥ 60 % (trigger) · Trend · Daily · close below EMA 200 (context) · Volume change · 24h > +50 % (context) · same five abstentions | short · signal candle Daily, worst entry −1 % · stop `extreme_n` 5 · Target 2 R · validity 2 candles | `structural_exit` `broken` | composable now |
| 1-L′ / 1-S′ with a measured base | as above, the 30-day proxy replaced by « abstains when range width · 20 candles > x % » | same | same | needs the range-width criterion |
