# Strategy Builder — the usability pass (draft mandate)

*Draft by Fable, 2026-10-08, revised the same evening on Vincent's
correction of the frame. The frame is Vincent's review of the deployed
Builder v3 (741a2f9b) and his decisions of 2026-10-08; Opus's review (2/5 for
usage) and ChatGPT's review are inputs, nothing more. Checked against the
code on `main` (`builder_page.py`, `catalogue.py`, `composition.py`,
`composer.py`, `preview.py`, `words.py`, `editor.py`, `momentum_breakout/
pivot4h.py`, `scan.py`, `plans.py`, `notify.py`, `pages.py`, `telegram.py`,
`campaign.py`, `chart.py`). Authority above it: `docs/LIVRAISON.md`; the
fixed decisions of `docs/machine/STRATEGY-BUILDER-V3-MANDATE.md` (§2, §8)
stay, except where Vincent's decisions below supersede them.*

## 0 · What it is, and what it is not

**The job.** Make the deployed builder understandable and quick for one
person building a strategy without help: the strategy readable in one
sentence; the plan seen on a dated, named chart instead of a tab of modules;
one editing rule (every change kept in the draft, said, undoable); the three
obscure criteria named by what they detect; fewer gestures per criterion.
And apply two decisions of Vincent's that reach beyond the page: **the
six-plans-per-detection limit is removed, in the Builder and in Momentum's
detection in service** (§3); **a Short A–B–C is studied precisely and shown
on charts** — a study, not validated, not executable (§4). New signals are
**not excluded by principle**: step 0 named the missing ones; ratifying this
mandate authorizes the three already defined (lots 9–11); swing failure is
built after Vincent agrees to its definition (lot 12a, a reserved checkpoint);
liquidations and the long/short ratio wait for a source decision (§5).

**Not in it.** The Claude API / natural-language strategy (postponed by
Vincent). Any order path, trader limit (1 % per plan, stop ≤ 10 %),
activation, Testnet or Mainnet action. No short execution: a Short is
composed, previewed, studied — marked « not executable today ».

## 1 · Vincent's points, checked against the code

| Point | Today in the code | This pass |
|---|---|---|
| « The plan » tab useless and incomprehensible | `SECTIONS` ends with `["output", "The plan"]` (`builder_page.py` l. 90): six selects, no picture, no price | The tab disappears; a **Trade** section shows the plan on the chart of the chosen market, modules folded under it (§2.2) |
| Divergence, Candle, Structure incomprehensible; Structure in short? | `words.LABELS`: « Divergence », « Decisive candle », « Closed near its high », « Structure »; `HELP` gives formulas; nothing says a direction | Renamed by what they detect, a schematic, a direction badge (§2.4). Structure's badge says **« Long today — Short under study »**, never « Long only » as a choice |
| « Set » unclear | Windows and presets already send at once (l. 225–227); only typed comparison, values, parameters wait for « Set » (l. 229–235) | No « Set », no « Set the list »: every control sends on change; one status region; Undo (§2.3) |
| « plans per detection » still shows 6 | Editable risk field (`editor.RISK_FIELDS`, Risk section, `words.risk`); `pivot4h.PLANS_PER_DETECTION = 6` ranks the 7th structure « candidate » (`rank`, l. 197–203); `plans.issue` skips any `state != "plan"` (l. 182); the cap is worded in `notify.py` l. 418, `pages.py` l. 201/297/475/581, `telegram.py` l. 693–697; `limits.EXECUTION` reads the v2 `scan.PLANS_PER_SCAN`; `composer.statuses` lists « the trader issues 6 at most » | **Removed everywhere** (§3): its own lot, a change to the strategy in service |
| Editing a criterion takes many clicks | Open the family, check (defaults), window, comparison, value, « Set »: **6 gestures** for « RSI 14 above 70 on Daily » | Recipes as the main path (§2.5): **≤ 3 gestures**, measured |
| Prompt a strategy to fill the modules | — | Postponed (Vincent): out of this mandate |
| Research 2–3 strategies and implement them | Step 0 (Opus): five example strategies classified constructible / partial / impossible, the missing criteria named, the Short study | Input of §4, §5 and the checkpoint (§8) |

## 2 · The page

### 2.1 · The strategy in one sentence
Under the name, one sentence rebuilt after every change: **markets · when ·
direction · entry · stop · Target · size** — e.g. « All Hyperliquid markets
above $5M · when RSI 14 is above 70 on Daily and a 4h pullback in an uptrend
is confirmed · Long · buy up to 1 % above the signal close · stop one step
under the signal candle · Target 2 R · 1 % of the reference capital at the
worst allowed entry price ». Written by the server (`words`), never by the
page; on the version pages too. Execution reasons stay on the plan.

### 2.2 · The Trade section, around a chart
Replaces « The plan ». For the market chosen in the preview sample (the first
until one is chosen), a chart **on the timeframe that produced the entry** —
the signal candle's (1h, 4h or Daily) for the signal-candle entry, 4h for the
structure entry — **named and dated** (« SOL · 1h · signal candle closed
2026-10-08 12:00 UTC »), with that candle marked, draws the closed candles the
preview read, with the plan's prices **from the same preview**: the
**worst allowed entry price** (labelled so: maximum buy price for a Long,
minimum sell price for a Short), the stop and the Target; the A–B–C letters
when the entry is the structure. Under it: the plan's figures (`plan_rows`),
its two statuses, then the six modules folded (« Change the plan »),
unchanged in meaning. No preview yet = the chart area says so and offers
Preview. The drawing reuses `chart.py` (`DRAW_JS`, `lwc.js` served by the
site) through a new pure payload builder taking a plan and candles —
`chart.payload` requires a fiche and is not forked. The preview response
carries, for every market with a plan (ten at most, 90 candles each), the closed
bars of the entry's timeframe, so choosing another market reads nothing again
(revised 2026-10-09, ratified by Vincent; it said « the chosen market only »).

### 2.3 · One editing rule
Every control (selects, inputs, window buttons, presets, radios, the allow
list) sends on change — typed inputs on change/blur, never per keystroke. One
region, present at load, `role="status"` (WCAG 2.2 SC 4.1.3, polite, never
focus-stealing): « Saving… », then « Saved to the draft · 14:02:11 — Save as
v6 keeps it », or « Not saved: <the editor's reason> ». **Undo** steps back
one change (the editor keeps the previous draft snapshot; `undo` is an
operation like the others, refused when nothing to undo). « Save as vN »
and Discard stay explicit. No slider for any free value: typed, with its unit.

### 2.4 · The three criteria, by what they detect
Wording only; ids, parameters, defaults and verdicts untouched.

| Today | Label | Explanation (first line) | Badge |
|---|---|---|---|
| Divergence | **Momentum fading** (RSI or CVD divergence) | « Price makes a higher high but RSI 14 a lower one: the move is losing strength (bearish). The mirror on lows is bullish. » | Bearish → Short · Bullish → Long |
| Decisive candle / Closed near its high | **Decisive candle** · **Closed near its high** (family « Candle ») | « A candle whose body fills most of its range — a rise or a fall, the direction is not read. » / « The close sits near the top of the candle. » | Long or Short |
| Structure | **Pullback in an uptrend (A–B–C)** | « A high B, a higher low C, price between them: the uptrend held its pullback. » | **Long today — Short under study (§4)** |

A small inline schematic each (SVG, ≤ 1 KB, in the catalogue payload); the
badge is read from the catalogue, never typed in the page.

### 2.5 · Fewer gestures
Recipes first: each metric lists its presets first; clicking a preset of an
unchecked metric adds the criterion with that preset and its default window
in one gesture; the typed form stays below for free values. Beside the
input, the sample's current value when a preview was run (« BTC today:
61.3 »). Target: « RSI 14 above 70 on Daily » in ≤ 3 gestures, « Funding
below 0.01 %/h » in 2.

## 3 · The six-plans limit removed — a change to the strategy in service

**Independent of every other lot**: built first, without waiting for the page lots or the studies.

**Decision (Vincent, 2026-10-08)**: no cap on plans per detection, in the
Builder and in Momentum's detection; the 7th eligible market is no longer a
« candidate » because of its rank.

**What changes.** `pivot4h.rank` keeps its order (largest 24 h notional
first — the listing order) and gives every structure `state = "plan"`;
`PLANS_PER_DETECTION` and the v2 `scan.PLANS_PER_SCAN` go; `plans.issue`
issues every eligible structure (the other withholds — no reference
capital, a blocked coin, one trade per market — keep their named reasons);
the words « beyond the six plans » (notify, pages, Screener, Telegram scan
line, the rules page) disappear; `limits.EXECUTION` loses
`plans_per_detection`, `composer.statuses` its reason; the Builder's Risk
section loses the field; the document key becomes optional (absent = no
cap), stored versions keep their 6 and are never rewritten. **An old value
never re-applies the limit**: the preview, the composer's statuses and any new
draft or version started from v1–v5 ignore `plans_per_detection` (a new draft
drops the key; reading an old version shows it as history, never as a rule);
the historical fingerprints stay intact.

**Versioning.** `momentum.version()` exports v1–v4 from constants, including
`plans_per_detection`, with pinned fingerprints (`test_strategies_momentum.py`):
the exports **freeze 6 for v1–v4**, so their fingerprints do not move; the
detection without a cap is the next Momentum rules version
(`RULES_VERSION` 3 → 4) exported as the next number after the store's last
(Vincent's saved v5 exists) and pinned; `store.RUNNING` is updated to it.

**Proofs.** The 32 detection fixtures: the close `h4-2026-10-06T04` has 8
structures, 2 withheld by rank today — after the lot, 8 issued, no
`state == "candidate"` by rank anywhere in the 32; every other detection
unchanged (same plans, same prices); no page, list or message contains
« six plans » / « beyond the 6 »; fingerprints v1–v4 unchanged, the new one
pinned; the fiche of a plan keeps its `rank` (listing order only); a draft
started from v4 or v5 carries no `plans_per_detection`, and the preview of a
version that still stores 6 shows no cap and no « 6 » reason.

**Risk note.** More plans per detection → more cards and Telegram rows on a
busy close (8 instead of 6 on 2026-10-06); nothing else moves: 1 % per plan,
stop ≤ 10 %, one trade per market, Confirm per plan. `scan.py`, `plans.py`,
`pivot4h.py` are **not GO-pinned** (`campaign.MODULES`: testnet, trader,
campaign, intention, follow, record, telegram, indicators — verified); the
Testnet campaign is **closed** since 2026-10-08 15:53 UTC and any
resumption needs a new GO anyway. Risk level: without capital
(`docs/LIVRAISON.md`); deployed under the standing rule, Vincent's
decision being the GO for this change.

## 4 · A Short A–B–C: the study (no execution)

« Long only » describes today's engine (`pivot4h.structure` defines the
higher-low pullback only), not Vincent's choice for the Builder. Opus
produced, in step 0, a first **precise Short definition**
(`openinterests-reviews/13-strategy-builder-step0/`, 2026-10-08: 56 structures over 15
markets and 10 days, three charted examples — BTC, ETH, SOL). It found the structures often
tiny (C′ a median 1.41 % under A′, as little as 0.02 %) and its Target a simplification (the
nearest of the previous Daily, 2-week or 45-day low ≥ 2 % under B′), not the long's
credible-obstacle rule. What remains for this lot: a failure example, the Target as the mirror
of `targets.select`, and the size question stated for Vincent. It must contain, as the exact
mirror unless the study argues otherwise:

- **Pivots**: a pivot low B′ = the most recent confirmed pivot low (a 4h low
  strictly beyond the two lows before and after, confirmed two closes
  later), refused if any 4h close lies below B′ after its confirmation; A′ =
  the most recent confirmed pivot high before B′; C′ = the most recent
  confirmed pivot high after B′, **lower than A′**, refused if any close lies
  above C′ after its confirmation; the last 4h close strictly between B′ and C′.
- **Entry condition**: the structure confirmed; reference price = the mark
  at detection; **worst allowed entry price = minimum sell price**, the
  highest of three bounds (the stop 10 % away; one step above a credible
  support; the price still leaving 2 R to the Target).
- **Invalidation**: a 4h close above C′ (the structure is void); a close
  below B′ before the fill (the move left).
- **Stop**: one step above C′. **Target**: the key level below selected by
  the mirror of the rule in service, at least 2 % under B′.
- **Examples**: at least three on recorded Hyperliquid 4h candles
  (`data/hl/`), drawn with `chart.py` (`standalone_html` / `render_png`),
  letters checked against the candles, each with its worst allowed entry
  price, stop, Target and the risk-reward at that price — including one
  that would have failed.

Delivered as a dated note in `openinterests-reviews/13-strategy-builder-
usability/short-structure-study/` (not a PR, until decided), every surface
saying **« study — not validated, not executable »**. **Decision left to
Vincent after reading it**: whether the Short structure becomes an entry
option of the Builder (a later lot, previewable, still « not executable
today »), and whether it ever reaches the engine (a Momentum mandate).

## 5 · Missing signals — four named lots, two awaiting their source

Step 0 (`openinterests-reviews/13-strategy-builder-step0/`) named the criteria
the five example strategies lack. The four built on data already read are
**lots of this mandate** (§6), each with its proofs; the two needing a new
source wait for Vincent's source decision.

| Criterion | Data | Where it lands | Lines | Status |
|---|---|---|---|---|
| Breakdown below the low of the last N candles (mirror of `m.breakout_high`, N free 2–299) | Hyperliquid candles, already read | `document.CATALOGUE`, `evaluate`, `words`, catalogue | 100–150 | lot 9 |
| EMA against EMA (e.g. EMA 21 above EMA 50, periods free 2–300) | candles (`indicators.ema_last`) | same | 100–150 | lot 10 |
| Relative strength **underperforming** BTC/ETH (mirror of `outperforms`, same windows) | comparators already read | `evaluate`, `words` | 60–100 | lot 11 |
| Swing failure | candles + the levels matrix | same, plus a level parameter | 150–220 | lot 12, **definition first** |
| Liquidations · long/short ratio | a **new source** (Binance futures public endpoints; Hyperliquid has none) | collector + registry + evaluator | 300+ | **awaits the source decision** |

**Swing failure — the definition is fixed before any code** (lot 12a, a short
note in `openinterests-reviews`, Vincent's agreement before 12b): which
**level** (a key level of the matrix — previous Daily/Weekly high or low — or a
confirmed swing pivot, the same pivots as A–B–C), what counts as the **wick
crossing** (the candle's high above the level by at least one price step for a
bearish failure; its low below for a bullish one), the **close back** (the
same candle's close back on the other side of the level, on the chosen
timeframe), and how long the signal lives (until the next close beyond the
wick, or N candles). Shown on recorded candles: two firing, one refused.

## 6 · Lots, in order

| Lot | Content | Lines |
|---|---|---|
| 1 | Words: the three criteria renamed, explained, badged, schematics; the funding criterion's failure reason fixed for « above » (step 0 found « funding above threshold » shown when the rule asks for a funding above a value) | 160–240 |
| 2 | The six-plans limit removed in the detection, the words, the exports and fingerprints, the Builder field, `limits`, `composer` (§3) | 220–300 |
| 3 | The one sentence: `words.sentence`, builder top and version pages | 140–200 |
| 4a | Auto-save on change, the status region, « Set » and « Set the list » removed | 150–220 |
| 4b | Undo: the previous draft snapshot, the `undo` operation, the button | 140–200 |
| 5a | The plan chart payload (pure, from a composed or Momentum plan and candles); the preview carries the chosen market's bars | 150–220 |
| 5b | The Trade section: tab removed, chart drawn, figures, statuses, modules folded; phone and desktop | 200–280 |
| 6 | Recipes first, add-by-preset, the sample's value beside the input; the gesture-count test | 180–260 |
| 7 | The Short A–B–C study (§4): a note and charts in `openinterests-reviews`, no PR — the credible Target, a rejected example, the minimum-size question | — |
| 9 | Breakdown below the low of N candles (§5) | 100–150 |
| 10 | EMA against EMA (§5) | 100–150 |
| 11 | Relative strength underperforming (§5) | 60–100 |
| 12a | Swing failure: the definition note, Vincent's agreement (§5) | — |
| 12b | Swing failure: the criterion, after 12a | 150–220 |
| 8 | Real screens at 400 and 1 280 px, `docs/PILOTAGE.md`, the checkpoint | — |

About 1 760–2 570 lines, tests included, 13 pull requests under the 300-line
target (450 hard refusal), measured on the diff. 7 to 8 builder days, 1.5×
slip admitted, **stop line day 11**: past it, Opus stops, reports the exact
head and what is missing, and waits. May cut, in this order: the sample's
value beside the input; the schematics (badge and words stay); Undo (the
status region stays). May never cut: the limit's removal with its proofs,
the sentence, the chart, the removal of « Set » with the status region, the
three renamings, the badge, the Short study.

## 7 · Proofs owed — acceptance

1. **Nothing regresses beyond lot 2**: strategy suites green; Momentum v1–v4
   and Vincent's v5 fingerprints unchanged; guard tests pass (no order path,
   detection or message reads a document); `composer` arithmetic,
   `evaluate` verdicts, `limits` for risk and stop, `campaign.MODULES`
   untouched (`git diff --stat` in each PR).
2. **Lot 2** as §3: the 32 fixtures, `h4-2026-10-06T04` issuing 8, no state
   « candidate » by rank, no « six plans » wording, the new version pinned.
3. **Browser tests** (Playwright, the `tests/test_strategies_builder_page.py`
   harness) **at 400 and 1 280 px**: the sentence present and rebuilt after
   a change; no element named « Set »; no « The plan » tab; the Trade section
   with a chart whose title names the market and the last close; the entry,
   stop and Target drawn equal the plan rows' figures; the modules
   reachable; the structure's badge « Long today — Short under study »; no
   « plans per detection » input.
4. **Status message**: an element with `role="status"` exists at page load;
   after one change its text starts with « Saved to the draft »; after a
   refused change, with « Not saved: »; asserted with
   `get_by_role("status")`. Undo restores the previous draft (rules and sha
   equal); Undo with nothing to undo is refused and said.
5. **Gesture count**: a test scripting « RSI 14 above 70 on Daily » and
   « Funding below 0.01 %/h » counts clicks and typed fields: **6 and 5
   before** (recorded as the baseline), **≤ 3 and ≤ 2 after**.
6. **Chart payload**: on recorded candles, for one composed long, one
   composed short and Momentum v5's plan, the payload's entry, stop, Target
   and A–B–C equal the plan's and the fiche's; the candles stop at the
   signal close.
7. **The Short study**: every example's letters checked against the source
   candles; every figure derived by hand in the note; « study — not
   validated, not executable » on every page and picture.
8. **Real screens** at 400 and 1 280 px in
   `openinterests-reviews/13-strategy-builder-usability/real-screens/`.

## 8 · The one checkpoint

An **unaided session**: Vincent, alone, builds — in the **local version** of the
builder, served on his own screens from the candidate code (pages are deployed
only after validation) — a
strategy **fully constructible with today's catalogue** (chosen by Opus from
step 0's « constructible » class, named in the PILOTAGE entry before the
session), in **under 5 minutes**, and says in one line per module what each
does. Then he opens **one impossible case** from step 0 and the gap must be
evident on screen (the missing criterion or data named where he looks for
it, not discovered in a preview). Pass = both; fail = the mandate reopens at
the lot the failure names. He validates the pages (`VALIDATED.json` updated
only then) and then decides deployment of the page lots. The same session is
where he reads the Short study (§4).

**A reserved checkpoint, distinct from the session**: the swing failure
definition (lot 12a) — level, wick crossing, close back, life — shown on
recorded candles (two firing, one refused); Vincent agrees or amends it, and
only then is 12b built.

## 9 · Permissions

**Opus may, without coming back**: choose the implementation; branch, push,
open and merge under `docs/LIVRAISON.md` (result, risk, proof; green CI; no
exclusion touched); change `pivot4h.py`, `scan.py`, `plans.py`, `notify.py`,
`pages.py`, `telegram.py` words and `store.RUNNING` **for lot 2 only**, as
decided; run previews on this Mac; deposit captures and the study in
`openinterests-reviews`; deploy `main` to the VPS under the standing rule
(Vincent, 2026-09-25: deploy and check, never activate) — lot 2 is built and merged
as any lot but **deployed only with Vincent's agreement** (it changes the
detection in service); the page lots after the checkpoint. **Ratifying this
mandate authorizes lots 9, 10 and 11** (breakdown below the low of N candles,
EMA against EMA, relative strength underperforming) and lot 12a.

**Opus may not**: activate, deactivate or replace a strategy beyond lot 2's
version bump of Momentum; change `limits.EXECUTION` for risk or stop, any
GO-pinned module (`campaign.MODULES`, `machine/*`), the trader; change a
verdict, a formula or a default of any existing criterion; build swing failure
(12b) before Vincent agrees to its definition, a source-dependent signal before
the source decision, or a Short entry option before Vincent's decision; add an external source; call
the Claude API; present a preview plan or the Short study as approved or
executable; update `VALIDATED.json` before Vincent's validation; resume
Testnet (a new GO); change the scope, the budget or the authority of this
mandate.

**Early escalation** only for: a fingerprint failure on v1–v5 that is not a
new-code defect; a detection fixture other than `h4-2026-10-06T04` that
changes under lot 2; a lot that cannot stay under 450 lines without cutting
a « may never cut » item; a scope or budget change.

**Left to Vincent, and nothing else**: ratifying this mandate (which
authorizes lots 1–11 and 12a); the agreement to lot 2's deployment; the swing
failure definition (12a, reserved checkpoint); the unaided session of §8;
after the Short study, whether it becomes a Builder entry option (§4); the
source for liquidations and the long/short ratio, whenever he chooses.

**Revision 2026-10-09** (Vincent: « inclut les graphiques et go pour ratifier »):
§2.2 — the preview carries the chart of every market with a plan, not only the
chosen market's (#845, after the product design review).
