# Momentum Breakout Swing — rules v3: the recommendation contract

*Vincent, 2026-10-01 and 2026-10-02. OpenInterests recommends trades; it is
not an edge-research machine waiting for statistical proof before each
improvement. Every proposed plan carries **an entry, an invalidation and a
numeric Target**, and is sent **before the move**. v3 is never presented as
more profitable than v2. Code on `main` (#695, #698–#703), inert until the
deploy PR #696 is ratified; production stays on rules v2 until then.*

## 1 · Signal — a structure already confirmed, in a Daily context

At each 4h close (00, 04, 08, 12, 16, 20 UTC), every liquid Hyperliquid
perpetual is judged in this order, the first failure named:

| step | criterion | read on |
|---|---|---|
| liquidity | 24 h notional > $5 M | the asset context at detection |
| Daily context | close above the 50 EMA · RSI 14 within 55–75 · ADX 14 above 22 · 7-day change above BTC's or ETH's | the last Daily candle closed (read once a day, prepared at midnight) |
| structure | **A** the leg's confirmed pivot low · **B** the most recent confirmed 4h pivot high, never closed above — the entry level · **C** the most recent confirmed pivot low after B, higher than A, never closed under — the invalidation · the last close strictly between C and B | closed 4h candles; a pivot is beyond the two candles before and after, confirmed once the second after has closed |
| caps | 24 h change ≤ +30 % · 7-day change ≤ +60 % | 4h candles |
| open interest | higher than 72 h before | five-minute captures |
| funding | below +0.01 %/h (+0.015 %: extreme) | the asset context |

- **Nothing from a candle to come**: A, B and C are confirmed by the last
  closed candle. The breakout candle's volume and form criteria are
  **removed** (their value is unknown when the plan is sent).
- **One plan per structure** (contract, B, C): a structure seen again is
  named, never planned twice. **Several plans per contract** for distinct
  structures, each with its own entry, stop, size, Target, decision,
  execution and result. The « plan already active » block is removed; the
  14-day block after a stop is kept.
- More than six at one close: the most liquid six; at most six proposals
  per detection.
- **Sent at once**: the follow writes a new plan at its first observation,
  the notifier runs 12 s and 30 s after the detection.

## 2 · Entry rule — conditional, before the move

- **Entry above B**, by hand. Approving records a decision: **neither an
  order nor a fill**.
- **Entry zone — a convention, not an optimum**: from B up to the lower of
  B + 0.5R and the price at which the stop would lie 10 % away.
- **Closed for good**: at the stop, at the Target reached once (even if the
  price comes back under), or when the signal expires (48 hours) before any
  entry. A price back inside reopens nothing.
- **Approve and Confirm are refused at the press** when the plan is closed,
  without a current price (at most 10 s old), at the stop, at the Target,
  above the zone's top — and, once ratified, above the risk caps (§6).
- **The reference entry**: the first mark inside the zone.

## 3 · Execution — manual, declared

The declared fill sets the effective risk (size × (fill − stop)), the size
and the trade's own +2R. **Any execution actually made is declarable**,
marked **off-plan** with its reasons (above the zone; stop more than 10 %
below the fill; plan closed before the fill; not approved; fill under the
entry level). **A partial sale actually made** is declared too (time,
price, size); the result is counted on the size still held. A Testnet trade
shows only the sold part, from the declared prices — **never a result
computed on Mainnet prices presented as realised**. When the fill puts the
Target under the trade's own +2R, the Journal says so.

## 4 · Stop

One price step under **C**; no plan when it lies more than 10 % under B.
Size = 0.75 % of the reference capital ÷ (B − stop), rounded down.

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
- **R available**: to the Target from the entry, at the price now (on the
  card at decision) and from the declared fill (Journal, review), with the
  estimated taker fees in and out.
- **Sale**: one third at the Target (recommended); the rest keeps the
  initial stop, then the **trailing stop from +2R** (the higher of the 4h
  EMA 10 and the lowest low of the last three closed 4h candles, never
  lowered). Nothing is sold at +2R. **No forced exit after 14 days**; the
  time held and the funding so far are shown.

## 6 · Several plans, cumulated risk

The residual risk of a plan: the size still held × (fill − stop) for a
declared trade, the planned risk of an approved plan not executed yet. At
Approve, the card shows what the plan would leave open: **1.5 % per
instrument, 3 % for the portfolio — proposed caps**, enforced only once
ratified (`OI_MOMENTUM_RISK_CAPS=enforce`, deploy PR #696). Every plan stays
visible.

## 7 · Exactly what changes from v2

| | v2 (production) | v3 |
|---|---|---|
| when | three openings | after each 4h close, 6 a day |
| signal | Daily close > 20-day high | a confirmed 4h structure, before the move |
| 24 h · 7-day change | +8–30 % · +15–60 % | ≤ +30 % · ≤ +60 % |
| outperformance | 24 h and 7 days | 7 days |
| volume · candle form | Daily breakout candle | **removed** (unknown when sent) |
| score | six factors, six best | none; six most liquid |
| plans per contract | one active | one per structure, several |
| entry | the mark at issuance | conditional above B, zone up to a convention, closed for good |
| stop | under the Daily breakout low | under the higher low C |
| Target | none | nearest credible resistance above the zone, else the structure's projection; none → no plan |
| exit | stop, trailing from +2R, 14 days | a third at the Target, the rest at the stop or trailing from +2R, no time limit |
| execution | approved plans only | any real fill, off-plan marked; partial sales declared |
| risk at approval | 0.75 % per plan | the same, with the cumulated residual risk shown (caps proposed) |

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
invalidated before any entry, 3 % expired; Target median +2.16R from the
entry (343 of 1 415 under 1R); stop median 6.0 %; sent a median 3.0 % under
the entry.

**Uncertain on R**: no figure here shows a net edge. The plan's reference
outcome and your trades are recorded apart, never summed.

## 9 · Decisions to ratify

1. **A minimum R to the Target** — none today. Bounded comparison on the
   130 plans described before (Target R from the plan price): no floor keeps
   128 plans, of which 30 sell a third at a near Target (median +0.35R) then
   stop the rest — about −0.55R each instead of −1R; a 0.5R floor keeps 88;
   1R keeps 58 and removes that case; 1.5R keeps 36; 2R keeps 23. Every plan
   below a floor would stay a visible candidate.
2. **The sale at the Target**: one third, the trailing unchanged on the rest.
3. **The cumulated caps**: 1.5 % per instrument, 3 % for the portfolio, enforced at Approve.
4. **Go-live** (#696): the detection, the captures moved off the closes, the
   caps line, the opening scans without issuance.
