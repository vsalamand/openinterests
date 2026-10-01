# Momentum Breakout Swing — rules v3: the recommendation contract

*Vincent, 2026-10-01: the next recommendation rule is the break of a
confirmed 4h pivot in a Daily context. OpenInterests is a trade
recommendation system, not an edge-research machine waiting for statistical
proof before each improvement. v3 gives **more plans, a potentially earlier
entry and closer stops** than v2; it is **not shown to be more profitable**,
and is never presented so. Production stays on rules v2 until Vincent's
go-live decision (deploy PR); the code is on `main` (#695), inert until then.*

## 1 · Signal

After each 4h close (00, 04, 08, 12, 16, 20 UTC), every liquid Hyperliquid
perpetual is judged in this order; the first criterion failed is named.

| step | criterion | read on |
|---|---|---|
| liquidity | 24 h notional > $5 M | the asset context at detection |
| Daily context | close above the 50 EMA · RSI 14 within 55–75 · ADX 14 above 22 · 7-day change above BTC's or ETH's | the last Daily candle **closed before the 4h signal candle opened** (read once a day) |
| level L | the most recent **confirmed 4h pivot high**: a 4h candle whose high is strictly above the two candles before and the two after, confirmed at the close of the second after, **before the signal candle opens**, with no 4h close above it since | 4h candles |
| signal | the **first 4h close strictly above L** (one signal per pivot) | the signal candle |
| caps | 24 h change ≤ +30 % · 7-day change ≤ +60 % (rolling, on 4h candles) | 4h candles |
| cleanliness | body ≥ 60 % of the range · upper wick ≤ 30 % | the signal candle |
| open interest | higher than 72 h before (five-minute captures) | captures |
| funding | below +0.01 %/h (+0.015 %: extreme) | the asset context |
| volume | the signal candle's quote volume ≥ 1.8 × the average of the 20 previous 4h candles, on the **lower bound of exact bounds** from 15-minute candles | 15-minute candles |

More than six signals at one close: the six with the highest lower volume
bound, then the largest 24 h notional. **The alert is sent at once**: the
detection issues the plan, the reference follow takes it within seconds, the
notifier sends the list 12 s after the detection.

## 2 · Entry rule — the immediate entry

- **Plan price**: the mark read when the plan is written, shown with its
  time; **never presented as Vincent's execution price**. A scan's or a
  detection's mark is never an executed price.
- **Valid up to — a convention, not an optimum**: the lower of plan price +
  0.5R and the price at which the stop would lie 10 % away.
- **Pivot**: the first mark observed at or under L closes the immediate
  entry **for good**. A price back above L does not reopen it; a retest is a
  separate method needing its own confirmation (not built).
- **Approve and Confirm are refused at the press** when the entry is
  closed, the current price is above the maximum, or no current price
  (at most 10 s old) can be read. The card says why; Reject stays possible.
- No plan at detection when the plan price is at or under L, or the stop
  lies beyond 10 %.
- Signal validity: 48 hours after the 4h close (unchanged, a separate subject).

## 3 · Execution — manual

Vincent trades by hand and **declares his fill** in the Journal. The fill
sets his **effective risk** (size × (fill − stop)), his size and **his own
+2R** (fill + 2 × (fill − stop)). **Any execution actually made can be
declared**, approved or not; it is marked **off-plan** with its reasons:
above the maximum price; stop more than 10 % below the fill; entry already
closed at the pivot; not approved. No automatic order exists.

## 4 · Stop

One price step under the **4h signal candle's low**; a plan whose stop lies
beyond 10 % of the plan price is not issued. Size = 0.75 % of the reference
capital ÷ (plan price − stop), rounded down. The stop is never moved closer.

## 5 · Exit — the sale rule

- The **initial stop**, then the **trailing stop activated at +2R**: the
  higher of the 4h EMA 10 and the lowest low of the last three closed 4h
  candles, never lowered. **Nothing is sold at +2R**: it only starts the
  trailing stop.
- **No forced exit after 14 days** (Vincent's preference, built for v3):
  the stop or the trailing stop ends the position.
- **Shown while it runs**: the time held and the funding paid so far (hours
  whose rate is not read yet are counted, never estimated).
- **No Target in v3 as built.** The indicative technical levels stay
  indicative; **no card calls a level or +2R a « Target »**.

## 6 · A Target — Vincent's proposal confronted with the 4h plans

*Proposal, not a rule: first major historical level at or beyond +2R, sell
one third there, the trailing unchanged on the rest; in price discovery a
Fibonacci extension only on confirmed pivots. The earlier framing
(`MOMENTUM-TARGET-EXIT-FRAMING.md`) studied Daily examples; here, the 130
plans of the 4h rule counted on 80 contracts over 680 days.*

- **Major level**: weekly swing high, previous month high or Hyperliquid
  all-time high, from the contract's whole Daily history closed before the
  signal, **unbroken since it formed**; Target = the lowest at or beyond
  plan price + 2R. **Price discovery** (no observed level above the plan
  price): the three-point Fibonacci 1.618 on Daily fractal pivots confirmed
  before the signal, if at or beyond +2R. Otherwise **no Target**, with its
  reason.

| | plans |
|---|---|
| a Target | **118 of 130**: weekly swing high 97, previous month high 11, all-time high 8, Fibonacci 1.618 2 |
| no reliable level | **12**: a major level only under +2R 9; price discovery with Fibonacci pivots missing 2, or its 1.618 under +2R 1 |
| Target distance from the plan price | median **+7.6R** (25–75 %: +3.9 to +14.0R); under +4R 30, +4–10R 43, beyond +10R 45 |
| from a fill 4 h later (56 still executable then) | median +7.5R — no real fill exists yet |
| a third actually sold at the Target | **11 of 118** — the trailing stop ends most positions first |
| net R, fees, funding not counted, all 130 plans | today's exit +2.2 R · with a third at the Target +3.2 R — **indistinguishable** (about +0.008 R a plan) |

**What this shows.** With a 4h stop, 1R is small, so the first major level
at or beyond +2R lies far (median +7.6R): the Target rarely sells. **A
mandatory Target would be a new filter**: it would exclude the 12 plans
without a reliable level (9 %) — on this sample they made +2.3R with
today's exit, so the filter is not neutral. **It is not applied**; Vincent
decides.

## 7 · Exactly what changes from v2

| | v2 (production) | v3 |
|---|---|---|
| when | three openings (Asia, London, US) | after each 4h close, 6 a day |
| breakout | Daily close > 20-day high | 4h close > confirmed 4h pivot high |
| 24 h change | +8 % to +30 % | ≤ +30 % (lower bound dropped) |
| 7-day change | +15 % to +60 % | ≤ +60 % (lower bound dropped) |
| outperformance | BTC or ETH, 24 h and 7 days | BTC or ETH, 7 days |
| trend · RSI · ADX | Daily, at the scan | Daily context, last Daily closed before the 4h candle |
| volume | Daily breakout ≥ 1.8 × 20 days | 4h candle ≥ 1.8 × 20 previous 4h |
| cleanliness | Daily breakout candle | 4h signal candle |
| open interest · funding | unchanged | unchanged |
| score | six factors, ranks the six best | none; > 6 signals: highest volume bound |
| stop | under the Daily breakout low | under the 4h signal low |
| plan price | mark at the scan's issuance | mark at the detection's issuance, with its time |
| entry validity | 48 h | 48 h, **and** maximum price, **and** closed for good at the pivot |
| approval | two presses | two presses, refused out of bounds |
| execution | approved plans only | any real fill, marked off-plan when outside |
| +2R | starts the trailing stop | the same, nothing sold |
| time limit | 14 days | **none** |
| shown while running | — | time held, funding so far |
| risk | 0.75 % of reference capital | the same |

## 8 · Verified, and uncertain

**Verified**:
- tests: the rule's criteria and their order, the pivot without future
  information, the exact 4h volume, the plan's fields, the closure at the
  pivot surviving a restart, the card text, the refusals at the press,
  off-plan fills, the pages, the shared read budget;
- live on Hyperliquid from the VPS (2026-10-01): a detection on real data;
- the read cost on the VPS, measured.

**Uncertain on R**:
- every R above is **exploratory**: a sample of today's survivors;
  open interest and funding not replayed; volume estimated;
- 11 v2 plans and 130 v3 plans on the sample; a standard error of about 0.14 R a trade:
  **v3's net R is indistinguishable from zero**;
- the human delay is the practical risk: a decision 4 hours late found
  54 % of the plans no longer executable in the study. It is now
  recorded in normal operation (`scripts/machine/momentum_delays.py`).

*Study note with the scripts that reproduce every figure:
`vsalamand/openinterests-reviews`, `05-momentum-signal-entry-study/`.*
