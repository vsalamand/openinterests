# Momentum Breakout Swing — rules v3: the recommendation contract

*Vincent, 2026-10-01 and 2026-10-02. OpenInterests recommends trades; it is
not an edge-research machine waiting for statistical proof before each
improvement. Every proposed plan carries **an entry, an invalidation and a
numeric Target**, and is sent **before the move**. v3 is never presented as
more profitable than v2. Code on `main` (#695, #698–#707), inert until the
deploy PR #696 is ratified; production stays on rules v2 until then.*

## 1 · Signal — a structure already confirmed, in a Daily context

At each 4h close (00, 04, 08, 12, 16, 20 UTC), every liquid Hyperliquid
perpetual is judged in this order, the first failure named:

| step | criterion | read on |
|---|---|---|
| liquidity | 24 h notional > $5 M | the asset context at detection |
| Daily context | close above the 50 EMA · RSI 14 within 55–75 · ADX 14 above 22 · 7-day change above BTC's or ETH's | the last Daily candle closed (read once a day, prepared at midnight) |
| structure | **A** the leg's confirmed pivot low · **B** the most recent confirmed 4h pivot high with no 4h close above it between its confirmation and the detection — the entry level · **C** the most recent confirmed pivot low after B, higher than A, not closed under since — the invalidation · the last close strictly between C and B | closed 4h candles; a pivot is beyond the two candles before and after, confirmed once the second after has closed |
| caps | 24 h change ≤ +30 % · 7-day change ≤ +60 % | 4h candles |
| open interest | higher than 72 h before | five-minute captures |
| funding | below +0.01 %/h (+0.015 %: extreme) | the asset context |

- **No 4h close above B is required — the plan is sent before any.**
  « Not closed above » describes B's history before the plan, not a
  condition on what follows.
- **Two states, never one for the other**: an instrument that passes the
  Daily filters, and a plan one can execute — which needs the structure
  A–B–C for its entry and its stop. The Daily filters alone never make a
  trade; a Daily-qualified instrument without a structure gets no plan, and
  no other entry method is implied. The detection records both
  (`daily_qualified`, `without_structure`) and the Screener says so.
- **Nothing from a candle to come**: A, B and C are confirmed by the last
  closed candle. The breakout candle's volume and form criteria are
  **removed** (their value is unknown when the plan is sent).
- **One plan per structure** (contract, B, C): a structure seen again is
  named, never planned twice. **Several plans per contract** for distinct
  structures, each with its own entry, stop, size, Target, decision,
  execution and result. The « plan already active » block is removed, and
  so is the 14-day wait after a stop (Vincent, 2026-10-02): a stop on one
  plan blocks no new structure.
- More than six at one close: the most liquid six; at most six proposals
  per detection.
- **Sent at once**: the follow writes a new plan at its first observation,
  the notifier runs 12 s and 30 s after the detection.

## 2 · Entry rule — conditional, before the move

- **Entry above B**, by hand. Approving records a decision: **neither an
  order nor a fill**.
- **Entry zone — a convention, not an optimum**: from B up to the lower of
  B + 0.5R and the price at which the stop would lie 10 % away. **A
  credible resistance inside the zone bounds it** one price step under that
  level, which becomes the Target (« under a credible resistance »); one
  right above B leaves no plan, with that reason.
- **Closed for good**: at the stop, at the Target reached once (even if the
  price comes back under), or when the signal expires (48 hours) before any
  entry. A price back inside reopens nothing.
- **Approve and Confirm are refused at the press** when the plan is closed,
  without a current price (at most 10 s old), at the stop, at the Target,
  above the zone's top — and, once ratified, above the risk caps (§6).
- **The reference entry**: the first mark inside the zone.

## 3 · Execution — manual, declared

The declared fill sets the effective risk (size × (fill − stop)), the size
and the trade's own +2R. **Its venue is chosen** in the declaration —
Hyperliquid Testnet (the default) or Mainnet: a Mainnet trade is measured
on the follow's prices and counted in the Mainnet risk; a Testnet one is
recorded, never measured, never counted. **Any execution actually made is declarable**,
marked **off-plan** with its reasons (above the zone; stop more than 10 %
below the fill; plan closed before the fill; not approved; fill under the
entry level). **A partial sale actually made** is declared too (time,
price, size); the result is counted on the size still held. A Testnet trade
shows only the sold part, from the declared prices — **never a result
computed on Mainnet prices presented as realised**. When the fill puts the
Target under the trade's own +2R, the Journal says so.

## 4 · Stop

One price step under **C**; no plan when it lies more than 10 % under B.
**Size = 1 % of the reference capital ÷ (B − stop), rounded down** (Vincent,
2026-10-02: $5 at the stop on $500); the card and the dashboard show the
risk left after the rounding. Plans issued before keep their own (0.75 %
for rules v2); a manual trade's risk comes from its declared fill and size.

## 5 · Target and exit — the sale rule

- **Obstacles**: every observed level above the entry (previous ISO week
  and month highs and lows, confirmed weekly swing highs and lows, the
  Hyperliquid all-time high), shown with its distance and its
  **credibility** for this trade — never hidden.
- **Credible**: a high with no Daily close above it since it formed. A
  former support, or a high closed above since, is shown, never chosen.
- **Target**: the nearest credible resistance strictly above the entry
  zone's top. Without one, the structure's own **projection on its
  confirmed anchors**: C + k × (B − A), the first of k = 1.0, 1.272, 1.618,
  2.618 above the zone. Without either, **no plan**: the instrument stays a
  visible candidate, its reason named.
- **R available**: to the Target at the entry level B and at the zone's
  top; at the price now **only when it lies inside the zone**, where the
  entry is allowed (under B a plan sent before the move shows no current
  R); and from the declared fill (Journal, review). Estimated taker fees
  in and out, at the entry.
- **Sale**: one third at the Target (recommended); the rest keeps the
  initial stop, then the **trailing stop from +2R** (the higher of the 4h
  EMA 10 and the lowest low of the last three closed 4h candles, never
  lowered). Nothing is sold at +2R. **No trade duration limit**
  (`time_limit_at` is null in v3); the time held and the funding so far are
  shown.

## 6 · Several plans, the Mainnet risk alert at approval

**No cap blocks an approval** (Vincent, 2026-10-02): **1.5 % per instrument
and 3 % overall are alert benchmarks**; going over them blocks neither
Approve nor Confirm — the decision is Vincent's. With 1 % per plan they are
reached at the second plan on one instrument and the fourth overall.

The card shows what approving would leave at risk **on Mainnet**, an
**estimate at the stops, never a maximum loss** (gaps and fees come on
top), in two parts never mixed:
- **positions**: the trades declared on Mainnet, still open — the size
  still held × (fill − the stop protecting it now: its own active stop,
  else the plan's trailing stop once active, else the initial stop);
- **plans waiting**: the approved plans still open and not executed on
  Mainnet, at their planned risk — this one included;

then the instrument's total and the overall total, and « ⚠️ Alert: … —
Approve stays possible » when a benchmark is crossed. **A Testnet
declaration adds to neither.** Nothing bounds a manual fill: a larger
Mainnet fill is recorded as declared, and the declaration says which
benchmark it crosses.

## 7 · Exactly what changes from v2

| | v2 (production) | v3 |
|---|---|---|
| when | three openings | after each 4h close, 6 a day |
| signal | Daily close > 20-day high | a confirmed 4h structure, before the move |
| 24 h · 7-day change | +8–30 % · +15–60 % | ≤ +30 % · ≤ +60 % |
| outperformance | 24 h and 7 days | 7 days |
| volume · candle form | Daily breakout candle | **removed** (unknown when sent) |
| score | six factors, six best | none; six most liquid |
| plans per contract | one active, then 14 days after a stop | one per structure, several; no wait after a stop |
| entry | the mark at issuance | conditional above B, zone up to a convention, closed for good |
| stop | under the Daily breakout low | under the higher low C |
| Target | none | nearest credible resistance above the zone, else the structure's projection; none → no plan |
| exit | stop, trailing from +2R, 14 days | a third at the Target, the rest at the stop or trailing from +2R, no trade duration limit |
| execution | approved plans only | any real fill, off-plan marked; partial sales declared |
| risk per plan | 0.75 % | **1 %** of the reference capital, new plans |
| risk at approval | — | the Mainnet risk shown — positions and plans waiting apart — with alert benchmarks 1.5 % / 3 %, never a refusal |

## 8 · Measured, verified, uncertain

**Measured on the VPS (2026-10-02, real Hyperliquid data)**:
- 4h candle served 5.2 s after the close; detection read at 9.5 s; detection
  work about 19 s alone — 62 s when the five-minute capture ran at the
  close's second (moved off the closes by #696), 127.5 s before the alert's
  priority next to the Asia scan;
- the shared read budget's heaviest minute: 1 047 (priority), 900 otherwise;
- the follow takes a new plan in 1.9 s to 14.8 s.

**Verified end to end on the VPS**, without real messages: structures
valid on HYPE and LINK, their Targets (HYPE: all-time high 97.999,
+1.71R; LINK: previous month high 15.777, +2.78R, behind broken highs and
former supports shown), no duplicate, the follow, one list, the cards equal
to the fiche, the page and the registry, two approvals, the cumulated risk
(1.49 %), a restart, a declared execution and a partial sale.

**Described on the sample already read** (80 contracts, 680 days; open
interest and funding not replayed; no profitability test): about 63 plans
a month; within 48 hours 46 % crossed the entry level, 51 % were
invalidated before any entry, 3 % expired; Target median +1.42R from B;
stop median 6.0 %; sent a median 3.0 % under the entry. **Coverage**: of
the (instrument, 4h close) pairs passing the Daily filters, 15 % had a
confirmed structure — the other 85 % got no plan.

**Uncertain on R**: no figure here shows a net edge. The plan's reference
outcome and your trades are recorded apart, never summed.

## 9 · Decisions to ratify, with their effects

*Effects counted on the anticipated plans of the sample (80 contracts, 680
days, 1 413 plans with a Target; open interest and funding not replayed;
descriptive, no profitability test).*

1. **A minimum R to the Target, or none** — none today.

   | minimum R | plans kept, R at B | R at the zone's top |
   |---|---|---|
   | none | 1 413 | 1 413 |
   | 0.5 | 1 100 | 825 |
   | 1 | 856 | 615 |
   | 1.5 | 675 | 485 |
   | 2 | 575 | 399 |

   A plan under the floor stays a visible candidate, no card. A third sold
   at a Target of +xR then the rest stopped gives x/3 − 2/3 R before fees
   (−0.5R at +0.5R, −0.33R at +1R, 0 at +2R).
2. **One third sold at the Target**, the trailing unchanged on the rest. Of
   the 656 plans whose entry was crossed, 247 reached the Target and sold a
   third; the rest then ended 137 times on the trailing stop and 109 times
   at the initial stop. 409 never reached it (339 at the initial stop).
3. **Decided — the Mainnet risk benchmarks alert, never refuse** (Vincent,
   2026-10-02). If every plan were approved when sent, an alert would show
   on 1 138 of 1 413 approvals at 1 % per plan (995 at 0.75 %): the overall
   3 % on 1 102, the 1.5 % per instrument on 412 (95 at 0.75 %) — an
   approved plan counts while it waits for its entry, up to 48 hours.
4. **Approve refused once the Target has been touched** (the occasion closed
   for good, even if the price comes back under): 205 of 1 413 plans had
   their Target touched while still approvable — before the entry or after
   it within the 48 hours; from that moment no approval.
5. **Going live** (#696): the detection, the captures off the closes, the
   opening scans without issuance.

*Also decided on 2026-10-02: 1 % of the reference capital per new plan.*
