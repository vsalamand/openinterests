# Momentum Breakout Swing — signal and entry: framing for decision

*Framing only (Vincent, 2026-10-01), before ratifying rules v3. No code,
no deployment. The initial stop and the trailing stop stay the base; the
Target and a partial sale stay a separate decision; the 48-hour signal
validity stays a separate subject.*

*Revision 2 (2026-10-01), on Vincent's corrections to revision 1 (#693):
the signal is sent when it becomes detectable and the first decidable
price is shown apart (§2); a return to the broken level closes the
immediate entry for good (§3); +0.5 R is a Testnet trial cap, and the
bound that actually binds is measured (§3, §7); any execution actually
made can always be declared, marked off-plan (§4); setup B waits for a
Daily close (§6); a third setup C — Daily context, 4h signal — is defined
(§6) and the three are compared whole (§7).*

## 1 · What the entry is today, said plainly

- **The plan's price is a reference, not an order.** It is the mark
  re-read when the plan is written, at the scan that found it.
- **An approval places no order.** Vincent's executed price may differ;
  his trade is declared in the Journal and followed apart (the plan's stop,
  his own +2R, his own risk). The declaration only checks that his price
  is above the stop.
- **The retest the mandate and the rules page describe does not exist.**
- **The scan time makes the entry theoretical.** A Daily candle closed at
  00:00 UTC on a Friday or a Saturday is first read 13.5 hours later (US
  scan); a mark taken at 00:03 on a proposal received at 13:30 is a price
  nobody could act on.

## 2 · Signal at detection, first decidable price apart

**Signal instant.** The close of the signal candle: a Daily close at
00:00 UTC (setups A and B), a 4h close at 00, 04, 08, 12, 16 or 20 UTC
(setup C).

**Detection and sending, at once.** The first read after that close
(Daily: up to 15 minutes while Hyperliquid serves the closed candle, the
Asia scan's wait today; 4h: seconds) detects the signal and **sends it
immediately**, seven days a week. The message names two things, never one
for the other:

- **the signal** — the contract, the level L, the signal candle and its
  close, the time;
- **the first decidable price, P_plan** — the mark re-read at sending,
  with its time. It is the plan's reference: size, risk, stop distance,
  +2R and the reference follow start from it.

The candle's close is never the plan's price, and a scan's mark never
stands for an executed price.

**The price at which Vincent actually decides** is the one he sees when
he opens the card: the card always shows the **current mark and its
age** beside P_plan, and the state of the bounds (§3). A Daily signal
sent at 00:05 UTC reaches Vincent at 02:05 in Paris; when he decides at
waking, his first actual price comes hours later — the comparison of §7
measures what a decision 4 hours after detection loses.

**The three openings** (Asia, London, US) **send fresh market data, never
a plan.** For each signal still open: the current mark, its distance to L
and to P_max, and the state (approvable, price stale, closed). The plan
was written once, at detection; its identity — (contract, level, signal
candle) — forbids a second plan for the same breakout, whichever opening
reads it.

## 3 · Approval bounds

**P_max — the highest admissible execution price** = the lower of
**P_plan + 0.5 × R_plan** and **the price at which the stop would lie
10 % away** (stop ÷ 0.90). The 10 % stop rule is the hard limit. **+0.5 R
is a Testnet trial cap, fixed before any figure, not an optimum**; on the
cases retained in §7 the 10 % stop is the bound that binds for every A
and B plan, and for 11 of the 17 C plans.

**Under L: the immediate entry is closed for good.** The first mark
observed at or under L after detection (the reference follow reads the
mark every few seconds) closes it: Approve disappears, the card reads «
Breakout failed: the price came back to L at HH:MM — immediate entry
closed ». **A price back above L does not reopen it**: that would be a
retest without its confirmation. The retest is a separate method (§5).
The reference plan is still followed to its own exit, and counted.

**Above P_max: price stale.** Approve is refused while the mark is above
P_max; it returns if the mark comes back under P_max before the signal
expires, provided L was never touched.

## 4 · Execution: always declarable

An approval outside the bounds may be refused. **An execution actually
made can always be declared** — never refused — and is **marked
« off-plan »** (« hors plan ») when any of these holds:

- P_x above P_max;
- the stop more than 10 % from P_x;
- the immediate entry already closed under L;
- no approval given.

Its **real risk is always computed and shown**: S_x × (P_x − stop), in
dollars and in % of the reference capital, beside the 0.75 % the plan
targets; its own +2R = P_x + 2 × (P_x − stop). **Two results, never
summed**: the plan's (from P_plan) and the trade's (from P_x); an
off-plan trade stays visible in the Journal, apart.

**Worked example.** Daily close 100.0, low 92.5, L = 98.0. Sent at 00:05
UTC with P_plan = 100.4: stop 92.5 (7.9 %), R_plan 7.9, +2R 116.2, P_max =
min(104.35, 102.78) = **102.78 — the 10 % stop binds**. At 07:00 Vincent
sees M = 101.9: approvable; he fills at 102.1: stop 9.4 %, size for
0.75 % on $500 = 3.75 ÷ 9.6 = 0.39, his +2R 121.3. Had he filled at
103.5: declared, off-plan, real risk 0.39 × 11.0 = $4.29 (0.86 %). Had
the mark touched 98.0 at 04:12: entry closed, even if the price is 101 at
07:00.

## 5 · The retest: a separate method

**Definition.** After a signal, within its validity: a 4h candle whose
low touches L, then a **later 4h close strictly above L — the retest's own
confirmation**; the entry is the first decidable price after that close;
the stop stays the setup's logical stop; size, risk and +2R recomputed
there. It is never reached by reopening Approve.

**Counted whole**: signals, executed, never executed (no touch-and-close
in time), false breakouts, net R per signal — a never-executed signal
counts 0 R and is listed with what the immediate entry made on it.

## 6 · Three setups

**A and B wait for a Daily close.** Setup B, as defined in revision 1,
signals at the Daily close above the pivot: it **does not answer an entry
on a 4h breakout** — its signal can come up to 24 hours after the price
first closed a 4h candle above the pivot. Setup C does.

| | **A — Daily close above the 20-day high** (today) | **B — Daily close above a confirmed pivot high** | **C — 4h close above a confirmed Daily pivot high** |
|---|---|---|---|
| level L | the highest high of the 20 previous Daily candles | the most recent confirmed Daily pivot high, unbroken | the same pivot as B |
| pivot, without future information | — | a Daily candle whose high is strictly above the two before and the two after; confirmed at the close of the second after; no Daily close above it since | the same, **confirmed before the 4h breakout candle opens**, and no 4h close above it since its confirmation |
| signal candle | the first Daily close strictly above L | the first Daily close strictly above L | the **first 4h close strictly above L** |
| signal instant | 00:00 UTC | 00:00 UTC | 00, 04, 08, 12, 16, 20 UTC |
| volume | the breakout day's quote volume ≥ 1.8 × the 20-day average | the same | the 4h candle's quote volume ≥ 1.8 × the average of the 20 previous 4h candles (80 hours); exact bounds live from 15-minute candles, served 52 days |
| cleanliness | Daily candle: body ≥ 60 %, upper wick ≤ 30 % | the same | on the 4h candle |
| logical stop | one price step under the Daily candle's low | the same | one price step under the **4h candle's** low |
| entry | P_plan, first decidable price after the Daily close | the same | P_plan, first decidable price after the 4h close |
| too far | at detection: P_plan ≤ L or stop > 10 % → no plan; after: M > P_max → stale; M ≤ L → closed | the same | the same |
| identity | (contract, breakout day) | (contract, pivot day): one signal per pivot | (contract, pivot day): one signal per pivot |

**C — which Daily conditions stay context, which are recomputed at the 4h
close.**

| Daily context, from the last closed Daily candle (fixed for the day) | Recomputed at the 4h close |
|---|---|
| trend: close above the 50-day EMA | liquidity: 24 h quote volume over the rolling 24 hours ending at the close > $5 M |
| RSI 14 within 55–75 | 24 h change within 8–30 %, rolling (six 4h candles) |
| ADX 14 above 22 | outperforms BTC or ETH over the rolling 24 hours |
| 7-day change within 15–60 % | funding at the signal hour |
| outperforms BTC or ETH over 7 days | open interest over 3 days, from the five-minute captures |
| the pivot itself (a Daily structure) | volume and cleanliness of the 4h candle |

**Open choice for C, not measured:** a 4h pivot (the same fractal on 4h
candles) instead of a Daily one — more levels, closer to the price, more
noise.

## 7 · The comparison

**Conventions, fixed before reading any figure.** The 80 Hyperliquid
contracts with the largest 24 h volume on 2026-10-01; 730 days. Filters
as in §6, with these limits: open interest not replayed (no history
served); volume estimated by base volume × typical price; the score and
the six-plan ceiling not applied; for C the 24 h comparison with BTC and
ETH uses their last Daily change. **P_plan = the open of the 4h candle
after the signal's close** — a traded price, never a scan's mark. Follow:
today's rule (initial stop; trailing from +2R; 14 days), on 4h candles,
stop first inside a candle. Fees: taker 0.045 % in and out. Funding:
Hyperliquid's hourly rates. **False breakout: a 4h close at or under L
within 48 hours** — the same horizon for the three. **Decided 4 hours
later**: entry at the next 4h open, if L was not touched in between and
that open is within P_max; else not executed. A non-executed signal
counts 0 R. Computed by a throwaway script outside the repository,
read-only (Hyperliquid weight 14 231).

| | **A** | **B** | **C** |
|---|---|---|---|
| raw breakouts (no filter) | 1 427 | 2 069 | 2 469 |
| **signals** (filters passed) | **101** | **72** | **27** |
| false breakouts within 48 h | 44 (44 %) | 23 (32 %) | 15 (56 %) |
| no plan: price at or under L at detection | 1 | 0 | 0 |
| **no plan: stop beyond 10 %** | **89 (88 %)** | **67 (93 %)** | 10 (37 %) |
| plans | 11 | 5 | 17 |
| median stop distance | 9.0 % | 9.0 % | 7.9 % |
| P_max above P_plan, median (range) | 1.1 % (0.2–1.9) | 1.1 % (0.3–1.9) | 2.3 % (0.4–3.3) |
| bound that binds: 10 % stop / +0.5 R | 11 / 0 | 5 / 0 | 11 / 6 |
| **decided at detection**: net R, total | −3.1 | −5.1 | +2.7 |
| per executed trade (wins) | −0.29 (3 of 11) | −1.02 (0 of 5) | +0.16 (8 of 17) |
| **per signal** | **−0.03** | **−0.07** | **+0.10** |
| fees / funding per trade | 0.01 / 0.02 R | 0.01 / 0.01 R | 0.01 / 0.05 R |
| **decided 4 h later**: not executed, closed under L / above P_max | 3 / 3 | 3 / 1 | 7 / 5 |
| executed, net R total | 5, +2.1 | 1, −1.0 | 5, +2.2 |
| **per signal** | **+0.02** | **−0.01** | **+0.08** |

**What this shows, and what it does not.**

- **Nothing concludes on net R.** 11, 5 and 17 trades; the standard error
  of the mean is about 0.3 to 0.4 R per trade; the universe is today's
  most liquid contracts (survivors). The differences are within the
  noise.
- **The stop under the Daily candle kills most Daily signals.** A
  breakout day that passed the 8–30 % change band usually has its low far
  under its close: 88 % of A signals and 93 % of B signals never become a plan under
  the 10 % rule. This is a property of the current rules, independent of
  the entry instant. C's stop, under a 4h candle, leaves 63 % plannable.
- **With A and B, P_max leaves about 1 % of room**: the 10 % stop binds
  every time and +0.5 R never does. With C, the room is about 2 %, and
  +0.5 R binds on one plan in three.
- **A decision 4 hours late loses most of the signals**: 6 of 11 (A), 4
  of 5 (B), 12 of 17 (C) are then closed under L or above P_max. The
  definitive closure under L is the larger cause for C.
- **C fires more false breakouts within 48 hours** (56 %) — a 4h close is
  a shorter confirmation — and 7 of its 27 signals fall within a day of an
  A or B signal on the same contract.

**Read cost on the VPS** (measured 2026-10-01; 1 vCPU, rate limiter at 900
weight a minute, under Hyperliquid's 1 200 per minute and per IP, shared
with the five-minute captures and the follow):

| read | weight | time | CPU |
|---|---|---|---|
| one scan today (330 markets, 88 above the liquidity floor) | about 2 250 | 131–135 s | 1.5 s |
| one 4h pass: 40 days of 4h candles on the 88 markets | 2 200 | 127 s | 1.0 s, 24 MB |
| A or B detected after each Daily close, seven days a week | about 2 250 a day; the openings read marks only (`allMids`, weight 2) | | |
| C, read naively at each 4h close | about 6 × 2 200 + 2 250 ≈ 15 500 a day, about 15 minutes of pacing a day | | |
| C, Daily context first (once a day), 4h candles only for the markets that pass it | estimated a few hundred per pass — **not measured** | | |

## 8 · How any comparison is counted

Every comparison counts **every signal**: detected, plan issued or not
(and why), executed or not (and why), false breakout — and reports net R
(fees and funding) per signal as well as per executed trade. Conventions
are fixed before any figure is read; no optimum is chosen on a sample.

## 9 · Vincent's decisions

1. **Signal sent at detection** (after each Daily close, or each 4h close
   for C), the first decidable price shown apart, the openings sending
   fresh data only: yes or no.
2. **The immediate entry closed for good** at the first mark at or under
   L: yes, or closed only by a 4h close at or under L.
3. **P_max for the Testnet trial** = min(P_plan + 0.5 R, the 10 %-stop
   price): yes, or another trial cap.
4. **Approval outside the bounds refused**; **any execution actually made
   declarable**, marked off-plan, real risk shown: yes or no.
5. **The retest**: studied as a separate method — or dropped from the
   mandate and the rules page.
6. **The setups to study further**: A, B, C (Daily pivot) — and for C,
   whether a 4h pivot is also measured. Any study keeps the whole count
   of §8 and a sample decided beforehand.

*Noted, separate subject: under the current rules, the 10 % stop rule
removes nearly all Daily signals (§7). No change proposed here.*
