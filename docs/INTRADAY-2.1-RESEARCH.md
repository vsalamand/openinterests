# Intraday 2.1 — research proposal (portfolio of flow-first setups)

**Status: FOR VINCENT'S VALIDATION, 2026-08-09.** Built from the failed
2.0 gate's own findings + the Grok/Gemini practitioner consultation
(job 31315617781; question doc
`analysis/consultations/2026-08-09-intraday-research.md`). Vincent's
three directives shaping this: inspiration from outside (Grok=X/CT,
Gemini=YouTube/academic), the flat 0.2R friction challenged, and the
product carrying SEVERAL setups — one per regime, because one family
mechanically starves the flow (exactly how 2.0's Setup A died).

Source honesty: the names the voices cite (@Pentosh1, @CryptoCred,
@52kskew, QuantifiedStrategies, Makarov & Schoar…) are LEADS from model
knowledge, not verified citations. Our verification is the gate — same
one that just killed 2.0 in an afternoon for $0.

## 1. The friction model — per trade, not flat (both voices, unanimous)

`friction_R = round-trip_cost% / stop_distance%`, with round-trip =
taker 0.05%×2 + slippage 0.015% ≈ **0.115%** (maker-entry variant
0.085% measured as a virtual arm, never assumed). Consequences, and
they cut BOTH ways of Vincent's intuition:

| stop | friction | verdict |
|---|---|---|
| 0.20% | 0.58R | unfundable |
| 0.40% | 0.29R | floor — **minimum-stop guard: no setup under 0.40%** |
| 0.60% | 0.19R | ≈ the old flat model |
| 1.00% | 0.12R | the flat 0.2R was overtaxing these |

The flat 0.20R stays charged to intraday-1.0 (its ruleset, unchanged);
2.1 pre-registers the per-trade model + the 0.40% minimum-stop guard
BEFORE its gate runs.

## 2. The portfolio — four families, one per regime (the consultation's
## convergent core, harmonized to our data)

Deterministic thresholds below are the PROPOSAL; percentiles replace
every absolute level the voices gave (an absolute "$2M delta" ages,
a 95th percentile doesn't). All computable from Binance 5m + taker
delta — nothing new to buy. CVD confirmation is a GATE on every family
(the one thing 2.0 proved: confirmed +0.38R vs unconfirmed −0.36R).

| # | Family | Regime | Thesis | Trigger sketch | Expected flow |
|---|---|---|---|---|---|
| F1 | **Absorption reversal** | range | extreme taker pressure into a session edge that DOESN'T move price = limit orders absorbing | price at/beyond outer Bollinger(20,2) 5m AND taker delta beyond its 95th pctile (14d) AND close back inside; stop beyond the extreme (≥0.40%); target session VWAP | 3-5/wk |
| F2 | **VWAP break + CVD expansion** | trend | NY/London impulse that the flow funds keeps going | 5m close beyond session VWAP + 1σ after a 2h-extreme break, CVD above its MA(10), volume ≥ 1.8× MA(20); stop at VWAP; target +2.5R or 2×ATR trail | 2-3/wk |
| F3 | **Liquidation cascade fade** | shock | forced-seller exhaustion snaps back | ≥1.5% move in 3 candles with sell delta beyond 99th pctile, then a 5m reversal candle with POSITIVE delta; stop beyond the wick (≥0.6%); target 50% retrace | 1-2/wk |
| F4 | **Funding-extreme fade** | time/positioning | crowded leverage pays at the timestamp | |funding| beyond its 90th pctile (90d) into 00/08/16 UTC; fade the crowded side on a 5m close against it within ±15min of the timestamp; stop 0.7%; target 1.8R | 1-2/wk |

Pooled: **7-12 setups/week before quality filters** — the flow the
2.0 gate said one family alone can never produce. Option F5, Vincent's
call: re-pre-register 2.0's sweep-reclaim CONFIRMED (its +0.38R OOS
arm) as a fifth range-family — it costs nothing to journal.

Explicitly banned (both voices, no dissent): ICT/SMC order blocks,
FVG, classic 5m chart patterns, price-only indicators (RSI/MACD 5m) —
infalsifiable or arbitraged; we will not spend a gate on them.

## 3. The window — 07:00–21:00 UTC (proposal)

Both voices: 13:00–21:00 misses ~40% of European taker volume. Proposal:
detection **07:00–21:00** (London open through NY close; F4 alone may
act at 00:00 and 08:00 by its nature). The 13:00 brief slot is
UNCHANGED — the reader product keeps its hour; detection is code and
the cards are agent-layer. Asia open coverage deferred (Gemini: thin
depth makes Asia scalping a backtest artifact; Grok disagrees —
measured later as a witness window if 2.1 launches).

## 4. What Grok/Gemini disagreed on (recorded)

- **Close fade on BTC** (the video's family): Grok — flat/negative OOS
  on BTC, an index-market edge that doesn't transfer. Not proposed;
  the video's value was its REPORTING format (already adopted in the
  360 plan).
- **Asia session**: covered above — witness-window question, not a
  launch question.
- **Funding fade threshold**: Gemini wants annualized >30%, Grok
  >0.03%/8h — the percentile form (90th, 90d) subsumes both; the grid
  tests 85/90/95.

## 5. The 2.1 gate (pre-registration sketch — frozen before its replay)

Same machinery, same discipline, three design fixes learned from 2.0:

1. **N criterion pooled**: ≥20 product setups OOS POOLED across
   launched families (a per-family ≥20 re-starves the portfolio);
   per-family readable at ≥8 (SLICE_MIN).
2. **Per-trade friction** (§1) + minimum-stop guard 0.40%.
3. Unchanged: chronological IS/OOS 60/40, both expiries as outputs,
   regime labels from the router days, 2 free parameters per family,
   sensitivity grids ≥70% positive OOS pooled, failure = family dead,
   no re-parametering. Acknowledged in the pre-registration: this is
   our SECOND intraday attempt and the criteria were designed knowing
   the 2.0 replay — the false-discovery count carries forward.

## 6. Sequencing

1. Vincent validates/amends: family list (F1-F4, ±F5), window, friction
   constants, gate criteria.
2. Detectors + gate build (~an afternoon: the session/replay/gate
   machinery is done and tested — only the four detector functions are
   new).
3. Gate replay on the VPS → figures published → launch decision. No
   date promised before the gate speaks; swing-2.2's Monday launch
   stays the week's priority.
