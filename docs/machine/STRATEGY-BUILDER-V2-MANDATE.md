# Strategy Builder v2 — the builder's mandate

*Vincent's review of the delivered Strategy Editor (2026-10-08, seven points),
ChatGPT's review the same day, the product-design proposal and the clickable
mock-up v2 validated in direction by Vincent with three corrections, then
his decision of the same day — no themes; the Screener shows together every
plan of the strategies in service — all consolidated into one autonomous
mandate for Opus. Merging the pull request
that adds this file requires Vincent's explicit ratification; deploying what
it builds is a separate decision of his (§9). Every user-facing text is in
English.*

**Reference mock-up**: the artifact "Strategy Builder v2"
(claude.ai/artifact/Wcrw4M8oMNwc5gxEytiRFM, **version 4**, 2026-10-08) and its
copy in `openinterests-reviews/11-strategy-builder-v2/` (`index.html`, commit
`dbd81eb`). Its phone and desktop views, its Screener with two strategies on
example data and its availability map are the journey and the scope the delivery is compared with
(§7.7).

## 0 · What it is, and what it is not

**The job.** Turn the delivered Strategy Editor (an editor of rule documents)
into a **Strategy Builder** (a catalogue the admin checks): criteria by
family, each with its timeframe or window, its comparison and its value; key
levels as named conditions; risk typed freely in a draft; what a strategy
would produce; a preview attached to what it simulated; a Screener that shows
together the plans of every strategy in service, each naming the strategy and
the version that produced it. Built on what exists: the strategy store, versions and diff, the
three-state evaluator, the plan template, the preview, the editor process and
its deployment (`docs/machine/STRATEGY-EDITOR-MANDATE.md`, merged #756;
delivered #760–#788, deployed 2026-10-07).

**Not in it.** No strategy activation; no change to the trader, its orders,
its sizing or its gates; no change to the execution limits; no real alert; no
new external data source; no themes; no multi-strategy engine; no strategy
put in service other than Momentum Breakout Swing; no Testnet or Mainnet
action. The Testnet campaign and its GO are untouched: no module that decides
an order changes (`campaign.MODULES`, the machine layer).

## 1 · The journey (what Vincent can do on real screens)

1. Open the **Screener**: every plan produced by the strategies in service,
   together, with no filter by strategy; each plan and each open position
   names its strategy and version; two strategies on one asset make two
   plans. Today only Momentum Breakout Swing is in service.
   Open **Strategies**: the list of strategies, each with its version, its
   output and its three states.
2. Open a strategy: a **sticky top bar** with its name, its states, **Preview**,
   **Save** and a "⋯" menu (Discard changes, Versions and differences,
   Duplicate, and "Activate…", which only says activation is a separate
   decision).
3. In **Criteria**, browse the full catalogue by family, check a criterion,
   choose its timeframe or window, its comparison and its value (preset
   ranges included); active criteria show as removable chips; a search filters
   the catalogue.
4. In **Key levels**, build conditions as sentences: "The 4H candle closes
   above the previous high of the week"; no live matrix in the journey (one
   link to inspect a contract's values).
5. In **Risk**, type any value; the effect is shown on an example; a value
   beyond what the trader executes today is marked in amber and saved.
6. In **What it would produce**, choose Watchlist or Trade plan (Alert shown,
   "not yet").
7. Run a **Preview** on a chosen sample; read per market and per criterion
   the verdict; edit, see the result kept and marked outdated; Save, see it
   still outdated until a new run.
8. Save versions, read their differences, and verify nothing changed on
   Testnet.

## 2 · Fixed decisions (not to be reopened)

1. **Three states, never merged**: *saved* (an immutable version), *simulated*
   (a preview, dated, on a draft or a version), *activated* (outside this
   page, a separate decision with its checkpoint). Watchlist, Trade plan and
   Alert describe a potential output, never an activation.
2. **No themes. The Screener has no filter by strategy**: it shows together
   every plan really produced by the strategies *in service*, and the open
   positions. A draft, a saved version not in service, or a preview never
   appears in it. Each plan and position names the strategy and the version
   that produced it. Two strategies proposing the same asset make **two
   distinct plans** — no merging of signal, result or risk. A multi-strategy
   engine is out of scope; this delivery puts no other strategy in service
   and changes no order.
3. **A preview is attached to what it simulated**: the settings (the
   document's fingerprint), the sample, the data instants and the read
   instant are stored with its result. After any edit, the previous result
   stays visible, marked *outdated* with the reason; after Save, it stays
   outdated until a new run — never presented as the saved version's result
   if that version was not simulated as such.
4. **Configurable ≠ computed.** The catalogue shows, per criterion and per
   timeframe, whether the product *computes* it today. A criterion can be
   configured in a draft before its computation is delivered; the preview
   then gives it **no verdict** ("not computed yet") and the market is
   *incomplete*, never passing. A computation becomes *computed* only when
   its code is merged with its proof (§7.2); the status is read from one code
   registry, never from a page.
5. **Risk is free in a draft; execution limits are unchanged.** The document
   accepts any positive value (the `RISK_BOUNDS` refusal goes); the page
   shows, beside each field, what the trader executes today, read from the
   code (`plans.RISK_FRACTION_V3` and `testnet.RISK_FRACTION`: 1 % per plan;
   `plans.MAX_STOP_DISTANCE`: stop at most 10 %; six plans per detection;
   exposure caps 1.5 % per instrument and 3 % for the book, alert only), and
   marks a value beyond it in amber. The document bounds of the delivered
   editor (2 %, 15 %, 4.5 %) were never execution limits. No order path reads
   a document (the existing guard test stays).
6. **No new external source** before the inventory of existing bricks
   (`docs/BRIQUES.md`): Long/short ratio (Binance adapter at the legacy tag)
   and market cap (CoinGecko brick) are shown as *existing brick, to
   requalify*; liquidations as *new source*; none is offered as configurable.
7. **The preview shows its real sample and its time** ("1 of 6 pass in this
   sample — not the whole market"); never a continuous count of the market.
8. **The A–B–C structure outside 4h is a signal change**, not a timeframe
   option: shown as "signal to define", configurable, never computed in this
   delivery.

## 3 · The catalogue and what this delivery computes

The availability map of the mock-up is the scope. Data: Hyperliquid candles
(the shared pacer), the 5-minute asset-context captures, the existing
Binance USDⓈ‑M klines reader.

| Family | Criterion | Computed today | Computed by this delivery | Not computed (shown) |
|---|---|---|---|---|
| Trend | Close vs EMA 21/50/200; 20-period high breakout | 1D | 15m, 1h, 4h, 12h, 1W | — |
| Momentum | RSI 14; ADX 14 | 1D | 15m, 1h, 4h, 12h, 1W | — |
| Price change | over a window | 24h, 7d | 1h, 4h, 30d | — |
| Volume | notional over a window; change vs previous window | 24h (notional) | 1h, 4h, 7d; change 1h, 4h, 12h, 24h (named an estimate, volume × close) | — |
| Open interest | change vs the window before | 24h, 72h | 1h, 4h | 7d, 30d: *needs longer history* (captures kept 7 days) |
| Funding | rate now; 24h average | now | 24h average | — |
| Structure | A–B–C confirmed | 4h | — | 15m, 1h, 12h, 1D, 1W: *signal to define* |
| Relative strength | beats BTC or ETH | 24h, 7d | 4h | — |
| Candle | body / range; upper wick / range | 1D | 15m, 1h, 4h, 12h, 1W | — |
| Divergence | price / RSI / CVD | 4h, 1D (Watch only) | 1h | — |
| Key levels | candle close vs a named level | 4H close | 1H and 1D closes | — |
| Market data | market cap, OI/market cap, long/short | — | — | *existing brick, to requalify* |
| Market data | liquidations | — | — | *new source* |

Every computed value uses **closed candles only**, states its data instant
and its undecidable cases (too little history, a candle not served, a missing
capture), and is **one function per indicator with the timeframe as a
parameter** — never a copy per timeframe. Extending the capture retention
beyond 7 days is a separate proposal (storage on the VPS), not in this
delivery.

## 4 · The document

- A criterion becomes `{metric, window, comparison, values, params}` where
  `window` is a timeframe or a lookback; the existing elements map onto it
  one to one. **Documents saved by the delivered editor stay readable and
  their fingerprints unchanged**: Momentum Breakout Swing v1–v4 keep their
  sha256, and the equivalence proof of #765 still holds on the 32 recorded
  detections.
- Key-level conditions: `{candle, how, level, period}` ("4H", "closes above",
  "previous high", "week"); the existing `level.key` criteria read as such.
- The output keeps its kinds (`watch`, `plan:4h-structure-long`); `alert`
  stays not editable. The page names them Watchlist, Trade plan and Alert.

## 5 · The pages

As in the mock-up, phone and desktop:

- **Screener** (the home page, validated 2026-10-05): the strategy selector in
  its header goes; each plan row and each position row gains the strategy's
  name and version; the rows of different strategies on one asset stay
  distinct. The strategy and version of a plan are those it was issued under:
  its `specialist` and the version in force at its issue instant (the rule the
  versions page already uses); recording them at issuance would touch the
  detection and is not in this delivery.
- **Strategies** (`/strategies/`): the list of strategy cards with their three
  states and their last preview (time, outdated or not), "+ New strategy".
- **Builder** (`/strategies/<id>/edit/`): sticky top bar (name, states,
  Preview, Save, ⋯), four sections (Criteria, Key levels,
  Risk, What it would produce) as a rail on desktop and tabs on the phone; the
  preview as a side panel on desktop and a bottom sheet on the phone. No
  engine vocabulary on screen (`cur_mid`, "Passes when the value is",
  "where", bound paragraphs).
- The version page, the versions list and their diff stay; the diff reads the
  new criterion shape.

## 6 · Lots

| Lot | Content | Lines (estimate) |
|---|---|---|
| 1 | Document v2 shape (window, level conditions), reading the delivered documents unchanged, `RISK_BOUNDS` refusal removed with execution limits read from code, the computation registry (configurable vs computed) | 350–450 |
| 2 | Candle indicators by timeframe: EMA, breakout, RSI, ADX, change, body and wick, relative strength 4h; evaluator wiring; proofs (§7.2) | 500–650 |
| 3 | Window metrics: volume and its change, open interest 1h/4h from the captures, funding 24h average, divergence 1h, key-level closes on 1H and 1D | 400–550 |
| 4 | The builder page: top bar, sections, catalogue, chips, presets, key-level sentences, free risk with the effect and the amber marks, output | 700–850 |
| 5 | The preview attached to what it simulated (stored snapshot, outdated after edit and after Save), panel and bottom sheet, "not computed yet" and "incomplete" | 350–450 |
| 6 | The Screener of the strategies in service: no strategy selector, strategy and version on each plan and position, one row per strategy and asset; the two-strategy proof on example data | 150–250 |

About 2 450–3 200 lines, tests included, in 9 to 13 pull requests under the
300-line target (450 hard refusal). Line counts are measured on the diff.

## 7 · Proofs the builder owes — acceptance

1. **Nothing regresses**: the delivered strategy suites stay green; Momentum
   v1–v4 fingerprints unchanged; the equivalence proof of #765 still holds;
   the guard tests (no order path reads a document, no message path from a
   strategy) still pass and now also cover the new modules.
2. **Each computation is proven before it is marked computed**: the existing
   Daily values equal through the new parameterised function (`rsi_last`,
   `adx_last`, the EMA, the changes); each new timeframe cross-checked on
   three contracts (BTC, AVAX, TAO) against an independent implementation —
   TradingView's `ta.rsi`, `ta.ema`, `ta.dmi` run by PineTS on the same
   Hyperliquid candles — to the stated precision; open-interest windows
   against hand-derived values from recorded captures; a forming candle never
   read; each undecidable case tested.
3. **Configurable ≠ computed**: a criterion whose computation is not
   registered gives no verdict in the preview and makes the market
   *incomplete*; marking it computed without its proof fails a test.
4. **Preview attachment**: a preview stores the document's fingerprint, the
   sample and the instants; an edit makes it outdated with its reason and
   keeps its result; Save keeps it outdated; a new run replaces it.
5. **Risk**: any positive value saved in a draft (4.5 % per plan included);
   the amber mark shown exactly when a value exceeds the execution limit read
   from code; the trader's behaviour unchanged (its modules untouched, its
   GO's module digest identical before and after).
6. **The Screener of the strategies in service**, proven on example data (a
   fixture where a second, invented strategy is in service): its plans and
   Momentum's appear together; the same asset under two strategies gives two
   rows, each with its own entry, stop, Target, risk and page; a draft, a
   saved version not in service and a preview never appear; the open
   positions stay; with Momentum alone (today), every plan row reads exactly
   as before apart from the strategy line and the selector's removal. The
   Screener is a validated page: its new fingerprints wait in `CANDIDATE.json`
   for Vincent's visual validation.
7. **Real screens**: the journey of §1 played on this Mac against a read-only
   copy of the VPS data and live public reads, captured at 400 px and
   1 280 px beside the mock-up's states (the Screener; the strategies list; builder with a
   draft; a criterion on a new timeframe; a criterion configurable but not
   computed; key-level sentences; risk at 4.5 % in amber; output; a preview,
   then outdated after an edit and after Save), each difference named.
   Deposited in `openinterests-reviews/11-strategy-builder-v2/real-screens/`.

## 8 · Budget and cuts

9 to 13 pull requests, 7 to 9 builder days, 1.5× slip admitted, **stop line
day 13**. May cut, in this order: the 15m and 12h timeframes; the divergence
on 1h; the 30-day price change; the presets. May never cut: the three states,
configurable ≠ computed, the preview attachment, closed candles only, the
fingerprints of the delivered documents, the guards, the free risk with the
execution limits shown.

External cost: none. Hyperliquid reads under the shared pacer; PineTS runs on
this Mac for the proofs only.

## 9 · Permissions, autonomy, the one checkpoint

**Opus may, without coming back**: choose the implementation; create branches
and push; open and merge pull requests under `docs/LIVRAISON.md` (result,
risk, proof; green CI; no exclusion touched); read the VPS data read-only by
copy; run previews on this Mac; deposit captures in `openinterests-reviews`
(pushed to `main`, verified on `origin/main`).

**Opus may not**: deploy to the VPS or restart a service; change a module that
decides an order or the trader's limits; activate a strategy; send any
message; add an external source; update `VALIDATED.json` for a visible page
before Vincent's visual validation; change the scope, the budget or the
authority of this mandate.

**Early escalation** only for: an equivalence or fingerprint failure on the
delivered documents that is not a new-code defect; a computation whose
independent cross-check disagrees beyond its stated precision after one
investigation; a scope or budget change.

**The one checkpoint**: the real-screen session (§7.7), where Vincent
validates the pages and decides deployment. **No economic arbitrage is asked
of him in this delivery**: execution limits, activation, alerts and new
sources all stay outside it.
