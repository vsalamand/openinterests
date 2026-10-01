# Momentum Breakout Swing — signal and entry: framing for decision

*Framing only (Vincent, 2026-10-01), before ratifying rules v3. No code,
no deployment. The initial stop and the trailing stop stay the base; the
Target and a partial sale stay a separate decision. Counts below: the 40
most liquid Hyperliquid contracts, 365 days of Daily candles, read once on
2026-10-01; raw signals, other filters not applied.*

## 1 · What the entry is today, said plainly

- **The plan's price is a reference, not an order.** It is the mark
  re-read when the plan is written, at the scan that found it. The plan's
  reference outcome is followed from that price.
- **An approval places no order.** Vincent's executed price may differ;
  his trade is declared in the Journal and followed apart: the plan's stop,
  his own +2R (his price + 2 × (his price − stop)), his own risk (his size
  × (his price − stop)). The declaration only checks that his price is
  above the stop — not the 10 % rule.
- **The retest the mandate and the rules page describe does not exist.**
- **The scan time moves the reference price**: a Friday or Saturday Daily
  candle is first read 13.5 hours after its close (US scan). 27 % of the
  setup-A signals counted below are such candles.

**On every surface**, the plan's price is named for what it is — « Plan
price (reference) · not an order; your execution is declared in the
Journal » — and a declared trade shows its own price, size, risk and +2R
beside the plan's.

## 2 · One rule for four instants

**I1 — Signal.** A **detection after each Daily close, seven days a
week**, at 00:00 UTC once Hyperliquid serves the candle closed (the Asia
scan's wait, up to 15 minutes). The signal's instant is that read. The
three openings (Asia, London, US) become **presentation rendezvous**: they
send the plans still approvable, with their age; they detect nothing.

**I2 — Plan price.** The mark re-read right after detection: **P_plan**.

- At or under the broken level L: **no plan** — « the breakout no longer
  holds at detection » — and the signal is counted as such.
- Stop = the setup's logical stop; a distance beyond 10 % of P_plan: no
  plan, as today.
- Size, risk (0.75 % of the reference capital) and +2R from P_plan. The
  reference follow starts at P_plan.

**I3 — Approval.** The card shows P_plan, its age, the current mark M and
the **highest admissible execution price P_max = the lower of P_plan +
0.5 × R_plan and the price at which the stop would lie 10 % away**.
Approve is possible only while the signal is valid (48 hours, a separate
subject), **M ≤ P_max** and **M > L**. Otherwise the card reads « price
stale: the mark is above P_max » or « the breakout no longer holds: the
mark is under L », and Approve is refused; it becomes possible again if
the mark comes back within bounds before the signal expires. The reference
plan continues in every case.

**I4 — Execution.** Vincent declares his price P_x and size S_x.

- Admissible: P_x ≤ P_max and the stop within 10 % of P_x; otherwise the
  declaration is recorded and marked « outside the plan's bounds »
  (decision: recorded marked, or refused).
- Recomputed on P_x: the size for 0.75 % is 0.75 % × capital ÷ (P_x −
  stop), shown before he declares; his risk = S_x × (P_x − stop); his +2R =
  P_x + 2 × (P_x − stop); his trailing stop starts at his +2R.
- **Two results, never summed**: the plan's (from P_plan) and his trade's
  (from P_x).

**Worked example.** Breakout candle close 100.0, low 92.5, L = 98.0. At
00:03 UTC P_plan = 100.4: stop 92.5 (7.9 %), R_plan 7.9, +2R 116.2, P_max =
min(104.35, 102.78) = 102.78. At the US rendezvous, 13.5 hours later, M =
101.9: approvable. Vincent fills at 102.1: stop 9.4 % (admissible), size
for 0.75 % on $500 = 3.75 ÷ 9.6 = 0.39, his +2R 121.3. Had M been 103.2:
« price stale ». Had M been 97.6: « the breakout no longer holds ».

## 3 · Edge cases

| case | what happens |
|---|---|
| the mark is under L at detection | no plan; counted « no longer holds at detection » |
| under L at approval time | Approve refused; the reference plan continues; approvable again if the mark returns above L in time |
| above P_max at approval | « price stale »; approvable again if it comes back under P_max in time |
| the fill gaps beyond P_max | declared and marked « outside the plan's bounds » (or refused) |
| the stop beyond 10 % from P_x | idem |
| a Friday or Saturday breakout | detected at 00:00 UTC; P_plan then; presented at the next opening with its age, never re-priced |
| the same breakout read twice | one signal per (contract, breakout day) — the v3 draft's identity |
| signal expiry (48 h) | unchanged, a separate subject |

## 4 · The retest: a separate entry method, not production

**Definition.** After a signal, within 48 hours: a 4h candle whose low
touches L (low ≤ L), then a later 4h close strictly above L; the entry is
the mark at that close; the stop stays the setup's logical stop; size,
risk and +2R recomputed there.

**Comparison, counted whole.** For every signal: the detection entry's
result, and the retest's — or « never executed » when no touch-and-close
came within 48 hours. Each method reports: signals, executed, never
executed, false breakouts, net R **per signal** (a never-executed signal
counts 0 R and is listed with what the detection entry made on it) and per
executed trade. Never the executed trades alone.

## 5 · Two setups side by side

| | **A — Daily breakout of the 20-day high** (today) | **B — breakout of a known pivot high** |
|---|---|---|
| level L | the highest high of the 20 previous Daily candles | the most recent **confirmed** pivot high — a Daily candle whose high is strictly above the two before and the two after, confirmed at the close of the second after — with no Daily close above it since; confirmed before the breakout candle opens |
| signal candle | the first Daily close strictly above L | the first Daily close strictly above L |
| volume | the breakout day's quote volume ≥ 1.8 × the 20-day average (exact bounds) | the same |
| cleanliness | body ≥ 60 %, upper wick ≤ 30 % | the same |
| logical stop | under the breakout candle's low | the same (alternative: under the lowest low between the pivot and the breakout) |
| signal identity | (contract, breakout day) | (contract, pivot day, breakout day): a pivot gives one signal |
| no future information | the 20 candles before the breakout | the pivot confirmed by two later candles, both before the breakout |
| measured, raw (365 days) | 382 signals; false breakouts 40 % | 560 signals; false breakouts 44 %; the close stands 2.4 % above L at the median, 5.0 % at the 75th percentile |
| overlap | 207 days on which A and B fire on the same contract (54 % of A) | |
| Friday and Saturday candles | 27 % | 26 % |

*A false breakout: a Daily close back at or under L within the next two
closes.*

**What would change for B.** The breakout filter (close above the 20-day
high → close above an unbroken confirmed pivot high); whether the 24 h and
7-day change bands still apply (B fires on smaller moves); the signal
identity and its de-duplication when A and B fire together; the plan's
fields (the level's kind and its pivot day); the projected level's base;
the rules page, the Screener's criteria and their tests. The score, the
stop, the trailing stop and the four instants of §2 are the same.

## 6 · How any comparison is counted

Every comparison of entries or setups counts **every signal**: detected,
plan issued or not (and why), approved, executed, false breakout — and
reports net R (fees and funding) per signal as well as per executed trade.
Conventions are fixed before any figure is read; no optimum is chosen on a
sample.

## 7 · Vincent's decisions

1. **Detection after each Daily close, seven days a week**, the openings
   becoming presentation rendezvous: yes or no.
2. **P_max**: 0.5 R above P_plan (or 0.25 R, or 1 R), capped by the 10 %
   stop rule.
3. **Approval refused** when the mark is under L or above P_max: yes or
   no (else only shown).
4. **A declaration outside the bounds**: recorded and marked, or refused.
5. **The retest**: studied as a separate method with the whole count — or
   dropped from the mandate and the rules page.
6. **Setup B**: studied side by side (with its filter questions) — or not.
