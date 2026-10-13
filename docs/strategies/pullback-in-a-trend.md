# Pullback in a trend

*Candidate 3 of 6 · lot 2 of the swing product mandate · `main` 04d3e268 · inactive, no Builder
draft. Common facts and the entry rule: [README](README.md). Code paths are under
`src/openinterests/research/strategies/`. Every number below is a **hypothesis**.*

**Versions.** **Long** (A–B–C in an uptrend) and **Short** (A′–B′–C′ in a downtrend) are two
versions. Momentum Long is a test strategy of the circuit, not this candidate: its thesis must
be its own (§14).

| # | Section | Content |
|---|---|---|
| 1 | Situation and mechanism | A trend pauses; a pullback makes a higher low C (Long) after a pivot high B; buyers defend C and the trend resumes toward and beyond B. Short: the mirror, a lower high C′ under A′. |
| 2 | Context where it applies | A Daily trend with stacked EMAs; the pullback is shallow enough to keep the structure. |
| 2a | **Abstains when — trend** | No trend: ADX 14 · Daily · under 20 → `m.adx` · 1D · `above` 20 (hypothesis). Long also abstains when EMA 21 · Daily is under EMA 50 → `m.ema_vs_ema` · 1D · `fast_above` 21/50; Short mirrors with `fast_below` (hypothesis). Abstains when BTC or ETH trend against the trade: **not expressible today** (§13). |
| 2b | **Abstains when — range** | EMA 50 · Daily under EMA 200 for a Long (the market is not in an established uptrend) → `m.ema_vs_ema` · 1D · `fast_above` 50/200 (hypothesis). |
| 2c | **Abstains when — high volatility** | Price change · 24h · beyond ±12 % → `m.change` · 24h · `between` −0.12 and 0.12 (hypothesis). |
| 3 | Trigger | Long: Pullback in an uptrend (A–B–C) · 4h · confirmed — the close between C and B. Short: Pullback in a downtrend (A′–B′–C′) · 4h · confirmed, B′→C′ ≥ 1 × ATR 14. |
| 4 | Invalidation | A 4h close beyond C (Long: under C; Short: above C′) — the structure is broken. |
| 5 | Stop | One price step beyond C / C′. Refused beyond 10 % from the worst entry. |
| 6 | Exit | Long: the key level the rule in service selects above the buy zone. Short: the nearest credible support under the zone and ≥ 2 % under B′, else the projection (`short_abc.plan`). |
| 7 | **When the thesis ages** | Default **`hold`** (what Momentum does today). Option for Vincent: `time_exit` after 18 4h candles (3 days, hypothesis) without a new high above B. `structural_exit` on a close beyond C is not expressible as lot 6b is written (C is neither a matrix level nor a signal candle) and the stop already sits one step beyond it. |
| 8 | Horizon | 2 to 7 days (hypothesis). |
| 9 | Failure modes | The pullback becomes a reversal (C breaks); the Target is too close for the R at the limit → no plan; BTC turns while the market's own trend holds; a deep pullback passes the structure test while the trend is spent. |
| 10 | **Posture facing a concurrent signal** | Same-side Breakout (1) or Expansion (2): cumulative exposure, one trade per market at Approve. Opposite Deleveraging (6) Short against this Long: opposite theses on the same market, both may be live. Momentum Long on the same market and side is the closest twin: same structure criterion. No priority; the trader decides on the conflict mark (lot 4). |
| 11 | Data needed | Hyperliquid Daily (800 days) and 4h (40 days) candles; for the BTC/ETH context, their Daily candles (already read as comparators, `preview.py::readings`). Spot (lot 5): informs whether the pullback is sold on spot or only on perps — **never a filter by default**. |

## 12 · Composable today

| Element | Code |
|---|---|
| A–B–C · 4h only (other timeframes « a signal to define ») | `document.py::CATALOGUE["m.structure_abc"]` · `registry.py::ALIASES[("m.structure_abc","4h")]`, `registry.py::status` |
| A′–B′–C′ · 4h only, B′→C′ ≥ 1 × ATR 14 | `document.py::CATALOGUE["m.structure_abc_short"]` · `short_abc.py::structure` |
| EMA against EMA · Daily · fast 2–300, slow 2–300 | `document.py::CATALOGUE["m.ema_vs_ema"]`, `FREE` · `registry.py::DIRECT` |
| ADX 14 · Daily | `registry.py::ALIASES[("m.adx","1D")]` |
| Price change · 24h | `registry.py::DIRECT` |
| Entry `structure` · stop `c` · Target `key_level` (Long) / the A′–B′–C′ plan (Short) · validity `hours` | `composition.py::check` · `composer.py::_plan`, `composer.py::_short_structure_plan` |

## 13 · Missing functions

| Missing | Why it matters | Mandate lot |
|---|---|---|
| A context criterion reading BTC's or ETH's own trend | abstain when the market leader turns; « Strength » only compares changes | 6c |
| A pullback-depth criterion (C's retracement of A→B, or distance to an EMA) | the candidate's own thesis, distinct from Momentum's | not in the mandate (reported) |
| Criterion roles; the rule after the fill | abstention lines; `time_exit` option | 6a, 6b |

## 14 · Open definitions

Its own thesis, distinct from Momentum's test rules: the pullback's depth, the EMA stack
(21/50, 50/200 or both), the BTC/ETH context · Long only or both sides.

## 15 · Thresholds — all hypotheses

ADX over 20 · EMA 21/50 and 50/200 · 24h change within ±12 % · time exit 18 4h candles ·
horizon 2–7 days.

## 16 · Entry into the Builder

**Not yet.** Data: present. Missing: its own thesis (Vincent), the BTC/ETH context
criterion (lot 6c), a depth measure if the thesis needs one, criterion roles (lot 6a), the
rule after the fill (lot 6b).
