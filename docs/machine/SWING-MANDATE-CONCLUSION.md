# Swing product mandate — conclusion (lot 7)

*Written 2026-10-15 by Claude (Opus), at Vincent's request of the same day: « la conclusion du mandat swing,
fondée sur le produit réellement livré et les six familles désormais présentes ». It answers the swing product
mandate, revision 4 (`docs/machine/SWING-PRODUCT-MANDATE.md`), condition by condition (§1bis) and lot by lot
(lots 1 to 6c). It is a proposal: the mandate (§2, « Actes de Vincent ») makes the conclusion, held or not,
condition by condition, Vincent's act. Documentary, no capital. Nothing here is a claim of profit: no backtest,
replay or handful of trades is evidence that a strategy earns.*

**What was checked, and when.** Code and tests on `main` b9b75d5f. Production read-only on the VPS on
2026-10-15 between 11:50 and 12:15 UTC: the deployed commit is `13356c9a41b6ad33633adb2ff3cbb3a00347d082`
(`git log -1` on the VPS, merge of #962), the activation register, the served Journal and Performance pages, the
spot collector's timer, the engine's pass records. « Merged » below means on `main`; « deployed » means in
13356c9a.

**Frame set by Vincent on 2026-10-15, applied here.**

- The context criterion reading BTC's or ETH's own trend is **optional**: it does not block closing the current
  scope.
- The 1h clock was set aside (decision D11 of `docs/strategies/README.md`: Expansion after compression gets no
  1h clock and no retest entry).
- No new framing work.
- A family that gives no signal during the Testnet campaign is **not declared failing for that reason alone**.

**Verdict words.** *Held*: the mandate's condition or lot is met, with its evidence. *Held with a stated
limit*: met, and the limit is named. *Not held*: not met as written; when a decision of Vincent replaced it,
that decision is quoted. *À constater au bilan du 2026-10-18*: only the Testnet campaign
`strategies-testnet-2026-10-11` (until 2026-10-18 18:00 UTC) can show it.

## 0 · In one table

| | Item | Verdict |
|---|---|---|
| C1 | Knowing when not to trade | Held with a stated limit |
| C2 | Managing the trade over several days | Held with a stated limit — behaviour on a real position à constater au bilan du 2026-10-18 |
| C3 | Choosing between concurrent signals | Not held as written — the conflict mark was dropped by Vincent on 2026-10-14; what replaces it is described |
| C4 | Knowing what really earns | Held with a stated limit — executed trades net for every strategy; the reference reading exists for Momentum only and is mostly unknown |
| 1 | Nothing distorts a decision (trade page, Markets, chart) | Held with a stated limit |
| 2 | Six comparable fiches | Held with a stated limit (stale lines named in §5) |
| 3 | Observed state | Held — never used in production |
| 4 | The book before Confirm, the net R after | Held with a stated limit — the book and the conflict mark dropped by Vincent |
| 5 | Spot data, Binance and Coinbase | Held with a stated limit — Coinbase taker flow collected; Binance spot read live, not stored |
| 6a | Criterion roles | Held |
| 6b | Rule after the fill | Held — no real position under a rule yet |
| 6c | Other missing functions | Held for what was needed (range width); BTC/ETH context optional, 1h clock set aside |

## 1 · The four conditions of the trader (§1bis)

### C1 · Knowing when not to trade — held with a stated limit

**What exists.** Each criterion of a new version carries a role: `context`, `trigger` or `abstain` (lot 6a,
« criterion roles »). The evaluation is unchanged: every criterion must pass; an abstention is stored as its
exact complement (the author writes « ADX ≥ 25 », the version stores « below 25 »). The trade page, the Telegram
card and the Builder show three rows: « Context », « Trigger », « Abstains when ».

**Evidence.**

- Merged and deployed in #950 (release of 2026-10-14, integrating the stacked PRs #942, #943, #944).
- Guarded by `tests/test_strategies_criterion_roles.py` (old version keeps its fingerprint and has no role; an
  abstention reads as the exact complement; an undecidable abstention blocks as unknown, never as a pass),
  `tests/test_roles_references.py`, `tests/test_trade_page_roles.py`, `tests/test_strategies_builder_roles.py`.
- Pinned references `rec-card-roles` and `rec-trade-page-conditions-roles`, validated by Vincent on
  2026-10-14 (« La révision 2 du lot 6a me convient pour le reste », mock-up `openinterests-reviews/20-lot6a-roles`).
- Production: the eleven active versions each carry 3 or 4 abstention criteria (checked on
  `docs/strategies/configs/`, whose fingerprints equal the register's, §4).

**Limits.**

- Momentum Breakout Swing v6 (active) is an older version without roles: it shows no « Abstains when » row.
- An active version that abstains on a market leaves no record of the abstention. The pass record
  (`recommendations/closes.jsonl`) lists only the recommendations issued and the markets that could not be
  judged. Only an observed version (lot 3) lists its verdicts with their reasons.
- Pullback in a trend has no range abstention of its own: its trend context (Daily EMA stack) and the
  « ADX ≤ 20 » abstention cover it. Rejected breakout has none by explicit choice (a range edge is its context).
- The criterion reading BTC's or ETH's own trend is not built. It is optional (Vincent, 2026-10-15). Today the
  7-day strength against BTC and ETH is shown beside the verdict and never judged.

**À constater au bilan du 2026-10-18**: whether the abstentions of the eleven versions keep them silent on the
markets their fiches name (trend, spike, wide range).

### C2 · Managing the trade over several days — held with a stated limit

**What exists.** A rule after the fill (lot 6b), frozen in the version's fingerprint and shown before Approve:

- `hold` (the default when absent): kept until the stop or the Target;
- `time_exit`: N closes of the entry's timeframe after the fill;
- `structural_exit`: a close of the entry's timeframe (4h or Daily) beyond a named level.

The engine writes « thesis invalid » on the recommendation's events at the close; the trader alone closes,
reduce-only, through `close_position`, and the exit reads « Thesis exit » or « Time exit » in the close message
and in the Journal. No trailing stop.

**Evidence.**

- Merged and deployed in #950 (stacked PRs #940, #941, #945). Its visible part was validated by Vincent on
  2026-10-14 (mock-up `openinterests-reviews/21-lot6b-after-fill`, « the lot 6b revision 2 rules and the level
  vocabulary validated for the six fiches »). Targeted mutations: 16 of 17 killed (#950).
- Guarded by `tests/test_after_fill_engine.py` (thesis invalid on the first close beyond, never on a wick; a
  level not read issues nothing, never a silent hold), `tests/test_after_fill_trader.py` (a time exit closes at
  the N-th close and not before; a hold never closes; a short under a time exit is bought back reduce-only; an
  incomplete close says what remains open), `tests/test_after_fill_visible.py`, `tests/test_after_fill_references.py`.
- Production: 9 of the 11 active versions carry `structural_exit` (broken level for 1, 2 and 6A; swept level for
  4, 5 and 6B); the two Pullback versions carry `hold`. No version uses `time_exit` (decision D4: any N would be
  a guess).

**Limits.**

- No position has yet been opened under a rule after the fill: the thesis exit has never closed a real Testnet
  position.
- A thesis exit is judged at 4h or Daily closes only, never inside a candle.
- Momentum v6 and the closed trades of Ttttt have no rule (hold).

**À constater au bilan du 2026-10-18**: one thesis exit, if the market gives one — the record « thesis invalid »,
the reduce-only close, the stop cancelled or left resting as the code says, the Journal's « Thesis exit ».

### C3 · Choosing between concurrent signals — not held as written

**What the mandate asked.** A conflict mark on Markets, the card and the page when two open recommendations aim
at the same market, naming the other strategy and the rule that decides.

**What Vincent decided, 2026-10-14** (`openinterests-reviews/19-lot4-book-netR`, revision 2; PR #933 closed):
« Plus de marque Conflict : RSR Long et RSR Short sont deux recommandations concurrentes, pas une erreur. […] La
règle un trade par marché reste : quand un trade occupe le marché, le second ordre est refusé, raison dans la
ligne de statut de la décision. »

**What exists instead.**

- Markets lists no plan on a market where a position is open, whatever its strategy (#899).
- The refusal names the rule in one family of words, on the page status, the Telegram card and the no-trade
  message: « one trade per market · #59 open on INJ » (#938, in #950; validated « ok sur tout » on 2026-10-14).
  Guarded by `tests/test_one_trade_per_market.py`. `tests/test_trade_page_lot4.py::test_no_conflict_mark_on_the_page_nor_on_markets`
  guards the absence of the mark.
- Each fiche states its posture facing a concurrent signal (§10 of each fiche).

**Limit.** Two open recommendations on one market (a Long and a Short, or two strategies on one side) are listed
side by side with no mark; the trader sees the competition only by reading both lines. With eleven versions
active, such pairs become more likely (for example Breakout Long and Deleveraging Short on one market).

**For Vincent**: whether the rule « one trade per market », named at the refusal, satisfies this condition.

### C4 · Knowing what really earns — held with a stated limit

**What exists.**

- An executed trade's net R counts the fills, their fees and the funding really paid or received, read by
  `userFunding` between the first entry fill and the last exit fill. The denominator is unchanged: filled
  quantity × |average fill − initial stop|.
- Performance shows, per strategy and for the portfolio, two readings never summed — « Executed · net » and
  « Reference · net » — with the count beside every total.
- The Journal lists each closed trade net, its strategy named on its line, with one portfolio total.
- Before the order, the trade card shows the funding « ≈ $x per day » on the order's network, never a total.

**Evidence.**

- Merged and deployed in #950 (stacked PRs #931, #932, #934–#937, #939).
- Guarded by `tests/test_net_r.py` (funding of the trade's coin only, between first entry and last exit;
  unread funding is unknown, never zero), `tests/test_trades_net.py`, `tests/test_close_message_net.py`,
  `tests/test_ledger_two_readings.py` (a strategy's total is the sum of its trades; the portfolio's the sum of
  the strategies; the two readings never summed), `tests/test_journal_performance_net.py`,
  `tests/test_order_funding.py`, `tests/test_trade_page_lot4.py`.
- Validated by Vincent on 2026-10-14 (« ok sur tout »).
- Production, `paper/site/performance.html` as served (written 2026-10-15 02:24 UTC):
  - Executed · net −$35.67, 9 trades, −9.0R, 0 unknown;
  - per strategy: Momentum Breakout Swing −$18.37 over 5 trades (−5.2R); Ttttt −$17.30 over 4 trades (−3.8R);
  - Reference · net +$1.36 over 31 plans, of which **29 unknown**.

  These figures describe the Testnet account. They say nothing about any strategy's worth.

**Answers to the questions asked.**

- *Performance reads all strategies or only Momentum?* All. The served page is `trades.performance_net`. The
  former function `web.performance_body` (« Momentum only ») is still in the code, reachable only through the
  retired paper dashboard (`paper/dashboard.py`, when a `momentum_live` context is set, which nothing sets); it
  is not what production serves.
- *Journal grouped by strategy?* No. It is one list, newest first, each line naming its strategy, with one
  portfolio total. The per-strategy totals are on Performance.

**Limits.**

- The reference reading exists only for Momentum plans, followed by `follow.py`. A Builder strategy's
  recommendation not taken has no reference follow: production reads « Ttttt · No reference », and the eleven new
  versions will read the same. For them, only executed trades will give a net figure.
- Of Momentum's 31 ended reference plans, 29 are `incomplete`: the follow was interrupted for a few seconds, the
  order of events in that gap is unknown, and the net is shown « — », never estimated. The reference reading is
  therefore mostly unknown today.
- A strategy with few trades gives a total that means little; no threshold is set, and none should be read into
  it.

## 2 · Lot by lot

| Lot | Verdict | Evidence (merged PR · tests · production) | Limit |
|---|---|---|---|
| **1 · Nothing distorts a decision** | Held with a stated limit | #899 (Markets: tradable plans only, Long/Short pills, leverage from the quote), #900, #902 (leverage ≤ 10× with liquidation beyond the stop; Journal and Performance list every closed trade), all 2026-10-13. In #950: #914 (the engine records each recommendation's trigger), #915 (candles kept for every open recommendation), #916 (Markets by open interest in dollars), #918–#920 (Signal line, trigger drawn on the chart at the signal's timeframe), #921 (decision status line), #922 (conditions re-read at each close), #923–#925 (trade page v6). #952 (bounded render), #956, #959. Tests: `test_strategies_trigger_record.py`, `test_trade_page_chart.py`, `test_trade_page_signal.py`, `test_trade_page_v6.py`, `test_markets_by_open_interest.py`, `test_strategies_recheck.py`, `test_strategies_kept_candles.py`, `test_trade_page_status_line.py`. Deployed. | « RR at the stop » was not built: Vincent's direction of 2026-10-13 (`openinterests-reviews/17-designer-review`) keeps the RR live and never replaces it; Markets is no longer ordered by RR; the stop's distance is shown; no amber threshold was set. The trade page reads spot values live (CVD 24h from Binance spot, book ±5 %). |
| **2 · Six comparable fiches** | Held with a stated limit | #905 (six fiches, 2026-10-13), #955 (status after roles and exits), #958 (eleven initial configurations and the seeding script, decisions D1–D11 accepted by Vincent on 2026-10-15). Tests: `test_strategies_initial_configurations.py` (each file passes the code's own checks, is created, saved and passes activation's checks in a scratch store, gets a verdict on recorded candles), `test_seed_strategy_drafts.py`. | Stale lines in the fiches, named in §5. The mandate's targeted determinism proof (« same verdicts with later candles appended ») exists for the range-width element (`test_strategies_range_width.py::test_the_same_verdict_with_later_candles_appended`), not for each of the eleven configurations. |
| **3 · Observed state** | Held | #926 in #950 (stacked #927, #928). Tests: `test_strategies_observed_register.py` (the register replays exactly active, observed, inactive), `test_strategies_observed_engine.py` (no recommendation, card or Markets row; no module of the order path reads the observed folder), `test_strategies_observed_page.py`. Mock-up validated by Vincent on 2026-10-14 with two decisions (list grouped by market; the gesture in the ⋯ menu), `openinterests-reviews/18-lot3-observed`. Deployed. | Never used in production: the activation register holds no `observe` event; Vincent activated the eleven versions directly (precision (b) of 2026-10-15: observing is recommended, not required). |
| **4 · The book before Confirm, the net R after** | Held with a stated limit | See C4. In #950: #931, #932, #934–#937, #938, #939; #906 (the per-position value cap is the allocated capital of Profile › Capital and risk). | Dropped by Vincent on 2026-10-14 (`19-lot4-book-netR`, revisions 2 and 3): the « Book » block on the order card (losses at the stops, Long · Short counts, margin) and the « All stops » line at Confirm (« le risque cumulé ira plus tard à l'écran Positions »); the conflict mark (C3). The reference reading is Momentum's only (C4). |
| **5 · Spot data** | Held with a stated limit | #907 (versioned lists), #908 (store and the comparable taker delta), #909 (Binance spot klines collector), #910 (Coinbase candles collector), #911 (Coinbase trades collector, `side` = maker side inverted), #912, #929 (trades-only run, per-market isolation, status file), #930 (aggregated signed taker flow, a library), #913 (`deploy/` unit, ratified). Tests: `test_spot_*.py` (10 files). Production: `openinterests-spot-trades.timer` active, every 5 minutes; 64 Coinbase products stored (1h, 4h, trades), 1.1 MB. No criterion reads spot data (`document.py::CATALOGUE`). | Only the Coinbase trades collector runs; the Binance klines and Coinbase candles collectors are built, not run (decision of 2026-10-14, #929), so no Binance spot history is stored and the trade page reads Binance spot live. The aggregated Binance + Coinbase flow is not displayed: its screens wait for Vincent's validation (parallel work named in the PILOTAGE update proposed in #965). |
| **6a · Criterion roles** | Held | See C1. | Momentum v6 has none (older version, fingerprint unchanged by design). |
| **6b · Rule after the fill** | Held | See C2. | No real position closed by a rule yet. |
| **6c · Other missing functions** | Held for what the candidates needed | Range width: #957 (decision D6; the base is the N closed candles before the signal candle; the signal candle never widens it), `test_strategies_range_width.py` (7 tests, including « the breakout candle never widens the base »). It qualifies candidates 1 and 2 (Vincent's precision (a)). Funding in the result: delivered by lot 4. | Not built: the BTC/ETH trend context (optional, decision D7), the 1h clock and the retest entry (set aside, D11), a lower-wick criterion (outside the mandate). |
| **7 · This conclusion** | — | This file. | The unaided comprehension session of a Long, a Short and a refusal (§1bis, « le test UX ») was not run as such; see §3. |

## 3 · Validations by journey, and the unaided test

The mandate asks for at most four real-screen sessions (UX-2, real screens at 400 and 1 280 px), one per
journey, and for the conclusion to cite each one. What the pinned manifests (`tests/fixtures/*/*/VALIDATED.json`)
and the reviews repository record:

| Journey | Date | What Vincent validated |
|---|---|---|
| Markets and the trade page | 2026-10-13 | Markets with tradable plans only, Positions, Long and Short (#899); leverage, Journal, Performance (#902); the campaign's scenario S3 (real screens at 400 and 1 280 px) |
| Markets and the trade page | 2026-10-14 | the v6 trade page on real screens (« ok validé », screens-v6b: #916, #918–#920, #923, #924); the trade card in white bold values only, the RR coloured on Markets, Positioning beside the card; the CVD wording; the status line (#921); the relative strength on two rows; the skeletons of #952 at 400 px |
| Strategy page, observed state | 2026-10-14 | the lot 3 mock-up, rendered by the real functions on a copy of production, with two decisions |
| Confirm with the portfolio block | 2026-10-14 | the block and the « All stops » line dropped; the funding row kept, value only |
| Position, close, Journal | 2026-10-14 | lot 4 « ok sur tout » (net per trade with its strategy; one trade per market named); lot 6b's card, page and close messages |
| Market page with the spot reading | 2026-10-14 | the trade page's Positioning (CVD 24h from Binance spot, book ±5 %); the aggregated Binance + Coinbase reading not yet shown |

**The unaided test** (« devant une recommandation, repérer sans aide le contexte, le déclencheur, l'entrée,
l'invalidation, la sortie prévue, l'effet sur ses positions et ce que Confirm enverra »): no session recorded
its hesitations and errors on a Long, a Short and a refusal. The validations above are approvals of screens,
not that test. The campaign's first recommendations from the eleven versions are a natural occasion for it.

## 4 · The six families in production

**Fact.** On 2026-10-15 between 11:11:59 and 11:13:54 UTC, Vincent activated version 1 of the eleven initial
configurations from the Builder (register `strategies/activations.jsonl`, `by: Vincent`, `via: builder`). Ttttt
v4 was deactivated at 11:10:51 UTC. Momentum Breakout Swing v6 stays active. Each registered fingerprint equals
the fingerprint of its file in `docs/strategies/configs/` computed with `document.py::fingerprint`: the versions
in service are the configurations as written, unedited. They run on the Testnet campaign
`strategies-testnet-2026-10-11` until 2026-10-18 18:00 UTC.

**First pass with the twelve active versions** (engine record of the 12:00 UTC close, written at 12:02 UTC):
12 strategies judged, 11 recommendations issued, all from the new versions:

- Pullback in a trend · Long: 4 (TIA, kPEPE, xyz:CL, xyz:NATGAS);
- Breakout after consolidation · Short: 3 (xyz:ORCL, xyz:HOOD, xyz:CRCL);
- Pullback in a trend · Short: 2 (PAXG, xyz:GOLD);
- Rejected breakout · Long: 2 (ARB, xyz:BRENTOIL);
- every other version, Momentum included: 0.

Markets not judged are named with their reason. Breakout · Short: 24, mostly a history too short for the
Daily EMA 200. The Rejected breakout versions skipped six rejections dated before their activation (« rejection
… before the strategy's activation »): nothing is recorded late. One pass is an observation of the circuit, not
of any family's quality.

| # | Family | Versions active | Status | What is missing or open | Fiche |
|---|---|---|---|---|---|
| 1 | Breakout after consolidation | Long, Short | Ready: composable and active | nothing blocking; a lower-wick criterion would let the Short require a close near its low (outside the mandate) | [fiche](../strategies/breakout-after-consolidation.md) |
| 2 | Expansion after compression | Long, Short | Ready: composable and active | no 1h clock, no retest entry (D11, set aside) | [fiche](../strategies/expansion-after-compression.md) |
| 3 | Pullback in a trend | Long, Short | Ready: composable and active | BTC/ETH trend context not built (optional, D7); no depth criterion in v1 | [fiche](../strategies/pullback-in-a-trend.md) |
| 4 | Rejected breakout (swing failure) | Long, Short | Ready: composable and active | the period-level variant is a later version (D8) | [fiche](../strategies/rejected-breakout.md) |
| 5 | Reversal after capitulation | Long | Ready: composable and active | the Short mirror (blow-off) not prepared (D1) | [fiche](../strategies/reversal-after-capitulation.md) |
| 6 | Deleveraging of an overloaded long | Short A (breakdown), Short B (sweep) | Ready: composable and active | the Long mirror (squeeze) not prepared (D1) | [fiche](../strategies/long-deleveraging.md) |

« Ready » means: its rules are defined, its thresholds chosen and marked hypotheses before any reading of
results (D2), its indispensable data present, and its version passes the code's own checks. It says nothing about
whether the family earns. Every threshold stays a hypothesis; a change is a new version.

**À constater au bilan du 2026-10-18, per family**: the recommendations issued, the abstentions where the fiche
expects them, a trade's path from Approve to exit when one is taken, a thesis exit if one occurs. A family that
gives no signal in these three days is **not declared failing for that reason alone** (Vincent's rule): a
consolidation breakout on Daily candles or a weekly-low capitulation may simply not occur in that window.

## 5 · Known stale lines, not corrected here

This pull request adds this one file. These lines contradict later decisions and are left for an ordinary
documentary PR:

- §10 of five fiches (expansion, pullback, rejected breakout, capitulation, deleveraging) ends with « the trader
  decides on the conflict mark », and §10 of the breakout fiche with « the conflict mark names both »; the mark
  was dropped on 2026-10-14.
- The breakout fiche still describes the 30-day proxy in §2b, §13 and §15, replaced by the range width on
  2026-10-15 (its §16 and the configuration say so).
- `docs/strategies/README.md` describes the eleven versions as « inactive drafts »; since 2026-10-15 11:13 UTC
  they are active (PILOTAGE update proposed in #965).

## 6 · Decisions left to Vincent

1. **Condition 3**: does the rule « one trade per market », named at the refusal, satisfy « choosing between
   concurrent signals », or does a mark come back once real pairs appear in the campaign?
2. **The reference reading for Builder strategies**: build a reference follow for recommendations not taken, or
   accept that the eleven versions are read on executed trades only.
3. **Momentum's incomplete reference follows** (29 of 31): accept « — », or decide how a gap of a few seconds is
   resolved.
4. **The unaided comprehension test**: hold it on the campaign's first recommendations, or accept the screen
   validations in its place.
5. **The cumulative risk on Positions**, announced when the « All stops » line was dropped: wanted, and when.
6. **Declaring the swing feature set complete** for the current scope, condition by condition — after the
   campaign report of 2026-10-18, which brings the observations marked above.
