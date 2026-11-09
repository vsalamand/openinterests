# Strategy Editor — the builder's mandate for the first delivery

*Vincent's brief of 2026-10-07, the consolidated proposal v2 reviewed the
same day, and his two further limits, consolidated by Fable for Opus. This
is the autonomous mandate for one delivery: a Strategies page where the
single admin creates, edits, previews, saves and compares strategies, with
**no strategy activation, no order and no real alert**. One explicit
ratification by Vincent is the condition of merging the pull request that
adds it; the deployment of what it builds is a separate decision of his
(§10). Every user-facing text is in English. **Reference mock-ups**: the
artifact "Strategy Editor" (claude.ai/artifact/N5cduhWPUZsD9GKLeGHJi7,
**version 3**, 2026-10-07) and its copy in `openinterests-reviews`,
`10-strategy-editor/index.html` (the page), `10-strategy-editor/mobile.jpg`
(400 px) and `10-strategy-editor/desktop.jpg` (1 280 px), commit `3129aa9`.
The thirteen phone screens and three desktop screens of that page are the
journey the delivery is compared with (§8.7).*

> **Two limits added by Vincent on 2026-10-07, after v2.**
> 1. **The capital used for an order is re-read at Confirm and dated.** The
>    preview's capital is a dated figure of the preview; it is never the
>    capital of an order. `withdrawable` is a capacity, never the risk base
>    by default. An order too small for Hyperliquid's minimum is refused
>    without ever exceeding the authorised risk. Nothing is wired to the
>    trader before his arbitration (§6).
> 2. **A CVD computed on Binance USDⓈ‑M is named as such everywhere**, with
>    the contracts it covers, its accumulation period and its missing data,
>    before any real alert. The real alert stays out of this delivery; the
>    "Watch only" preview is enough (§7).

## 0 · What it is, and what it is not

**The job.** Build the Strategies page and what feeds it: a versioned
strategy document, a closed catalogue of criteria (metrics, the key-level
matrix, the price/RSI/CVD divergence), a three-state evaluator, a preview
on real instruments at the last closes, drafts, immutable versions and
their diff. Momentum Breakout Swing v1–v3 are exported from the code as the
first strategies of the catalogue; the central proof is that the exported
v3 document, evaluated by the new evaluator on identical data, reproduces
the engine's detections **and its plans with their numbers** (§8).

**What it is not.** It activates nothing: no saved version runs, no order
is issued or sized from a document, no Telegram message is sent by a
strategy of the editor. Momentum v3 keeps reading its code constants; the
Testnet trader keeps its sealed fiches. The Screener only consumes the
strategies that run (today, one). Admin = the single user, on the same
web, without sign-in, through the tunnel; no accounts.

**Authority.** This mandate, `docs/LIVRAISON.md` and `docs/PILOTAGE.md`.
Decisions on orders, real alerts, activation and deployment are Vincent's
(§10). The frozen documents of `docs/v5/FREEZE.json` and
`docs/CONTRAT-CAPITAL.md` are untouched.

## 1 · Observable result

On the real screens (phone and desktop), Vincent can:

1. open the **Strategies** tab and see the catalogue: Momentum Breakout
   Swing at v3 (running), its versions v1 and v2 (kept), any draft, any
   saved strategy with its result kind (Watch, Plan · 4h structure long);
2. read a version in the editor's words: selection, result, risk, clock;
3. press **Edit** on v3, get a draft, change the RSI band, add a level
   criterion from the matrix, set its comparison, see the live value on the
   preview instruments;
4. run a **Preview** on up to ten instruments at the last closes and read,
   per instrument and per criterion, the value, the data instant, the
   state (pass, fail, undecidable) and the reason; for a selected
   instrument, the plan the template would compute, under the draft's
   risk rules, with the dated preview capital;
5. **Save as v4**, close the page, come back, find the draft or the version;
6. open **Versions**, read the diff v3 → v4 criterion by criterion, and the
   same instant under both versions;
7. create a **divergence** strategy (price / RSI / CVD on 4h), preview it on
   TAO, AVAX and SUI, and read why it would or would not have fired, with
   the CVD source named Binance USDⓈ‑M and its coverage stated;
8. verify that nothing changed on Testnet: no plan, no order, no message.

## 2 · Stake

Vincent wants to administer strategies, not tune scan filters, and to
understand every verdict: what each element measures, on which market and
timeframe, at which instant, and why an instrument passes, fails or cannot
be judged. The frontier between a signal and a trade must stay honest:
positive criteria select an instrument; only a code-defined template turns
a selection into an entry, a stop, a Target and a size.

## 3 · Scope and exclusions

**In scope — seven lots, each acceptable alone (§8).**

| lot | content | lines |
|---|---|---|
| 1 | the strategy document format; Momentum v1, v2, v3 exported from the code; the equivalence proof on identical data, plans and numbers included | 400–500 |
| 2 | the three-state evaluator on the metric catalogue; the store (immutable versions with sha256, one draft per strategy, idempotent save), reusing the mechanics of `specialists/store.py` | 450–550 |
| 3 | the Strategies page: catalogue, version read, versions, diff; the fifth tab | 450–550 |
| 4 | the key-level matrix (§5.2) and level criteria; also shown on the Market page | 350–450 |
| 5 | the editor, the criterion picker, value setting; the editor process (writes under `strategies/`, runs previews under the shared pacer) | 700–850 |
| 6 | risk rules in the document and their numeric effect in the preview (§6); nothing wired to orders | 300–400 |
| 7 | the divergence criterion as a Watch-only preview: RSI series, confirmed pivots, Binance USDⓈ‑M CVD named, combination, alert identity and life shown in the preview only (§7) | 550–700 |

A `deploy/` pull request (the editor's systemd unit, one forwarding flag in
the dashboard server) is **prepared as a draft** and waits with the
deployment decision (§10).

**Excluded.** Running any saved strategy; real alerts (lot 8 of v2); any
read of a strategy document by an order path; any change to
`plans.py`, `testnet.py`, `trader.py`, `campaign.py` sizing or gates;
activation or replacement of Momentum v3; the deployment of the editor
process to the VPS; accounts or sign-in; OR between criteria, weights, a
score; metrics outside the catalogue (volume profile, VWAP, the breakout
quote-volume ratio, which needs 21 intraday reads per instrument); 1h and
lower timeframes; the short side; a whole-universe preview; a Hyperliquid
trade collection (the legacy WebSocket collector stays stopped); any
purchase, key or second VPS; any change to frozen documents.

## 4 · The strategy document

A strategy is one JSON document per version, in four parts; Opus fixes the
exact shape and validates it with a schema, as `record.py` does for plans:

- **selection**: a universe (markets, 24 h notional floor) and an ordered
  list of criteria `{element, timeframe, comparison, value}` taken from the
  closed catalogue of §5; all must pass;
- **result**: `watch` or `plan:4h-structure-long`; the plan template
  requires the 4h structure criterion and refuses otherwise with its reason
  (a `alert` result exists in the format for later, and no runtime honours
  it in this delivery);
- **risk**: the parameters of §6, with their code-written bounds;
- **clock**: fixed, `4h-close` (the detection cadence of rules v3).

Layout: `<OI_MOMENTUM_DIR>/strategies/<id>/strategy.json`,
`v<n>.json` (immutable, `sha256` of the rules, `from_version`, `created_at`),
`draft.json` (one per strategy, rewritten on each edit, deleted on save).
Saving a draft identical to its base version creates no version. Momentum's
id is `momentum-breakout-swing`; its versions 1, 2, 3 are exported from
the code once, with their rules as text and as structure; their sha256
is then the reference every plan fiche carries from the next natural
delivery of the engine (field added, nothing else of the fiche changes).

**Continuity.** Plans and results keep `specialist` and `version`; the
diff shows, for each version, the plans it produced (count and link).
Editing creates a draft or a new version, never a change of a version.

## 5 · The closed catalogue

### 5.1 Metrics, with their instant and their undecidable cases

| group | elements | instant and data | undecidable when |
|---|---|---|---|
| Daily | close vs EMA N (21, 50, 200); RSI 14; ADX 14; 24 h change; 7-day change; close above the 20-day high; body and upper wick; 7-day relative strength vs BTC or ETH (BTC vs ETH only, ETH vs BTC only) | the last Daily candle closed at the instant (00:00 UTC); closed candles only, `pivot4h.daily_context` and `indicators.py` | fewer than 50 closed Daily candles (200 for EMA 200); candle not served; comparator not served |
| 4h | the confirmed A‑B‑C structure (`pivot4h.structure`); 24 h change (6 candles); 7-day change (42 candles) | the last closed 4h candle; pivots confirmed two candles after the extreme | fewer than 43 closed 4h candles; a gap in the history |
| read at detection | 24 h notional volume; hourly funding; open interest vs 72 h before; open interest vs 24 h before | the asset contexts read at the instant, at most 60 s old; past open interest from the 5-minute capture within ±10 min | no capture in the window; unreadable value |
| key levels | the matrix of §5.2 | Daily and 4h candles, closed only | no closed previous period in the contract's history |
| divergence | §7 | 4h (or Daily) closed candles; Binance USDⓈ‑M klines | no confirmed pivot pair; no Binance equivalent |

Every element shows, in the picker and on the preview, what it measures,
on which data, at which instant, and when it is undecidable. **Three
states per criterion**: pass, fail, undecidable; an instrument is selected
when every criterion passes; undecidable never counts as a pass. The
preview evaluates **every** criterion (the production detection stops at
the first failure and records one reason; the exported document must
reproduce that first reason, §8).

### 5.2 The key-level matrix

Six timeframes × seven elements, all computed from the contract's own
Hyperliquid candles, closed at the instant:

- timeframes: **4H** (4h candles), **Daily** (UTC day), **Weekly** (ISO
  week from Monday 00:00 UTC), **Monthly**, **Quarterly**, **Yearly**
  (calendar, UTC), the last four built from Daily candles plus the current
  day's closed 4h candles;
- elements: **Open**, **Current High**, **Current Low**, **Current Mid**,
  **Previous High**, **Previous Low**, **Previous Mid**; Mid = (High + Low)
  / 2;
- "current" is the period containing the last closed 4h candle, its values
  use closed candles only; "previous" is the closed period before it; at
  a 4h close, the 4H "current" is the candle that just closed;
- every value carries its period, the date of its extreme (origin) and its
  state: **evolving** (period still open; Open is fixed once the period
  opened) or **closed**; a contract without a closed previous period gives
  an undecidable element, said as such;
- comparisons: the 4h close is *above*, *below*, *within x % of*, *crossed
  up*, *crossed down* the element; a crossing compares the last two 4h
  closes with the level as it stood at each of them.

Reference values, hand-derived on 2026-10-07 12:00 UTC for AVAX (2 205
Daily candles from 2020-09-23), to be the golden fixture of lot 4:

| tf | period | state | Open | Cur. High | Cur. Low | Cur. Mid | Prev. High | Prev. Low | Prev. Mid |
|---|---|---|---|---|---|---|---|---|---|
| 4H | 08:00 → 12:00 | closed | 11.328 | 11.336 | 10.955 | 11.1455 | 11.354 | 10.981 | 11.1675 |
| Daily | 7 Oct | evolving (3 × 4h) | 11.61 | 11.66 | 10.934 | 11.297 | 11.74 (6 Oct) | 11.107 | 11.4235 |
| Weekly | 5 → 12 Oct | evolving | 11.102 | 11.74 (6 Oct) | 10.80 (5 Oct) | 11.27 | 12.019 (29 Sep) | 10.143 (28 Sep) | 11.081 |
| Monthly | October | evolving | 10.947 | 11.74 | 10.432 (2 Oct) | 11.086 | 12.019 (29 Sep) | 7.0372 (2 Sep) | 9.5281 |
| Quarterly | Q4 2026 | evolving | 10.947 | 11.74 | 10.432 | 11.086 | 12.019 (29 Sep) | 6.0382 (1 Aug) | 9.0286 |
| Yearly | 2026 | evolving | 12.312 | 14.947 (14 Jan) | 5.6826 (19 Jun) | 10.3148 | 45.023 (6 Jan 2025) | 7.6432 (10 Oct 2025) | 26.3331 |

The "credible" resistances of the plan template (`targets.py`) stay in the
template; they are not elements of the matrix.

## 6 · Capital and risk rules — in the document, never in an order

**What exists (verified 2026-10-07).** Reference capital typed in the
admin (`capital.json`, no history), frozen on each plan; 1 % of it at
the buy limit (`plans.RISK_FRACTION_V3`) and, separately,
`testnet.RISK_FRACTION`; stop at most 10 %; 2R to the Target at the limit;
48 h validity; six plans per detection; one trade per contract; the
exposure benchmarks 1.5 % per instrument and 3 % for the book as **alerts
only** (Vincent, 2026-10-02, recorded in code comments and tests, in no
contract document); Hyperliquid's $10 minimum notional checked at Confirm
(`testnet.size_at`) and not at issuance; sealed caps on the L4 fiche;
leverage never set; `clearinghouseState.marginSummary.accountValue` read
at every render and never used for a size; `withdrawable` read only by the
withdrawal gate.

**What this delivery does.** The document carries, per strategy and per
version, editable within code-written bounds:

| parameter | choices | bound in code |
|---|---|---|
| capital base | `reference` (amount typed, dated) · `hyperliquid_account_value` (the execution account's `marginSummary.accountValue`, on its network) | never a key; never a read older than 60 s; `withdrawable` is shown as a **capacity** (can this order be funded?) and is not a base |
| risk per plan | 0.25 % to 2 % of the base, at the buy limit | ceiling 2 %, default 1 % |
| stop at most | 5 % to 15 % | ceiling 15 % |
| R at the buy limit | 1.5 to 3 | floor 1 |
| signal validity | 12 h to 96 h | — |
| plans per detection | 1 to 6 | ceiling 6 |
| exposure caps | per instrument and for the book, in %, with a mode: `alert` · `block_at_approval` · `block_at_issuance` | book cap ≤ 4.5 % |
| minimum order | read-only fact, $10 notional | Hyperliquid |

**The preview** shows, for a selected instrument, the plan the template
would compute under these rules, with the capital it used labelled
**"preview capital, read at HH:MM:SS"** (the reference amount with its
date, or the account value with its read instant), the size, the notional,
the risk in dollars, the implied leverage on the account, and "under the
$10 minimum" when size × limit < $10, **without ever raising the size to
reach the minimum**. The page says in one line that an order's capital is
re-read at Confirm and that the order rule stays the code's until decided.

**What is not built.** No order path reads the document. The rule that
will one day size an order from a re-read, dated capital at Confirm
(lower of the plan's and the fresh read? refusal rules?) is **Vincent's
decision R1**, with R2 (caps mode) and R3 (per-plan ceiling), before any
wiring; a guard test proves that `plans.py`, `testnet.py`, `trader.py` and
the L4 service import nothing from the strategy store.

## 7 · The divergence criterion, Watch-only preview

- **Pivots**: fractal on closed candles, strictly beyond N candles on each
  side (N = 2 default, 1 to 5), confirmed N candles after the extreme (the
  `pivot4h._pivots` rule); a divergence compares two consecutive confirmed
  pivots of the same type at most K candles apart (60 default). Bullish:
  lower low on price, higher low on the indicator; bearish: higher high on
  price, lower high on the indicator.
- **Timeframe**: 4h or Daily. **RSI 14**, Wilder, as a series (the code
  exposes `rsi_last` only; add a series function with the same arithmetic
  and prove equality on the last value).
- **CVD**: no buy/sell side exists in Hyperliquid candles. The source is
  **Binance USDⓈ‑M**, klines field "taker buy base volume" (exact per
  candle, served historically; the legacy brick `data/compute/flow.py`
  `cvd_series` and `data/adapters/binance.py` at tag
  `legacy-v4-2026-09-21` may be restored, `docs/BRIQUES.md` rule). It is
  **named "Binance USDⓈ‑M <SYMBOL>" everywhere** it appears: picker,
  preview, diff, any future message. **Coverage**: a versioned list maps
  Hyperliquid contracts of the first market to their Binance USDⓈ‑M
  symbol (never a live symbol search); a contract without a mapping
  (`xyz:`, `mkts:`, `para:` and any unmapped coin) gives an **undecidable**
  CVD, said as such. **Accumulation period**: the verdict uses only the
  net taker delta between the two pivot candles; the displayed curve is
  cumulated over a stated window (30 days rolling by default), which
  changes no verdict. **Missing data**: a Binance kline absent for a pivot
  candle makes the CVD undecidable for that pair; the preview names the
  missing candle.
- **Combination**: RSI only · CVD only · RSI and CVD · RSI or CVD (the one
  disjunction, inside the criterion).
- **Alert identity and life, shown in the preview only**: identity =
  (contract, timeframe, side, second pivot); one live alert per (contract,
  timeframe, side), until a close beyond the second pivot or 12 candles;
  a new divergence on the same side extends it. The preview shows what
  would have fired, extended, expired. **No message is sent** in this
  delivery; the `alert` result is not honoured by any runtime.
- Golden cases (hand-derived 2026-10-07, 4h, N = 2): **TAO** bearish, price
  309.44 (6 Oct 12:00 UTC) → 309.99 (7 Oct 00:00), RSI 50.3 → 41.0, CVD
  Binance USDⓈ‑M TAOUSDT −1 442 425 → −1 453 044, confirmed 7 Oct 12:00:
  fires under every combination; **AVAX** bullish, 10.804 (30 Sep 12:00) →
  10.779 (1 Oct 00:00), RSI 50.5 → 53.6, CVD −22 390 878 → −22 535 925:
  fires under "RSI only", not under "RSI and CVD"; **SUI** bearish twice,
  1.2187 → 1.2888 (27 Sep 08:00) then 1.2888 → 1.294 (27 Sep 20:00), RSI
  75.3 → 71.9 → 71.2: one alert extended, never two.

## 8 · Proofs the builder owes — acceptance

1. **Equivalence on the recorded inputs, plans and numbers included.** The
   exported v3 document, run by the new evaluator on **the inputs the
   engine actually read**, reproduces for every recorded detection of the
   last 30 days on the VPS: the set of candidates, the first exclusion
   reason per excluded contract, the ranking, and for every issued plan its
   buy limit, stop, Target (price, kind, date, source), size, risk and R,
   to the last decimal. **The original inputs are required to claim full
   equivalence**: the scan records (`scans/scan-*.json`, with each
   candidate's `context`, `facts`, `oi_now`, `oi_d3`, `funding`,
   `day_notional`), the Daily context cache (`context/daily-*.json`), the
   kept 4h candles (`candles-4h/`), the 5-minute asset-context captures
   (`asset-ctx-*.jsonl.gz`) and the plan fiches (`plans/`), copied
   read-only from the VPS into committed fixtures. Public candles alone
   do not reconstitute the open interest, the funding and the 24 h
   notional read at each detection. **If those inputs stay inaccessible**,
   the proof is split and both parts are named: the **partial equivalence**
   obtained on public candles (the Daily context, the 4h structure, the
   candle-derived reasons, the levels, the Target and every plan number
   that depends on candles only) and the **undemonstrated part** (the
   open-interest, funding and liquidity criteria, and the excluded
   contracts whose first reason is one of them); that limit is reported
   at the checkpoint of §10, never silently. Expected answers are written
   before the evaluator. A single disagreement is a finding reported in
   the PR, never a change of the document to fit.
2. **Three states**: undecidable never selects; no forming candle is read
   (a fixture with an open candle); every element shows its instant.
3. **Level matrix**: the AVAX golden table of §5.2; a contract with no
   previous period; an evolving level that changes at the next candle and a
   closed one that does not; the five comparisons; the crossing rule.
4. **Risk**: the numeric effect reproduced (AVAX 7 Oct: reference $500 →
   13.81 AVAX, $156, risk $5.00; account 90.60 USDC → 2.50 AVAX, $28.2,
   risk $0.91; under $10 once the stop is wider than 9.06 %); the "under
   the minimum" state never raises a size; the guard test of §6.
5. **Divergence**: the three golden cases of §7; an unmapped contract gives
   an undecidable CVD; an unconfirmed pivot never fires; the source name
   appears in every rendering; no message path exists.
6. **Versions and isolation**: immutable versions, stable sha256, no
   version on an unchanged save, draft resumed after closing, exact diff;
   detection and trader import nothing from the store; no production
   journal line from a demonstration; the hashes of `VALIDATED.json`
   unchanged except for the pages that gain the tab, which wait for
   Vincent's visual validation before that file is updated.
7. **Real screens, compared with the mock-ups**: the journey of §1 played
   on this Mac against a read-only copy of the VPS data and live public
   reads, phone width and desktop. Captures at 400 px and 1 280 px are
   deposited in `openinterests-reviews` **side by side with the mocked
   state of `10-strategy-editor/`** for each of these states: the
   catalogue; the editor with a draft; the level picker (the matrix, one
   timeframe on the phone, the whole matrix on the desktop); the three
   preview verdicts on one page (selected with its plan, not selected with
   its first failing criterion, undecidable with its reason); the
   divergence preview (TAO fires, AVAX does not under "RSI and CVD", SUI
   extended once); the versions list and the diff v3 → v4. Each pair names
   what differs from the mock-up and why (a real value, a wording, a
   layout); a difference of substance is a finding for the checkpoint, not
   a silent change. The existing suites stay green on every PR.

## 9 · Budget

3 200 to 4 000 lines, tests included, in 11 to 14 pull requests under the
300-line target (450 hard refusal). 7 to 10 builder days at the pace
observed since 2026-09-29 (the whole specialist, 2 500–3 500 lines, in
eight days), 1.5× slip admitted, **stop line day 14**. May cut: the
Quarterly and Yearly timeframes, the CVD part of lot 7 (RSI divergence
alone), the Market-page display of the matrix. May never cut: three
states, closed candles only, the instants shown, immutable versions, the
equivalence proof with plans and numbers, the guard that no order path
reads a document, the Binance naming.

Hyperliquid: previews under the shared pacer (900 weight a minute); ten
instruments ≈ 1 000–1 600 weight; the matrix reads a contract's full
Daily history once a day (≤ 57 weight, cached). Binance: one klines
request per contract and per preview, no collection. External cost: none;
no key, no purchase, no second VPS.

## 10 · Permissions, autonomy, the one checkpoint

**Opus may, without coming back**: choose the implementation; create
branches and push; open pull requests under `docs/LIVRAISON.md` (result ·
risk · proof) at the "sans capital" level; **merge** a pull request itself
when its CI is green, no `stop` or `checkpoint` label is set, its merge
runs no external action and it touches no exclusion of `docs/LIVRAISON.md`
"Merger" (`deploy/`, workflows, frozen documents, `CLAUDE.md`,
`.claude/skills/checkpoint/`, any secret path); fix ordinary defects found
on the way (a test before the fix); read the VPS read-only through the
existing SSH access to copy fixtures; run the product locally on this Mac
for the real-screen session; keep `docs/PILOTAGE.md` current at each lot.

**Opus may not**: deploy to the VPS (`deploy/update.sh` included) or
restart any service; merge or deploy the `deploy/` pull request; run any
saved strategy; send any Telegram message from a strategy; touch sizing or
gates of the Testnet path; update `tests/fixtures/momentum/web/VALIDATED.json`
for the tab before Vincent's visual validation; change scope, budget,
risk level, authority or source of truth.

**Reserved to Vincent**: R1, R2, R3 (§6) before any wiring to orders; the
real alert (lot 8 of v2) and its source; activation or replacement of any
running strategy; the deployment of the editor process and the `deploy/`
pull request; the visual validation of the tab on real screens; any
escalation below.

**The one checkpoint needing Vincent**: the real-screen session of §8.7,
at the end of the delivery, where he validates the tab and the journey and
then decides deployment and the reserved items. Everything before it is
autonomous. Only motives for an earlier escalation: a disagreement in the
equivalence proof that is not a defect of the new code; a scope, budget,
risk or authority change. A VPS read refused is not an escalation: the
proof is split as §8.1 says and the limit is reported at the checkpoint.

**Start**: this mandate merged after Vincent's ratification;
`docs/PILOTAGE.md` pointing here; the model switched to Opus by Vincent.

**#755** (the `/api/state` NameError) lives in its own Testnet circuit:
Vincent ratifies it, then the agent merges it; its deployment and the approval service's restart are a
campaign checkpoint, never part of this delivery.

## 11 · Known pitfalls, verified in the code on 2026-10-07

- The detection stops at the first failed criterion and keeps one reason
  per excluded contract; excluded contracts keep no values (`scan.py`,
  `pivot4h.context_reason`, `structure_reason`). Candidates keep `context`,
  `facts`, OI, funding, comparator.
- `record.RULES_VERSION` is still 2; v3 is `record.RULES_V3` /
  `pivot4h.RULES_VERSION`. `pivot4h.py` and `record.py` cite
  `docs/machine/MOMENTUM-RULES-V3.md`, which does not exist (only the
  DRAFT). The rules text is duplicated in `plans._filters_v3`,
  `market.CRITERIA` and the rules page.
- `indicators.rsi_last` returns one value; `ema` returns a series.
- `tests/fixtures/momentum/web/VALIDATED.json` pins twelve page states
  (screener, search, positions, journal, performance, plan and trade pages);
  `strategy.html` is not pinned.
- The web is static pages rendered each minute by `scripts/machine/paper.py`
  from `<OI_MOMENTUM_DIR>`; writes go through a JSON API behind the
  `X-OI-Decide` header, forwarded by `scripts/machine/dashboard_server.py`
  for `/api/*` only; the admin tool on 8788 holds `/momentum/capital`.
- `market.py:8` still says "% of the $500 capital"; `momentum_admin.py:9`
  still says 0.75 %.
- Python on this Mac is 3.9: `chart.py:385` is 3.12 syntax, so several
  web test files do not collect here; use `uv run --python 3.12`. Playwright's
  Chromium lives at `~/Library/Caches/ms-playwright/chromium_headless_shell-1234`.
- zsh: a word starting with `=` or a `$T:path` expands; use `${T}:path`.
- Hyperliquid serves 4h candles about 833 days back, Daily the whole
  history; Binance USDⓈ‑M klines 1 500 a request; `fapi.binance.com` answered
  from this Mac on 2026-10-07.
- The scan record of 2026-10-07 12:00 UTC (universe 336, AVAX the only
  candidate; SUI, AAVE, BTC without structure; DOGE RSI out of band; ETH no
  7-day outperformance; HBAR under $5 M) was reproduced from public candles
  with the engine's own functions: the same structure, context and reasons.
