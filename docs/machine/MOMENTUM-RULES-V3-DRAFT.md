# Momentum Breakout Swing — revised rules contract (draft v3, for Vincent's arbitration)

*Draft (Vincent, 2026-10-01). Production keeps rules v2 until Vincent
decides; no code, no deployment before. Two revisions asked: no forced
exit at 14 days, and several independent plans on one instrument. The
signal's 48-hour validity is a separate subject, unchanged here; the
Target and a partial sale stay a separate decision
(`MOMENTUM-TARGET-EXIT-FRAMING.md`); the effective entry is put to an
explicit decision (§6). Figures: Hyperliquid data read once on 2026-10-01;
illustrations, not a backtest.*

## 0 · What does not change

The filters and their thresholds, the score and its ranking, the three
scans and their times, six plans at most per scan, the initial stop under
the breakout candle's low (a stop beyond 10 % rejects the plan), the
trailing stop from +2R (the more protective of the 4h EMA 10 and the lowest
low of the last three closed 4h candles, never lowered), the risk of a plan
(0.75 % of the reference capital at the stop; $3.75 on $500), the
reference follow's conventions, an approval that records a decision and no
order.

## 1 · R1 — No forced exit at 14 days

**Rule.** A plan ends at its stop — initial, or trailing once +2R is
reached — and at nothing else. No time limit.

**A plan that stays under +2R without touching its stop.** Example:
entry 100, stop 92 (8 %, 1R = 8), +2R at 116; for 40 days the price ranges
94–113. Today it would end at day 14 near its price then; under R1 it stays
open, its initial stop in force, its trailing stop not started. The page
and the Journal show it as « active N days, under +2R » with the funding
paid so far; its reference result stays **open**, never a final R.

**Funding without an exit date.** A long pays the hourly rate on its
notional; in R, per 30 days, it is 24 × 30 × the hourly rate ÷ the stop
distance:

| hourly rate (yearly) | stop 3 % | stop 5 % | stop 8 % | stop 10 % |
|---|---|---|---|---|
| 0.00125 % (11 %) | 0.30 R | 0.18 R | 0.11 R | 0.09 R |
| 0.0025 % (22 %) | 0.60 R | 0.36 R | 0.23 R | 0.18 R |
| 0.005 % (44 %) | **1.20 R** | 0.72 R | 0.45 R | 0.36 R |

Measured on the eleven breakouts: up to 0.14 R paid over 21 days, and
sometimes received. A plan with a tight stop held for months in a high
funding regime can lose more than 1R to funding without touching its stop:
the funding is shown on every active plan, and counted in its result.

**The follow without an exit date.** The WebSocket follow keeps the plan
subscribed for as long as it lives. Every interruption over 10 seconds that
the data cannot decide makes the outcome incomplete, as today; a longer
life gives more occasions. The interruption count is shown with the
records.

**Bounded data, without an exit date.** Retention becomes **by age**, no
longer « until N days after the outcome »:

- the raw per-second stream: the last 7 days of each active plan, rolling
  (≈ 0.5 MB a day, ≤ 3.5 MB a plan);
- the per-minute summary: the last 30 days, rolling (15 kB a day);
- one daily summary per plan (open, high, low, close of the mark,
  interruptions), kept for the plan's life (≈ 1 kB a day);
- the follow's **state checkpointed** (trailing level, +2R reached,
  interruptions, highest mark since the entry) so that a restart replays
  at most the last 7 days of stream, never the whole life.

At 180 active plans (two per liquid contract, §2): raw ≤ 630 MB,
per-minute ≤ 81 MB, daily ≈ 66 MB a year — within the VPS's 13 GB free.
WebSocket: 180 subscriptions, under Hyperliquid's 1 000 per address.

## 2 · R2 — Several independent plans on one instrument

**Rule.** A new plan may be issued on an instrument that already has an
active plan, as a **separate plan**: its own entry, stop, size, +2R,
follow, decision and result. Nothing of an earlier plan is moved.

**One breakout, one plan.** A signal is identified by **(contract,
breakout day)**. The London and US scans re-read the same Daily candle as
the Asia scan; a breakout day that already gave a plan, or was withheld or
not sent, gives **no second plan**: the later scan records « same breakout
as plan X ». A new 20-day-high breakout on a later day is a new signal.

**Example, SOL.** Plan A: breakout day D, entry 150, stop 140 (1R 10),
+2R 170. On D+9 a new breakout: plan B, entry 168, stop 159 (1R 9), +2R
186. At that moment A's trailing stop stands at 160: A carries no
residual risk (its stop is above its entry) and B is a new 0.75 %. If
instead A were still under +2R (stop 140), a fall to 140 stops both: the
instrument loses 2R in one move.

**Detection.** The scan reads every active plan's (contract, breakout
day) before issuing; it adds no data read.

## 3 · R3 — Cumulative risk, per instrument and for the book

**Residual risk of a plan** = its size × (entry − current stop) when the
current stop is under the entry, else 0 (a trailing stop above the entry
locks a gain). Funding is not counted in it.

**Why a cap is needed.** Plans on crypto perpetuals fall together. Over
the last 365 days, on **20 days** half or more of the 40 most liquid
Hyperliquid contracts fell 8 % or more from the previous close within the
day; on the worst days 37 of 37 (2026-02-05) and 36 of 36 (2025-10-10).
On such a day every plan under +2R is stopped at once, beyond its stop
when the price gaps.

**Proposed caps**, to decide before lifting the per-instrument block:

- **per instrument: 1.5 % of the reference capital** in residual risk
  (two plans under +2R at 0.75 %);
- **for the book: 3 % of the reference capital** (four plans under +2R),
  so that a market-wide stop-out costs about 3 % plus slippage — $15, about
  $19.50 with a 30 % slippage beyond the stops, on $500.

Alternatives: 4.5 % for the book (six plans, one full scan: $22.50, ≈
$29 with slippage), or 2.25 % (three plans).

**Where the cap binds** — a decision: (A) at **approval**, on the plans
approved or declared — reference plans carry no capital, so issuance stays
free and the record complete, and a card that would exceed the cap says
so and cannot be approved; or (B) at **issuance**, on every active plan —
no plan beyond the cap is issued at all.

## 4 · Two blocks, kept apart

- **The block during an active plan** (today « plan already active »):
  replaced by R2 and R3 — one plan per (contract, breakout day), and the
  caps.
- **No new plan within 14 days after a stop** (today « stopped within 14
  days »): **kept as it is**, per instrument, a separate rule. A plan
  stopped on SOL blocks new SOL plans for 14 days; SOL's other active plans
  continue untouched.

## 5 · What R1 and R2 change, measured

On the eleven breakouts (#690, #691), removing the time limit changes one
outcome (ETH 2026-08-21: +0.20 R at 14 days, +0.72 R to its trailing stop
at day 21.6); the other ten end by their stop before 14 days or are still
open. Active plans ≈ plans issued a day × their mean life; without a time
limit the life of a plan that neither reaches +2R nor its stop has no
bound — the caps of §3 and one plan per signal bound the book instead.

## 6 · The effective entry — an explicit decision

The audit (#691): the code enters at the mark re-read when the plan is
written; the retest the mandate and the rules page describe is produced by
no code; a breakout candle closing Saturday or Sunday 00:00 UTC is first
read by the US scan, 13.5 hours after its close (ETH 2026-08-21: −3.6 %).

- **EN1 — the entry is the mark at issuance** (what runs). The mandate and
  the rules page drop the retest; the plan shows its entry's gap from the
  breakout close and the scan that issued it.
- **EN2 — EN1, and a plan is withheld when the mark at issuance is at or
  under the breakout level** (the 20-day high it broke): « the breakout
  no longer holds ». A new filter.
- **EN3 — build the retest**: within 48 hours, a touch of the breakout
  level then a 4h close strictly above it; the entry at that confirmation;
  stop, size and +2R recomputed. A new rule version.

## 7 · The Grok system: a comparison, not a specification

**Contradictions in it.**

- « Enter on the next 4H close above the breakout level » **with a limit
  order at the breakout level**: after a close above, a limit at the level
  fills only if price comes back to it — the entry may never happen, or
  only on a deeper pullback.
- The trailing stop « 1.8 × ATR from the highest high (or under EMA 20
  4H) »: the « or » leaves the rule undecided.
- « Compression » of a 4H range of 12 candles is not defined.
- A stop at min(retest low, range low, breakout low) − 1.6 × ATR is wide;
  with a breakeven move at +1.2R and a first sale at +1.8R, R itself
  depends on that undefined range.
- « Max 3 positions » counts positions, where our plans are proposals:
  the two are not the same quantity.

**Rules that would change our strategy** (none adopted): a 4H range
setup instead of a Daily 20-day high; an EMA 50 > EMA 200 trend filter;
volume on 4H base units against 2× its 20-candle average instead of the
breakout day's quote volume ≥ 1.8×; a retest-only entry by limit order; an
ATR buffer under the stop; a breakeven stop at +1.2R; sales of 40 % at
+1.8R and 30 % at +3R; an ATR trailing stop; 0.8 % per trade.

**Hypotheses worth a separate study only:** a book cap near 2.4–3 % (it
meets §3); moving the stop to breakeven at a fixed R; an EMA 200 regime
filter; an ATR buffer under the candle-low stop; a 4H compression breakout
as a distinct specialist, not a change to this one.

## 8 · The decisions that are Vincent's

1. **R1** — no forced time exit, funding shown and counted: yes or no.
2. **R2** — several independent plans per instrument, one plan per
   (contract, breakout day): yes or no.
3. **R3** — the caps: per instrument 1.5 %; for the book 3 % (or 4.5 %,
   or 2.25 %); bound at approval (A) or at issuance (B). To decide
   **before** the per-instrument block is lifted.
4. **The 14-day block after a stop**: kept (proposed) or revised.
5. **The entry**: EN1, EN2 or EN3.

Separate, and unchanged here: the signal's 48-hour validity; the Target
and a partial sale.
