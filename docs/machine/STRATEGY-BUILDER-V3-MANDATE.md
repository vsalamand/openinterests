# Strategy Builder v3 — the correction pass (draft mandate, revised)

*Vincent's review of the deployed Strategy Builder v2 (2026-10-08, nineteen
points on real screens, after saving a v5 of Momentum Breakout Swing that is
NOT in service) and ChatGPT's review the same day (GO with conditions for a
correction pass; activation blocked until its effect on plans and positions
is defined), checked point by point against the code on `main` 88b96bb0
(pass 1 merged since, #807, 6268fce8), and consolidated into one
proportionate mandate for Opus. Draft by Fable; his eight interface
decisions of the same day are in §8 and are unchanged.*

***Revision of 2026-10-08 (evening), after Vincent SUSPENDED the ratification
of pull request #808.*** *Two messages of his correct the model, not the
interface: (1) the « signal-candle template » of the first draft is a
preview exploration, never an economically approved plan nor anything wired
to the trader; its entry, stop, Target, validity and size rules need an
explicit decision before any activation; the reference price at the close
must be told apart from the worst allowed entry price, and the mandate must say
which one sizes the position and computes loss and risk-reward; a value
beyond the trader's limits stays simulable with a clear « not executable
today » status, never hidden; « EMA free » must not mask the 300-candle data
limit. (2) A–B–C is Momentum Long's particular rule, not the prerequisite of
a plan: the Builder separates Direction, Entry condition, Stop, Target,
Validity (and Size), none fixed by a template on his behalf; the mandate
explains the exact rules that choose A, B and C today and why B is not the
execution price; the A–B–C letters on the 1h and 15m charts are checked
against the source candles. The strategy in service is not changed by this
review. §1bis, §1ter, §3, §4, §5 and §8.9–8.10 carry this revision; the
rest of the first draft is kept. The facts cited in §1bis and §1ter were
verified in the code and against Hyperliquid's candles by Opus on
2026-10-08; this mandate cites them and does not redo them.*

**Pass 1, done separately (not re-specified here).** Opus fixed, outside
this mandate (#807): the 404 on a strategy created but never saved; the
site's script reloading every page every 60 s (the builder scrolling to the
top); the two Preview triggers merged into one; "Set" giving no feedback;
the per-window "Remove" becoming a corner ✕ and "+ Another window" a distinct
"+ Add". This mandate starts from that state.

## 0 · What it is, and what it is not

**The job.** Make the builder say what it does and do what Vincent asked:
free values where the engine already takes them (EMA period, breakout candle
count), with the data limit shown; criteria phrased as the events they are
(Candle, RSI divergence); values he wants to see (funding per hour and its
indicative yearly equivalent, open-interest change by magnitude); a universe
section (all markets or a list); risk fields that read as information and
never as a limit; **one aim — a trade plan — composed from separate modules
(§1bis)**, every plan it shows a preview exploration with its execution
status, never an approval; an archive; a plain answer on the page to "how
do I activate or deactivate"; and the A–B–C letters placed on the right
candle below 4H (§1ter). Built on the delivered store, document, evaluator,
registry, preview and pages (`docs/machine/STRATEGY-BUILDER-V2-MANDATE.md`,
#792–#804, #807).

**Not in it.** No activation and no deactivation mechanism: today the
version in service is a constant in code (`store.RUNNING`), the detection
reads no document (`tests/test_strategies_guard.py`), so a document-driven
activation is the multi-strategy engine that v2 excluded — it is a separate
mandate; its semantics are decided (§8.2). **No economic approval of any
plan rule**: the options of §1bis are what the builder can simulate, not
what anyone has decided to trade; before any activation of a composition
other than the one in service, its entry, stop, Target, validity and size
rules are an explicit decision of Vincent's (§8.9). No change to the
trader's limits, to any module the Testnet GO pins (`campaign.MODULES`:
testnet, trader, campaign, intention, follow, record, telegram;
`machine/*`) nor to `plans.py`, `scan.py`, `pivot4h.py`, `targets.py`,
`risk.py`: **Momentum Breakout Swing v4 in service is not changed by this
review** (Vincent, message 2). No short execution: the trader executes long
only; a short is composed, previewed and marked « not executable today ».
No real alert; no new external data source; no Testnet or Mainnet action.

## 1 · The feedback, checked against the code

| Vincent's point | What the code does today | What this pass does | Kind |
|---|---|---|---|
| Delete a strategy | No operation: `store` has create, edit, discard, save only; `strategies()` lists every `*/strategy.json` | **Archive** (§8.1): a flag in `strategy.json`, the list hides it under "Archived", versions and pages stay readable, old plans keep their `specialist` name; refused for the strategy in service; "Restore" | store + page — **decided §8.1** |
| Activate / deactivate | `store.RUNNING = {momentum: 4}` in code; the page says "Activate · a separate decision, never here"; stopping Momentum's new plans = stopping `openinterests-momentum-detect.timer`, which leaves follow, trader and approval running | Words only: the "⋯" menu explains in two sentences what in service means today and what activating a saved version would require (§8.2); the mechanism is a separate mandate | words — **decided §8.2** |
| EMA: any period, not 21/50/200 | `document.CATALOGUE["m.close_vs_ema"].n ∈ ("21","50","200")` and `_criterion` refuses any other; `indicators.ema_last(cs, n)` takes any `n`; the evaluator keeps `indicators.WINDOW` = **300 candles** and already answers "history too short" when `len(cs) < n` | `n` becomes a free integer 2–300 (typed, not chosen); **the field shows the data limit ("computed on the last 300 candles of this timeframe") and the preview shows the state "history too short: n needed, k available"** where it applies — "free" never masks the window; the engine element `daily.close_vs_ema` of the kept versions is untouched | document + page — **§8.9** |
| Breakout: choose the candle count | `m.breakout_high` has no count; `indicators.high_before(cs, n)` takes any `n`, `breakout()` hard-codes 20 | a parameter `n` (default 20, free 2–299), read by `high_before`; absent in a saved document = 20, never rewritten; the same data-limit sentence | document + evaluator + page |
| OI change is missing | The family "Open interest" exists (`m.oi_change`, windows 1h, 4h, 24h, 72h; 7d and 30d shown unavailable) with **rising / falling only**; the search box matches on label and family, so "OI" finds nothing | magnitude comparisons (`at_least`, `at_most`, `between`, in %) on the ratio the evaluator already computes; search synonyms ("OI", "open interest", "EMA", …) | evaluator + page |
| Funding per hour **and** annualized | The document's unit is the hourly rate (`%/h`, Hyperliquid settles hourly); nothing shows a yearly figure | typed per hour; beside the value and in every preview figure, "≈ x % a year (×8 760, indicative)" — an extrapolation, never a forecast, said as such | words |
| Uncheck vs Remove | Before pass 1, unchecking removed the last occurrence; since pass 1 (#807), unchecking removes every window of the criterion and ✕ removes one | §8.3: unchecked = kept but off (optional `enabled` key, skipped by the evaluator, shown "off" in the diff); ✕ removes the occurrence | document + evaluator + page — **decided §8.3 (B)** |
| Candle criteria not understood | `m.body` = \|close − open\| / range (direction ignored), `m.upper_wick` = (high − max(open, close)) / range, both from the "clean breakout" rule of rules v2; their fail reason reads "breakout not clean" | phrased as events: "Decisive candle: body at least 60 % of its range (up or down)", "Closed near its high: upper wick at most 30 % of its range"; the reason gives the measured share; the name and the explanation say it counts a rise **or** a fall | words — **decided §8.4** |
| RSI divergence not understood | `divergence` = two **consecutive confirmed** pivots of one type at most 60 candles apart, price higher high with a lower RSI 14 high (bearish) or the reverse (bullish); `pivot` 1–5 is the **confirmation width** (a fractal confirmed N candles after), shown as "pivots of 2"; timeframes 1h, 4h, Daily — **no Weekly**; the preview already shows both prices and both RSI values (`story.tell`), not always both dates | the criterion reads as a sentence ("On the Weekly, the last two confirmed highs: price higher, RSI 14 lower — bearish; a pivot is confirmed 2 candles later"); the width parameter renamed; **1W added now**; the preview shows, for each of the two pivots, its date, its price and its RSI 14 | words + evaluator — **decided §8.5** |
| No hard limit on risk (plans per detection, caps) | The document has no upper bound (`RISK_RANGE`: plans ≥ 1, caps ≥ 0, risk > 0, stop < 100 %); what reads as a limit is the amber "Above what the trader executes today (6 …)" from `limits.EXECUTION`, and the word "Cap" for benchmarks that only alert (`risk.INSTRUMENT_ALERT`, `PORTFOLIO_ALERT`) | §8.6: the amber mark stays for risk per plan and stop (the trader sizes with them) and is reworded as information; for plans per detection and the two caps it becomes a quiet note ("the strategy in service applies 6 today"); "Cap" becomes "Alert" while the mode is alert. Every value stays free, **and a plan whose value exceeds a limit is still computed, with the status of §1bis.5** | words + preview — **decided §8.6, §8.9** |
| "What it would produce": every plan must propose a trade | Kinds `watch`, `plan:4h-structure-long` (editable), `alert` (never honoured), `plan:daily-breakout-long` (kept-only); a new strategy starts as `watch`; **a trade plan requires the 4h A–B–C criterion** (`document.validate`), because the only template (`strategies/template.py`) prices its stop under C and its Target above B | every new strategy aims at a trade plan **composed in the output section from separate modules** (§1bis): Direction, Entry condition, Stop, Target, Validity, Size, each with its options; A–B–C becomes one option of the Entry module, not a prerequisite; every plan shown is a preview exploration with its execution status | document + evaluator + preview + page — **§1bis, §8.7, §8.9–8.10** |
| A universe section (all assets or a list) | `selection.universe = {markets: first \| all, notional_24h_floor}`; the builder has **no Universe section** (floor and markets editable only through the old edit page); the evaluator judges the floor only | a **Universe** section: "All Hyperliquid markets" or "Only these markets" (a list of coins, checked against Hyperliquid's names at preview), plus the 24h volume floor; optional `allow` key (absent = all), the evaluator fails a market outside the list; the preview proposes the list as its sample (ten at most, `preview.MAX_INSTRUMENTS`) | document + evaluator + page |
| *(message 2)* The A–B–C letters below 4H | `chart.py` l. 278: each letter is placed at `floor(4h start / tf) × tf`, aboveBar (B) or belowBar (A, C) of that bar, the pivot's price (`m.price`) unused | §1ter: the letter goes on the sub-candle that carries the pivot's price, proven on the 27 plans in the store; display only | chart — **§1ter** |

## 1bis · The plan model: separate modules, one option set for Momentum

### 1bis.1 · What a plan is made of

A trade plan is the composition of six modules. The output section of the
builder shows the six, each with its options and its current choice; none is
fixed by a template on Vincent's behalf; a strategy's version stores the
choice of each (new optional keys, §1bis.7).

| Module | What it answers | Options the builder offers (each computed in preview) |
|---|---|---|
| **Direction** | Long or Short | `long` · `short` (**previewable, never executable today**: the trader executes long only — §1bis.5) |
| **Entry condition** | *What triggers*, *the reference price*, *the worst allowed entry price* | **(a) 4h structure confirmed** — Momentum's rule, long only in its current definition (§1bis.2): trigger = a confirmed A–B–C with the last 4h close strictly between C and B; reference price = the mark at detection, else the last 4h close; worst allowed entry price = the Momentum bound (§1bis.3). **(b) Signal candle** — the close of a candle of the signal timeframe (1h, 4h, Daily) at which every active criterion passes: reference price = that close; worst allowed entry price = the close plus a share (exploration default 1 %, typed), minus it for a short |
| **Stop** | Where the plan is wrong | one price step under C (structure entries only) · one step under the signal candle's low · one step under the lowest low of the last N candles of the signal timeframe (default 10) · one step under a key level chosen in the levels matrix · a fixed share of the reference price (typed). A short mirrors each (above) |
| **Target** | Where the plan sells | the key level selected by the rule in service (`targets.select`, with the floor above B when a structure exists) · a multiple of the risk (default 2 R) · a key level chosen in the levels matrix. A short mirrors (below) |
| **Validity** | When an unfilled plan expires | hours (the document's `validity_hours`, as today) · N candles of the signal timeframe (default 6) |
| **Size** | How much | the strategy's own risk per plan (`risk_per_plan`) of the reference capital, **at the worst allowed entry price** (§1bis.4) — the only rule; shown beside what the trader applies today (1 %) |

A–B–C is therefore **one entry option** (with its natural stop and Target
companions), not the condition of having a plan: a strategy with no 4h
structure criterion composes a plan from the signal-candle entry; a strategy
with it may still choose another stop or Target in preview. The
"the 4h structure plan needs the 4h structure criterion" rule of
`document.validate` keeps protecting the stored `plan:4h-structure-long`
documents and becomes, for the composer, "the structure entry needs the 4h
structure criterion" — the only coupling that remains, because that entry
reads A, B, C.

### 1bis.2 · The exact rules that choose A, B and C today (Momentum v3–v4)

Verified by Opus on 2026-10-08 in
`src/openinterests/research/momentum_breakout/pivot4h.py` (`_pivots`,
`structure`), on the last 180 **closed** 4h candles of the contract:

- A **pivot high** (low) is a 4h candle whose high (low) is **strictly**
  beyond the highs (lows) of the two candles before and the two after; it is
  **confirmed** once the second candle after it has closed. Nothing is read
  from a candle to come.
- **B** = the most recent confirmed pivot high, refused if any 4h close lies
  above B after its confirmation (« never closed above » is B's history, not
  a condition on what follows).
- **A** = the most recent confirmed pivot low before B — where the leg
  started.
- **C** = the most recent confirmed pivot low after B, which must be higher
  than A (a higher low), refused if any 4h close lies below C after its
  confirmation.
- The last 4h close must lie **strictly between C and B**.
- One structure = (contract, B, C) = one plan id, whatever the number of
  detections that see it. The times of A, B and C are the **start times of
  their 4h candles**.

These rules are Momentum Long's. Their short mirror (a lower-high structure)
is **not defined anywhere today** and this mandate does not define it: the
structure entry is offered for `long` only; a short composes with the
signal-candle entry. Defining a short structure, if Vincent ever wants one,
is a strategy decision, not a builder feature.

### 1bis.3 · Why B is not the execution price

Rule of 2026-10-03 (Vincent): **B recognises the structure, and nothing
else** — it is neither the Target, nor a crossing required to buy, nor the
base of a R (`plans._fiche_v3`, `plans.buy_limit`). What the plan in service
actually does, verified by Opus:

- **Stop** = one price step under C.
- **Reference price** = the mark at detection (else the last 4h close): the
  price the obstacles and the Target are judged from.
- **Maximum buy price** (the buy limit, this long's worst allowed entry price) = the **lowest** of three bounds:
  the price at which the stop sits 10 % away (`MAX_STOP_DISTANCE`); one step
  under a credible resistance (`targets.zone`); the price that still leaves
  2 R to the Target (`MIN_R_AT_LIMIT`). A lower limit never rejects a plan;
  it can make it valid.
- **Target** = the key level selected by `targets.select` (since 2026-10-07,
  at least 2 % above B, #753).
- **At Confirm**, the trader sends a limit IOC at the Testnet ask + 0.2 %,
  never above the worst allowed entry price; **size** = 1 % of the reference
  capital between **that limit** and the stop (`testnet.size_at`); the card's
  risk and risk-reward are computed at that limit.

Hence B can lie far below or far above the execution price, and no 4h close
above B is required at any point. **Named defect, not fixed here**: the
header docstring of `pivot4h.py` still calls B « THE ENTRY LEVEL: a
conditional buy above it », and the structure's dict key is named `entry`
— both contradict the 2026-10-03 rule. `pivot4h.py` is not in the GO-pinned
list but it is in the detection path of the strategy in service, and this
review must not touch that strategy; the docstring is corrected, by words
only, in the next natural Momentum delivery (a behaviour-free change, proven
by the 32 detection fixtures), and the key name stays until a Momentum
mandate renames it. Until then, every builder and preview surface names it
**« B (structure high) »**, never « entry ».

### 1bis.4 · Two prices, and which one sizes

Every surface that shows a plan (output section, preview, version page,
Screener preview) names **both** prices, with these exact labels:

- **Reference price** — the price at detection: the mark, else the close of
  the candle that triggered (the signal candle's close for the signal-candle
  entry). It is where obstacles, the Target's distance and the chart's
  « now » are read.
- **Worst allowed entry price** — the common term for the bound the order may
  never pass: for a **Long**, the **maximum buy price** (the buy limit); for a
  **Short**, the **minimum sell price** (the sell limit). Surfaces name the
  Long or Short form; the common term names the convention.

**Size, loss at the stop and risk-reward are computed at the worst allowed
entry price** — as the trader does today at the limit it really sends (§1bis.3).
This is the single convention: a plan never shows a risk-reward « at the
reference price » as its figure. Where it helps, the preview may add, as
information and labelled so, the risk-reward the plan would have if filled
exactly at the reference price — never in place of the sized figure.

### 1bis.5 · Nothing the trader would refuse disappears

A plan the builder can compute is always shown, with two statuses on it:

1. **Status of the plan**: « **Preview exploration** — simulated on recorded
   candles; not an approved plan; no detection runs it, no order reads
   it ». Every plan of the builder carries it, including a plan whose
   composition equals the one in service — the builder approves nothing.
2. **Execution status**, computed from `limits.EXECUTION` and the trader's
   direction:
   - « **Within the trader's limits today** » — long, stop ≤ 10 % from the
     worst allowed entry price, risk per plan ≤ 1 %, plans per detection ≤ 6; or
   - « **Not executable today** » with **every reason listed**: « short — the
     trader executes long only », « stop 13.5 % from the worst allowed entry price — the trader's limit is 10 % », « risk 2 % per plan — the trader
     applies 1 % », « 8 plans per detection — the trader issues 6 at most »,
     and when it applies « this composition is not the one in service ».

The amber marks of §8.6 and this status say the same thing in two places;
neither one hides a figure. The only plans with no numbers are those the
arithmetic cannot build (price at or under the stop, no credible level, no
Daily history), each with its reason, as today.

### 1bis.6 · Which strategies can produce a plan today, and what their composition is

| Strategy | Version | Composition read from the stored document | Status |
|---|---|---|---|
| Momentum Breakout Swing | v4 | long · structure entry · stop under C · Target key level (≥ 2 % above B) · validity hours · 1 % at the worst allowed entry price | **In service**: the detection issues its plans, the trader executes them on Testnet under the GO. Not changed by this mandate |
| Momentum Breakout Swing | v3, v5 | same composition (v5 with its own values) | Preview exploration; v5 is saved, not in service |
| Momentum Breakout Swing | v1, v2 | long · daily breakout entry · stop under the breakout candle's low · 14-day validity (`plans.issue`, rules v1–v2) | Kept read-only; the preview does not build it (retired code); not claimed equivalent to any option above |
| ggger, ttttt | drafts | `watch` — no plan | Readable; a new strategy no longer starts as `watch` |

### 1bis.7 · Storage and fingerprints

Every new key is optional and absent by default (`("added", …)` in
`document.SPEC`), read with its default and **never written back**:
`result.kind = plan:4h-structure-long` is read as the Momentum composition
of §1bis.6 without any rewrite, so Momentum v1–v4 and Vincent's v5 keep
their sha256 exactly and the equivalence proof of #765 holds. A new
strategy stores its composition explicitly (direction, entry, stop, Target,
validity, each as an object of strings under `result`); Opus chooses the
exact shape. The guard tests (`tests/test_strategies_guard.py`) cover the
new keys: no order path, detection or message reads them.

### 1bis.8 · Exploration defaults

The composer shows a default for each module of a new strategy (long,
signal candle on 4h, worst allowed entry price = close + 1 %, stop one step under
the signal candle's low, Target 2 R, validity 6 candles, the document's
risk per plan) so that a preview can run at once. They are **exploration
defaults**: shown, editable, labelled « exploration default — not an
approved rule », and they decide nothing. The rules of a composition are
approved only by the explicit decision of §8.9, which this mandate does not
ask for.

## 1ter · The A–B–C letters on the 1h and 15m charts (display defect)

**Verified by Opus on 2026-10-08**, on the 27 rules-v3 plans of the VPS
store (2026-09-30 → 2026-10-08) against Hyperliquid's public
`candleSnapshot`:

- **Selection is right**: the engine re-derives exactly the fiche's A, B and
  C — price and time — for 27 of 27 plans. This proves **fidelity to the
  engine**, not yet that its choice of pivots always matches the pattern one
  expects by eye (Vincent, 2026-10-08); that question is outside this
  mandate, which does not change Momentum in service.
- **Display is wrong below 4H**: `chart.py` (l. 278) places each letter at
  `floor(4h start / tf) × tf`, above or below **that** bar, and never uses
  the pivot's price (`m.price` unused). On 1h, the candle that really carries
  the pivot's price is the 4h candle's first hour for only 27 of 81 pivots
  (the others are one to three hours later); on 15m it is worse. On 4H the
  letter sits on the right candle.

**The fix (lot 7, display only)**: place each letter on the sub-candle of
the 4h candle whose high (B) or low (A, C) equals the pivot's price, or draw
it at the pivot's price; prove it on the 27 plans (a fixture of their
candles; for each pivot and each timeframe, the bar that carries the letter
holds the pivot's price). `chart.py` is not GO-pinned and the change alters
no detection, plan or order; the fixtures of the 32 detections stay green.
It is a visible change: `VALIDATED.json` is updated only after Vincent's
validation of the corrected chart, at the checkpoint.

## 2 · Fixed decisions (not reopened here)

1. Three states, never merged; configurable ≠ computed; a preview attached
   to what it simulated; closed candles only; the Screener of the strategies
   in service — all as v2 §2.
2. **Free input is not execution authorization, and a preview is not an
   approval.** A draft takes any positive risk value and any composition;
   the trader executes its own constants and its own rules until a separate
   decision; no order path reads a document (the guard tests stay and cover
   the new keys and the composer).
3. **A saved document is never rewritten on read**: a new parameter absent
   from a stored version is read at its default (`n` = 20, `allow` absent =
   all markets, `enabled` absent = on, no composition keys = the kind's
   composition of §1bis.6).
4. **The annualized funding is indicative**: hourly rate × 24 × 365, named
   as an extrapolation on every surface that shows it.
5. **Archive never erases**: versions, previews and the plans' origin stay;
   an archived strategy's pages still render at their address.
6. **Two prices, one sizing convention** (§1bis.4): reference price and
   worst allowed entry price named everywhere; size, loss and risk-reward at the
   worst allowed entry price.
7. **Nothing simulable is hidden** (§1bis.5): a value beyond the trader's
   limits, a short, a composition not in service — computed, shown, marked.
8. **Vincent's decisions of 2026-10-08** (§8) are fixed.

## 3 · Lots, in order

| Lot | Content | Lines (estimate) |
|---|---|---|
| 1 | Words: Candle criteria as events counting a rise or a fall, and their measured reason; divergence as a sentence, width parameter renamed; funding per hour with the yearly equivalent (builder, preview, version page); search synonyms; risk texts — the limits the trader applies (risk per plan, stop distance) marked apart from the thresholds that only alert, every value free; the activation and deactivation explanation in the "⋯" menu; **the two price labels of §1bis.4 and the « B (structure high) » wording on every existing plan surface** | 280–380 |
| 2 | Free values: EMA period typed (2–300) **with the data-limit sentence and the "history too short" state**; breakout candle count `n`; open-interest change by magnitude; proofs §4.2 | 220–320 |
| 3 | Universe section and `allow` key; the preview's sample from the list | 150–220 |
| 4 | Divergence on 1W (weeks from Daily, Binance 1w deltas); the preview shows each pivot's date, price and RSI 14 | 100–150 |
| 5 | Archive and Restore (store, editor routes, list page, "⋯" menu; refused for the strategy in service); the checkbox as inactive with settings kept (optional `enabled` key, skipped by the evaluator, shown "off" in the diff), ✕ removing the occurrence | 250–320 |
| 6a | The composition in the document: the new optional keys, their reading for the stored kinds (§1bis.6–7), validation (the structure entry needs the 4h structure criterion; a short cannot take the structure entry), the guard tests extended | 150–220 |
| 6b | The composer's arithmetic in preview: each entry, stop, Target and validity option for long and short; the two prices; size, loss and risk-reward at the worst allowed entry price; the two statuses of §1bis.5 with every reason; proofs §4.5 | 300–420 |
| 6c | The output section: the six modules with their options, exploration defaults labelled, the statuses shown; Watchlist and Alert withdrawn from new strategies; the "preview exploration" sentence on the page, the list and the menu | 180–260 |
| 7 | The A–B–C letters on 1h and 15m (`chart.py`), the 27-plan fixture and its proof (§1ter) | 80–140 |
| 8 | Real screens (§4.7) on Vincent's v5, on one long and one short composition using the signal-candle entry, and on the corrected chart of one plan in the store; `docs/PILOTAGE.md` | — |

About 1 700–2 400 lines, tests included, in 10 to 13 pull requests under the
300-line target (450 hard refusal), measured on the diff.

## 4 · Proofs the builder owes — acceptance

1. **Nothing regresses**: the strategy suites green; Momentum v1–v4
   fingerprints unchanged; **v5 read from a read-only copy of the VPS store
   as a fixture, its sha256 unchanged** through every lot; the equivalence
   proof of #765 holds; the 32 detection fixtures unchanged; the guard tests
   pass and cover the new keys, verbs and the composer.
2. **Free values proven where they are computed**: the EMA at a period
   outside 21/50/200 (34, on BTC Daily) equals TradingView's `ta.ema` by
   PineTS on the same candles, through the existing harness
   (`tests/test_strategies_timeframes.py`); a period larger than the
   available history yields the "history too short" state with both numbers;
   the data-limit sentence names `indicators.WINDOW`; the breakout at
   `n` ≠ 20 and the open-interest magnitude against hand-derived values on
   recorded candles and captures; a saved criterion without the new
   parameter reads at the default and its fingerprint does not move.
3. **Universe**: a market outside the list fails the universe verdict with
   its reason; an unknown coin is named at preview, never silently dropped;
   a document without `allow` judges every market as before.
4. **Archive**: refused for the strategy in service; an archived strategy
   leaves the list, keeps its versions, its preview and its pages; Restore
   brings it back; the Screener's rows are unchanged (plans name their
   strategy from the fiche, never from the store).
5. **The composer**: (a) the Momentum composition read from a stored
   `plan:4h-structure-long` document gives, on the detection fixtures, the
   same entry, worst allowed entry price, stop, Target, validity and size as
   `strategies/template.py` gave before — the existing equivalence does not
   move; (b) on recorded candles, for each entry, stop, Target and validity
   option, long and short, the plan built by the preview equals a plan
   derived by hand (both prices, stop, Target, validity, size, loss at the
   stop, risk-reward at the worst allowed entry price); (c) a stop beyond 10 %, a
   risk above 1 %, more than 6 plans, a short, and a composition not in
   service each produce a plan **with numbers** and the « not executable
   today » status listing exactly these reasons; (d) a short cannot take
   the structure entry and says why; (e) the guard tests prove no order
   path, detection or message reads the composition; the "preview
   exploration" sentence is on the page, the list and the menu.
6. **Inactive criteria**: an unchecked criterion keeps its settings in the
   draft, gives no verdict, is shown "off"; checking it again restores the
   same settings; a saved version without `enabled` keeps its sha256.
7. **The letters**: for each of the 27 plans' 81 pivots, on 1h and 15m, the
   bar carrying the letter holds the pivot's price (high for B, low for A
   and C); the 4H placement is unchanged; no detection fixture moves.
8. **Real screens**: Vincent's v5 opened in the builder, captured at 400 px
   and 1 280 px: the Candle and divergence sentences, the funding value with
   its yearly figure, an EMA at a free period with its data-limit sentence
   and one "history too short" case, a breakout count, an open-interest
   magnitude, the Universe section with a list, the risk fields with their
   notes, an unchecked criterion "off", the output section with its six
   modules and the Momentum composition read from v5, both prices on its
   preview plan, the "⋯" menu with Archive and the activation explanation;
   one long and one short strategy composed with the signal-candle entry,
   their preview plans with both statuses (the short « not executable
   today »); and the corrected 1h and 15m charts of one plan in the store
   beside the old rendering. Deposited in
   `openinterests-reviews/12-strategy-builder-v3/real-screens/`.

## 5 · Budget and cuts

10 to 13 pull requests, 7 to 8 builder days, 1.5× slip admitted, **stop line
day 11**: past it, Opus stops, reports the exact head and what is missing,
and waits. May cut, in this order: the open-interest magnitude; the
preview's sample from the list; the « key level chosen in the matrix »
options of Stop and Target; the « N candles » validity (hours stay); the
fixed-share stop. May never cut: the fingerprints (v1–v5), the guard tests,
free input without execution authorization, archive never erasing, the
activation explanation, the Weekly divergence, the six modules with Long
and Short, the two prices and the sizing convention, the two statuses that
hide nothing, the EMA data limit, the letters' fix.

External cost: none. Hyperliquid and Binance public reads under the shared
pacer; PineTS on this Mac for the proofs only.

## 6 · Permissions, autonomy, the one checkpoint

**Opus may, without coming back**: choose the implementation; create
branches and push; open and merge pull requests under `docs/LIVRAISON.md`
(result, risk, proof; green CI; no exclusion touched); read the VPS store
read-only by copy; run previews on this Mac; deposit captures in
`openinterests-reviews`; deploy `main` to the VPS after the checkpoint under
the standing rule (Vincent, 2026-09-25: deploy and check, never activate).

**Opus may not**: activate, deactivate or replace a strategy; change
`store.RUNNING`; touch a module that decides an order, the trader's limits
or the detection (`plans.py`, `scan.py`, `pivot4h.py`, `targets.py`,
`risk.py`, `campaign.MODULES`, `machine/*`) — not even the stale docstring
of `pivot4h.py` (§1bis.3); present any preview plan as approved or
executable beyond §1bis.5; define a short structure rule; send any
message; add an external source; update `VALIDATED.json` for a visible page
or chart before Vincent's visual validation; change the scope, the budget
or the authority of this mandate.

**Early escalation** only for: a fingerprint or equivalence failure on v1–v5
that is not a new-code defect; a cross-check that disagrees beyond its
precision after one investigation; a pivot of the 27 plans whose price is
carried by no sub-candle (would contradict §1ter); a scope or budget change.

**The one checkpoint**: the real-screen session (§4.8) on Vincent's v5, on
one long and one short composition, and on the corrected chart, where he
validates the pages and the chart (`VALIDATED.json`), sees the exploration
defaults, and decides deployment. No economic arbitrage is asked of him in
this delivery; his decisions are in §8.

## 7 · Known pitfalls, verified in the code on 2026-10-08

- `document.SPEC` refuses unknown fields: every new key goes through
  `("added", …)` or the stored versions stop validating at render
  (`pages.render` calls `doc.check` on each).
- `strategies/template.py` reads `st["entry"]` and `st["low"]` (B and C)
  and already takes `stop_max` and `r_at_limit` from the document's risk
  rules: the composer generalises it, it does not fork it; the key `entry`
  of the structure dict means B and is not renamed here.
- `catalogue.as_builder` maps engine criteria to builder twins; a new
  parameter on a builder metric must keep the twin of `daily.close_above_20d_high`
  reading as `n` = 20.
- `words.AS_ENGINE` routes `m.oi_change` to `ctx.oi_vs_24h` for display: a
  magnitude comparison needs its own `rule()` and `shown()` branch.
- `limits.EXECUTION` gives the applied limits and how they apply; the
  execution status of §1bis.5 reads them there, never from a constant typed
  in the page.
- `chart.py` l. 278 draws the letters in JavaScript from `p.abc` (name,
  time, price): the fix is in the payload or in that marker mapping, not in
  the strategy; `tfs <= H4` already excludes Daily.
- The checkbox's `onchange` and the ✕ both post `remove`; after pass 1 the
  page's wiring changed — read the branch, not this table.
- The preview reads ten instruments at most; a long allow-list is sampled,
  and the page must say so.
- Python on this Mac is 3.9: run the suite with `uv run --python 3.12`.

## 8 · Vincent's decisions (2026-10-08)

*Ratified by Vincent on 2026-10-08 with one correction, applied: the
worst allowed entry price — maximum buy price for a Long, minimum sell
price for a Short — is the bound at which size, loss at the stop and
risk-reward are computed.*

1. **Archive and restore**, never erasing versions nor old plans; the
   strategy in service cannot be archived directly.
2. **Deactivating** stops new plans and lets the management of open
   positions run to its end. Activation stays a separate mandate.
3. **Choice B**: unchecking keeps the settings and makes the criterion
   inactive; ✕ removes that occurrence. The catalogue keeps its checkboxes.
4. **Candle** keeps its current computation; its name and explanation say
   plainly that it accepts a rise and a fall.
5. **Divergence**: the current definition of two confirmed pivots stays;
   Weekly is added now; the preview shows both dates, prices and RSI values
   compared.
6. **Risk**: free input; the limits the trader really applies are told apart
   visibly from the thresholds that only alert.
7. **Every new strategy aims at a trade plan** — composed from the modules
   of §1bis, never presented as activable meanwhile.
8. **Funding** typed per hour, its indicative annualized equivalent beside it.
9. *(message 1, same day)* **A plan of the builder is a preview exploration**,
   not an economically approved plan nor anything wired to the trader; its
   entry, stop, Target, validity and size rules are an explicit decision of
   his before any activation. The reference price and the worst allowed entry
   price (maximum buy price for a Long, minimum sell price for a Short) are
   told apart; size, loss and risk-reward are computed at the
   worst allowed entry price. A value beyond the trader's limits stays simulable
   with the status « not executable today » and its reason. « EMA free »
   shows the 300-candle data limit and the « history too short » state.
10. *(message 2, same day)* **A–B–C is Momentum Long's rule, not a plan's
    prerequisite**: the builder separates Direction, Entry condition, Stop,
    Target and Validity; no template fixes them on his behalf. The rules
    that choose A, B and C and why B is not the execution price are in
    §1bis.2–3. The letters below 4H are a display defect (§1ter), not a
    selection defect. The strategy in service is not changed by this review.

**Left to Vincent, and nothing else**: ratifying this revised mandate (the
pull request #808 updated); then, at the one checkpoint, validating the
real screens and the corrected chart and deciding deployment. The
exploration defaults of §1bis.8 are shown and editable and decide nothing;
they need no decision now. The approval of any composition's rules (§8.9)
is asked only when an activation is proposed — not by this mandate.
