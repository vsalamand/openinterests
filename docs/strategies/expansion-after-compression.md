# Expansion after compression

*Candidate 2 of 6 · lot 2 of the swing product mandate · `main` 04d3e268 · inactive, no Builder
draft. Common facts and the entry rule: [README](README.md). Code paths are under
`src/openinterests/research/strategies/`. Every number below is a **hypothesis**.*

**Versions.** **Long** (expansion up) and **Short** (expansion down) are two versions; a
compression does not say its side, the first close beyond it does.

| # | Section | Content |
|---|---|---|
| 1 | Situation and mechanism | Volatility contracts — true ranges shrink, the high–low band narrows — then expands. The first close beyond the compressed band, or its retest, is the entry; the expansion is the move. Distinct from candidate 1: it reads the **volatility** of the base, not only its length. |
| 2 | Context where it applies | A measurable contraction on the 4h unit, after a quiet period; not inside a spike. |
| 2a | **Abstains when — trend** | ADX 14 · 4h · over 30: a strong trend in progress, the « compression » is a pause better read by candidate 3 → `m.adx` · 4h · `below` 30 (hypothesis). |
| 2b | **Abstains when — range** | No compression: ATR 14 over ATR 50 at or above 0.7, or the 20-candle band wider than x % (hypothesis). **Not expressible today**: no contraction criterion (§13). |
| 2c | **Abstains when — high volatility** | Price change · 24h · beyond ±10 % (the expansion already happened) → `m.change` · 24h · `between` −0.10 and 0.10 (hypothesis). |
| 3 | Trigger | Contraction criterion passing (missing) and Breakout · 4h · close above the high of the 12 candles before (Long) / Breakdown · 4h · below their low (Short), N 12 (hypothesis). Retest entry on 1h: not judgeable (§13). |
| 4 | Invalidation | A close of the entry unit back inside the compressed band. |
| 5 | Stop | One price step beyond the extreme of the last N candles, N = the compression's length, 12 (hypothesis); or beyond the signal candle. |
| 6 | Exit | 2.5 R (hypothesis), or a level of the matrix (Daily Previous High / Low). |
| 7 | **When the thesis ages** | Default **`hold`**. Option for Vincent: `time_exit` after 6 4h candles (24 h, hypothesis) — an expansion that does not expand quickly is not one. `structural_exit` on a close back under the signal candle's low (Long) is expressible as lot 6b is written. |
| 8 | Horizon | 1 to 4 days (hypothesis). |
| 9 | Failure modes | Fake expansion that re-enters the band (candidate 4's setup on the other side); compression measured on too few candles; a band so narrow the stop is near the noise of one candle; the 1h retest missed because the engine judges 4h closes only. |
| 10 | **Posture facing a concurrent signal** | Same-side Breakout (1) or Pullback (3) on the same market: cumulative exposure, one trade per market at Approve. Opposite Rejected breakout (4) on the same edge: opposite theses. No priority; the trader decides on the conflict mark (lot 4). |
| 11 | Data needed | Hyperliquid 4h candles (≈ 240 read, enough for ATR 50). Spot taker delta (lot 5): informs which side is pressing during the compression — **never a filter by default**. |

## 12 · Composable today

| Element | Code |
|---|---|
| Breakout / Breakdown · 4h · N free 2–299 (≤ ≈ 239 with 40 days of 4h candles) | `document.py::CATALOGUE["m.breakout_high"]`, `["m.breakdown_low"]` · `registry.py::CANDLE_WINDOWS`, `DIRECT` · `preview.py::readings` |
| ADX 14 · 4h | `registry.py::CANDLE_KINDS`, `CANDLE_WINDOWS` |
| Price change · 24h | `registry.py::DIRECT` |
| Entry signal candle 4h · stop `extreme_n` / `signal_extreme` · Target `r_multiple` / `level` · validity `candles` | `composition.py::ENTRIES`, `STOPS`, `TARGETS`, `VALIDITIES` |

## 13 · Missing functions

| Missing | Why it matters | Mandate lot |
|---|---|---|
| A contraction criterion: ATR 14 over ATR 50, or N-candle band width over the close | the candidate's core; also the high-volatility measure | 6c |
| An entry at the retest | no entry kind « retest »: `composition.py::ENTRIES` has `structure` and `signal_candle` only | not in the mandate (reported) |
| A 1h clock | a 1h signal candle is refused at activation (`store.py::cadence`) | 6c, only if Vincent decides a 1h cadence |
| Criterion roles; the rule after the fill | abstention lines; `time_exit` option | 6a, 6b |

## 14 · Open definitions

The contraction measure (ATR ratio or band width) and its window · the retest's definition ·
the cadence (4h close entry, or 1h if decided) · N · sides.

## 15 · Thresholds — all hypotheses

ATR ratio 0.7 · band width x % · N 12 · ADX under 30 · 24h change within ±10 % · Target 2.5 R
· time exit 6 4h candles · horizon 1–4 days.

## 16 · Entry into the Builder

**Not yet.** Data: present (4h candles). Missing: the contraction criterion (lot 6c), the
contraction and retest definitions and the cadence (Vincent), criterion roles (lot 6a), the
rule after the fill (lot 6b).
