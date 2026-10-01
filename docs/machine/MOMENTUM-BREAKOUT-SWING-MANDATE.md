# Momentum Breakout Swing — the specialist's mandate

*Vincent's brief and consolidated decisions of 2026-09-29, drafted by Fable,
corrected in one pass by Opus to match those decisions. This is the
builder's mandate for one deterministic specialist on Hyperliquid
perpetuals. **One explicit ratification by Vincent is the condition of
merging the pull request that adds it**, and of any code. It places no real
order, activates nothing automatically, and authorises no testnet or
mainnet operation. Every user-facing text is in English.*

> **Rules v2 — in force since 2026-09-30 (Vincent).** The market-cap
> criterion is removed for every underlying: an absent, ambiguous or stale
> market cap no longer excludes a contract, and it is not in the score.
> The universe is every tradable perpetual on **every Hyperliquid market**
> (Hyperliquid's own and the markets deployed by third parties), each
> identified by its market and its contract as Hyperliquid names them. No
> market-cap source, CoinGecko included, is read by a scan. Every other
> criterion is unchanged, notably the 24 h volume strictly above $5 M on the
> Hyperliquid contract. Each scan and each plan records the rules version
> that produced it; scans recorded before are v1.

## 0 · What it is, and what it is not

**The job.** At every scan, read the tradable Hyperliquid perpetuals,
keep the instruments that pass every filter of §1, rank them by the score
of §4, issue **zero to six plans**, let the user decide each one, and follow
every issued plan to its reference outcome. Target holding time: 3 to 14
days. The user always decides; there is no real order and no automatic
activation.

**The first case of a new approach.** A screener provides, for every
instrument, identified and dated data; a **strategy is a versioned set of
rules** that filters those instruments, ranks them and defines entry, stop,
exit and risk management. Momentum Breakout Swing is the first strategy
delivered end to end on that approach. Reproducing it for other strategies
comes later: **no generic strategy builder is built now**.

**Not a research machine.** No backtest, no replay, no demonstration of
edge is asked or produced. No edge is presumed: the frozen V5.2 protocol
already returned K1 on Hyperliquid trend and momentum families, and that
verdict is not reopened here. The specialist's record keeps two readings,
never summed: plans issued (reference outcome) and trades executed after
the user's decision.

**Data and sources.** Hyperliquid only for the rules (v2): every datum a
rule reads comes from Hyperliquid and shows the **contract identity** it
was read for (market and contract), its **source**, its **read instant**
and the **freshness** admitted. A source that serves no rule is not read. A venue's figure is that venue's: a Binance measure is never
called "Hyperliquid open interest".

## 1 · Filters — all mandatory, Vincent's rules

A candidate is an instrument that passes every filter at the scan. Every
exclusion carries its visible reason. **A scan with zero candidates is a
valid result.**

| filter | rule | source · availability | when missing or failed |
|---|---|---|---|
| universe | tradable perpetual on **any Hyperliquid market** (v2) | `perpDexs` and each market's asset contexts, at the scan; identity = market + contract (`BTC`, `xyz:TSLA`) | a delisted contract is not listed; an unreadable market is named on the scan and its contracts are not judged |
| liquidity | 24 h notional volume **strictly above $5 M** | Hyperliquid asset context `dayNtlVlm`, Hyperliquid's own notional volume over its rolling 24 hours, read in the scan (§3bis) | `24 h volume ≤ $5 M` |
| 24 h change | daily close-to-close change **from +8 % to +30 %** | Hyperliquid daily candles, closed | `24 h change out of band` |
| 7-day change | daily close-to-close change over seven days **from +15 % to +60 %** | idem | `7-day change out of band` |
| breakout | daily close **strictly above the highest high of the 20 previous daily candles** | idem | `no breakout` |
| breakout volume | **quote volume** of the breakout candle **≥ 1.8 ×** the simple average of the 20 previous candles' quote volume | exact bounds of each UTC day's quote volume from Hyperliquid intraday candles: 1-minute for the breakout day, 15-minute for the 20 previous days (§3bis); never base volume × close | `volume below 1.8×`; bounds straddling 1.8× or a day's candles incomplete: `quote volume undetermined` |
| breakout cleanliness | body **≥ 60 %** of the candle's total range **and** upper wick **≤ 30 %** of it | the breakout candle | `breakout not clean` |
| trend | daily close **above the Daily 50 EMA** | Hyperliquid daily candles | `below the 50 EMA` |
| RSI | Daily RSI 14 **between 55 and 75** | idem | `RSI out of band` |
| ADX | Daily ADX 14 **above 22** | idem | `ADX ≤ 22` |
| relative strength | outperforms **the same asset, BTC or ETH, over 24 h and over seven days**; BTC is compared with ETH only, ETH with BTC only | idem, with the BTC and ETH daily candles | `no outperformance` |
| open interest | **Hyperliquid** open interest of the day **above that of D−3** | Hyperliquid asset context `openInterest`, in contracts: the scan's own read at instant t against the product's capture closest to t − 72 h, within ±10 minutes (§3bis) | `open interest not rising`; no capture in that window: `Hyperliquid open-interest history missing` |
| funding | Hyperliquid hourly funding **strictly below +0.01 %** | Hyperliquid asset context `funding`, at the scan | from +0.01 % to below +0.015 %: `funding above threshold`; **+0.015 % and above**: `funding extreme`; unreadable: `funding unknown` |

**Open-interest capture starts during construction**, at least 72 hours
before the first real scan, so the history the filter needs exists. If the required
Hyperliquid history is missing for an instrument, that instrument is
excluded with its reason. **No transitional substitute from Binance open
interest.**

## 2 · Scans, entry, expiry

- **Scans, automatic, only at three openings** (Vincent, 2026-09-29):
  **Asia at 09:00 Tokyo time, Monday to Friday**; **London at 08:00 London
  time, Monday to Friday**; **the United States at 09:30 New York time,
  every day**, Saturday, Sunday and US holidays included. Local time zones
  and their daylight-saving changes apply. There is no other automatic
  scan. Every scan is complete: universe, sources, filters, score, plans.
  The follow of active plans continues between scans.
- **A scan with no candidate** sends **no automatic Telegram message**. The
  admin page shows the scan's time, "zero candidates" and the reasons for
  exclusion. In this first delivery, **`/scan` shows the latest dated
  result**; it does not start a new scan.
- **Decision instant** = the scan's read instant, recorded as read, never
  backdated. The daily candle must be served closed: the Asia scan, at
  09:00 Tokyo time, falls on the 00:00 UTC daily close and reads that
  candle once Hyperliquid serves it closed. Only data available
  at that instant enter the decision.
- **Signal**: the initial Daily breakout is the signal; no second Daily
  breakout is required.
- **Entry**: the **confirmed entry after the breakout** is preferred. A
  **retest** remains possible **within 48 hours of the signal**: the price
  touches the breakout level, then **a 4-hour candle closes strictly above
  it**, which confirms the retest. The plan names which of the two it uses.
- **At the effective entry**, the stop, the risk, the size and the +2 R
  price are **recomputed**; the plan is rejected if the logical stop lies
  more than 10 % away. An entry higher than planned imposes the same full
  recomputation.
- **Expiry**: the signal expires **48 hours** after the breakout; no plan
  is acted on after it.
- **No repeat**: an instrument is **not proposed again while a plan on it
  is active, nor during the 14 days following a stop**.

## 3 · The plan and its reference follow — Vincent's decisions

- **Initial stop**: below the low of the Daily breakout candle. If its
  distance from the effective entry **exceeds 10 %, the plan is rejected**
  (`stop beyond 10 %`). The stop is **never moved closer artificially**.
- **No TP1, no partial sale, no fixed TP2.**
- **Trailing stop from +2 R.** When the price reaches +2 R, measured from
  the effective entry and the initial stop, a trailing stop is activated on
  **the whole position**. Its level is the **more protective** of the
  **4-hour 10 EMA** and the **lowest low of the last three 4-hour candles**.
  It is updated as 4-hour candles close and **never goes down**. +2 R is an
  activation threshold, **not a profit-taking**.
- **Reference exit**: at the stop (initial or trailing), or **at the latest
  14 days** after entry. No other exit rule is decided.
- **Order of events**, shown on the plan: the stop wins; then the 14-day
  limit. Within one candle, the stop wins over everything.
- **Reference follow conventions** (Vincent, 2026-09-29), recorded with
  every outcome: the **Hyperliquid mark price** triggers the stop and the
  +2 R threshold; the trailing stop uses the **closed 4-hour candles** of
  the rule above; if the stop is crossed between two observations, the
  outcome takes **the first observable price**, even when less favourable;
  if a needed price is missing, the outcome stays **incomplete**. A
  reference outcome never promises a real execution price.
- **No reward-to-risk filter and no forecast ratio**: without a fixed sale
  target they cannot be computed for the whole plan. Every plan shows the
  stop **as a price**; the **risk at the stop as a percentage of the
  reference capital**, which is 1 R given the position size, **with its
  amount in reference dollars** (for example "Risk at stop: 0.75 % of
  reference capital; 1 R = $75"), then the size; the **price of +2 R**;
  and, once closed, the **final reference R**. The distance from the entry
  to the stop, in price or percent, is **never displayed**: it is used
  only inside the computation (the size, the +2 R price) and by the filter
  that rejects a plan beyond 10 % (Vincent, 2026-09-29).
- **Recommended maximum risk: 0.75 % of the reference capital per plan**.
  The **reference capital** is an amount in dollars **entered in the admin,
  with no default**, and **frozen on each plan**. The size is **rounded
  down** so that the risk computed at the stop never exceeds 0.75 % of that
  capital. **Without an amount, no priced plan is issued**, and the reason
  is visible.

**Conventions as built** (2026-09-29, `plans.py`): the confirmed entry is
the Hyperliquid mark read again when the fiche is written (the follow
counts the entry as its first observation, and a scan lasts about a
minute); "below the
low" is one step of Hyperliquid's price grid below it (five significant
figures, at most 6 − size decimals); the size is rounded down to the
asset's size decimals; the fiche's `risk_ref_usd` is the exact risk at the
stop, never above 0.75 % of the reference capital. Plans are issued only
when the scan is switched on (`OI_MOMENTUM_ISSUE_PLANS=1`), which waits for
the reference follow to run.

**Reference fees** (Vincent, 2026-09-30). The reference plan is entered
and exited once each at the TAKER rate, never a maker rate and never an
account's personal discounts. The first market keeps the convention of
0.045 %. A deployed contract whose fees differ gets the rate of
Hyperliquid's official formula (docs, trading/fees) from its public
`deployerFeeScale` and `growthMode`: × (scale + 1) below a scale of 1, else
× (2 × scale); × 0.1 in growth mode. The rate is frozen on the plan
(`reference_fee`). The official formula also depends on whether the
market's collateral is an « aligned quote token », which Hyperliquid's
public API does not publish (`alignedQuoteTokenInfo` answers 422, `spotMeta`
carries no flag): a deployed contract's reference fee is therefore not
confirmed and its R is shown **provisional**, never « final net ». The
fees really paid on an executed trade are another measure, read from its
fills. Example on 2026-09-30: `xyz:TSLA`, scale 1.0 in growth mode, taker
0.045 % × 2 × 0.1 = 0.009 %.

Every issued plan is followed to its reference outcome, approved or not.

**Results, in two separate records** (Vincent, 2026-09-29): **all plans
proposed**, and **the trades taken after Vincent's decision**. Each shows
its **final R net of fees and of the funding observed**, under visible
calculation conventions. When a needed component is missing, the result is
shown as **provisional** and never called "final net R". Each record
shows how many of its outcomes are **incomplete** (§3bis).

## 3bis · Data and follow contract — measures, instants, freshness

This section fixes how the rules above are measured. It changes no
threshold, score, scan time or exit rule. Measurements quoted were made on
Hyperliquid's public API on 2026-09-29.

**Quote volume of a day.** A day's quote volume is the sum of price ×
size of its trades, over the UTC day of the Daily candle. Hyperliquid
serves no quote volume per candle: its candles carry `v` in base units.
Base volume × close is only an estimate: on the UTC day of 2026-09-28,
across eleven perpetuals from BTC to the $5 M liquidity floor, it differed
from the 1-minute reconstruction by −3.5 % to +6.7 %. On a breakout day,
whose close lies far above the day's average traded price, it overstates
the very candle the filter tests. It is not used. Every trade inside a
candle traded between that candle's low and high, so over a day's candles
**Σ v × low ≤ quote volume ≤ Σ v × high**, an exact bound. The breakout
day is bounded from its 1 440 one-minute candles, which Hyperliquid serves
about 3.5 days back, so they always cover the breakout day at a scan. Each
of the 20 previous days is bounded from its 96 fifteen-minute candles,
served about 52 days back. Measured bound widths: 0.09–0.89 % of the day's
volume at one minute, 0.42–2.2 % at fifteen minutes. **A day counts only
if its intraday base volumes add up to its Daily candle's base volume**:
this proves no candle is missing, and it held exactly on 2026-09-28,
including for the three thinnest perpetuals. The ratio's lower bound is
the breakout day's lower bound over the average of the previous days'
upper bounds, and its upper bound the reverse. The filter passes when the
lower bound is ≥ 1.8. It fails with `volume below 1.8×` when the upper
bound is below 1.8. Otherwise, or when a day is incomplete, the instrument
is excluded with `quote volume undetermined`. The score's relative volume
is **an estimate, labelled as such**: the midpoint of the ratio's exact
bounds, which are shown beside it. The 24 h
liquidity filter uses Hyperliquid's own `dayNtlVlm`, its notional volume
over its rolling 24 hours at the read instant, as served. That window is
Hyperliquid's and is not documented; a 1-minute reconstruction differs
from it by 0.25–0.54 %. It is labelled "Hyperliquid 24 h notional volume".

**Open interest at consistent instants.** The value is `openInterest` as
Hyperliquid serves it, in contracts, not dollars, so a price move alone
does not raise it. Every 5 minutes on the UTC grid (:00, :05, …) the
product captures the asset contexts of every perpetual (`openInterest`,
`markPx`, `oraclePx`, `funding`, `dayNtlVlm`) with their read instant. OI
of the day is the value in the scan's own read, at instant t. OI of D−3 is
the captured value whose read instant is closest to **t − 72 hours**,
admitted only **within ±10 minutes** of it; otherwise the instrument is
excluded with `Hyperliquid open-interest history missing`. The rise, for
the filter and the score, is OI(t) ÷ OI(t − 72 h) − 1.

**Where each value comes from — served or collected** (verified
2026-10-01, `docs/machine/MOMENTUM-KEY-LEVELS-FRAMING.md` §1). Served by
Hyperliquid on demand, no prior collection: every Daily value the filters
read — the 24-hour and the **7-day change (close-to-close over seven Daily
candles of `candleSnapshot 1d`, 300-day window)**, the 20-day high, the
EMA 50, the RSI, the ADX, the comparators' changes — the breakout volume
(1-minute and 15-minute candles), funding (`fundingHistory`) and the
scan's own asset-context read. Needs the product's prior collection: the
open interest at t − 72 h (the filter) and at t − 24 h (the list's ΔOI
24h, display only), since Hyperliquid serves no open-interest history; a
missing capture gives the named exclusion, or « n/a » on the list.

**Identity and markets** (rules v2, Vincent 2026-09-30). A contract is
identified by its Hyperliquid market — `first` for Hyperliquid's own, else
the deployer's name from `perpDexs` (`xyz`, `para`, …) — and its contract
as Hyperliquid names it (`BTC`, `xyz:TSLA`). On 2026-09-30, 329 contracts
are active across five markets (first 178, xyz 109, para 29, io 8, mkts
5); six other markets list only delisted contracts. A market deployed by a
third party is not selected by Hyperliquid: being listed is no guarantee
of quality, and no quality filter is added without Vincent. TradingView
lists only the first market's perpetuals: a deployer's contract has no
chart, and its page says so. No market cap is read (the criterion and its
CoinGecko source, identity map and key were removed in v2).

**Deployed markets — known differences, reported to Vincent, no filter
added** (Hyperliquid documentation and `perpDexs`, read 2026-09-30):
the deployer sets the market's oracle prices and leverage limits, and may
settle a contract with `haltTrading` (orders cancelled, positions settled at
the mark); each contract has a streaming open-interest cap and its own
funding multiplier; the deployer may add a fee share of 0–300 % on top of
Hyperliquid's fees. Consequences for this specialist: fees are corrected by the
reference-fee rule of §3 (Vincent, 2026-09-30); a settled or silent market makes an active plan's outcome incomplete by the §3bis rule,
never invented.

**Freshness of mandatory data**, judged at the decision instant t. Data
too old or absent gives the named exclusion, never a default:

| data | admitted | too old or absent |
|---|---|---|
| universe, `dayNtlVlm`, `funding`, `openInterest` | one read of the asset contexts, at most 60 s before t | re-read once; still unreadable: the filter's reason (`funding unknown`, …) or, for the universe, a failed scan named as such |
| Daily candles | the candle closing at the latest 00:00 UTC before t, served closed, history contiguous; the Asia scan waits for it up to 15 minutes after 00:00 UTC | `daily candle not served`; fewer than 50 closed Daily candles: `daily history too short` (no 50 EMA); BTC or ETH candle missing: `comparator candle not served` |
| intraday candles for quote volume | read in the scan, complete as above | `quote volume undetermined` |
| open interest at D−3 | a capture within ±10 minutes of t − 72 h | `Hyperliquid open-interest history missing` |
| 4-hour candles (retest, trailing) | the candle closing at the latest 4-hour boundary, served closed | the evaluation waits; when the candle is served, the follow is replayed in chronological order from the recorded observations; nothing is skipped |

A retest's touch is a closed 4-hour candle whose low is at or below the
breakout level; its confirmation, a later 4-hour close strictly above it.

**The follow between scans.** While a plan is active, from its issue to
its outcome, the follow subscribes to Hyperliquid's documented WebSocket
feed `activeAssetCtx` for its instrument, records each mark and oracle
price with its receipt instant, and pings the connection every 5 seconds.
Measured on 2026-09-29: the feed pushes one message per second per
instrument even when the price does not move (69 messages in 70 seconds for
BTC, and for GAS, a thin perpetual whose mark changed twice), and
Hyperliquid publishes a new mark about every 3 seconds. Every published mark
is therefore seen, and a silence is a measured fact, not a quiet market.
The feed costs no REST weight: the whole REST quota, 1 200 per minute per
IP address, stays with the scans and the 5-minute capture. One connection
carries every active plan, within the limits of 10 connections and 1 000
subscriptions per IP address. Every outcome records its number of messages,
its median and maximum interval, and its interruptions.

- An interval of **up to 10 seconds** between two messages for the
  instrument is normal. A level found crossed at a message is taken at its
  mark: the decided "first observable price".
- An interval **longer than 10 seconds**, or a dropped connection, is an
  interruption, from a (last message) to b (first message after). The
  stop active at a can only have risen during it, so a mark at b below that stop proves the exit: it is taken
  at b's mark, the first observable price. Whether the initial or the
  trailing stop ended the trade, and when, is unknown and said. In every
  other case a level may have been crossed unseen, and the order of events
  is unknown. The reference outcome becomes **incomplete from a**, with
  the reason "interruption a → b, order of events unknown". The follow
  keeps observing and showing the path, but that outcome never becomes
  final. No mark-price history is reconstructed from trade candles.
- **Funding**, paid hourly, is valued as Hyperliquid does: size × oracle
  price × hourly rate, a long paying a positive rate. The rate is read from
  `fundingHistory`, which Hyperliquid serves historically, so a late read
  recovers it. The oracle price is the follow's message nearest the funding
  instant, admitted within ±10 seconds. A missing rate or oracle price
  leaves that hour missing: the result stays **provisional**, with the
  missing hours listed, and is never estimated.

These rules apply identically to the reference outcome and to a taken
trade's follow from its declared execution.

**Product trade-off — decided by Vincent (2026-09-29) for the first
version.** When an interruption of the follow exceeds 10 seconds and the
data cannot tell whether the mark crossed the stop or +2 R, the reference
outcome stays **incomplete**; no final R is invented. The number of plans
whose outcome is incomplete is displayed with the records (§3, §7). The
WebSocket follow and the retention windows below are retained. No purchase
and no second VPS is implied.

**Retention** (bounded, Vincent 2026-09-29). Market series and follow
summaries roll; only the compact plan fiches the Journal needs are kept.

- Rolling: the 5-minute asset-context captures, 7 days (the D−3
  comparison needs 72 hours); the candle reads, which Hyperliquid serves
  again, while a scan or a follow needs them; the per-second follow stream
  of a plan, until 7 days after its outcome; the per-minute follow summary
  (lowest and highest mark, message count, longest silence), until 30 days
  after the outcome; each scan's per-instrument results and exclusions,
  30 days.
- Kept: one **compact fiche per issued plan**: its decision values (the
  plan JSON of §5), its follow events (a level crossed, +2 R activation,
  each trailing update, each interruption with its a and b marks), its
  declared execution and its outcome.

## 4 · The score — six factors, Vincent's weights

The score ranks **only the candidates that passed every filter**; it never
compensates a failed filter. The six factors and their weights are fixed:

| factor | weight |
|---|---|
| relative volume strength | **25** |
| breakout cleanliness | **20** |
| outperformance against BTC / ETH | **20** |
| ADX | **15** |
| open-interest rise | **10** |
| funding | **10** |

Total 100. No other factor is added and these weights do not change.
**Scales** (Vincent, 2026-09-29), linear and bounded:

| factor | points |
|---|---|
| relative volume | 1.8× → 0, 3.0× and above → 25, on the labelled estimate of §3bis |
| cleanliness | 10 for the body (60 % of the range → 0, 100 % → 10) + 10 for the upper wick (30 % → 0, 0 % → 10) |
| outperformance | 10 for the 24 h gap (0 point → 0, +10 points → 10) + 10 for the seven-day gap (0 → 0, +20 points → 10), against the comparator |
| ADX | 22 → 0, 40 and above → 15 |
| open-interest rise | D−3 to D: 0 % → 0, +20 % and above → 10 |
| funding | hourly +0.01 % → 0, 0 % or below → 10 |

When BTC and ETH both qualify an instrument as outperformed, the
**comparator giving the better sub-score** is used and shown. **Ties** are
broken by the unrounded score, then the 24-hour volume, then the symbol.
The score **ranks** setups; **it is not a probability**. The score, its six
factors and their values are shown for every candidate; the six best
become plans.

## 5 · What each plan is — readable text and strict JSON

Every plan exists as **readable text** for the user and as **strict JSON**
for the follow. The schema reflects the decisions above: it has **no TP1,
no partial exits, no fixed target and no forecast reward-to-risk field**.
Its fields, at least:

```json
{
  "plan_id": "…", "specialist": "momentum-breakout-swing", "version": 1,
  "instrument": "…", "identity": {"market": "first | xyz | …", "contract": "BTC | xyz:TSLA"},
  "scan_at": "…", "breakout_day": "…",
  "filters": [{"name": "…", "value": "…", "rule": "…", "source": "…", "read_at": "…"}],
  "score": {"total": 0, "total_unrounded": 0, "comparator": "BTC | ETH",
            "factors": {"relative_volume": 0, "cleanliness": 0, "outperformance": 0,
            "adx": 0, "open_interest": 0, "funding": 0}},
  "reference_capital_usd": "entered in the admin, frozen on the plan",
  "entry": {"mode": "confirmed | retest", "price": "…", "at": "…", "recomputed": true},
  "signal_expires_at": "…",
  "initial_stop": "…",
  "risk_pct": "percent of the reference capital lost if the initial stop is hit (1 R), e.g. 0.75",
  "risk_ref_usd": "that loss in reference dollars (1 R), e.g. 75",
  "size_ref": "…",
  "stop_distance_pct": "internal: entry-to-stop distance in percent of the entry, for the 10 % filter; never displayed",
  "activation_2r_price": "…",
  "trailing": {"basis": "max(EMA10 4h, lowest low of last 3 4h candles)", "active": false, "level": null},
  "time_limit_at": "…",
  "reference_fee": {"taker_rate": "0.00045 | deployed contract's rate", "basis": "…", "confirmed": "true | false"},
  "conventions": {"trigger_price": "Hyperliquid mark price", "trailing": "closed 4-hour candles",
                  "gap": "first observable price", "missing": "outcome incomplete"},
  "status": "issued | approved | declined | expired | active | closed",
  "decision": {"by": "Vincent", "via": "existing Telegram approval flow",
               "choice": "approved | rejected | expired", "at": null},
  "execution": {"state": "not entered | declared",
                "suggested": {"at": "…", "entry_price": "…", "size": "…"},
                "declared": {"at": null, "entry_price": null, "size": null, "confirmed_at": null},
                "risk_taken_usd": "(declared entry − stop) × declared size; null before confirmation",
                "risk_taken_pct": "that amount in percent of the reference capital"},
  "exit": {"reason": "initial stop | trailing stop | stop crossed during interruption | 14-day limit", "at": null, "price": null},
  "follow": {"observations": 0, "median_interval_s": null, "max_interval_s": null,
             "interruptions": [{"from": "…", "to": "…", "effect": "none | exit at first observable price | incomplete"}]},
  "result": {"final_r_net": null, "fees_usd": null, "funding_usd": null,
             "state": "provisional | final", "missing": []}
}
```

The builder writes the schema file and validates every plan against it;
exclusions are recorded per instrument with their reason.

**The schema as built** (2026-09-29): `src/openinterests/research/
momentum_breakout/plan.schema.json`, generated from `record.py`, the one
format the plans, the follow, the pages and Telegram share. It keeps the
fields above and makes explicit: instants as ISO UTC strings with
milliseconds, numbers as decimal strings; `status` is `active` or `closed`
(the decision lives in `decision`, `choice` adding `pending`); the follow
events kept for good (`events`); the plan's reference outcome in `result`
and a taken trade's own in `trade_result`, each `open`, `provisional`,
`final` or `incomplete`; the fee and funding conventions. No key may name a
target, a partial exit or a reward ratio.

## 6 · Conventions decided by Vincent on 2026-09-29

The reference capital (§3), the retest (§2), the follow conventions (§3),
the scan schedule and the empty scan (§2), the two result records (§3), the
score scales, comparator and ties (§4), and the benchmark rule (§1: the
same asset, BTC or ETH, beaten over 24 hours and over seven days; BTC
against ETH only, ETH against BTC only) are decided. **Nothing in the
rules remains open.** The surfaces are fixed in §7 by its early UX review,
ratified by Vincent before any interface code. An unresolvable cut longer
than 10 seconds leaves a reference outcome incomplete; no final R is
invented (§3bis, Vincent, 2026-09-29).

## 7 · Surfaces — decided by Vincent (2026-09-29) — and the early UX review

The early UX review (stripped version, 2026-09-29) fixes the surfaces
below. One new dashboard page, one read-only rules page; the follow lives in
the production Journal and the decision in the production Telegram flow.
Criterion: in ten seconds, which plan to look at, its risk at the stop in
capital, and the state of its follow.

**Telegram: the decision flow already in production, reused as it is.**
Buttons and confirmation are unchanged (Approve trade, then Confirm; or
Reject); the confirmation already shows only the loss at stop when a plan
has no target. Specialist-specific content only: a short announcement of
new plans; the card with entry, stop, risk at stop in capital (percent of
the reference capital and 1 R in dollars), the +2 R price, the trailing
rule and the approval deadline, **no target and no forecast
reward-to-risk**; for taken trades, the +2 R activation and the end of the
trade (the production end message, "pending" while a fee or funding
component is missing), **no message on each trailing raise**. A scan with
no candidate sends nothing; `/scan` shows the latest dated result. No
button sends a real order.

**Times.** A scan is labelled with its market's local time, then the Paris
time the production dashboard uses: "London open · 08:00 London (09:00
Paris)". Every other time on the dashboard is in Paris time.

**Screener — the one new page.** The dated result of the latest scan,
never shown as a live signal: its session and time, then the plans ranked
by score and a short list of the other candidates with the reason each is
not a plan. A scan with no candidate is **one sentence** saying so and why;
the exclusions per filter are on demand. Data health takes space only when
there is a problem, as the existing interruption banner. On a desktop, a
short sortable table; on a phone, rows. An opened plan shows first: entry,
stop, risk at the stop (percent of the reference capital and 1 R in
dollars; the stop distance in percent is never displayed), the +2 R price
the trailing state and the signal's expiry in one line, "Valid until …";
then the chart; then, collapsed, the criteria against their thresholds, the
sources with their read times, the size and the time limit. Previous scans are reachable; the table's
controls explore results, they never change the strategy's rules.

**Chart — the official TradingView widget, never a chart built by
OpenInterests.** No in-house chart and no chart library fed by our data.
The widget shows the exact Hyperliquid perpetual, symbol
`HYPERLIQUID:<COIN>USDC.P` (coin in capitals: kPEPE is `KPEPEUSDC.P`), in
Daily and 4-hour. Verified on 2026-09-29: all 178 active Hyperliquid
perpetuals have their exact contract on TradingView, and the widget
renders them in both intervals; an unknown symbol shows TradingView's own
"This symbol doesn't exist" and nothing else. Entry, stop and +2 R stay in
the plan's lines; they are not drawn on the widget, no drawing capability
having been verified. The symbol is built from the coin, never looked up:
the product depends on no symbol-search API, documented or not. Under
every chart, a link to the exact TradingView chart. A contract TradingView
lacks is shown by the widget itself as "This symbol doesn't exist", with
nothing substituted; a contract found absent at a real-screen check is
added to a versioned list, and its plan then has no chart and says why
("No TradingView chart for this contract"). Never a spot market or another
exchange's contract in its place. This choice changes neither the
calculation sources nor the strategy's rules.

**View strategy — a read-only rules page**, linked from the Screener and
from every plan at the rules version that produced it (the production
"Specialists" page shows no rules). Short collapsible sections: the active
version, the scan times, the Hyperliquid universe, criteria and thresholds,
the score and "the score ranks setups; it is not a probability", entry,
stop, trailing and exit, the risk at stop (0.75 % of the reference capital,
its amount and date), the sources and the exclusions for missing data. No
editor, no threshold editing.

**Journal — the production page, carrying both outcomes.** Its filters
stay All, Traded and Skipped; each line names its specialist; no new
Follow page, no specialist filter. A plan's fiche shows its reference
outcome and, when taken, the trade's own result, kept apart; provisional
results and missing data are flagged, and the number of plans whose
reference outcome is incomplete is shown.

**Declared execution, in the Journal fiche.** Time, entry price and size
are **suggestions** prefilled from the plan and correctable; they become a
declared execution only on an explicit confirmation. Between the Telegram
confirmation and that one, the plan's state is **"Approved · execution not
entered"**: it stays followed as a proposal (its reference outcome), does
not count as traded, and has no R of a taken trade. After it, the **risk actually taken at the stop**
is computed from the declared entry and size, `(declared entry − stop) ×
declared size`, in dollars and percent of the reference capital, never
assumed equal to the plan's 0.75 %; the taken trade's R is measured on it.
No final R of the taken trade before its data is complete.

**Trades executed on Hyperliquid Testnet** (Vincent, 2026-09-30). The
follow reads Mainnet mark prices, so an R it would compute for a Testnet
execution is not that trade's result. Every declared execution carries its
venue, frozen at the declaration (`Hyperliquid Testnet` today), so that its
status stays exact after any move to Mainnet. A Testnet execution is
recorded and shown (decision, time, price, size, venue) and counts in
« Traded » with « Testnet result not measured »; no R is shown for it, not
even labelled as an estimate, no +2R or end message is sent for it, and it
enters no performance figure or R counter. The plan's Mainnet reference R
stays.

The session on the real screens (§11) remains the final proof, and it
checks that screens and messages always keep proposal, human decision,
declared execution and reference outcome apart. **Data collection and the
engine may advance after this mandate's ratification**; interface code
waits for Vincent's ratification of the review.

## 8 · What is built, on existing bricks

| item | reuse | new |
|---|---|---|
| Hyperliquid asset-context capture (open interest, mark, oracle, funding, 24 h notional) | `scripts/archive_hl.py snapshot` (reads meta, asset contexts, funding) | capture every 5 minutes on the UTC grid, rolling history file |
| quote-volume bounds | Hyperliquid 1-minute and 15-minute candles | exact bounds, completeness check against the Daily candle |
| mark-price follow | — | Hyperliquid's `activeAssetCtx` WebSocket feed while a plan is active, recorded; interruption handling; rolling raw stream, durable summaries |
| daily and 4-hour indicators (changes, 20-day high, quote volume, cleanliness, 50 EMA, RSI 14, ADX 14, relative strength, 4-hour 10 EMA) | daily candles served and archived | pure functions |
| the specialist: filters, score, ranking, plans, text and JSON | family contract, availability at T, named silences | new |
| reference follow: +2 R activation, trailing stop, 14-day limit | outcome engine | the trailing exit; the family contract's "no recomputed exit" rule is revised for this engine-computed exit, documented |
| multi-instrument pilot, every plan followed, no repeat | pilot, approval service, cards, journal, dashboard | new |
| Screener page, read-only rules page, execution declared in the Journal fiche, the TradingView widget | dashboard pages, Journal, the official TradingView widget | new |
| tests and fixtures | conformance test, demo isolation | new |

**Budget.** 2 500 – 3 500 lines; 8 – 14 builder days at the observed pace
then 1.5–2× slip; **stop line day 16**. May cut: the dashboard to one
block. May never cut: the three opening scans, availability at T, the named
exclusion per filter, the never-closer stop, the trailing stop that never
goes down, following every issued plan, the text and JSON of every plan,
the demo isolation. External costs: none (Hyperliquid public data only
since v2), no model call.

## 9 · Proofs the builder owes — no performance verdict

- **Deterministic cases derived from the rules**, expected answers written
  before the code: one synthetic instrument passing every filter; a scan
  with zero candidates; one case per filter failing alone, with its named
  exclusion; the three funding bands (below +0.01 %, from +0.01 % to below
  +0.015 %, +0.015 % and above); no market cap, however absent or small,
  excluding anything (v2); a contract of another market judged like any
  other; an unreadable market named; Hyperliquid open-interest history
  missing; the cleanliness
  bounds; a stop beyond 10 % rejected; a retest inside and outside 48 hours;
  an instrument not proposed again while active and during 14 days after
  a stop.
- **The reference follow**, on hand-derived fixtures: the initial stop;
  the +2 R activation on the whole position; the trailing level as the
  more protective of the 4-hour 10 EMA and the three-candle low, never
  lower; the 14-day limit; the stop winning inside a candle; the final
  reference R.
- **The score**: exactly six factors with weights 25, 20, 20, 15, 10, 10;
  each scale at its bounds; the comparator giving the better sub-score;
  ties by unrounded score, 24-hour volume, symbol; computed only for
  candidates; seven candidates give six plans in score order.
- **The scans**: the three openings in their local time, across a
  daylight-saving change, weekdays only for Asia and London, every day for
  the United States; no other automatic scan; an empty scan sends no
  message; `/scan` returns the latest dated result.
- **The plan's money**: no priced plan without a reference capital; the
  size rounded down so the risk at the stop never exceeds 0.75 %; the full
  recomputation at a retest or a higher entry, with the 10 % rejection.
- **The follow**: the mark price triggering the stop and +2 R; a stop
  crossed between two observations taken at the first observable price;
  an incomplete outcome when a price is missing; a provisional result when
  fees or funding are missing; the two records kept apart.
- **The data contract (§3bis)**, on hand-derived fixtures: a breakout
  that base volume × close would pass but the quote-volume bounds fail; a
  ratio whose bounds straddle 1.8 and a day whose intraday volumes do not
  add up, both `quote volume undetermined`; open interest at D−3 inside
  and outside ±10 minutes of t − 72 h; each freshness row, too old and
  absent, giving its named exclusion; a late 4-hour candle giving, once
  served, the same outcome as an on-time one; an interruption with the
  mark below the stop at b (exit at b's mark) and one without (incomplete
  from a); a funding hour without rate or oracle read (provisional); the
  observation counts and intervals recorded. At the first control after
  deployment, the recorded median and maximum intervals of a real follow.
- **A measured budget, at the delivery control** (Vincent, 2026-09-29),
  on the VPS, at a representative load and **across a restart of the
  follow service**, with no architecture imposed beyond §3bis: free disk
  space at the start; the
  daily volume of asset-context captures and of candle reads; the follow's
  storage per active plan; the Hyperliquid REST weight actually consumed
  during a scan and during the follow, with every refused request counted;
  the WebSocket interruptions and the number of plans whose outcome is
  incomplete, displayed; the CPU, memory and disk of the follow at the
  real number of active plans; and a projection to 14 days.
  **Six plans per scan is not a cap on active plans**: up to three scans a
  day each issue up to six, a plan stays active up to 16 days (48-hour
  entry window, 14-day limit), and only "one plan per instrument" bounds
  them, so the projection covers 6, 18, 45 and 178 (every tradable
  perpetual) active plans. First measurements, on the VPS on 2026-09-29,
  over 21 minutes:

  | item | measured | projection |
  |---|---|---|
  | free disk | 13 GB of 20 GB | — |
  | scan, REST | 57 reads, weight 1 738 (candles weigh 20 plus 1 per 60 items), paced under 900 per minute: 74–77 s, 0 refused, three scans | the Daily candles, the heaviest part, are read for the 44–45 instruments above the liquidity floor only |
  | follow, REST | 0: WebSocket feed | a 2-second REST read would have taken 600 of the 1 200 per minute and more than doubled a scan's duration |
  | follow, WebSocket | 12 instruments, one connection: 1 230 messages each, median interval 1.02 s, longest 1.81 s, 0 interruption over 10 s, 0 drop; pings answered within 5.5 s | an interruption rate and an incomplete-outcome count over the delivery period, service restarts included |
  | follow storage | raw per-second stream 0.40–0.51 MB a day per plan, compressed; per-minute summary about 15 kB a day, both rolling | 14 days: 6 plans 42 MB, 18 plans 126 MB, 45 plans 315 MB, 178 plans 1.25 GB raw, before the rolling window frees it |
  | asset-context capture | 178 perpetuals, 5.3 kB a capture compressed, at most 1.5 MB a day | 7-day window: about 11 MB |
  | candles | 5–53 kB compressed per window read (Daily 200, 15-minute 21 days, 1-minute 1 day) | rolling cache, a few MB |
  | CoinGecko | none since v2 | 0 |
  | all markets (v2), estimated 2026-09-30 | 329 active contracts on five markets, about 90 above $5 M | a scan ≈ 2 350–2 500 weight (12 context reads + about 90 Daily histories), ≈ 2 min 40 paced under 900 per minute; the 5-minute capture 12 reads = 240 weight (48 per minute); captures ≈ 2.8 MB a day, ≈ 20 MB on 7 days; measured at the first scans after deployment |

  The CPU and memory of the follow were not measured at scale: the VPS has
  1 vCPU and 961 MB (478 MB available on 2026-09-29), and the delivery
  control measures them at the real number of active plans.
- **The JSON**: every plan validates against the schema; the schema has
  no TP1, no partial exit, no fixed target, no forecast ratio.
- **Availability at T**: a row published after the read instant is absent
  from the decision.
- **A real scan** on the VPS at the first control after deployment, with,
  per instrument, source, read instant and reason. It may legitimately
  return zero candidates.
- No line in the product journal from a demonstration; the existing
  suites green.

## 10 · Exclusions

Real orders; automatic activation; testnet or mainnet operation; backtest,
replay, proof of edge; parameter search; reopening K1; the short side;
partial sales, TP1 or fixed TP2; a reward-to-risk filter or forecast
ratio; an exit on a daily close below the breakout level (not decided);
moving the stop closer to fit the 10 % bound; any substitute for
Hyperliquid open interest; a quote volume estimated as base volume ×
close; a mark-price history reconstructed from trade candles; any
automatic scan other than the three openings; a generic strategy builder;
free creation or editing of strategies; a performance table; a market-cap criterion or source (removed in v2); a quality filter on markets
without Vincent's decision; any rule not written in Vincent's brief or
decisions.

## 11 · Start, autonomy, checkpoints

**Start**: this mandate merged after Vincent's explicit ratification;
`docs/PILOTAGE.md` pointing here; the builder model switched by Vincent.
The surfaces of §7 are those of its early UX review, ratified by Vincent
before any interface code.

**Construction order** (2026-09-29). Four steps, each with a result
checked before the next depends on it; independent work runs in parallel.
**No plan is sent before its reference follow works.**

1. Data: the asset-context capture (running on the VPS since 2026-09-29
   13:36 UTC, 72 hours reached on 2026-10-02), the Daily candles and
   indicators, the quote-volume bounds (the market cap and identity map of
   v1 were removed in v2).
2. The scan engine (filters, named exclusions, score, the three openings),
   then the Screener page and the read-only rules page, on real dated
   scans that issue no plan.
3. Plans and their follow, built together: entry, stop, size, +2 R,
   retest and expiry; the WebSocket follow, interruptions, trailing stop,
   funding; the compact fiche; the plan's detail with the TradingView
   widget; the Journal completed.
4. The existing Telegram flow wired to the plans, and an isolated
   end-to-end demonstration; then the first real plans, and the session
   on the real screens.

The 72 hours of capture run in parallel and block nothing but the open-
interest filter's first pass. Vincent ratifies the `deploy/` pull
requests (the scan timer, the follow service), grouped as few as
possible; every other pull request follows `docs/LIVRAISON.md` without
his validation.

**Autonomy**: the builder delivers under `docs/LIVRAISON.md`; comes back
only for a change of scope, risk, authority or source of truth; a
`deploy/` pull request; the deployment; any key; the UX review of §7.

**Early checkpoint**: the UX review of §7, before any interface code.

**Final checkpoint**: after the integrated delivery and enough open-interest
capture, one session on the real screens at the next scan, judged by
Vincent: why each candidate is there or absent, a plan read in ten
seconds, each filter with its source found under the hood. Then his
admission judgement. No activation.
