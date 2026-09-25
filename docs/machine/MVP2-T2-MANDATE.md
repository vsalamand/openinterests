# MVP 2 · tranche 2 — create and evolve a specialist: the mandate

*Design session of 2026-09-25 with Vincent (prototype
https://claude.ai/artifact/QPRDEVgy6bpJxuYJUByzrV, revision 4). Corrected
after the Fable and Astra reviews and Vincent's arbitration of the same day,
then after Vincent's UX review of the prototype
https://claude.ai/artifact/EDrt1qo1uoN9QqxAuXZhdi (the visual direction of
this mandate, not a specification to copy pixel for pixel).
This is the builder's mandate. It is ratified only by Vincent's explicit
approval, which is the condition of merging the pull request that adds it.
It changes `MVP2-SPECIALIST-CONTRACT.md` only through the amendment of §8,
whose normative text is `MVP2-SPECIALIST-CONTRACT-ADDENDUM-1.md` and which
Vincent ratifies as a separate decision. Neither ratification activates a
specialist or authorises a testnet or mainnet operation. Every user-facing
text is in English.*

## 0 · Purpose and limits

Establish the **capacity to create and evolve specialist agents** in the
admin tool:
- create agents without code in an available family;
- see the effect of a change before saving it;
- replay two versions under common conditions;
- run one complete demonstration of the version just changed, isolated
  from the current market.

**Scope, stated plainly.** This tranche delivers an **agent configurator**
and an **assisted process for adding families**. It is not an autonomous
strategy builder.
- In the admin: create and tune a specialist in an available family.
- Adding a family: a short brief handed directly to the builder (one admin,
  no request or tracking interface), which the builder turns into code with
  tests. The family then comes back into the same preview, replay,
  versions and demonstration.

This tranche proves the second half with Range Reclaim itself: §2 is its
brief.

The construction case is **Range Reclaim · BTC · 4h**. No edge is claimed.
Its historical result is neither a reason to reject it nor an expected
performance.

Out of scope: setup optimisation, ranking, observation periods, proof
machines, general frameworks, new exit semantics, storage of Hyperliquid
history.

The product targets mainnet and the pilot is a test bench. Nothing on
screen may present a simulated confirmation price as an executed order.
Value Pullback stays inactive. There is **no activation and no testnet or
mainnet operation** in this tranche. A demo is not a UX validation: the
catalogue, the card and the admin are judged in the real product.

## 1 · Observable result (definition of done)

### Result 0 — a family built from its brief, with low coupling

0. Range Reclaim is built from §2 with **low coupling as the objective**,
   not an absolute ban on touching a shared file:
   - **the common contract first** (§3): the minimal family contract, the
     family-aware form, the removal of Value Pullback's assumptions from
     shared code. It changes no behaviour of Value Pullback;
   - **then the family**: its module, its tests, its fixtures and scenario,
     one line in `families.py`, and as few shared files as possible.
   - The delivery reports **every shared file touched** by the family's
     changes, with its line count and its reason, and **the couplings that
     remain** for the next family. Known today, to resolve or report
     (read on `main` 1b4db3e1):
     - `research/paper/model.py:240` reads `params["target_r"]` for every
       specialist; Range Reclaim has no `target_r`;
     - `research/paper/derive.py:778` and `:790`, and
       `research/paper/telegram_text.py:404`, write "take profit … (N R)"
       from `plan["target_r"]`: a ratio label to generalise, since the
       target is now a market level;
     - `research/paper/derive.py:191` reads the parameter name
       `approval_window_min`, which the family must keep or the contract
       must name;
     - `research/paper/telegram_text.py:209` and
       `research/paper/dashboard.py:70`: Value Pullback's exit texts;
     - `specialists/admin.py:170`: the form shows the first family;
     - accepted as they are for this family: 1h candles and `COIN = "BTC"`
       in the market reader, the rule exit decided on a 1h close by the
       engine, one active specialist in the pilot.

   The family then appears in the admin, and Results 1 to 3 show a
   specialist created and tuned in it, with a card faithful to its version.

### Result 1 — the right family, two agents, no code

1. In the creation form, selecting `range-reclaim` shows **that family's**
   parameters, bounds and help. Today the form always shows the first
   family's (`admin.py:170`).
2. The admin creates **two distinct Range Reclaim agents without code**:
   "Range Reclaim · BTC" at the defaults, and a second agent that differs
   by at least one declared parameter. Each has its own identifier,
   versions and preview.
3. **No Value Pullback text or behaviour** appears in Range Reclaim's path:
   card, preview, admin, progress and end messages, dashboard. Today
   the rule-exit cause "Back inside yesterday's value" is hardcoded in
   `telegram_text.py:209` and `dashboard.py:70`. The preview never shows an
   hour that is not a 4h decision as a failed setup.

### Result 2 — see a change, then replay it fairly

4. **Before saving**, "Preview these settings" with `min_ratio` (minimum
   target/risk ratio) changed from 1.5 to 2 shows:
   - the readable rule with the new value;
   - **the same example** at both values. Reference case, 20 Apr 2026,
     4h candle closing 04:00 UTC: the target/risk ratio is 1.52 from the
     estimated entry, so version 1 sends a card and the trial version is
     silent, with that reason.
5. Saving creates **version 2**.
6. "Replay versions" runs **the two chosen versions (default: v1 and v2) in
   one pass**:
   - the candles and funding are read once;
   - the fee and fill assumptions are the same;
   - the code executed is the same.
7. The pass shows **one block per version**, side by side, each with:
   - the number of trades;
   - the net R;
   - the worst drawdown in R;
   - the open trades and the incomplete trades, counted explicitly;
   - the trade list (entry time, side, entry, stop, target, exit cause,
     exit, R).

   There is no ranking, no merged figure and no "better" label. The two
   trade lists may legitimately differ: a higher threshold removes setups,
   which can also change which later setups find no trade open. The block
   stays short (Vincent: "remove the superfluous"): four figures, one line
   for open or incomplete trades, a folded trade list, provenance folded
   under "Data and assumptions".
8. **One compact provenance line** gives:
   - the fingerprints of both versions;
   - the candle window, with the hashes of the candles and of the funding
     used;
   - the declared fee rate and the engine's slippage;
   - the code revision executed and the family version.
9. **Earlier passes stay unchanged**, listed under the latest one, and a
   pass is never rewritten. A completed pass with zero trades is a result.
   A failed read is not: it is reported as a failure and stores no pass.

### Result 3 — the demonstration of the chosen version

10. From the page of **the chosen agent and version** (the reference case
    is v2 at `min_ratio` 2), the admin sees **the card that will be sent**
    before sending it, then "Send to Telegram" starts the **fixed named
    scenario**. The scenario supplies the **historical data** only. **The
    chosen version's parameters produce the plan**, so the card carries
    `v2`. Reference scenario: 18 Jun 2026, 4h candle closing 08:00 UTC,
    target/risk 2.05 from the estimated entry.
11. If the chosen version is silent at the scenario's hour, or if its
    `max_hours` goes past the end of the scenario's data, the demonstration
    is **refused with that reason**. It never falls back to other
    parameters.
12. The card goes through the **real approval service**:
    - two presses, Approve then Confirm;
    - expiry and refusal are effective: 15 min to approve, 60 s to confirm,
      then a terminal `Refused`;
    - the confirmed plan is recorded before it is displayed;
    - then `Scenario in progress`, and `Scenario ended · <cause>`, at a cause and a price consistent with **v2's plan** (target,
      stop, rule exit or time stop, depending on what the historical
      candles gave). In the reference scenario, the stop: exit 63 499
      against a stop of 63 562, −$11.28 fees included.
13. **No line in the product journal** is attributable to the
    demonstration, and the existing isolation tests keep passing.

### UX acceptance

**One check, after delivery, on the real admin screens and in Telegram**,
in the session already planned with Vincent. It is not a validation period
and not a new design cycle. Vincent reports only what he did not
understand or read wrongly; those points are corrected within the budget.
Two readings count:

- **Admin.** Vincent can do all of the following without a command or a
  technical explanation: choose the family, create an agent, change a
  setting, understand the effect before saving, find v1 and v2 again, and
  start the demonstration.
- **The card, on an iPhone.** In about ten seconds, Vincent can say:
  - why the setup is proposed now;
  - what risk he takes;
  - when the card expires;
  - what each of his two choices produces.

  The v2 card and the followed plan tell the same story. User surfaces
  carry no simulation prose and no technical metadata.

### Messages, as Vincent reviewed them (2026-09-25)

- **Telegram's own formatting only**: bold, italic, one monospace block for
  the plan, inline buttons. No coloured badges, no laid-out columns.
- **Why now** makes three things readable: the **trigger fact** (with its
  numbers), the **thesis** ("the move back into yesterday's range can
  continue up to yesterday's high, 66 429"), and the **trade's
  invalidation** after entry ("invalidated after entry by an hourly close
  back below 63 878"). No "the specialist says/thinks", no story about
  buyers' or sellers' intentions. The builder writes the exact sentences
  within these rules.
- Three different things, never merged in the text: the **card's
  validity** before a decision ("Card valid until 14:17 while BTC stays
  between 63 878 and 64 518"), the **trade's invalidation** (the rule
  exit), the **protective stop** (a level in the plan block).
- The plan block: entry `≈`, stop with its loss **marked `≈`** (fees and
  slippage come on top), target with its gain, the target/risk ratio, size.
- **States of a trade followed by the test bench** (the pilot, no order):
  `In progress` then `Ended · <cause>`, with the same plan block as the
  card. This provisional label replaces `Followed`, which did not read
  clearly (addendum 1, §5). `Opened` / `Closed` are said **only after an
  observed opening**, on mainnet.
- **Demonstration**: a discreet `DEMO` at the start of each message; the
  **date of the historical setup** stated apart from the message's own
  time; `Scenario in progress`, `Scenario ended · <cause>`.
- **No sentence explaining the simulation** anywhere in the interface:
  "No real order: this demo follows the plan on past prices" and its like
  are excluded.
- The creation form shows every parameter **editable, with its range, its
  default and one line on what it does** (for example, the stop buffer:
  "the stop sits this far below the dip's lowest point, the swing low of
  the 4-hour candle").

The verdict belongs to Vincent. The builder never declares the UX passed
from the prototype or from automated tests alone. The catalogue and the
complete user journey remain separate subjects unless they are actually
walked through in that session.

## 2 · The family `range-reclaim` (version 1)

The family is pure, like `value_pullback`: closed candles in; out, either a
setup with its plan in fixed levels or a named silence. It decides only at
**4h boundaries** (00:00, 04:00 … UTC), on the 4h candle aggregated from
the four 1h candles the product already reads.

| Element | Long (the short mirrors it at yesterday's high) | Default |
|---|---|---|
| Universe | BTC-PERP on Hyperliquid, closed 1h candles aggregated to 4h | BTC only |
| Context | yesterday's UTC high and low, from its 24 closed 1h candles | — |
| Trigger | the 4h candle trades below yesterday's low and closes back above it | — |
| Silences | the target/risk ratio is below `min_ratio` · it closes below the low (a breakout, not a reclaim) · a close of the day is already below that low · not the first sweep of that side today · the sweep goes deeper than `max_depth_atr` × ATR(14, 4h) · the stop distance is outside [`stop_min_pct`, `stop_max_pct`] · data is missing · a card or trade of this agent is already open | `max_depth_atr` 1 · `stop_min_pct` 1 · `stop_max_pct` 5 |
| Reference entry | close of the 4h setup candle; the estimated entry adds 0.04 % adverse slippage | — |
| Stop | sweep low − `stop_buffer_atr` × ATR(14, 4h), fixed at proposal | `stop_buffer_atr` 0.1 |
| Target | **a market level: yesterday's high** (short: yesterday's low), fixed at proposal. It is set by the family, not a setting | — |
| Target/risk threshold | silent when (target − estimated entry) / (estimated entry − stop) is below `min_ratio`. **One base everywhere**: the estimated entry is the close × (1 + 0.04 %) (short: − 0.04 %), the price the card shows and the outcome engine fills at; the threshold, the card's ratio, the entry zone and the replay all use it | `min_ratio` 1.5 |
| Rule exit (after entry) | **a 1h close below yesterday's low**: the reclaim failed. The short exits on a 1h close above yesterday's high. The level is fixed at proposal. | — |
| Time stop | `max_hours` after the signal, taken at the next open | `max_hours` 48 |
| Card validity | `approval_window_min` after the signal | 15 |
| Entry zone | from yesterday's low up to the price where the target/risk ratio falls to `min_ratio` | — |

**Card facts.** See "Messages" in §1: the trigger fact, the thesis, the
trade's invalidation, then the plan block and the card's validity.

**Target principle.** Vincent's rule (2026-09-25): a trade's target is an
identifiable market level (a level, a reaction, a visible convergence on
the chart); the target/risk ratio is a **minimum selection threshold**, not
a target fixed in R. Yesterday's high is this family's target; it is not a
rule for other families.

**Exit causes** (the texts shown by Telegram and the dashboard):

| Exit | Long | Short |
|---|---|---|
| Stop | Stop | Stop |
| Target | Target | Target |
| Rule exit | Back below yesterday's low | Back above yesterday's high |
| Time stop | Time stop | Time stop |

**Reference from the design session.** A scratch run with the product's
outcome engine, not a condition: Hyperliquid BTC 1h, 1 Mar – 25 Sep 2026.
With `min_ratio` 1.5: 14 trades, −10.44 R. With `min_ratio` 2: 11 trades,
−10.16 R. It is **not a performance**.

## 3 · The family contract, as small as possible

**Already consumed, kept as is:** `FAMILY`, `VERSION`, `NAME`, `JOB`,
`PARAMS`, `check`, `evaluate`, `SILENCES`, `MISSING`, `EXITS` (fixed exits
only), `zone_exit_reason`, `describe`, `reading`, `declaration`.

**Added:**
- `DECISION_H` (1 or 4). The preview and the replay iterate only these
  hours; the pilot records the other hours without a verdict.
- `EXIT_TEXTS`, keyed by exit and by side. Telegram and the dashboard read
  it instead of their hardcoded texts.
- `rule_text(values)`: the readable rule, if / then / else, with the
  version's values.
- `EXAMPLES`: two recorded fixtures, one card and one silence, shared by
  the tests and the admin page.
- `DOSSIER_KINDS`: the dossier forms this family accepts for activation
  (§8).

**Tested:** a conformance test goes through `FAMILIES` and checks these
members and the two fixtures for every family.

There is no generic framework and no composable rule language.

## 4 · The replay: one pass, two versions, reuse only

The replay is a loop, not an engine.
- It reads the served 1h candles (about 5 000) and the Hyperliquid funding
  for that window **once**, with the existing market reader.
- For each chosen version, at each decision hour of the family, it calls
  `evaluate()`.
- For each setup, while no trade is open (one position at a time, as in
  the product), it calls `research/paper/engine.simulate` from the setup
  close, with the plan's levels.

**Assumptions:**
- Fees are a declared constant: 0.045 % per side, the Hyperliquid taker
  rate. The engine receives it as one read per UTC day, labelled as
  declared. Slippage and exit precedence are the engine's.
- Not simulated, and said on the result: the 15-minute decision window and
  the entry zone. Fills are "from the setup close".

**Storage:** one file per pass in the agent store, never rewritten. It
holds:
- the candle window and the hashes of the candles and of the funding;
- the fee and fill assumptions;
- the code revision and the family version;
- one block per version, bound to its fingerprint.

The hashes document the inputs. Since no data is archived, they do not
guarantee a future identical replay. When the family or engine code
changed between two passes, the provenance says so: an old family version
number is never run under new code silently.

A pass writes **nothing** to any journal.

**Evidence from the design session:** this loop, on Value Pullback v1 and
two years of Binance data, found the same 179 trades as the Pine dossier.

## 5 · The demonstration scenario and its safety boundary

**The scenario** is a small recorded fragment, committed with the family.
It is a closed Range Reclaim trade on Hyperliquid BTC (reference: 18 Jun
2026, 08:00 UTC), with:
- the 1h candles from about 96 h before the signal to at least 49 h after
  it (yesterday's range, ATR(14, 4h), the time stop);
- its hourly funding;
- the declared fee rate **for each UTC day the scenario spans**, from the
  setup day to the exit day (the engine prices each execution with a read
  of its own UTC day);
- its historical reference price, the setup close.

It is a few kilobytes. No history is archived.

**Safety boundary:**
- The scenario reader exists only in the **demonstration network**
  (`network: demo`, separate journal, `demo-` identifiers).
- **The product pilot refuses any named scenario**, and a test proves it.
- The demonstration path takes **only** from the scenario:
  - the candles, for the plan and the trade's end;
  - the historical reference price, as the price read while the card
    waits and at confirmation;
  - the declared fee rate of each UTC day it needs;
  - the recorded funding.
- The **current price, today's fees and the recent funding window never
  intervene**. A test makes them hostile and the demonstration still
  reaches its end.

**Two clocks, stated:** the **real clock** governs the buttons (15 min,
60 s); the **historical chronology** governs the trade. The confirmation
price is historical and declared as simulated: it proves no mainnet
execution. Because the waiting price is the fixed reference, an
entry-zone refusal cannot occur in this scenario. The zone logic stays
covered by the existing tests.

## 6 · The admin page, kept simple

It reuses the existing page, store, versions and preview. It adds:
- the family-aware creation form;
- the readable rule and the two examples in the pre-save preview;
- "Replay versions": choose two, default the latest two; the two blocks,
  the provenance line, and the earlier passes listed below;
- "Run the demonstration" on the page of a version.

- every parameter editable with its range, default and one line of help;
- the card that the demonstration will send, shown before sending.

It does not add: an hourly census page, automatic comparison or ranking,
charts beyond the existing ones (a chart of the example, TradingView-like,
is noted for later), a parameter search.

## 7 · Proofs the builder owes

**Family**
- Tests derived by hand: trigger, each silence, plan levels, symmetry, the
  non-decision hours, the two fixtures.
- The rule exit fires on a 1h close **below** yesterday's low for a long,
  and **above** yesterday's high for a short.
- The conformance test over `FAMILIES`.
- **The coupling report** (Result 0): every shared file the family's
  changes touched, with its reason, and the couplings that remain.
- **One ratio base**: for a given setup, the ratio in the rule, on the
  card, at the entry-zone bound and at the replay's start are computed from
  the same estimated entry (a test).

**Decoupling**
- No Value Pullback text in Range Reclaim's card, preview, end messages or
  dashboard: one test per rendering, including the long and short exit
  causes.
- The creation form shows the selected family's parameters (a test with
  two families).

**Replay**
- A fixture whose trades are derived by hand.
- Both versions of a pass read the same candles and funding (a test on the
  pass file).
- A pass is never rewritten, and writes no journal line.
- Open and incomplete trades are counted.
- The one-off reproduction of Value Pullback v1's 179 trades, recorded in
  the PR; the data is not committed.

**Demonstration**
- At v2, the card carries `v2` and v2's plan (target/risk 2.05 on the reference scenario).
- It runs end to end through the approval service while the current price,
  today's fees and the recent funding window are hostile.
- Expiry and the 60 s refusal are effective.
- A scenario whose trade crosses a UTC day is priced with the declared
  rate of each day, and never with the current fees (a test).
- Card plan = recorded plan = followed levels = exit (contract §9).
- The product pilot refuses a named scenario.
- No product journal line.

**Screens:** the catalogue and the card show no `paper`, and no replay
figure outside the specialist's detail.

## 8 · Dossier and activation — the amendment, a separate decision for Vincent

*Summary. The normative text is `MVP2-SPECIALIST-CONTRACT-ADDENDUM-1.md`.
If Vincent does not ratify it, this mandate does not start as written: the
`replay` dossier kind and the scenario demonstration would have to be
reframed.*

**Form, per version and for every family.** A version's dossier is one of
two kinds, always bound to the version's fingerprint and labelled:
- `typed`: the existing typed summary, labelled `Declared backtest ·
  third-party tool`;
- `replay`: a reference to a **completed pass** that includes this version
  (§4), labelled `Historical replay · product rules · simulated fills`.

There is no special case written for a family name in the store.

**What the existing condition accepts today:** activation is refused
unless the version has a typed dossier bound to its fingerprint
(`store.activation_refusal`). The family must also match the code, and
declare fixed exits only.

**The amendment:** the condition becomes "a dossier bound to the
fingerprint, of a kind listed in the family's `DOSSIER_KINDS`".
- Value Pullback declares `typed`: its policy is unchanged, Pine dossier
  included.
- Range Reclaim declares `replay` and `typed`: the replay is its normal
  path, and **Pine is not required**.

There is no performance threshold, no minimum number of trades and no
waiting period. A pass with zero trades is completed; a failed read is not.

**The demonstration:** for Range Reclaim, "send demo" (contract §1.3 and
§6) becomes the fixed scenario of §5, run at the chosen version.

**Scope:** this family only. Every future family declares its own
`DOSSIER_KINDS` in its own mandate, and the policy is not extended
silently. Ratifying this amendment authorises no activation.

## 9 · Budget and stop line

Re-estimated from the measured tranche 1: 900–1 000 lines announced, 2 702
added, merged the same day.

| Piece | Lines (code + tests) |
|---|---|
| Family `range-reclaim`, `rule_text`, `EXAMPLES`, tests | 450–650 |
| Minimal contract: `DECISION_H`, `EXIT_TEXTS`, `DOSSIER_KINDS`, family-aware form, conformance test, removal of the Value Pullback texts | 300–500 |
| One-pass replay, pass file, admin blocks and provenance, `replay` dossier kind | 400–650 |
| Pre-save preview: rule and example at the trial values | 150–250 |
| Scenario fragment, demo-only reader, version-bound demonstration through the approval service | 500–800 |
| **Total** | **≈ 1 800–2 850** |

**Duration: 5 to 7 days estimated, day 9 as the maximum stop.** The known
couplings, and the tranche 1 defects that surface in the first real run,
are part of this budget, not a surprise workstream.

`docs/LIVRAISON.md` sets **no line cap per PR**: its size rule is the
corrective cycle (stop at the second red of the same cause). The 300/450
thresholds belonged to the QA gate retired by the 2026-09-21 reform and
constrain nothing here. The split is the builder's.

**At day 9**, if the path does not reach the demonstration trade's end,
**stop and report an incomplete result**, with what works and what
blocks. It is never declared done by cutting its last step. If a cut is
needed before that, cut in this order:
1. the details of the examples (text rather than layout);
2. the list of earlier passes.

These are never cut: the version binding, the isolation of the replay and
of the demonstration, plan shown = plan followed, the absence of
activation.

## 10 · Start, autonomy, reasons to come back

**Start:** Vincent ratifies this mandate and, separately, the §8
amendment. He switches the build session to the builder model.

**Autonomous:** implementation, the split into PRs, ordinary corrections,
pushes and merges under `docs/LIVRAISON.md`.

**Come back to Vincent only for:**
- a change of scope, budget, risk, authority or source of truth;
- a PR touching `deploy/` or a secret path (mechanical ratification);
- any activation, testnet or mainnet operation;
- the Telegram demonstration session, held with him;
- a STOP at day 9;
- the delivery of the integrated result with its proofs.
- the UX verdict of §1, which is his.

## 11 · Settled in the final pass (2026-09-25)

- **Value Pullback** stays a draft family, with no activation. Its target
  rule is decided separately, outside this mandate. The admin says so next
  to the family: its specialists can be drafted and tuned, not activated.
- **Why now** keeps three parts: the observed fact, the thesis, the trade's
  invalidation. No "the specialist thinks/says".
- **Pilot vocabulary**: `In progress` / `Ended · <cause>`; `Opened` /
  `Closed` only after an observed opening (addendum 1, §5).
- **No prototype session before ratification**: one check on the real
  screens and in Telegram after delivery (§1, "UX acceptance").
- **Coupling**: low coupling is the objective; remaining couplings are
  reported, not hidden (Result 0).
- **No request or tracking interface for family briefs** in this mandate:
  with one admin, a short brief handed to the builder is enough.
