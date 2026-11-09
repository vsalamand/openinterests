# Swing product mandate — conclusion (lot 7)

*Written 2026-10-15 by Claude (Opus), at Vincent's request of the same day: « la conclusion du mandat swing,
fondée sur le produit réellement livré et les six familles désormais présentes ». It answers the swing product
mandate, revision 4 (`docs/machine/SWING-PRODUCT-MANDATE.md`), condition by condition (§1bis) and lot by lot
(lots 1 to 6c). Revised the same day with Vincent's answers to the first draft (§0). Documentary, no capital.
Nothing here claims a profit: no backtest, no replay and no handful of trades shows that a strategy earns.*

**The mandate is CONCLUDED, with the explicit limits of §6** (Vincent, 2026-10-15). The campaign's observations
of §7 are appended after 2026-10-18 without reopening this conclusion.

**What was checked, and when.**

- Code and tests on `main` b9b75d5f.
- Production, read-only on the VPS on 2026-10-15 between 11:50 and 13:30 UTC:
  - the deployed commit is `13356c9a41b6ad33633adb2ff3cbb3a00347d082` (`git log -1` on the VPS, merge of #962);
  - the activation register, the approval and trader journals, the served Journal and Performance pages;
  - the spot collector's timer, the engine's pass records.
- « Merged » below means on `main`; « deployed » means in 13356c9a.

## 0 · Vincent's frame and answers, 2026-10-15

Frame:

- The context criterion reading BTC's or ETH's own trend is **optional**: it does not block closing the scope.
- The 1h clock was set aside (decision D11 of `docs/strategies/README.md`: Expansion after compression gets no
  1h clock and no retest entry).
- No new framing work.
- A family that gives no signal during the Testnet campaign is **not declared failing for that reason alone**.

Answers to the first draft of this conclusion:

1. **« One trade per market », named at the refusal, suffices** for the retained scope of « choosing between
   concurrent signals ».
2. **Deferred, explicitly**: the results of plans not taken for the Builder strategies (their reference reading),
   and the cumulative risk on Positions.
3. **Unknown values stay unknown**: the 29 incomplete Momentum reference follows stay « — ».
4. **Comprehension is observed on Vincent's real usage** — his Approve, Confirm and activation gestures and the
   corrections he raised in production since 2026-10-11 — not on a staged test.
5. **Conclude the mandate with explicit limits.**

## 1 · Final verdicts

| | Item | Final verdict |
|---|---|---|
| C1 | Knowing when not to trade | **Held**, with the limits of §6 |
| C2 | Managing the trade over several days | **Held**, with the limits of §6 — a thesis exit on a real position is a campaign observation (§7) |
| C3 | Choosing between concurrent signals | **Held for the retained scope**: « one trade per market », named at the refusal (Vincent, 2026-10-15); no conflict mark (Vincent, 2026-10-14) |
| C4 | Knowing what really earns | **Held for executed trades**, net of fees and funding, per strategy and for the portfolio; the reference reading of Builder strategies is deferred (§6) |
| UX | Understanding a recommendation without help | **Observed on real usage** (§3) |
| 1 | Nothing distorts a decision | **Held**, with the limits of §6 |
| 2 | Six comparable fiches | **Held** (stale lines corrected by #974) |
| 3 | Observed state | **Held** — built and tested, not used in production |
| 4 | The book before Confirm, the net R after | **Held as narrowed by Vincent**: net R after; the book and the conflict mark dropped (2026-10-14) |
| 5 | Spot data, Binance and Coinbase | **Held**, with the limits of §6 |
| 6a | Criterion roles | **Held** |
| 6b | Rule after the fill | **Held** |
| 6c | Other missing functions | **Held** for what the candidates needed (range width); BTC/ETH context optional, 1h clock set aside |

## 2 · The four conditions of the trader (§1bis)

### C1 · Knowing when not to trade — held

**What exists.** Each criterion of a new version carries a role: `context`, `trigger` or `abstain` (lot 6a,
« criterion roles »). The evaluation is unchanged: every criterion must pass. An abstention is stored as its exact
complement: the author writes « ADX ≥ 25 », the version stores « below 25 ». The trade page, the Telegram card and
the Builder show three rows: « Context », « Trigger », « Abstains when ».

**Evidence.**

- Merged and deployed in #950 (release of 2026-10-14, integrating the stacked PRs #942, #943, #944).
- Guarded by `tests/test_strategies_criterion_roles.py`:
  - an old version keeps its fingerprint and has no role;
  - an abstention reads as the exact complement;
  - an undecidable abstention blocks as unknown, never as a pass.
- Also guarded by `tests/test_roles_references.py`, `tests/test_trade_page_roles.py` and
  `tests/test_strategies_builder_roles.py`.
- Pinned references `rec-card-roles` and `rec-trade-page-conditions-roles`, validated by Vincent on 2026-10-14
  (« La révision 2 du lot 6a me convient pour le reste », mock-up `openinterests-reviews/20-lot6a-roles`).
- Production: the eleven active versions each carry 3 or 4 abstention criteria (`docs/strategies/configs/`,
  whose fingerprints equal the register's, §4).

### C2 · Managing the trade over several days — held

**What exists.** A rule after the fill (lot 6b), frozen in the version's fingerprint and shown before Approve:

- `hold` (the default when absent): the position is kept until the stop or the Target;
- `time_exit`: the position is closed N closes of the entry's timeframe after the fill;
- `structural_exit`: the position is closed on a close of the entry's timeframe (4h or Daily) beyond a named level.

At the close, the engine writes « thesis invalid » on the recommendation's events. The trader alone closes,
reduce-only, through `close_position`. The exit reads « Thesis exit » or « Time exit » in the close message and in
the Journal. There is no trailing stop.

**Evidence.**

- Merged and deployed in #950 (stacked PRs #940, #941, #945).
- Its visible part was validated by Vincent on 2026-10-14 (mock-up `openinterests-reviews/21-lot6b-after-fill`).
- Targeted mutations: 16 of 17 killed (#950).
- Guarded by `tests/test_after_fill_engine.py`:
  - « thesis invalid » on the first close beyond the level, never on a wick;
  - a level not read issues nothing, never a silent hold.
- Guarded by `tests/test_after_fill_trader.py`:
  - a time exit closes at the N-th close and not before;
  - a hold never closes;
  - a short under a time exit is bought back reduce-only;
  - an incomplete close says what remains open.
- Also guarded by `tests/test_after_fill_visible.py` and `tests/test_after_fill_references.py`.
- Production:
  - 9 of the 11 active versions carry `structural_exit`: on the broken level for candidates 1, 2 and 6A, on the
    swept level for 4, 5 and 6B;
  - the two Pullback versions carry `hold`;
  - no version uses `time_exit` (decision D4: any N would be a guess);
  - the first trade of the new families, #100 kPEPE Long (Pullback in a trend · Long), runs under `hold` (§3).

### C3 · Choosing between concurrent signals — held for the retained scope

**What the mandate asked.** A conflict mark on Markets, the card and the page when two open recommendations aim
at the same market.

**What Vincent decided.**

- 2026-10-14 (`openinterests-reviews/19-lot4-book-netR`, revision 2; PR #933 closed): « Plus de marque Conflict :
  RSR Long et RSR Short sont deux recommandations concurrentes, pas une erreur. […] La règle un trade par marché
  reste : quand un trade occupe le marché, le second ordre est refusé, raison dans la ligne de statut de la
  décision. »
- 2026-10-15: this rule, named at the refusal, suffices for the retained scope.

**What exists.**

- Markets lists no plan on a market where a position is open, whatever its strategy (#899).
- The refusal names the rule in one family of words, on the page status, the Telegram card and the no-trade
  message: « one trade per market · #59 open on INJ ».
  - Delivered by #938, in #950; validated « ok sur tout » on 2026-10-14.
  - Guarded by `tests/test_one_trade_per_market.py`.
  - The absence of the mark is guarded by
    `tests/test_trade_page_lot4.py::test_no_conflict_mark_on_the_page_nor_on_markets`.
- Each fiche states its posture facing a concurrent signal in its §10 (aligned by #974).

### C4 · Knowing what really earns — held for executed trades

**What exists.**

- An executed trade's net R counts the fills, their fees and the funding really paid or received. The funding is
  read by `userFunding` between the first entry fill and the last exit fill.
- The denominator is unchanged: filled quantity × |average fill − initial stop|.
- Performance shows, per strategy and for the portfolio, two readings never summed — « Executed · net » and
  « Reference · net » — with the count beside every total.
- The Journal lists each closed trade net, its strategy named on its line, with one portfolio total.
- Before the order, the trade card shows the funding as « ≈ $x per day » on the order's network, never a total.

**Evidence.**

- Merged and deployed in #950 (stacked PRs #931, #932, #934–#937, #939); validated by Vincent on 2026-10-14
  (« ok sur tout »).
- Guarded by `tests/test_net_r.py`: only the trade's coin is counted, between first entry and last exit; unread
  funding is unknown, never zero.
- Was guarded by `tests/test_ledger_two_readings.py` (a strategy's total is the sum of its trades, the portfolio's
  the sum of the strategies, never summed): that ledger had no caller left and left `main` with its test on
  2026-11-09 (tag `code-before-cleanup-2026-11-09`).
- Also guarded by `tests/test_trades_net.py`, `tests/test_close_message_net.py`,
  `tests/test_journal_performance_net.py`, `tests/test_order_funding.py` and `tests/test_trade_page_lot4.py`.
- Production, `paper/site/performance.html` as served (written 2026-10-15 02:24 UTC):
  - Executed · net: −$35.67 over 9 trades, −9.0R, 0 unknown;
  - per strategy: Momentum Breakout Swing −$18.37 over 5 trades (−5.2R), Ttttt −$17.30 over 4 trades (−3.8R);
  - Reference · net: +$1.36 over 31 plans, of which 29 unknown.

  These figures describe the Testnet account. They say nothing about any strategy's worth.

**Answers to the questions asked.**

- *Does Performance read all strategies or only Momentum?* All strategies. The served page is
  `trades.performance_net`. The former function `web.performance_body` (« Momentum only ») is still in the code,
  but it is reachable only through the retired paper dashboard (`paper/dashboard.py`, when a `momentum_live`
  context is set, which nothing sets). Production does not serve it.
- *Is the Journal grouped by strategy?* No. It is one list, newest first, each line naming its strategy, with one
  portfolio total. The per-strategy totals are on Performance.

## 3 · Comprehension, observed on real usage

Vincent's rule of 2026-10-15: comprehension is observed on his real gestures and corrections in production since
2026-10-11, not on a staged test. What the production records show:

**Gestures on recommendations** (approval register `approval/decisions.jsonl`, trader journal
`testnet/trades.jsonl`):

- Cards opened from Telegram: 15 since 2026-10-11 (`approval/cartes.jsonl`).
- Approvals: 8 — #56 WLD, #59 INJ, #60 ALGO, #70 TIA, #76 PYTH, #77 PYTH, #78 RENDER and #100 kPEPE.
- Declines: none recorded in that window. The plans he did not want expired by themselves.
- Confirmed orders that reached Testnet: 7, each acknowledged (« ack »):
  - #56 WLD (2026-10-11 11:16 UTC) and #60 ALGO (16:07);
  - #70 TIA (2026-10-12 08:57) and #76 PYTH (20:20);
  - #77 PYTH (2026-10-13 09:29) and #59 INJ (12:17);
  - #100 kPEPE (2026-10-15 12:15).
- Refused at the send: #78 RENDER, 2026-10-13 09:30 UTC, because the free margin did not cover the position. The
  refusal was said, and nothing was sent.
- #100 kPEPE Long, Pullback in a trend · Long:
  - issued at the 12:00 UTC pass, approved at 12:10 UTC, filled at 12:15 UTC: 34 013 kPEPE at an average of
    0.003947;
  - the stop at 0.00381 and the Target were placed reduce-only and acknowledged;
  - still open at 13:30 UTC.

  It is the first trade of the six families, decided within 15 minutes of their first recommendations.

**Gestures on strategies** (activation register `strategies/activations.jsonl`):

- Ttttt v3 replaced by v4 on 2026-10-12.
- Ttttt v4 deactivated on 2026-10-15 at 11:10 UTC.
- The eleven initial versions activated one by one between 11:11:59 and 11:13:54 UTC.

**Corrections raised, dated** (pinned manifests `tests/fixtures/*/*/VALIDATED.json`, reviews
`openinterests-reviews/16` to `21`):

| Date | Correction or decision |
|---|---|
| 2026-10-13 | the RR stays and is never replaced by « At the stop »; Markets no longer ordered by RR; no label in the price axis; « n of n · detected » removed |
| 2026-10-13 | the trade block's Risk line removed (Profile › Capital and risk) |
| 2026-10-14 | trade card: white bold values only, every grey line removed; the RR coloured on Markets; the strategy on its own line; Positioning beside the trade card on desktop |
| 2026-10-14 | CVD: « Binance spot » removed from the tile, the volume share small and grey; book: « bids − asks » removed |
| 2026-10-14 | relative strength on two rows, BTC and ETH, never against the asset itself |
| 2026-10-14 | the status line's words (« Declined », « Approved · confirm to send », « New figures · confirm again ») |
| 2026-10-14 | no conflict mark; no book on the order card; no « All stops » line at Confirm |
| 2026-10-14 | the Observed list grouped by market; Observe in the ⋯ menu |
| 2026-10-14 | the funding colours inverted: negative red, positive green |
| 2026-10-15 | the range width qualifies the consolidation; observing is recommended, not required |

**Reading.** Each of the 8 approvals ended in an acknowledged order (7) or a refusal at the send with its reason
said (1). The recorded corrections bear on wording, on the order of values and on their weight; none records a
plan that was misread.

**What these records cannot show.** These records show gestures, not hesitations: a doubt that left no correction
is not visible here.

## 4 · Lot by lot

| Lot | Final verdict | Evidence (merged PR · tests · production) |
|---|---|---|
| **1 · Nothing distorts a decision** | Held | **Merged on 2026-10-13:** #899 (Markets: tradable plans only, Long/Short pills, leverage from the quote), #900, #902 (leverage ≤ 10× with the liquidation beyond the stop; Journal and Performance list every closed trade). **In #950:** #914 (the engine records each recommendation's trigger), #915 (candles kept for every open recommendation), #916 (Markets ordered by open interest in dollars), #918–#920 (Signal line; the trigger drawn on the chart at the signal's timeframe), #921 (decision status line), #922 (conditions re-read at each close), #923–#925 (trade page v6). **Later:** #952 (bounded render), #956, #959. **Tests:** `test_strategies_trigger_record.py`, `test_trade_page_chart.py`, `test_trade_page_signal.py`, `test_trade_page_v6.py`, `test_markets_by_open_interest.py`, `test_strategies_recheck.py`, `test_strategies_kept_candles.py`, `test_trade_page_status_line.py`. Deployed. « RR at the stop » was replaced by Vincent's direction of 2026-10-13: the RR stays live and the stop's distance is shown. |
| **2 · Six comparable fiches** | Held | #905 (six fiches, 2026-10-13), #955 (status after roles and exits), #958 (eleven initial configurations and the seeding script; decisions D1–D11 accepted by Vincent on 2026-10-15), #974 (stale lines aligned). **Tests:** `test_strategies_initial_configurations.py` checks that each file passes the code's own checks, is created and saved, passes activation's checks in a scratch store, and gets a verdict on recorded candles. Also `test_seed_strategy_drafts.py`. |
| **3 · Observed state** | Held | #926 in #950 (stacked #927, #928). **Tests:** `test_strategies_observed_register.py` (the register replays exactly active, observed, inactive); `test_strategies_observed_engine.py` (no recommendation, card or Markets row; no module of the order path reads the observed folder); `test_strategies_observed_page.py`. Mock-up validated by Vincent on 2026-10-14. Deployed. |
| **4 · The book before Confirm, the net R after** | Held as narrowed by Vincent | See C4. In #950: #931, #932, #934–#939. #906: the per-position value cap is the allocated capital of Profile › Capital and risk. The book on the order card, the « All stops » line and the conflict mark were dropped by Vincent on 2026-10-14. |
| **5 · Spot data** | Held | #907 (versioned lists), #908 (store and the comparable taker delta), #909 (Binance spot klines collector), #910 (Coinbase candles collector), #911 (Coinbase trades collector; `side` is the maker's side, inverted), #912, #929 (trades-only run, per-market isolation, status file), #930 (aggregated signed taker flow, as a library), #913 (`deploy/` unit, ratified). **Tests:** `test_spot_*.py` (10 files). **Production:** `openinterests-spot-trades.timer` active every 5 minutes; 64 Coinbase products stored (1h, 4h, trades), 1.1 MB. No criterion reads spot data (`document.py::CATALOGUE`). |
| **6a · Criterion roles** | Held | See C1. |
| **6b · Rule after the fill** | Held | See C2. |
| **6c · Other missing functions** | Held for what the candidates needed | Range width: #957 (decision D6). The base is the N closed candles before the signal candle; the signal candle never widens it. `test_strategies_range_width.py` has 7 tests, including « the breakout candle never widens the base » and « the same verdict with later candles appended ». The funding in the result was delivered by lot 4. |

## 5 · The six families in production

**Activation.**

- On 2026-10-15 between 11:11:59 and 11:13:54 UTC, Vincent activated version 1 of the eleven initial
  configurations from the Builder (register `strategies/activations.jsonl`, `by: Vincent`, `via: builder`).
- Ttttt v4 was deactivated at 11:10:51 UTC. Momentum Breakout Swing v6 stays active.
- Each registered fingerprint equals the fingerprint of its file in `docs/strategies/configs/`. The versions in
  service are the configurations as written, unedited.
- They run on the Testnet campaign `strategies-testnet-2026-10-11` until 2026-10-18 18:00 UTC.

**First pass with the twelve active versions** (engine record of the 12:00 UTC close; the pass ran from 12:02:00
to 12:11:25 UTC): 12 strategies judged, 11 recommendations issued, all from the new versions.

- Pullback in a trend · Long: 4 (TIA, kPEPE, xyz:CL, xyz:NATGAS).
- Breakout after consolidation · Short: 3 (xyz:ORCL, xyz:HOOD, xyz:CRCL).
- Pullback in a trend · Short: 2 (PAXG, xyz:GOLD).
- Rejected breakout · Long: 2 (ARB, xyz:BRENTOIL).
- Every other version, Momentum included: 0.
- The markets that could not be judged are named with their reason: 24 for Breakout · Short, mostly a history too
  short for the Daily EMA 200.
- The Rejected breakout versions skipped six rejections dated before their activation, so nothing is recorded
  late.

One pass shows that the circuit works. It says nothing about any family's quality.

| # | Family | Versions active | Status | Open, not blocking | Fiche |
|---|---|---|---|---|---|
| 1 | Breakout after consolidation | Long, Short | Ready, active | a lower-wick criterion for the Short (outside the mandate) | [fiche](../strategies/breakout-after-consolidation.md) |
| 2 | Expansion after compression | Long, Short | Ready, active | no 1h clock, no retest entry (D11) | [fiche](../strategies/expansion-after-compression.md) |
| 3 | Pullback in a trend | Long, Short | Ready, active; first trade #100 | BTC/ETH trend context (optional, D7); no depth criterion in v1 | [fiche](../strategies/pullback-in-a-trend.md) |
| 4 | Rejected breakout (swing failure) | Long, Short | Ready, active | the period-level variant, a later version (D8) | [fiche](../strategies/rejected-breakout.md) |
| 5 | Reversal after capitulation | Long | Ready, active | the Short mirror (blow-off) not prepared (D1) | [fiche](../strategies/reversal-after-capitulation.md) |
| 6 | Deleveraging of an overloaded long | Short A (breakdown), Short B (sweep) | Ready, active | the Long mirror (squeeze) not prepared (D1) | [fiche](../strategies/long-deleveraging.md) |

« Ready » means four things:

- its rules are defined;
- its thresholds were chosen and marked hypotheses before any reading of results (D2);
- its indispensable data are present;
- its version passes the code's own checks.

It says nothing about whether the family earns. Every threshold stays a hypothesis; a change is a new version.

## 6 · Limits

### Deferred by Vincent (2026-10-15)

- **The results of plans not taken for the Builder strategies.** The reference reading exists only for Momentum
  plans, followed by `follow.py`. A Builder strategy's recommendation that was not taken has no reference follow:
  production reads « Ttttt · No reference », and the eleven versions will read the same. Until this is decided,
  only executed trades give them a net figure.
- **The cumulative risk on Positions.** It was announced when the « All stops » line at Confirm was dropped
  (2026-10-14).

### Known limits

**Unknown values.**

- 29 of Momentum's 31 ended reference plans are `incomplete`. A follow interrupted for a few seconds leaves the
  order of events unknown, so the net reads « — » and is never estimated (Vincent, 2026-10-15: it stays unknown).

**Order path.**

- **A recommendation of a version out of service could still become an order.**
  - Found on 2026-10-15 while preparing the campaign review. No step between the proposal and the order reads the
    activation register.
  - Ttttt v4 was deactivated at 11:10:51 UTC while five of its proposals were live and undecided: #89 GRASS, #90
    ONDO, #91 PAXG and #92 ZRO (valid until 2026-10-16 00:00 UTC), and #93 AERO (valid until 04:00 UTC).
  - An Approve and a Confirm on one of them would have become a Testnet order.
  - Fix: #976 (« Trader: never send a recommendation whose version is out of service »). It carries the `stop`
    label: it is on the order path and in the GO's fingerprint, so deploying it closes the campaign, and
    deploying it is Vincent's decision.
  - Until then, the defect is avoided by not approving those five proposals; they expire on their own.

**Engine capacity.**

- **The engine's capacity is bound by the Hyperliquid read quota.**
  - The first pass with twelve versions ran 9 min 25 s (12:02:00 to 12:11:25 UTC) for 28.8 s of CPU.
  - The pass waits on the shared Hyperliquid read budget, about 885 weight a minute (measured on the VPS on
    2026-10-15, #977), not on the processor.
  - #977 cuts the pass's CPU by 69 % on a local fixture but does not shorten it (`stop` label, engine in the GO's
    fingerprint).
  - Each version or market added lengthens the pass: a recommendation is issued minutes after its close, never
    before the pass ends.

**What the product shows and does not show.**

- Two open recommendations on one market are listed side by side with no mark. The rule decides only at the
  order (C3).
- An active version that abstains on a market leaves no record of the abstention. The pass record lists only the
  recommendations issued and the markets that could not be judged; only an observed version lists its verdicts
  with their reasons.
- Momentum Breakout Swing v6 is an older version: it has no roles and no rule after the fill (hold).
- The Journal is not grouped by strategy. The per-strategy totals are on Performance.
- The observed state has never been used in production. Vincent activated the eleven versions directly
  (precision (b): observing is recommended, not required).

**Not built.**

- The BTC/ETH trend context (optional, D7). The 7-day strength against BTC and ETH is shown, never judged.
- The 1h clock and the retest entry (set aside, D11).
- A lower-wick criterion (outside the mandate).
- The Short mirror of candidate 5 and the Long mirror of candidate 6 (D1).

**Spot data.**

- Only the Coinbase trades collector runs. The Binance spot klines and Coinbase candles collectors are built but
  not run (decision of 2026-10-14, #929), so no Binance spot history is stored and the trade page reads Binance
  spot live.
- The aggregated Binance + Coinbase flow is not displayed: #975, screens to be validated before deployment.

**Proofs and evidence.**

- The targeted determinism proof (« same verdicts with later candles appended ») exists for the range-width
  element, not for each of the eleven configurations. Each configuration is evaluated on recorded candles with
  every criterion computed.
- The rule after the fill has not yet closed a real position.
- The trader journal labels the protective orders of #100 kPEPE (stop, Target, their acknowledgements) with the
  candidate `paper:momentum-breakout-swing`, while its entry lines read `rec:pullback-trend-long`. This is to be
  checked at the review; nothing in the order's figures depends on it.

**Figures.**

- A strategy with few trades gives a total that means little. No threshold is set, and none should be read into
  it.

## 7 · Campaign items appended after 2026-10-18, without reopening this conclusion

The campaign review of `strategies-testnet-2026-10-11` (until 2026-10-18 18:00 UTC) appends here, as dated
observations:

- Per family: the recommendations issued and the abstentions where the fiche expects them. A family with no signal
  in the window is **not declared failing for that reason alone**: a Daily consolidation breakout or a weekly-low
  capitulation may simply not occur in three days.
- Per trade of the six families: the decision, the order sent, the fill, the protection, the exit and the net
  result read on Testnet. This includes #100 kPEPE, under `hold`.
- A thesis exit, if the market gives one: the record « thesis invalid », the reduce-only close, the remaining
  stop, the Journal's « Thesis exit ».
- Real concurrent pairs on one market, if they appear, and the refusals « one trade per market » that they
  caused.
- The five Ttttt proposals of the defect fixed by #976: expired without an order, or not.
- The engine's pass durations across the campaign, against the 4h close.
- The candidate label of the protective orders (§6).
