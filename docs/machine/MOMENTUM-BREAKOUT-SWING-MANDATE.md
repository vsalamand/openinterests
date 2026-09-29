# Momentum breakout · swing — the specialist's mandate

*Vincent's brief of 2026-09-29, reviewed once by Fable, corrected after
Astra's reviews and Vincent's consolidated decisions of the same day (no
partial take-profit; trailing stop on the whole position from +2 R; no
reward-to-risk filter and no forecast ratio; mandatory market cap; score
0–100 and reference capital proposed for validation). This is the
builder's mandate for one deterministic screener specialist on Hyperliquid
perpetuals. **One explicit ratification by Vincent is the condition of
merging the pull request that adds it.** It places no real order,
activates nothing automatically, and authorises no testnet or mainnet
operation. Every user-facing text is in English.*

## 0 · What it is, and what it is not

**The job.** Every scan, read the Hyperliquid perpetuals that pass the
brief's criteria, rank them by a documented score, issue at most six
plans, wait for the human decision, and follow every issued plan to its
reference outcome, with no real order.

**Not a research machine.** No backtest, no historical replay, no proof
of edge is asked or produced. The frozen V5.2 protocol tested trend and
momentum families on Hyperliquid net of friction and returned K1: none
carried a positive net return with a Sharpe above 0.3. That verdict is
closed and is not reopened here; it is the one economic fact known about
this family, and it is negative. No edge is presumed. The specialist's
record is kept in two readings never summed: plans issued (reference
outcome) and trades executed after decision.

**Venues and sources.** Hyperliquid is the trading venue and the first
data source when its data fits. CoinGecko, Binance and other sources may
supply named, timestamped observations for what Hyperliquid does not
publish. Every observation carries its source, the asset identity it was
read for, its read instant and the freshness admitted. A venue's figure is
that venue's: Binance open interest is Binance's, never Hyperliquid's.

## 1 · Criteria — Vincent's, unchanged

All criteria are mandatory. A candidate is an instrument that passes every
one at the scan; the score (§4) ranks candidates and never compensates a
failed criterion.

| criterion | rule | source · asset identity | available at | freshness admitted | when missing or out of range |
|---|---|---|---|---|---|
| universe | perpetual listed on Hyperliquid, 24 h notional volume > $5 M | Hyperliquid asset context `dayNtlVlm`, by perpetual name | read instant | ≤ 4 h | excluded: `out of universe` |
| market cap | > $50 M | CoinGecko, through a maintained mapping perpetual → CoinGecko id, revised at every listing | daily read | ≤ 24 h | **excluded individually, reason visible**: `market cap not found` or `identity ambiguous` |
| breakout | daily close above the highest high of the previous 20 daily candles, with the day's volume ≥ 1.8 × the 20-day average volume | Hyperliquid daily candles, closed | served after 00:00 UTC | the day's candle | `no breakout` / `volume below 1.8×` |
| 24 h change | between +8 % and +30 % | Hyperliquid daily candles | idem | idem | `24 h change out of band` |
| 7-day change | between +15 % and +60 % | idem | idem | idem | `7-day change out of band` |
| trend | daily close above EMA 50 | idem | idem | idem | `below EMA 50` |
| RSI 14 | between 55 and 75 | idem | idem | idem | `RSI out of band` |
| ADX 14 | above 22 | idem | idem | idem | `ADX too low` |
| relative strength | outperformance against BTC **or** ETH over 24 h **and** over 7 days | idem, BTC and ETH candles | idem | idem | `no outperformance` |
| open interest | Hyperliquid open interest rising over 3 days | Hyperliquid asset context `openInterest`, captured by the product every 4 h into a rolling 30-day file | read instant | ≤ 4 h; three days of capture required | `open interest unknown` until three days exist; `open interest not rising` |
| funding | current hourly rate strictly below +0.005 % | Hyperliquid asset context `funding` (the current rate, not the realised payment) | read instant | ≤ 1 h | +0.005 % ≤ rate < +0.015 %: `funding above threshold`; ≥ +0.015 %: `funding extreme`; unreadable: `funding unknown` |

**Open interest capture starts during construction**, so three days exist
before the first session. No transitional use of another venue's open
interest: if an external open-interest source is ever retained, its
identity, universe and duration of use belong to an explicit version of
the specialist, ratified as such.

## 2 · Scans, decision instant, entry

- **Scans**: at least every four hours (00:00, 04:00, 08:00, 12:00, 16:00,
  20:00 UTC) **plus one at the US equity open** (09:30 New York time,
  converted each day). Every scan is complete: universe, sources, criteria,
  score, plans.
- **Decision instant** = the scan's read instant, recorded as read, never
  backdated to 00:00. The daily candle must be served closed. A breakout
  read late by a later scan is still that day's breakout; one plan per
  instrument per breakout day.
- **Entry**: the confirmed entry is preferred — the first scan after the
  breakout close, at the price then read; a **retest** of the breakout
  level within **48 hours** of the breakout close, confirmed by a 4-hour
  close back above it, is possible when the confirmed entry was not taken.
  The plan names which of the two it uses.
- The card lives 15 minutes with the existing two-press flow.

## 3 · The plan — Vincent's consolidated decisions

- **Initial stop**: below the low of the breakout candle, at most 10 % from
  the entry. **Never loosened.**
- **No partial take-profit, no partial sale.**
- **Trailing stop on 100 % of the position, activated at +2 R** measured
  from the effective entry and the initial stop. Once activated, the stop
  only rises. The trailing method is an implementation proposal for
  Vincent's validation (§5), not ratified here.
- **Thesis invalidation before activation**: a daily close back below the
  breakout level → exit at the next open.
- **Time limit**: the position is closed 14 days after entry, at the next
  open, if still open.
- **Priority, written on the card**: stop (initial or trailing), then
  invalidation at the daily close, then the trailing update at the daily
  close, then the time limit. Within one hourly candle, the stop wins over
  everything, as in the engine today.
- **No reward-to-risk filter and no forecast ratio.** The card shows the
  **initial risk** (stop distance in % and in reference dollars), the
  **+2 R activation level** in price, and nothing about expected gain.
  After the plan closes, the record shows the **final reference R**.

Every issued plan is followed to its reference outcome, approved or not.
Any cap on simultaneously executed positions belongs to the capital
contract, not to this specialist.

## 4 · The score 0–100 — deterministic, documented, proposed for validation

Computed only for instruments that pass every criterion; it ranks, it
never rescues. Weights are an implementation choice **to be validated by
Vincent before the first plans**; the proposal:

| factor (from the brief) | sub-score 0–100 | weight |
|---|---|---|
| 7-day change, position inside its band +15 % → +60 % | linear from 0 at +15 % to 100 at +60 % | 20 |
| 24 h change, position inside +8 % → +30 % | linear | 10 |
| breakout volume ratio | 0 at 1.8×, 100 at 3.0× and above | 20 |
| relative strength, 7-day outperformance against the stronger of BTC and ETH | 0 at 0 pt, 100 at +20 pt and above | 15 |
| ADX 14 | 0 at 22, 100 at 40 and above | 10 |
| RSI 14, distance from 75 | 100 at 55, 0 at 75 | 5 |
| open interest, 3-day change | 0 at 0 %, 100 at +20 % and above | 10 |
| funding, distance below +0.005 % | 100 at ≤ 0, 0 at +0.005 % | 10 |

Total 100. Ties broken by 24 h notional volume. The score, its factors
and their values are shown on the specialist's page for every candidate;
the card shows the rank and the score.

## 5 · Proposed for Vincent's validation before the first plans

1. **The trailing method**, once +2 R is reached: the stop is placed under
   the lowest low of the last three closed daily candles, updated at each
   daily close, never lowered; on activation day it is at least the entry
   price. Alternatives Vincent may prefer: a multiple of ATR(14) daily, or
   the previous daily low.
2. **Reference capital input**: the admin enters a reference capital
   (proposal: $1 000) and a risk per plan in percent (proposal: 1 %, i.e.
   $10 = 1 R, the pilot's current unit). Every card shows the risk in
   reference dollars; the reference capital is a setting of the account,
   visible once, never on a card as "your money".
3. **The score weights** of §4.
4. **The retest confirmation** (a 4-hour close back above the breakout
   level) and the reading of "US equity open" (09:30 New York).

## 6 · What is built, on existing bricks

| item | reuse | new |
|---|---|---|
| open interest capture | `scripts/archive_hl.py snapshot` (already reads meta, asset contexts, funding) | 4-hour cron, rolling 30-day file, 100–150 lines |
| CoinGecko connector and identity map | — | 150–250 lines, the map as a versioned file |
| daily indicators (EMA 50, RSI 14, ADX 14, changes, relative strength) | daily candles served and archived | 150–250 lines, pure functions |
| family `momentum-breakout`, eleven criteria, score, ranking | family contract, availability at T, named silences | 500–700 lines |
| engine: trailing exit with activation threshold, time limit | outcome engine | 250–350 lines; the family contract's "no recomputed exit" rule is revised for this engine-computed exit, documented |
| multi-instrument reader and pilot, every plan followed | pilot, approval service, cards, journal, dashboard | 600–900 lines |
| scan line and candidates on the dashboard | dashboard pages | 150–250 lines |
| tests and fixtures | conformance test, demo isolation | 600–800 lines |

**Budget.** 2 500 – 3 500 lines; 8 – 14 builder days at the observed pace
then 1.5–2× slip; **stop line day 16**. May cut: the dashboard to one
block, the US-open scan to a later delivery. May never cut: availability at
T, named exclusions per criterion, the never-loosened stop, following
every issued plan, the demo isolation. External costs: CoinGecko demo key
$0 (a dependency of the wiring, provisioned outside any pull request,
like the admin key), Binance public $0, no model call. VPS load: about 234
daily candle reads once a day and one asset-context snapshot every four
hours.

## 7 · Proofs the builder owes — no performance verdict

- **Deterministic cases derived from the rules**, expected answers written
  before the code: one synthetic instrument passing all eleven criteria;
  one scan with zero candidates; one case per criterion failing alone, with
  its named exclusion; the three funding bands; market cap not found and
  identity ambiguous; open interest with fewer than three days of capture;
  a breakout read by a later scan; a retest inside and outside 48 hours.
- **The engine**: on hand-derived fixtures, the initial stop, the
  invalidation at the daily close, the +2 R activation, the trailing stop
  that only rises, the time limit, and the priority written on the card.
- **Availability at T**: a row published after the read instant is absent
  from the decision; the decision instant equals the read instant.
- **Ranking**: seven candidates give six plans in score order, every plan
  followed to its reference outcome.
- **A real scan** on the VPS at the first control after deployment,
  producing the scan line with, per instrument, source, read instant and
  reason. **It may legitimately return zero candidates**; that is a
  delivered result, not a failure.
- No line in the product journal from the demonstration; MVP 1 and MVP 2
  suites green.

## 8 · Exclusions

Real orders; automatic activation; testnet or mainnet operation; backtest,
historical replay, price-only illustration, proof of edge; parameter
search; reopening K1; the short side; buying the Hyperliquid S3 archive;
transitional use of another venue's open interest; any rule not written
in the brief or in Vincent's decisions.

## 9 · Start, autonomy, checkpoint

**Start**: this mandate merged after Vincent's ratification; his
validation of §5 before the first plans (construction may start before
it: §5 items are settings and one exit method, not architecture);
`docs/PILOTAGE.md` pointing here; the builder model switched by Vincent.

**Autonomy**: the builder delivers under `docs/LIVRAISON.md`; comes back
only for a change of scope, risk, authority or source of truth; the
`deploy/` pull request for the capture cron; the deployment; the
CoinGecko key; §5.

**Checkpoint**: after the integrated delivery and three days of capture,
one session on the real screens at the next scan, judged on three
readings by Vincent: why each candidate is there or absent, the card and
its priority read in ten seconds, each criterion with its source found
under the hood. Then his admission judgement. No activation.
