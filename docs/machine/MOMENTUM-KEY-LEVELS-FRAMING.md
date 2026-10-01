# Momentum Breakout Swing — key levels and a possible Target: framing

*Framing only (mandate from Vincent, 2026-10-01). No trading code, no
change to the filters, the score, the follow, +2R or the 14-day exit, no
new long collection. Measurements: Hyperliquid public info API, read once
on 2026-10-01, paced under 900 weight a minute.*

## 0 · Two decisions, kept apart

1. **An indicative technical level** shown on the plan's dashboard page
   (and later, if wanted, on the card): a historical level observed above
   or below the entry, or a level projected from the plan's own data. It
   sells nothing and changes no outcome.
2. **A Target that triggers an exit.** A new exit rule: rules v3, a
   change of the reference follow and of the R accounting, decided by
   Vincent. Not proposed here. Until it is decided, no level is ever shown
   as a planned sale, and the exit stays: +2R starts the trailing stop and
   sells nothing; the trade ends at the stop or after 14 days.

## 1 · What the data really allows

**Served by Hyperliquid on demand, no prior collection.** Candles of every
interval, each request returning at most the last 5 000 candles:

| interval | history reachable | full request (5 000 candles) |
|---|---|---|
| 1d | the contract's whole Hyperliquid history (BTC: 2 235 days, from 2020-08-19; HYPE: 666 days) | 20 + 1 per 60 candles: BTC 57 weight, 1.1 s |
| 4h | about 833 days | 103 weight, 0.7–1.3 s |
| 1h | about 208 days (from 2026-03-06) | 103 weight, 0.6–1.3 s |
| 30m | about 104 days (from 2026-06-19) | 103 weight, 0.5–1.4 s |
| 15m | about 52 days (from 2026-08-10) | 103 weight, 0.7–1.4 s |
| 1w, 1M | exist, but **not calendar periods**: 1w opens on Thursday 00:00 UTC; 1M is a 30-day bucket aligned on the Unix epoch (2026-07-06, 2026-08-05, 2026-09-04) | — |

Weekly and monthly levels are therefore built **from Daily candles**, with
a stated calendar: ISO week from Monday 00:00 UTC, calendar month UTC.
BTC's Daily history starts in 2020, before Hyperliquid's mainnet; its
origin before that is Hyperliquid's and is not verified here.

Funding rates are served historically (`fundingHistory`). Trades are
served only recently (no historical trade tape): **no exact volume at
price exists for a past window**.

**The scan's 7-day change is computed from these Daily candles**: the
close-to-close change over seven Daily candles of the contract's
`candleSnapshot 1d` (300-day window), like the 24-hour change. It needs no
collection. Likewise the 20-day high, the EMA 50, the RSI and the ADX, the
comparators' changes, and the breakout volume (1-minute and 15-minute
candles, served about 3.5 and 52 days back).

**What needs the product's own collection** (the 5-minute asset-context
capture, kept 7 days): the open interest at t − 72 h (the filter, a
plan's prerequisite) and at t − 24 h (the list's ΔOI 24h, display only).
Hyperliquid serves no open-interest history. A contract met for the first
time has no such value until its captures are old enough; the capture
runs since 2026-09-29 13:36 UTC, so the 72-hour comparison exists from
2026-10-02 13:36 UTC for every contract captured since then.

## 2 · The inventory, family by family

*Exact: a value Hyperliquid serves, or computed from served candles by an
unambiguous rule. Estimate: approximated from candles because the source
(trades) is not served. Fixed: never changes once known. Evolving: changes
with every new candle.*

| family | use on a multi-day long | convention for a reproducible level | data on Hyperliquid contracts | cost per plan | kind |
|---|---|---|---|---|---|
| previous Day / Week / Month high and low | resistance above, support below; the most legible | UTC day, ISO week, calendar month, from Daily candles; previous = last closed period | always, from the Daily read; a week or month needs one closed period | none beyond the scan's Daily read | exact, fixed once the period closes |
| current Day / Week / Month high and low | where price stands in the period | same, period still open | always | none | exact, evolving |
| swing highs and lows, Weekly and Monthly | major historical resistances above the entry | fractal: a high above the 2 periods before and after it, **confirmed 2 periods later**; only pivots confirmed before the scan | needs ≥ 5 closed periods: weekly from 5 weeks, monthly from 5 months | none beyond a full Daily read (≤ 57 weight) | exact, fixed once confirmed |
| all-time high of the contract on Hyperliquid | first observed resistance; its absence defines price discovery (§3) | highest Daily high before the scan's day | always, within the contract's Hyperliquid history | full Daily read | exact, fixed until exceeded |
| rolling VWAP 7 / 30 / 90 / 365 days | mean price paid; distance to it | typical price (H+L+C)/3 weighted by candle volume; 1h candles for 7/30/90 d, 4h for 365 d | 1h covers 208 d, 4h 833 d; short contracts: only what exists | 1h read 37–103 weight; 4h up to 103 | **estimate** (no trades), evolving |
| EMA Daily 21 / 50 / 200 / 800 | trend supports below the entry, rarely above a breakout | EMA seeded by the SMA of its first N closes, Daily closes | 21/50 always for a plan (the scan needs 50 candles); 200 needs 200 d (HYPE yes, io:SNDK no); 800 only for the oldest (BTC) | none beyond a full Daily read | exact, evolving |
| EMA Weekly 21 / 50 / 200 / 800 | long-term trend | ISO-week closes from Daily | 21: ≥ 21 weeks; 50: about one year; 200: 4 years — none except BTC's served history; 800: none | none | exact, evolving |
| FRVP POC / VAH / VAL, 7 / 30 / 90 / 365 days | high-volume nodes as magnets or barriers | each candle's volume spread evenly over its low–high into fixed-width rows; value area 70 % | 15m for 7/30 d, 1h for 90 d, 4h for 365 d | 54–103 weight per window | **estimate only** — never "exact" from candles |
| TPO POC / VAH / VAL, Daily / Weekly / Monthly, naked POC | auction value areas; an untouched (naked) POC as a magnet | 30-minute brackets from 30m candles, each marking every row between its low and high; UTC sessions; row width fixed; naked = not revisited by any later candle | 30m covers about 104 days: Daily and Weekly profiles for 3 months, Monthly for 3 at most; older naked POCs not computable | 30m read 54–103 weight | exact **under its convention** (row width, UTC session), not equal to another platform's; fixed once the session closes |
| trendlines | dynamic resistance or support | through two confirmed swing points, projected to the scan instant | needs two confirmed pivots on the chosen period | none beyond the Daily read | exact under its convention, but **evolving** and ambiguous in its choice of points |

**Measured sample (2026-10-01)**, Daily candles served and what they
allow:

| contract | market | Daily candles | first Daily | weekly swings | EMA 200 D | Monthly profile (30m) |
|---|---|---|---|---|---|---|
| BTC | first | 2 235 | 2020-08-19 | yes | yes (EMA 800 D too) | 3 months |
| HYPE | first | 666 | 2024-12-05 | yes | yes | 3 months |
| xyz:XYZ100 | xyz | 354 | 2025-10-13 | yes | yes | 3 months |
| para:VST | para | 59 | 2026-08-04 | few (8 weeks) | no | under 2 months |
| io:SNDK | io | 44 | 2026-08-19 | barely (6 weeks) | no — under the scan's 50 days: no plan possible | under 2 months |
| mkts:USBOND | mkts | 37 | 2026-08-26 | barely (5 weeks) | no — no plan possible | under 2 months |

Deployed markets are recent: their history is weeks, not years. Any family
needing more than the contract's own history reads « not available », never
a value borrowed from another venue.

## 3 · Price discovery is not insufficient history

- **Price discovery on Hyperliquid**: the entry stands above every Daily
  high of the contract's whole Hyperliquid history. No historical level
  exists above it: the observed resistance reads « none above the entry
  (price discovery on Hyperliquid) ».
- **Insufficient history**: the contract is recent on Hyperliquid (weeks),
  so a level may exist on other venues that our data cannot see. The page
  says « Hyperliquid history: N days » beside the absence, and never
  claims an all-time high of the asset.

The two are told apart by the history's length, stated, not by a guess:
price discovery is the observation; « N days of history » qualifies how
much it is worth. Hyperliquid data cannot prove an asset-wide all-time
high; the Binance connectors kept at the legacy tag (`docs/BRIQUES.md`)
could, and are not proposed now.

Real cases: §6.

## 4 · A projected level: Fibonacci extension or trendline

| | Fibonacci extension | trendline |
|---|---|---|
| anchors | A = a confirmed swing low, B = the confirmed swing high after it, C = a confirmed higher low after B; level = C + k × (B − A), k = 1.272 or 1.618 | two confirmed swing highs (resistance) or lows (support) on one period |
| confirmation date | each pivot 2 periods after its extreme; all three before the scan | each pivot 2 periods after its extreme; both before the scan |
| look-ahead risk | none if only confirmed pivots are used; real if B or C is still forming | same; plus the choice of which two pivots is ambiguous |
| stability | **fixed** once A, B, C are confirmed | **evolving**: the line's value changes every period |
| on recent contracts | needs three pivots: often none under 2–3 months | needs two pivots: often none under 2 months |
| cost | none beyond a Daily read | none beyond a Daily read |

**Recommended fallback, simplest and reproducible: an extension of the
plan's own 20-day base.** Anchors A = the lowest low and B = the highest
high of the 20 Daily candles before the breakout day — B is the very
level the scan's breakout filter used — both fixed and dated before the
scan, read already, available for every plan (the scan needs 50 Daily
candles): **level = B + k × (B − A)**, k = 1.0 (the measured move) or
1.618. It uses no pivot detection, no future candle, no choice of points.
A trendline is not recommended as a level: it moves every day and its
points are a judgement.

When the data allow no reliable level — a degenerate base (B ≤ A), or a
family whose minimum history is not met — the result is **« no reliable
technical objective »**, said as such.

## 5 · Proposed first delivery — indicative levels on the plan's page

Limited to levels that are exact, fixed and legible, computed from the
Daily candles the scan reads (one full Daily read per plan, ≤ 57 weight;
six plans ≤ 350 weight, against a scan of about 2 400):

1. **Observed historical levels**, nearest first, above the entry
   (resistances) and below (supports): previous Week and Month high and
   low (ISO week, calendar month, UTC); confirmed Weekly swing highs and
   lows; the contract's Hyperliquid all-time high. Each with its source and
   date. Above the entry with none: « price discovery on Hyperliquid (N days
   of history) ».
2. **One projected level**, labelled projected: the 20-day-base extension
   at 1.0 and 1.618, or « no reliable technical objective ».

Not in the first delivery: VWAP, FRVP and TPO (estimates or windows of
three months at most, 50–100 weight each), Weekly EMAs (unavailable for
nearly every contract), trendlines (evolving, ambiguous).

Shown on the plan's dashboard page under « Technical levels —
indicative, nothing is sold there ». No filter, score, follow, +2R or
14-day exit change. Telegram unchanged until Vincent decides otherwise.

## 6 · Price discovery — real cases (survey of the 330 active contracts, 2026-10-01)

**HYPE, 2026-09-22 — price discovery on Hyperliquid.** The Daily close
(97.274) stood above every earlier Daily high of its Hyperliquid history
(96.153), 666 days from 2024-12-05: HYPE was born on Hyperliquid, so this
history is the asset's. No observed level existed above that close. The
20-day base before the breakout day (2026-09-02 → 2026-09-21: low 75.15 on
2026-09-15, high 96.153 on 2026-09-21) projects 117.156 at 1.0 and 130.136
at 1.618 — projected levels, nothing sold there. Since then HYPE peaked at
97.999 (2026-09-23) and marks 89.05 today: that high is now its first
observed resistance, 10.05 % above.

**ZEC, 2026-09-22 — the same observation, but insufficient history.** The
close (1 630.0) stood above every earlier Daily high of its Hyperliquid
history (1 594.1). That history starts on 2023-01-07; ZEC traded on other
venues for years before, outside our data. The page would say « above all
Hyperliquid history (1 364 days, from 2023-01-07) », never an all-time
high of the asset.

**Today (2026-10-01 at the survey)**, only two contracts mark above every
earlier Daily high: para:10Y (51 days of history, $0.6 M of 24 h volume)
and para:30Y (8 days, $0.02 M) — insufficient history, and far under the
scan's $5 M liquidity filter. Within the last 30 days, 38 contracts closed
at least once above all their Hyperliquid history, among them HYPE, ZEC,
VVV, LIT, xyz:META and xyz:AMD; most of the rest are deployed-market
contracts with 8 to 102 days of history. xyz:HO serves a single Daily
candle.

## 7 · Decisions Vincent alone takes

1. **Indicative technical levels**: yes or no to §5 (observed levels,
   and the 20-day-base projection, both on the plan's page only).
2. **A Target that triggers an exit**: not now; a later framing of
   rules v3 if wanted (exit share at the level, the follow's and the R
   accounting's change).

Nothing else needs a decision: conventions above are the builder's, and
are stated on the page.
