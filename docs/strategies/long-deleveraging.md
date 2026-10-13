# Deleveraging of an overloaded long

*Candidate 6 of 6 · lot 2 of the swing product mandate · `main` 04d3e268 · inactive, no Builder
draft. Common facts and the entry rule: [README](README.md). Code paths are under
`src/openinterests/research/strategies/`. Every number below is a **hypothesis**.*

**Versions.** **Short** only. Annexe A names two triggers joined by « or »; the evaluator has
no « or » (`evaluate.py::evaluate`), so they are two Short versions: **A** a 4h breakdown, **B**
a sweep of a 4h swing high. The mirror — a short squeeze read Long — would be a further
version; whether it exists is an open definition.

| # | Section | Content |
|---|---|---|
| 1 | Situation and mechanism | Longs pile in: open interest rises for days, funding stays high. When price stops making new highs and breaks down, the overloaded longs exit together; their selling is the move, and the Short collects their funding while it waits. |
| 2 | Context where it applies | After a rise with rising OI and a high 24h funding average. |
| 2a | **Abstains when — trend** | A runaway trend that can absorb more leverage: ADX 14 · Daily · over 40 → `m.adx` · 1D · `below` 40 (hypothesis). |
| 2b | **Abstains when — range** | No overloaded long: Price change · 7d · under +10 % (high funding in a range is carry, not overload) → `m.change` · 7d · `at_least` 0.10 (hypothesis). |
| 2c | **Abstains when — high volatility** | Price change · 24h · beyond ±15 % → `m.change` · 24h · `between` −0.15 and 0.15 (hypothesis). |
| 3 | Trigger | Funding · 24h avg · over 0.03 %/h (hypothesis); Open interest · 72h · higher than 72h before, or at least +10 % (hypothesis). Version A: Breakdown · 4h · close below the low of the 6 candles before (hypothesis). Version B: Level · 4H · swing high (strength 2) · Swept above. |
| 4 | Invalidation | A: a 4h close back above the broken low. B: a 4h close above the swept swing high (`sweep.py::judge`: « level broken »). |
| 5 | Stop | One price step above the signal candle (A) or above the rejection's wick (B). |
| 6 | Exit | 2 R (hypothesis), or Daily · Previous Low. |
| 7 | **When the thesis ages** | Default **`hold`** — funding is received while the Short waits, but is not counted in the result today. Option for Vincent: `time_exit` after 12 4h candles (2 days, hypothesis) — a deleveraging that does not cascade quickly has been absorbed. `structural_exit` on a 4h close above the signal candle's high equals the stop for A; for B the swing high is not a matrix level. |
| 8 | Horizon | 1 to 4 days (hypothesis). |
| 9 | Failure modes | Funding stays high because demand is real (a new trend leg); OI rises because shorts add, not longs; the breakdown is a single-candle dip (the setup of candidate 4's Long); the « no new high » condition, if omitted, lets version A fire inside a still-rising market. |
| 10 | **Posture facing a concurrent signal** | Any Long on the same market (1, 2, 3, 4 Long, 5): opposite theses, often at the same moment when a trend is crowded. Rejected breakout (4) Short on a swing high: same side, version B is close to it — cumulative exposure, one trade per market at Approve. No priority; the trader decides on the conflict mark (lot 4). |
| 11 | Data needed | Hyperliquid 4h and Daily candles; 5-minute captures for funding (24h average needs a capture in each of the 24 hours) and open interest (72h, kept 7 days). Spot (lot 5): informs « perps-led » (perps delta and OI up, spot delta flat) — **never a filter by default**. |

## 12 · Composable today

| Element | Code |
|---|---|
| Funding · 24h avg · above | `document.py::CATALOGUE["m.funding"]` · `registry.py::DIRECT` (m.funding, 24h avg) · `preview.py::funding_averages` |
| Open interest · 72h · rising / at least | `registry.py::ALIASES[("m.oi_change","72h")]` → `ctx.oi_vs_72h` |
| Version A: Breakdown · 4h · N free 2–299 | `document.py::CATALOGUE["m.breakdown_low"]` · `registry.py::DIRECT` · `store.py::_SIDE_OF` (Short) |
| Version B: Level · 4H · kind `pivot`, side high, strength 2/3/5 · Swept above | `document.py::CATALOGUE["level.condition"]` · `sweep.py::judge`, `sweep.py::SIDE` |
| ADX 14 · Daily; Price change · 7d, 24h | `registry.py::ALIASES[("m.adx","1D")]`, `DIRECT` |
| Direction short · entry signal candle 4h · stop `signal_extreme` · Target `r_multiple` or `level` Daily `prev_low` · validity `candles` | `composition.py` · `composer.py::_plan` |

## 13 · Missing functions

| Missing | Why it matters | Mandate lot |
|---|---|---|
| Funding received counted in the result | part of the Short's R while it waits | 4 |
| Criterion roles; the rule after the fill | abstention lines; `time_exit` option | 6a, 6b |
| A lower-wick criterion | the breakdown candle « closed near its low » | not in the mandate (reported) |
| Spot reading | an informing line, never a criterion | 5, then UX |

## 14 · Open definitions

« No new high »: by the sweep (version B), or omitted (version A) · the funding and OI
thresholds · N of the breakdown · whether a Long mirror exists.

## 15 · Thresholds — all hypotheses

Funding 24h avg > 0.03 %/h · OI 72h ≥ +10 % · breakdown N 6 · swing-high strength 2 · ADX
under 40 · 7-day change ≥ +10 % · 24h change within ±15 % · Target 2 R · time exit 12 4h
candles · horizon 1–4 days.

## 16 · Entry into the Builder

**Not yet.** Data: present (candles, captures). Missing: the open definitions (§14, Vincent),
criterion roles (lot 6a), the rule after the fill (lot 6b); funding in the result (lot 4) is
needed to read its R honestly.
