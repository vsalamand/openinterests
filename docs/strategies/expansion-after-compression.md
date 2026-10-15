# Expansion after compression

*Candidate 2 of 6 · lot 2 of the swing product mandate · written 2026-10-13, updated
2026-10-15 against `main` 64337d79 · no Builder version. Common facts, decisions and the
entry rule: [README](README.md). Code paths are under `src/openinterests/research/strategies/`.
Every number below is a **hypothesis**.*

**Versions.** **Long** (expansion up) and **Short** (expansion down) are two versions; a
compression does not say its side, the first close beyond it does.

| # | Section | Content |
|---|---|---|
| 1 | Situation and mechanism | Volatility contracts — true ranges shrink, the high–low band narrows — then expands. The first close beyond the compressed band is the entry; the expansion is the move. Distinct from candidate 1: it reads the **volatility** of the base, not only its length. |
| 2 | Context where it applies | A measurable contraction on the 4h unit, after a quiet period; not inside a spike. |
| 2a | **Abstains when — trend** | ADX 14 · 4h ≥ 30: a trend in progress, the « compression » is a pause better read by candidate 3 → `abstain`, stored `m.adx` · 4h · `below` 30. |
| 2b | **Abstains when — range** | No compression: range width · 12 candles > x % of the close → `abstain` on the missing range-width criterion (§13). |
| 2c | **Abstains when — high volatility** | Price change · 24h > +10 % and < −10 % (the expansion already happened) → two `abstain`, stored `m.change` · 24h · `at_most` 0.10 and `at_least` −0.10. |
| 3 | Trigger | The contraction condition (context) and Breakout · 4h · close above the high of the 12 candles before (Long) / Breakdown · 4h · below their low (Short). |
| 4 | Invalidation | A 4h close back inside the band, under the broken high (Long). |
| 5 | Stop | One price step beyond the extreme of the last 12 candles (the band). |
| 6 | Exit | 2.5 R, or Daily · Previous High / Low. |
| 7 | **When the thesis ages** | `structural_exit` on a 4h close back beyond the **broken** high/low; or `time_exit` 6 4h candles — an expansion that does not expand within a day is not one. Decision with D11. |
| 8 | Horizon | 1 to 4 days. |
| 9 | Failure modes | Fake expansion that re-enters the band (candidate 4's setup); a band so narrow the stop sits in one candle's noise; the retest missed (no retest entry, 4h clock). |
| 10 | **Posture facing a concurrent signal** | Same-side Breakout (1) or Pullback (3): cumulative exposure, one trade per market at Approve. Opposite Rejected breakout (4) on the same edge: opposite theses. No priority and no conflict mark (Vincent, 2026-10-14): both recommendations are listed, the trader decides; once a trade holds the market, the second order is refused at Approve with the rule named, « one trade per market · #n open on X ». |
| 11 | Data needed | Hyperliquid 4h candles (≈ 240 read). Spot (collected): informs which side presses during the compression — **never a filter by default**. |

## 12 · Composable today

| Element | Code |
|---|---|
| Breakout / Breakdown · 4h · N free | `document.py::CATALOGUE["m.breakout_high"]`, `["m.breakdown_low"]` · `registry.py::CANDLE_WINDOWS`, `DIRECT` |
| ADX 14 · 4h · abstain; Price change · 24h · abstain | `registry.py::CANDLE_KINDS`, `DIRECT` · `roles.py::COMPLEMENT` |
| Signal candle 4h · stop `extreme_n` · Target `r_multiple` / `level` · `structural_exit` `broken` or `time_exit` | `composition.py` · `after_fill.py` |

## 13 · Missing functions

| Missing | Effect | Lot |
|---|---|---|
| A contraction criterion (range width of N candles over the close, or ATR 14 over ATR 50) | the candidate's core; without it, it is candidate 1 on 4h | 6c (D6) |
| An entry at the retest, a 1h clock | the retest cannot be entered; a 1h signal candle is refused (`store.py::cadence`, `composition.py::ENTRIES`) | out, unless Vincent decides (D11) |

## 14 · Open definitions

The contraction measure and its window · N · sides · rule after the fill.

## 15 · Thresholds — all hypotheses

Band 12 candles · width x % · ADX 30 · 24h change ±10 % · Target 2.5 R · time exit 6 4h
candles · horizon 1–4 days.

## 16 · Entry into the Builder

**Decided 2026-10-15**: the contraction is the range width (lot 6c, D6), width ≥ 6 % over 12 4h candles as
an abstention (a hypothesis); both versions are written in [`configs/`](configs/) and are composable now (range
width merged, #957). No 1h clock, no retest entry (D11).

## 17 · Proposed configurations

| Version | Criteria (role) | Plan | After the fill | Status |
|---|---|---|---|---|
| **2-L Long, 4h** | Breakout · 4h · above 12-candle high (trigger) · abstains when range width · 12 candles > x % · abstains when ADX 14 · 4h ≥ 30 · abstains when Price change · 24h > +10 % · abstains when < −10 % | long · signal candle 4h, worst entry +0.5 % · stop `extreme_n` 12 · Target 2.5 R · validity 3 candles | `structural_exit` `broken` | needs the range-width criterion |
| **2-S Short, 4h** | the mirror: Breakdown · 4h · below 12-candle low (trigger), same abstentions | short · same modules | `structural_exit` `broken` | needs the range-width criterion |
