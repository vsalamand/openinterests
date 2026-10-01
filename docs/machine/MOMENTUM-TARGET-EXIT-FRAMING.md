# Momentum Breakout Swing — a Target with a partial sale and a trailing stop: framing

*Framing only (Vincent, 2026-10-01). Documents, no code, no production
change, no new collection, no order. The figures below are illustrations
on a handful of past breakouts, to decide — not a backtest and not a proof
of edge. Vincent decides before any implementation.*

## 0 · The exit today, the reference

Initial stop: under the breakout candle's low. At +2R the trailing stop
starts: max(EMA 10 of closed 4h candles, lowest low of the last three
closed 4h candles), never lowered. Exit: the stop (initial or trailing), or
14 days after the entry. +2R sells nothing. The whole position follows
this rule.

## 1 · The model studied

- A **relevant historical level** above the entry serves as Target.
- In **price discovery** (no observed level above), a **Fibonacci
  projection** serves as Target.
- **At the Target, a part is sold**; the rest runs with the EMA-based
  trailing stop.
- **No calculable or usable level: no Target.** The plan says so; nothing
  is invented to fill the page, and the whole position follows today's
  rule.

## 2 · The choices that really change the strategy

**D1 — Which historical level.** Measured on the cases of §4:

- *The next observed level* (the factual reading of the plan page) is
  often 0.0–0.5 R above the entry: the breakout candle's own high, or a
  weekly swing low of 2021–2025 (a former support). As a Target it acts as
  an early partial sale.
- *The first major level at or beyond +2R* — a weekly swing high, the
  previous month's high or the Hyperliquid all-time high, at least 2R
  above the entry — sits where the trailing stop has already started.
  It existed on five of the eleven cases and was reached within 14 days
  on none.

**D2 — The projection in price discovery, and which Fibonacci.**

- *A true three-point extension*: A a confirmed Daily swing low, B the
  confirmed swing high after it, C the lowest low after B, before the
  breakout; Target = C + k × (B − A), k = 1.272, 1.618 or 2.618. Pivots:
  a Daily fractal (beyond the two days before and after), confirmed two
  days later, only before the scan.
- *The 20-day range extension already displayed* is not a Fibonacci
  extension: two points (the 20-day low and high), B + k × (B − A).
- Measured: on a Daily momentum breakout the three points are often
  missing (LINK, HYPE twice) or stale — the last confirmed swing high lies
  far under the entry, so the extension falls under it (ETH, PENGU, TAO in
  January, xyz:AMD in September). Usable on ZEC (1.618 at +2.9 R) and
  TAO in August (1.618 at +3.0 R).

**D3 — The share sold at the Target**: one third or one half. Measured:
the larger the share, the more a near Target cuts a winner and softens a
loser.

**D4 — How the trailing stop fits.** Options: (a) unchanged — starts at
+2R for the whole remaining position, the Target sale moves nothing;
(b) the remainder's stop moves to the entry after the Target sale; (c)
the trailing starts at the Target when the Target comes before +2R. The
initial stop and the 14-day limit stay as they are in every option.

**D5 — No Target.** When no level qualifies under D1 and no projection
under D2, the plan reads « no Target » with its reason, and the whole
position follows today's rule.

## 3 · Conventions of the illustrations

Entry: the breakout day's Daily close; stop: its low; 1R = entry − stop.
Follow: Hyperliquid 4h candles for 14 days, today's trailing rule. A 4h
candle reaching both a stop and a Target or +2R: the stop first. A stop
level gapped through: filled at the candle's open. Fees: taker 0.045 % of
the notional at each fill. Funding: not counted. « Open » cases are marked
at the last close of 2026-10-01. The breakouts roughly pass the scan's
Daily filters (close above the 20-day high, 24 h +8 to +30 %, 7 days +15
to +60 %, stop within 10 %); the open-interest and breakout-volume filters
are not replayed.

## 4 · Illustrations — net R of the whole position, fees included

| breakout | entry · 1R | Target candidates (R from entry) | today's rule | next observed level, sell ½ / ⅓ | first major level ≥ 2R, sell ½ / ⅓ |
|---|---|---|---|---|---|
| ETH 2026-08-21 | 2 518.3 · 192.4 (7.6 %) | next: 2 621.4 weekly swing low (+0.5); Fibonacci stale (all under the entry) | −0.34 (14-day limit) | −0.34 / −0.34 (not reached) | not reached |
| TAO 2026-08-27 | 254.26 · 21.04 (8.3 %) | next: 281.0 weekly swing high (+1.3); major: 302.49 (+2.3); Fibonacci 1.618: 316.4 (+3.0) | −1.01 (initial stop) | −1.01 / −1.01 | −1.01 / −1.01 |
| LINK 2026-09-06 | 13.252 · 1.201 (9.1 %) | next: 13.363 weekly swing low (+0.1); Fibonacci: none | −1.01 | **−0.46 / −0.65** | — |
| VVV 2025-12-29 (a large winner later) | 1.627 · 0.1466 (9.0 %) | next: 1.6504 previous month high (+0.2); major: 2.6319 (+6.9) | **+2.18** (trailing) | **+1.17 / +1.51** — a near Target cuts the winner | +2.18 / +2.18 (not reached) |
| HYPE 2026-04-13 | 44.339 · 3.555 (8.0 %) | next: 45.844 weekly swing high (+0.4); major: 59.472 all-time high (+4.3) | −1.01 | −1.01 / −1.01 | −1.01 / −1.01 |
| xyz:AMD 2026-04-23 (discovery: only its own high above) | 328.83 · 30.46 (9.3 %) | next: 330.94, the breakout day's high (+0.1); Fibonacci 1.618: 340.3 (+0.4), 2.618: 383.4 (+1.8) | **+2.58** (trailing) | **+1.32 / +1.74** — cuts the winner | — |
| ZEC 2026-09-17 (discovery, open) | 1 466.4 · 140.1 (9.6 %) | next: 1 508.0, its own high (+0.3); Fibonacci 1.618: 1 866.5 (+2.9) | −0.66 open | −0.19 / −0.35 | Fibonacci 1.618 not reached |
| HYPE 2026-09-18 (discovery) | 92.611 · 7.537 (8.1 %) | next: 93.17, its own high (+0.1); Fibonacci: none | −1.01 | **−0.47 / −0.65** | — |
| xyz:AMD 2026-09-21 (discovery, open) | 620.37 · 57.62 (9.3 %) | next: 620.49, its own high (+0.0); Fibonacci stale (2.618 at +1.5) | −0.18 open | −0.09 / −0.12 | — |
| PENGU 2026-01-04 | 0.0126 · 0.001224 (9.7 %) | next: 0.013188 previous week high (+0.5); major: 0.017608 (+4.1); Fibonacci stale | −1.01 | −0.27 / −0.52 | −1.01 / −1.01 |
| TAO 2026-01-06 | 294.02 · 28.58 (9.7 %) | next: 301.55 weekly swing low (+0.3); major: 365.0 (+2.5); Fibonacci stale | −1.01 | −0.38 / −0.59 | −1.01 / −1.01 |

Fees cost 0.01–0.02 R per case (one entry, one to three exits).

**What the cases show.**

- **A near Target is an early partial profit-take**: it softens the losers
  (LINK, HYPE in September, PENGU, TAO in January) and **cuts the two
  winners** (VVV +2.18 → +1.17 R, xyz:AMD +2.58 → +1.32 R at half). It
  changes the strategy's profile, not just its display.
- **A Target at or beyond +2R changed nothing here**: none was reached
  within 14 days. Where it would be reached, it caps part of a run the
  trailing stop would otherwise follow.
- **The three-point Fibonacci rarely serves**: missing or stale on seven
  of the eleven, under +2R on two (VVV, xyz:AMD in April), at or beyond
  +2R on two (ZEC, TAO in August), reached on neither.
- **The 14-day limit and the initial stop dominate** these outcomes, far
  more than the choice of a Target.

## 5 · Recommended rule, alternatives, decisions

**Recommended, if a Target is wanted:**

- **Target = the first major observed level at or beyond +2R** (weekly
  swing high, previous month high, Hyperliquid all-time high), unbroken
  since it formed; levels nearer stay displayed, never a Target.
- **Price discovery: the three-point Fibonacci 1.618** only when A, B, C
  are confirmed and the Target lies at or beyond +2R; otherwise **no
  Target** (the 20-day range extension stays a displayed projection).
- **Sell one third at the Target**; the rest follows today's trailing
  stop, which by construction has already started at +2R; the initial
  stop and the 14-day limit unchanged.
- **No Target** when none qualifies: today's rule for the whole position.

This keeps the trailing stop's run on two thirds and never sells before
+2R; on these cases it would have changed no outcome — which is also what
the data say about its value so far.

**Alternatives worth deciding against:**

- the next observed level as Target (an early scale-out: fewer full
  losses, smaller winners);
- one half instead of one third;
- after the Target sale, the remainder's stop raised to the entry;
- no Target at all (today's rule), with the levels displayed only.

**What implementing it would change.** Rules v3; the reference follow
and the R accounting of a split position (two exits, their fees, one net
R); the plan's text, card and Journal; a new version so earlier plans keep
their rules.

**The decisions that are Vincent's, and only these:**

1. A Target that sells — yes or no.
2. If yes, D1: the first major level at or beyond +2R, or the next
   observed level.
3. D2: in price discovery, the three-point Fibonacci 1.618 (else no
   Target), or no Target in discovery.
4. D3: one third or one half.
5. D4: the trailing unchanged from +2R, or the remainder's stop raised
   to the entry after the Target sale.
