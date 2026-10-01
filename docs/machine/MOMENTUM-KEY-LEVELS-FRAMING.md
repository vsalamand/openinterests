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
| TPO POC / VAH / VAL, Daily / Weekly / Monthly, naked POC | auction value areas; an untouched (naked) POC as a magnet | 30-minute brackets from 30m candles, each marking every row between its low and high (the standard Market Profile marking); UTC sessions; row width fixed; naked = not revisited by any later candle | 30m covers about 104 days on Hyperliquid: Daily and Weekly profiles for 3 months, Monthly for 3 at most; older naked POCs need another venue (§8) | 30m read 54–103 weight | **reproducible from 30-minute highs and lows, never « exact »**: a bracket's range is marked whole, whether or not every price inside traded; differs from another platform's under another row width or session; fixed once the session closes |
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
2. **Two projected levels from one base**, labelled projected: the
   20-day base extended at 1.0 and 1.618, each shown as a level ahead only
   when it lies above the entry; « none ahead » when both are already
   under it; « no reliable technical objective » for a degenerate base.

Not in the first delivery: VWAP, FRVP, TPO and Weekly EMAs — not because
the data are out of reach (another venue may serve them, §8), but because
they are estimates, conventions or context rather than levels a trader
reads at once; trendlines (evolving, ambiguous). §8 orders what deserves a
next delivery.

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

## 8 · Other venues: what Binance adds (bounded check, 2026-10-01)

Hyperliquid's limits are not the data's limits: Binance serves longer
histories, and per-candle **quote volume**. A bounded, read-only check on
three representative contracts — no collection, no archive:

| contract | Hyperliquid Daily history | Binance equivalent | price gap at the check |
|---|---|---|---|
| SOL (liquid, on both) | 2 209 days from 2020-09-14 — the very day Binance listed its SOL USDⓈ-M perpetual: Hyperliquid's early history looks imported, origin unverified | spot SOLUSDT weekly from 2020-08-10 (321 weeks); USDⓈ-M from 2020-09-14 | spot +0.047 %, perp +0.013 % against Hyperliquid's mid |
| ZEC (short on Hyperliquid) | 1 364 days from 2023-01-07 (194 weeks) | spot ZECUSDT weekly from 2019-03-18 (394 weeks); USDⓈ-M from 2020-02-03 | spot +0.119 %, perp +0.035 % |
| xyz:XYZ100 (deployed, index) | 354 days from 2025-10-13 | **none reliable** | — |

**What Binance serves.** Klines carry the quote volume (Σ price × size,
exact) and the trade count: spot 1 000 candles a request (about 2 weight
of 6 000 a minute, 0.3 s), USDⓈ-M 1 500 (about 6 weight of 2 400). Its
public bulk files hold every aggregated trade: one day of 2026-09-29 is
3.5 MB zipped for SOLUSDT spot, 4.3 MB perp, 8.5 MB ZECUSDT spot, 30.8 MB
perp.

**Family by family, per contract:**

| family | SOL | ZEC | xyz:XYZ100 | precision | cost on demand, per plan | distinct interest on a plan's page |
|---|---|---|---|---|---|---|
| rolling VWAP 7 / 30 / 90 / 365 d | Binance **exact** (Σ quote ÷ Σ base volume, to the hour from 1h klines); Hyperliquid estimate | same; 365 d on Binance, Hyperliquid estimate from 4h | Hyperliquid estimate only, ≤ 354 d | exact on Binance's own market; estimate on Hyperliquid (no quote volume per candle) | 1d klines: 1 request for 365 d; 1h: 9 requests (≈ 20 weight) | the mean price paid and how far the entry stretches above it; usually **below** a breakout entry: context, not a level ahead |
| FRVP POC / VAH / VAL 7 / 30 / 90 / 365 d | exact only from Binance trades — 7 d ≈ 25–30 MB, 365 d ≈ 1.3–1.6 GB: not on demand; **estimate** from Binance 1m klines (90 d: 130 requests, ≈ 260 weight, about 1 min; 365 d: 526 requests, ≈ 1 050 weight, 3–5 min) or Hyperliquid 15m / 1h / 4h | same; 30 d exact would be ≈ 0.9 GB of ZEC perp trades | Hyperliquid estimate only | estimate in every on-demand form; finer with Binance 1m than Hyperliquid 1h | as stated | **expected high, measured low** (§9): a zone above the entry where much volume traded may act as supply, never certainly; the trial found few such zones on breakout plans |
| TPO profiles and naked POCs, D / W / M | from 30m H/L: Hyperliquid 3 months, Binance years (spot since 2020) | Binance years | Hyperliquid 3 months | reproducible under its convention, never « exact » (row above) | 30m klines: 3 months ≈ 5 requests; a year ≈ 18 | **moderate**: an untouched POC above the entry as a magnet; convention-heavy, needs explaining |
| EMA Weekly 21 / 50 / 200 / 800 | 200 W from either venue; 800 W nowhere (15 years) | 200 W only from Binance (394 weeks) | 21 W only | exact from closes, per venue | 1 request | **low**: below a breakout's price; a regime context (« above its 200-week EMA »), never a level ahead |

**Naming.** A level computed on Binance is always named for its venue and
market — « Binance spot SOLUSDT » or « Binance USDⓈ-M SOLUSDT » — and
never shown as a level observed on the Hyperliquid contract; the page
states the price gap at the read. A deployed contract with no reliable
Binance equivalent shows Hyperliquid's own data, or « not available ».

**Recommendation, in order.**

1. **Volume nodes above the entry (FRVP 90 d and 365 d), estimated** —
   held pending the trial of §9, which found them absent or weak on the
   plans studied.
2. **Possibly: naked TPO POCs above the entry** (weekly, monthly):
   magnets, but a convention to explain; Binance for depth.
3. **Context only, not as levels ahead**: rolling VWAP (exact on Binance)
   to say how stretched the entry is; Weekly EMAs as a regime line. They
   help little to decide a breakout long.
4. **Not worth it**: an exact FRVP from Binance trades — hundreds of MB
   to over a GB per plan for a precision a decision does not need.

## 9 · FRVP trial on three contracts (bounded, read-only, 2026-10-01)

Volume profiles over 90 and 365 days ending at a plan-like instant (the
last closed Daily as the breakout day, its low as the stop, so distances
read in R; an illustration, not a plan the filters would issue). Each
candle's quote volume — Hyperliquid: base volume × typical price, an
estimate; Binance: its own quote volume — spread evenly over its low–high,
rows 0.5 % of the entry wide; a node is a local peak at ≥ 1.5 × the
median row.

| case | displayed levels above the entry | nodes above the entry, by granularity | POC |
|---|---|---|---|
| **ZEC** 2026-09-30 (historical resistance; entry 1 438.6, 1R 48.4) | 1 443.7 previous week low (+0.1 R), 1 695.0 all-time high (+5.3 R) | 90 d: Hyperliquid 1d none; 4h 1 485, 1 529 (+1.0, +1.9 R); 1h 1 478, 1 521, 1 550 (+0.8, +1.7, +2.3 R); Binance 1h same rows as Hyperliquid 1h; Binance 1m 1 471, 1 514, 1 550. Each node holds 1.2–1.4 % of the window's volume (0.3–0.5 % over 365 d) | far under the entry: Hyperliquid ≈ 816–838, Binance 507 (−43 % to −65 %) |
| **HYPE** as of 2026-09-22 (price discovery; entry 97.274, 1R 5.112) | 97.816, the breakout day's own high (+0.1 R) | **none**, at every granularity and window, on both venues | 81–82 (90 d), 39–41 (365 d) |
| **xyz:XYZ100** 2026-09-30 (no Binance equivalent; entry 30 555, 1R 305) | 30 771 weekly swing high, 30 786 all-time high (+0.7, +0.8 R) | **none** (Hyperliquid 1d, 4h, 1h; 365 d covers its 353 days) | 29 410–29 560 (−3 %) |

**Cost measured.** Hyperliquid: one request per window and granularity,
21–56 weight, 0.3–1.2 s. Binance USDⓈ-M: 1h, 3–7 requests (≈ 15–35
weight, ≤ 2.5 s); **1m over 90 days, 88 requests, ≈ 440 weight, 31–35 s**
per plan.

**What the trial shows.**
- A breakout of a 20-day high usually stands at or above the recent
  trading range: on two cases of three, no node exists above the entry at
  all; on ZEC the nodes are thin (≈ 1.4 % of the volume a row), close to
  the entry (+0.7 to +2.3 R), and move by one row (0.5 %) with the
  granularity — the Daily candle sees none.
- They duplicate nothing displayed, but add little to it: the levels that
  matter on these cases are the exact observed highs (ZEC 1 695, XYZ100
  30 786).
- The venue changes the profile: ZEC's POC differs by 40 % between
  Hyperliquid's estimate and Binance's quote volume.

**Recommendation: no FRVP delivery now.** Reconsider only for a
breakout under an older, heavily traded range (a recovery), a case these
three do not show.

## 10 · Which level matters for this trade

> **Not validated (Vincent, 2026-10-01).** ATR14 × √14 is not a reliable
> reach of a 14-day trade, and the 0.5 R and 0.5 % thresholds and the 1–3
> weights do not show which level matters most. No level is called « main »
> or « best » without further grounds. **What the plan page shows
> instead, factually:** the next level observed above the entry, its
> distance in R, its source, and « very close to the entry » under 0.5 R (a
> display convention); in price discovery, apart, the first projected level
> ahead of the entry or its absence; every other level in the detail. To
> be checked on the first real plan. The study below is kept as a record.

**The question.** Among every level available, which one is the most
relevant to this plan, and why — or none.

**What enters.** Observed Hyperliquid levels above the entry (§5);
the 20-day-base extensions above the entry, as projections; an external
level (Binance) only to corroborate a Hyperliquid level, never alone.

**The selection, explainable, frozen at issuance** (the scan's data and
choice are written on the plan; nothing after the scan is read):

1. **Already crossed is out.** A high above the entry that a later Daily
   high exceeded before the scan; a former support above the entry that
   price broke and then rose back above.
2. **Distance in R** from the plan's own stop: a level under 0.5 R is
   friction at the entry, said apart, never the main level.
3. **Within the plan's reach.** The plan lives 14 days: reach = ATR14
   (Daily) × √14, a typical 14-day excursion. A level beyond it stays
   consultable, not main.
4. **Close levels reinforce.** Levels within 0.5 % form one zone; its
   weight sums its distinct formations — a day's extreme counts once
   under its strongest name: all-time high 3, weekly swing high 3, weekly
   swing low (former support) 2, previous month high 2, previous week high
   or low 1, projection 1.
5. **Main level**: the heaviest zone between 0.5 R and the reach, weight
   ≥ 2; ties go to the nearer. Neither the nearest nor the highest R
   decides by itself. Otherwise: **« no reliable main level »**, with
   why.

On the page: the main level and one short reason — « all-time high on
Hyperliquid, +5.3 R, unbroken, within the 14-day reach (≈ 11 R) » — the
others consultable below it. Nothing is sold there.

**Illustrations** (the last closed Daily as the breakout day, its low as
the stop; not plans the filters issued):

| contract | entry · 1R · reach | main level | why the others are not |
|---|---|---|---|
| ZEC 2026-09-30 | 1 438.6 · 48.4 · ≈ 11 R | **1 695.0, +5.3 R** — all-time high (also last week's and month's high) | 1 443.7 previous week low: +0.1 R, friction at the entry; projections +18.7 R and +27 R: beyond reach |
| HYPE as of 2026-09-22 | 97.274 · 5.112 · ≈ 3.7 R | **none — price discovery**: the only observed level is the breakout day's own high | 97.816 at +0.1 R: friction; projections 117.16 (+3.9 R), 130.14 (+6.4 R): beyond reach |
| HYPE 2026-09-30 | 90.945 · 6.399 · ≈ 3 R | **97.999, +1.1 R** — all-time high, before +2R | projections +4.7 R and +6.9 R: beyond reach |
| xyz:XYZ100 2026-09-30 | 30 555 · 305 · ≈ 4.5 R | **30 786, +0.8 R** — all-time high, before +2R | 30 771 weekly swing high: already crossed |
| BTC 2026-09-30 | 83 607 · 693 · ≈ 13 R | **87 471, +5.6 R** — last week's and month's high | the heaviest zone, 97 949–98 120 (weight 5), lies at +20.7 R, beyond reach |
| SOL 2026-09-30 | 118.05 · 1.05 · ≈ 21 R | **124.95, +6.6 R** — last week's and month's high | sixteen weekly swing highs above the entry already crossed; 148.60 swing high (+29 R) beyond reach |
| LIT 2026-09-30 | 3.9548 · 0.3048 · ≈ 5.8 R | **5.5858, +5.4 R** — all-time high | projections beyond reach |

**Decisions for Vincent.** Show this main level, with its reason, on the
plan's page (display only, frozen at issuance) — yes or no. A main level
is not a Target: no sale, no score change, the exit unchanged.
