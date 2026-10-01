# Momentum Breakout Swing — entry, time limit and exit: framing

*Framing and verification only (Vincent, 2026-10-01). Documents, no
rule change, no deployment: production keeps the current strategy until
Vincent decides. Figures are illustrations on the eleven breakouts of
`MOMENTUM-TARGET-EXIT-FRAMING.md`, with conventions fixed before running
them; no limit or rule is chosen as an optimum on them.*

## 1 · From the signal to the exit, as it runs today

1. **Signal.** A scan (Asia 00:00 UTC Monday–Friday, London 07:00 UTC
   Monday–Friday, US 13:30 UTC every day in summer time) reads the last
   closed Daily candle; an instrument that passes every filter and ranks in
   the top six becomes a plan. The signal expires 48 hours after the
   breakout candle's close.
2. **Entry.** The mark price **re-read when the plan is written**, a few
   seconds after the scan's decision instant, mode `confirmed`; the stop is
   under the breakout candle's low; the size and +2R follow from that entry.
   A stop beyond 10 % of the entry rejects the plan.
3. **Decision.** The plan is proposed in Telegram; Approve → Confirm or
   Reject until the signal expires. An approval records a decision, never
   an order; a position exists once an execution is declared.
4. **Follow.** From the entry, on the mark price (WebSocket, one message a
   second): the initial stop until +2R; from +2R the trailing stop, the
   more protective of the 4h EMA 10 and the lowest low of the last three
   closed 4h candles, never lowered.
5. **Exit.** The stop (initial or trailing), or 14 days after the entry;
   the stop wins inside a candle. +2R sells nothing.

## 2 · The entry: an audit

| | the mandate (§2, §6) | the code (`plans.py`, `follow.py`) | the rules page (`strategy.html`) |
|---|---|---|---|
| entry modes | confirmed entry after the breakout preferred; a **retest** within 48 hours of the signal possible: price touches the breakout level, then a 4h candle closes strictly above it; the plan names which it uses | **always `confirmed`**: the mark re-read when the plan is written (`entry.mode = "confirmed"`, `recomputed = False`) | « Entry: confirmed after the breakout » and **« Retest: within 48 hours »** |
| recomputation at the effective entry | stop, risk, size and +2R recomputed at the effective entry; a higher entry recomputes everything | the entry **is** the issuance mark: nothing is ever recomputed after issuance | — |
| 48-hour window | the signal expires 48 hours after the breakout; no plan acted on after | the window bounds the **approval** in Telegram (`signal_expires_at`), not an entry | « signal expires 48 hours after the breakout » |

**No other path realises the retest.** The format accepts `retest`
(`record.py`), but no code produces it: the scan, the notifier, the
follow and the admin never wait for a touch of the breakout level nor for a
4h close above it. **The rules page announces a retest the product never
makes** — a gap to correct, not silently: either the page and the mandate
drop the retest (the code is the rule), or the retest is built (a new rule,
§5).

**When production enters, against the illustrations.** #690's
illustrations entered at the Daily close. Production enters at the first
scan after the close:

- a candle closing Monday–Friday 00:00 UTC (Sunday's to Thursday's) is
  read by the Asia scan at 00:00 UTC, so **the entry is about the close**
  (minutes later);
- a candle closing Saturday or Sunday 00:00 UTC (Friday's and
  Saturday's) is first read by the **US scan, 13.5 hours later**: the
  entry can be far from the close.

Of the eleven cases, two are Friday breakouts. ETH (2026-08-21): close
2 518.3, entry at the US scan 2 426.9 (−3.6 %), so the stop distance falls
from 7.6 % to 4.2 % and the case reads +0.20 R instead of −0.34 R at 14
days. HYPE (2026-09-18): entry −0.3 %, the same outcome (initial stop).

## 3 · The time limit

**Why 14 days.** The mandate (ratified 2026-09-29) set a target holding
time of 3 to 14 days and the 14-day limit with it, as the swing horizon
Vincent chose; no study fixed it. A second 14 days, separate, forbids a
new plan on an instrument stopped out within 14 days.

**What a longer limit changes, by mechanism.** Only a plan still open at
the limit is affected:

- **with the trailing stop active** (after +2R): a longer limit lets the
  trailing stop end the trade instead of the clock — more of a winner's
  run kept, or a trailing exit lower than the price at day 14;
- **without +2R yet**: a longer limit leaves the initial stop in force
  longer — more time to reach +2R, or to be stopped.

**Illustrations, fixed in advance: 14, 21, 28 and 42 days**, production
entry timing, Hyperliquid funding read from `fundingHistory`:

| breakout | entry (scan) · stop distance | 14 d | 21 d | 28 d | 42 d |
|---|---|---|---|---|---|
| ETH 2026-08-21 | 2 426.9 (US) · 4.2 % | +0.20 R (time limit; funding −0.10 R) | +0.90 R (time limit; +2R reached after day 14; funding −0.14 R) | +0.72 R (trailing, day 21.6) | +0.72 R (trailing, day 21.6) |
| xyz:AMD 2026-04-23 | 328.83 (Asia) · 9.3 % | +2.46 R (trailing, day 12.5; funding −0.12 R) | same | same | same |
| VVV 2025-12-29 | 1.627 (Asia) · 9.0 % | +2.23 R (trailing, day 5.7; funding **+0.05 R received**) | same | same | same |
| ZEC 2026-09-17, xyz:AMD 2026-09-21 | Asia | still open at the data's end (−0.88 R, −0.16 R) | — | — | — |
| the six others | Asia or US | initial stop within 0.7–13.7 days (−1.01 to −1.05 R) | same | same | same |

Fees cost 0.01–0.02 R a case; funding, up to 0.14 R over 21 days at
the rates of the period, and sometimes received.

**Active plans and storage** (mandate §9: raw follow stream 0.40–0.51 MB
a day per plan, kept 7 days after the outcome; per-minute summary 15 kB a
day, kept 30 days):

- active plans ≈ plans issued a day × their mean life. Measured so far:
  no plan issued in the first seven scans. On the illustrations the mean
  life is about 9 days at a 14-day limit, about 10 at 28 or 42 (ETH alone
  lives longer): 1 plan a day keeps about 9–10 active; 6 a day, 55–60; the
  theoretical 18 a day, 160–180 — bounded in fact by one plan per
  instrument and the ~90 contracts above the liquidity floor;
- storage per plan ≈ (life + 7 days) × 0.5 MB: about 8 MB at a 9-day mean
  life, about 18 MB for a plan held 28 days;
- a longer life also keeps the instrument out of new plans longer (one
  plan per instrument).

## 4 · The exit, and a partial sale

The trailing stop stays the starting point: activation at +2R; its level
the more protective of the 4h EMA 10 and the lowest low of the last three
closed 4h candles; never lowered.

**If a part is sold at a Target** (`MOMENTUM-TARGET-EXIT-FRAMING.md`):

- **Target at or beyond +2R** (the recommended selection): the trailing
  stop is already active when the Target is reached; the sale reduces the
  size, and **the remainder keeps the same trailing level** — it neither
  moves nor resets, never lowered; the remainder's exits are the trailing
  stop or the time limit.
- **A Target under +2R** (the alternative): the remainder keeps the
  **initial stop** until +2R, then the same trailing stop; optionally its
  stop moves to the entry after the sale.
- The whole position's net R adds both exits and their fees, plus the
  funding paid on each part while it was held.

## 5 · Rules to decide together

**Entry.**

- **E1 — confirmed entry at issuance only** (what runs): the rules page
  and the mandate drop the retest; no strategy change.
- **E2 — build the retest**: within 48 hours, a touch of the breakout
  level then a 4h close strictly above it; the entry is that confirmation;
  stop, size and +2R recomputed then; the plan's follow starts there. A
  new rule version.

**Time limit.**

- **T1 — 14 days for every plan** (what runs).
- **T2 — 14 days, extended while the trailing stop is active**, up to a
  hard ceiling decided in advance (21 or 28 days): the clock no longer
  cuts a trade the trailing stop is following; a plan without +2R still
  ends at 14 days.
- **T3 — a fixed longer limit** (21 or 28 days) for every plan.

**Exit.** The trailing stop unchanged; a Target and a partial sale as
framed separately, the remainder keeping the trailing stop as in §4.

**One coherent set, proposed for discussion:** E1 now (correct the page
and the mandate to what runs); T2 with a 28-day ceiling, which only
changes trades the trailing stop already protects; the Target decision as
framed. No figure here shows any of it is better; it is a choice of shape,
to be watched on real plans.

**Vincent's decisions:** E1 or E2; T1, T2 (ceiling 21 or 28 days) or T3;
and, separately, the five Target decisions.
