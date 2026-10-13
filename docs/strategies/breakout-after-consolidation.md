# Breakout after consolidation

*Candidate 1 of 6 · lot 2 of the swing product mandate · `main` 04d3e268 · inactive, no Builder
draft. Common facts and the entry rule: [README](README.md). Code paths are under
`src/openinterests/research/strategies/`. Every number below is a **hypothesis**.*

**Versions.** One direction per composition: **Long** (close above the high of the N candles
before) and **Short** (close below their low) are two versions. Whether the Short exists is
an open definition.

| # | Section | Content |
|---|---|---|
| 1 | Situation and mechanism | Price has held inside a range for N candles; a close beyond its edge shows one side has absorbed the other, and the stops resting beyond the edge feed the move. |
| 2 | Context where it applies | A range that is a pause, not a reversal: the market is not already in a strong directional move, and not in a news spike. |
| 2a | **Abstains when — trend** | ADX 14 · Daily · over 25 (the market is already trending, the « range » is not a base) → written `m.adx` · 1D · `below` 25 (hypothesis). Long also abstains when Trend · Daily · close below EMA 200 → `m.close_vs_ema` · 1D · `closes_above` · n 200 (hypothesis); the Short mirrors it with `closes_below`. |
| 2b | **Abstains when — range** | The base is not a consolidation. No range-width criterion exists; proxy: Price change · 30d · outside −15 % to +15 % → `m.change` · 30d · `between` −0.15 and 0.15 (hypothesis). A true « N-candle high–low width under x % » is a missing function (§13). |
| 2c | **Abstains when — high volatility** | Price change · 24h · beyond ±15 % (a spike, not a breakout) → `m.change` · 24h · `between` −0.15 and 0.15 (hypothesis). A proxy: no ATR criterion exists. |
| 3 | Trigger | Long: Breakout · Daily · close above the high of the N candles before, N 20 (hypothesis). Volume change · 24h · over +50 % against the window before (hypothesis). Decisive candle · Daily · body ≥ 60 % (hypothesis). Short: Breakdown · Daily · close below the low of the N candles before. |
| 4 | Invalidation | A close of the entry unit back inside the range (under the broken N-candle high for the Long). |
| 5 | Stop | One price step beyond the extreme of the last N candles of the entry unit, N 5 (hypothesis); or one step beyond the signal candle. Refused by the trader beyond 10 % from the worst entry. |
| 6 | Exit | Target: Weekly · Previous High (Long) / Previous Low (Short), or 2 R (hypothesis). |
| 7 | **When the thesis ages** | Default **`hold`** to stop or Target. Option for Vincent: `time_exit` after 5 Daily candles (hypothesis) — a breakout that has not extended has failed. `structural_exit` on a close back under the broken high is not expressible as lot 6b is written (the N-candle high is neither a matrix level nor the signal candle); a close under the signal candle's low is, but equals the stop when the stop is `signal_extreme`. |
| 8 | Horizon | 3 to 10 days (hypothesis). |
| 9 | Failure modes | The close beyond fails the next candle (the setup of candidate 4); breakout on thin volume; the Weekly Target already under the entry → no plan (« the Target … is not beyond the worst allowed entry price », `composer.py::_plan`); a long base gives a stop beyond 10 % → not executable; at a 4h close « Volume change · 24h » reads the last closed Daily candle against the one before, so the breakout day's own volume is read only once that day has closed. |
| 10 | **Posture facing a concurrent signal** | Rejected breakout (4) on the same level, opposite side: exclusive at one close by construction (a close beyond is « breakout … not a failure », `sweep.py::judge`), possible on different closes. Deleveraging (6) Short against this Long: opposite theses. Pullback (3) or Expansion (2) on the same side: cumulative exposure, one trade per market at Approve. No priority: the conflict mark (lot 4) names both, the trader decides. |
| 11 | Data needed | Hyperliquid Daily and 4h candles; Hyperliquid 24h notional (universe). Spot (Binance klines taker fields, Coinbase trades), when lot 5 collects them: informs whether the breakout is spot-led or perps-led on the breakout candle — **never a filter by default**. |

## 12 · Composable today

| Element | Code |
|---|---|
| Breakout · Daily or 4h · close above the high of N candles before, N free 2–299 | `document.py::CATALOGUE["m.breakout_high"]`, `document.py::FREE` · `registry.py::ALIASES[("m.breakout_high","1D")]`, `registry.py::CANDLE_WINDOWS` |
| Breakdown (Short) · any timeframe · N free 2–299 | `document.py::CATALOGUE["m.breakdown_low"]` · `registry.py::DIRECT` · `evaluate.py::_generic` |
| Volume change · 24h (last Daily vs the one before) or 4h, estimated as volume × close | `document.py::CATALOGUE["m.volume_change"]` · `registry.py::WINDOW_SOURCE` |
| ADX 14 · Daily · below | `registry.py::ALIASES[("m.adx","1D")]` |
| Trend · Daily · close vs EMA n | `registry.py::ALIASES[("m.close_vs_ema","1D")]` |
| Price change · 24h, 30d · between | `registry.py::DIRECT`, `WINDOW_SOURCE[("m.change","30d")]` |
| Decisive candle, Closed near its high | `document.py::CATALOGUE["m.body"]`, `["m.upper_wick"]` |
| Entry signal candle Daily or 4h · stop `extreme_n` or `signal_extreme` · Target `level` (Weekly prev_high / prev_low) or `r_multiple` · validity `candles` | `composition.py::ENTRIES`, `STOPS`, `TARGETS`, `VALIDITIES` · `composer.py::_plan` |

## 13 · Missing functions

| Missing | Why it matters | Mandate lot |
|---|---|---|
| A range-width (contraction) criterion | qualifies the consolidation instead of a proxy; the same function serves candidate 2 and a volatility abstention | 6c |
| Criterion roles `context` / `trigger` / `abstain` | the abstention lines above must read « Abstains when » | 6a |
| The rule after the fill | `time_exit` option above | 6b |
| A lower-wick criterion | the Short's « closed near its low »; Long-only today | not in the mandate (reported) |

## 14 · Open definitions

What qualifies the consolidation (proxy or new measure) · N · the volume threshold · Long
only or both sides · entry unit Daily or 4h · Target Weekly level or R multiple · validity in
candles · the rule after the fill.

## 15 · Thresholds — all hypotheses

N 20 · ADX under 25 · EMA 200 · 30-day change within ±15 % · 24h change within ±15 % · volume
+50 % · body ≥ 60 % · stop over the last 5 candles · Target 2 R · time exit 5 Daily candles ·
horizon 3–10 days.

## 16 · Entry into the Builder

**Not yet.** Data: present. Missing: Vincent's open definitions (§14), criterion roles
(lot 6a), the rule after the fill (lot 6b).
