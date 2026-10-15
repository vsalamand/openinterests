# Pullback in a trend

*Candidate 3 of 6 · lot 2 of the swing product mandate · written 2026-10-13, updated
2026-10-15 against `main` 64337d79 · no Builder version. Common facts, decisions and the
entry rule: [README](README.md). Code paths are under `src/openinterests/research/strategies/`.
Every number below is a **hypothesis**.*

**Versions.** **Long** (A–B–C in an uptrend) and **Short** (A′–B′–C′ in a downtrend) are two
versions. Momentum Long is a test strategy of the circuit, not this candidate: its thesis
must be its own (D7).

| # | Section | Content |
|---|---|---|
| 1 | Situation and mechanism | A trend pauses; a pullback makes a higher low C (Long) after a pivot high B; buyers defend C and the trend resumes toward and beyond B. Short: the mirror, a lower high C′ under A′. |
| 2 | Context where it applies | A Daily trend with stacked EMAs. |
| 2a | **Abstains when — trend** | No trend: ADX 14 · Daily ≤ 20 → `abstain`, stored `m.adx` · 1D · `above` 20. The trend's side: EMA 21 above EMA 50 · Daily → `context` (EMA against EMA cannot be an abstention); the Short `fast_below`. BTC or ETH trending against the trade: needs a criterion (§13). |
| 2b | **Abstains when — range** | EMA 50 above EMA 200 · Daily (Long) → `context`; the Short `fast_below`. |
| 2c | **Abstains when — high volatility** | Price change · 24h > +12 % and < −12 % → two `abstain`, stored `m.change` · 24h · `at_most` 0.12 and `at_least` −0.12. |
| 3 | Trigger | Long: Pullback in an uptrend (A–B–C) · 4h · confirmed. Short: Pullback in a downtrend (A′–B′–C′) · 4h · confirmed, B′→C′ ≥ 1 × ATR 14. |
| 4 | Invalidation | A 4h close beyond C / C′. |
| 5 | Stop | One price step beyond C / C′. |
| 6 | Exit | Long: the key level the rule in service selects. Short: the A′–B′–C′ plan's support Target (`short_abc.plan`). |
| 7 | **When the thesis ages** | `hold`, recommended (D4): `structural_exit` on C is refused with the stop beyond C (`after_fill.py::SAME_AS_STOP`), and the stop already sits there. `time_exit` 18 4h candles is possible, not recommended without a reason for N. |
| 8 | Horizon | 2 to 7 days. |
| 9 | Failure modes | The pullback becomes a reversal (C breaks); the Target too close for the R at the limit → no plan; BTC turns while the market's own trend holds; a deep pullback passes while the trend is spent. |
| 10 | **Posture facing a concurrent signal** | Same-side Breakout (1): cumulative exposure, one trade per market at Approve. Opposite Deleveraging (6) Short: opposite theses on the same market. Momentum Long on the same market is the closest twin (same structure criterion). No priority and no conflict mark (Vincent, 2026-10-14): both recommendations are listed, the trader decides; once a trade holds the market, the second order is refused at Approve with the rule named, « one trade per market · #n open on X ». |
| 11 | Data needed | Hyperliquid Daily and 4h candles; BTC/ETH Daily (read as comparators). Spot (collected): informs — **never a filter by default**. |

## 12 · Composable today

| Element | Code |
|---|---|
| A–B–C · 4h; A′–B′–C′ · 4h | `document.py::CATALOGUE["m.structure_abc"]`, `["m.structure_abc_short"]` · `registry.py::ALIASES`, `DIRECT` |
| EMA against EMA · Daily · context | `document.py::CATALOGUE["m.ema_vs_ema"]` · `roles.py::allowed` |
| ADX 14 · Daily · abstain; Price change · 24h · abstain | `registry.py::ALIASES`, `DIRECT` · `roles.py::COMPLEMENT` |
| Strength · 7d against BTC or ETH · context, with its gaps shown | `registry.py::ALIASES[("m.relative_strength","7d")]` · `evaluate.py::relative_gaps` |
| Entry `structure` · stop `c` · Target `key_level` (Long) / the A′–B′–C′ plan (Short) · validity `hours` · `hold` | `composition.py` · `composer.py::_plan`, `_short_structure_plan` · `after_fill.py` |

## 13 · Missing functions

| Missing | Effect | Lot |
|---|---|---|
| A criterion reading BTC's or ETH's own trend | no abstention when the leader turns; Strength compares changes only | 6c (D7) |
| A pullback-depth criterion | the depth cannot be part of the thesis | not in the mandate (D7: not in v1) |

## 14 · Open definitions

Its own thesis (EMA stack, BTC context, depth) · sides · validity.

## 15 · Thresholds — all hypotheses

ADX 20 · EMA 21/50 and 50/200 · 24h change ±12 % · validity 24 h · time exit 18 4h candles ·
horizon 2–7 days.

## 16 · Entry into the Builder

**Ready once Vincent decides** its thesis (D7) and sides (D1): both versions are composable
now without the BTC/ETH context; with it, they need that criterion.

## 17 · Proposed configurations

| Version | Criteria (role) | Plan | After the fill | Status |
|---|---|---|---|---|
| **3-L Long** | A–B–C · 4h · confirmed (trigger) · EMA 21 above EMA 50 · Daily (context) · EMA 50 above EMA 200 · Daily (context) · abstains when ADX 14 · Daily ≤ 20 · abstains when Price change · 24h > +12 % · abstains when < −12 % | long · entry `structure` · stop `c` · Target `key_level` · validity 24 h | `hold` | composable now |
| **3-S Short** | A′–B′–C′ · 4h · confirmed (trigger) · EMA 21 below EMA 50 · Daily (context) · EMA 50 below EMA 200 · Daily (context) · same abstentions | short · entry `structure` · stop `c` · Target `key_level` (the A′–B′–C′ plan) · validity 24 h | `hold` | composable now |
| 3-L′ / 3-S′ with the leader | as above, plus « abstains when BTC trend · Daily against the trade » | same | `hold` | needs the BTC/ETH trend criterion |
