# Strategy execution — one common order circuit for every active strategy (mandate, RATIFIED)

*Draft by Fable, 2026-10-10, from Vincent's correction of the same day to the
activation mandate (`STRATEGY-ACTIVATION-MANDATE.md`, #851). **Status: RATIFIED by Vincent on
2026-10-10** (« je donne mon go sur tout », after the consolidated review; #861). No order
is sent before lot 5 is merged and the Testnet GO is given (§5). Every
fact below was verified on `main` 78a7470d on 2026-10-10. Authority for delivery:
`docs/LIVRAISON.md`; for capital: `docs/CONTRAT-CAPITAL.md`; steering:
`docs/PILOTAGE.md`.*

> **Note, 2026-10-19 (Mainnet readiness plan, revision 3, M3 — the prepared entry, pending ratification).** §3.3
> « One limit order, immediately executable (IOC); what is not filled at once is cancelled » stays the rule for an
> entry **at the confirmation**. For the « Limit » and « Trigger » entries Vincent authorises, the rule is M3's
> (`docs/machine/MAINNET-READINESS-PLAN.md` §3): a GTC limit at the sealed price, or a send at the trigger within the
> sealed ceilings. §3.4's attempts rule is unchanged: a new attempt only after a terminal outcome with zero fill.

## 0 · Vincent's decision (2026-10-10, verbatim)

> Vincent corrige la ratification du mandat d'activation (#851) : une stratégie **Active**
> doit produire des recommandations capables de passer un ordre via un circuit d'exécution
> commun, après Approve puis Confirm. Cela vaut pour Momentum et toutes les autres
> stratégies. Testnet n'est pas une étape d'activation ; le réseau et ses contrôles
> d'exécution sont séparés de l'état Active.
>
> Fable, cadre un **seul mandat d'exécution commune** qui remplace explicitement la clause
> « recommandation sans chemin d'ordre » de #851. Garde le moteur de recommandations livré
> comme base, préserve le suivi des anciens plans et l'interdiction actuelle d'envoyer des
> ordres depuis ce moteur jusqu'à la livraison et au GO approprié. Le Mainnet exige une
> décision de capital distincte. Pas de circuit d'ordres propre à Momentum pour les
> nouveaux plans.

And earlier the same day: « normaliser Momentum », « Momentum n'a aucune raison d'être
différente », « le chantier visait à normaliser toutes les stratégies ».

## 1 · Authority — what this mandate replaces in #851, and what stays

This mandate is the only authority on **how a recommendation becomes an order**. It
replaces the following clauses of the activation mandate (#851, ratified 2026-10-09),
quoted so that nothing is read into them any more:

| Clause of #851 (quoted) | Replaced by |
|---|---|
| §0: « **No Mainnet order is possible.** Recommendation and execution are two separate decisions. Telegram and the web can both send orders (Approve, then Confirm) — on the Testnet circuit only; a recommendation of an active strategy carries no order button in either channel. » | §3 — every active strategy's recommendation carries Approve then Confirm, in Telegram and on the web, through the one circuit. Recommendation and execution stay two decisions: the strategy recommends, Vincent decides. Mainnet stays a distinct capital decision (§5). |
| §0: « No Testnet step. Testnet stays available for technical trials … in a **separate circuit (the trader, its campaign GO, its circuit breaker), untouched**. » | §2 — « not an activation step » is kept; « separate circuit, untouched » is withdrawn: the trader, the GO and the breaker become the common circuit (§3), and the lots of §6 touch them. |
| §2.1: « Its version in service (v6) **keeps its own engine** — its rules unchanged — and that engine obeys the register » and « While Momentum is active and a Testnet campaign is open, **its plans keep feeding the separate Testnet circuit** as today ». | §4 — Momentum v6 runs on the document engine; `detect.py` issues no new plan; former plans are followed to their end. |
| §2.2: « A detection for active documents, **beside Momentum's (which stays its own code)** ». | §4 — `OWN_ENGINE` removed from `strategies/engine.py`. |
| §2.3: « the same card design as today's plans, **with no order button**. Longs and shorts alike: a recommendation is not an order. » and « **Momentum's own plans keep their engine and their Testnet circuit.** Adding the same identity to them touches `record.py` and `telegram.py` … a separate decision (§6), outside these lots. » | §3.4 — the card carries Approve; a recommendation is still not an order (only a Confirm consumed by the circuit is), and the identity of the rules is in every recommendation already, Momentum's included. |
| §5: « Opus may not: … **open any order path from a recommendation** ». | §7 — the builder delivers the circuit's lots; no order is sent before the GO (§5). |
| §6, decision 3: « Momentum's future plans carry the same identity of rules (version, sha256) — in a distinct lot, under its own GO ». | Superseded: Momentum's future plans **are** recommendations, which carry that identity since lot 2 of #851. |
| Proof 7, « No order path »: the guard that « a recommendation renders no Approve/Confirm in Telegram or on the web; the Testnet circuit's modules unchanged ». | §8, proof 1 — restated: the **engine** never orders (its import guard stays for good); the **circuit** reads the engine's records and is the only thing that orders. |

**What stays of #851, unchanged**: the activation register and the Builder's Inactive /
Active control (§2.1); the refusal of a cadence faster than the 4h close; the document
engine and its data, cadence and capital controls (§2.2); the recommendation record
`strategy-recommendation/1` and its identity of rules (§2.3); Momentum without privilege
(§2.1b); proofs 1–6 and 8–11; the decisions of §6 but decision 3.

## 2 · The state model — Active is not a network

```
strategy        Active | Inactive            Vincent's act in the Builder (register, #851 §2.1)
recommendation  open | expired | decided     written by the document engine at each 4h close
circuit         closed | open on <network>   opened by a GO (Testnet) or a capital decision (Mainnet)
order           proposed → approved → confirmed → sent → filled | not filled | refused
```

- **Active** means exactly what #851 says: the version judges Mainnet data at each close and
  issues recommendations. It says nothing about any network. Activating a strategy opens no
  circuit; closing the circuit deactivates nothing.
- **The circuit** has one network at a time, declared, never inferred: Testnet by the
  campaign GO file (`campaign.read_go`: closed fields, the account, the digest of the code,
  a window), Mainnet only by a distinct capital decision under `docs/CONTRAT-CAPITAL.md`
  (`i_know_this_is_real=True` in `hl_transport`, agent key never the master key, the
  withdrawal gate replayed at opening, `B_acc ≤ 50 $`). No automatic switch between the two.
- **Levels are Mainnet's, orders are the circuit's network's** — the rule the trader applies
  today (« two networks, one contract »): the stop, Target and worst entry of a
  recommendation are computed on Mainnet reads; on Testnet the price match within 1 % at the
  send and the 2 % alert on an open trade stay; on Mainnet there is one price.
- **Testnet is not an activation step** (kept from #851): no filled Testnet trade conditions
  anything about a strategy.
- **No Active strategy whose orders the circuit cannot confirm** (Vincent's rule, review of
  2026-10-10) — an invariant checked by code, in both directions. The circuit declares the
  directions it confirms (`long`, and `short` once lot 5 is merged). **Opening the circuit**
  (reading the GO, `campaign.read_go`) is refused with a named reason while any active
  strategy's direction is not declared (« <strategy> is active and short: short orders are
  not delivered »). **Activating** a strategy (`store.activate`) whose direction is not
  declared is refused while the circuit is open, with the same reason. By sequence, too: no
  Testnet GO and no circuit opening before the lot delivering shorts is merged (§6).

## 3 · One common circuit

### 3.1 · What it is

The circuit that exists today for Momentum's plans, generalised to take a **recommendation**
as its only input, and nothing else:

```
recommendations/<id>.json  ──►  proposer  ──►  intentions.jsonl  ──►  approval service  ──►  decisions.jsonl  ──►  trader  ──►  execution layer
   (document engine)        (notify.py)       (L4 registry)        (Approve → Confirm,      (one line per           (sizes, refuses,   (ApprovedOrderRunner,
                                                                    Telegram and web)        intention, never        sends an attempt   Executor's verbs)
                                                                                             rewritten)              at most once)
```

Verified pieces reused as they are: the 23-field sealed intention (`machine/l4/intention.py`
`FIELDS`); the approval service's two presses with its 60-second Confirm window, its six
conditions and its one decision per intention (`machine/l4/deciding.py`); the web press that
IS a press on the Telegram card under the service's lock (`web_decide.py`); the consumable
judgement and the approved-order port, « the consumed approval alone determines the order »
(`machine/l4/approved_order.py`); the trader's cycle, protection, Target sale, close and
messages (`trader.py`); the campaign GO and the circuit breaker (`campaign.py`).

**Nothing Momentum-specific remains on the path of a new order**: no plan fiche (`record.py`
`FICHE`) is read to build or send an order; the registry key, the intention prefix and the
client order id are derived from the **strategy's id**, not from `telegram.STRATEGY_ID`.

### 3.2 · The data handed from a recommendation to the circuit

The proposer builds the sealed intention from the recommendation record and from nothing
else — one intention per **attempt**, one live attempt at a time per recommendation (§3.5):

| Intention field | From the recommendation |
|---|---|
| `coin`, `side` | `instrument`; `direction` long → `buy`, short → `sell` |
| `limit_px` | `entry.worst_entry` — the worst price the rules allow; Confirm sends at the book's price, never above it (§3.3) |
| `stop_rule` | `stop` and its basis in words |
| `objective` | `target.price`, `target.kind`, `valid_until`, the recommendation's `id`, the strategy's `{id, name, version, sha256}` — the **identity of the rules** that produced it, read back by the card and the journal |
| `not_before`, `not_after` | the proposal's instant; `valid_until` — Approve and Confirm are possible until the recommendation's validity, never after |
| `quantity`, `risk_to_stop`, `funded_capital`, `notional_estimate` | the **size basis**: `risk.per_plan`, `risk.base`, `risk.base_amount`, `risk.base_set_at`, and the size the engine estimated — an estimate on the card (« set at Confirm »), re-computed at Confirm (§3.3) |
| `cloid` | `client_id(<strategy id>, coin, number, "open")` — the attempt's own client order id, derived from its intention number, checked by the runner before any effect |
| `network`, `account`, `order_type` | the circuit's: its network and account when open; « none — <why> » when closed, said on the card |
| `reason` | the verdicts that selected it (`verdicts`), as the card's « why now » lines |

The recommendation's `id` (`<strategy id>--<signal key>`) is the join key everywhere: every
attempt's intention names it, the trade record names it, the recommendation's `events`
receive each attempt's decision and execution (`proposed`, `approved`, `rejected`, `sent`,
`filled`, `not_filled`, `refused`, `unknown`, `expired`), each with its attempt number.

### 3.3 · Sizing at Confirm, on the read account

The rules the trader applies today, stated for every strategy:

- **The limit** is the book's price read at Confirm (the ask for a long, the bid for a
  short), 0.2 % through it, **capped by `worst_entry`**; a book beyond `worst_entry` refuses
  the order with its reason. One limit order, immediately executable (IOC); what is not
  filled at once is cancelled. **A click is never a fill**: only the fill sets the entry, the
  size and the risk taken.
- **The size** is `risk.per_plan × base ÷ |limit − stop|`, rounded down to the contract's
  size step. **The base is re-read and dated at Confirm** — the reference amount today
  (`capital.json`); the account value or the allocated capital once the capital mandate
  (`CAPITAL-PROFILE-MANDATE.md`, decision (b)) is delivered — never a default, never typed on
  the card. The notional is capped at `base ÷ limit` (leverage 1); under the exchange's $10
  minimum, the order is refused and the recommendation stays visible with that reason, never
  raised to reach it (decision (a) of the capital mandate).
- **The margin funds the order, or it is refused**: a separate check on the DEX concerned
  (standard markets; a builder-deployed `xyz:` market needs the collateral decision pending
  under the capital mandate — refused until then, said plainly).
- **Direction**: a short's stop is above the entry, its Target below; the protection is a
  reduce-only buy stop; the Target sale a reduce-only buy. Shorts are a lot of their own
  (§6, lot 5), merged **before** any GO: by the invariant of §2 the circuit is never open
  while a short strategy is active and shorts are not delivered, so a short recommendation
  without an order path is **unreachable** — no interim « refused » behaviour is designed
  for it.

### 3.4 · Refusals — said, never silent

At **Approve** (read without a key, in Telegram and on the web): the recommendation is
expired, decided, or its market already has a position, a live order or an unconfirmed
outcome (**one trade per market**, Screener decision of 2026-10-05); the current price is at
or beyond the stop or the Target; the price is beyond `worst_entry` (« refused while it
stays there »); the circuit is closed (« the campaign is not open »); the contract is not
listed on the circuit's network. At **Confirm** the same, re-read, plus: the 60-second
window passed; the book beyond `worst_entry`; the size under the minimum; the margin;
Testnet's price more than 1 % from Mainnet's; the breaker armed; the GO outside its window
or naming another code. Every refusal is written to the recommendation's `events` and said
on the card and the page.

### 3.5 · Uniqueness, attempts and expiry — the exact rule

- **One live attempt at a time per recommendation.** An attempt is one intention, under its
  own number, with its own client order id (`client_id(<strategy id>, coin, number,
  "open")`), **sent at most once**: before any send the trader reads the execution journal
  and never sends a `cloid` already targeted (`_send_confirmed`, delivered); the proposer
  adopts an attempt an interrupted run already proposed, never proposes it twice; one
  decision per intention, never rewritten (`deciding.py`).
- **A new attempt (« Decide again », frozen UX D4a) is possible only when the previous
  attempt is terminal with ZERO filled size**, read from the execution journal and the
  exchange — `not_filled` (the IOC filled nothing), `refused` (a refusal of §3.4 at the
  send), `rejected` (Vincent's Reject), or « approved, never sent » (confirmed while the
  trader was not running) — **never while its outcome is UNKNOWN** (« UNKNOWN is never
  FLAT »: nothing new on the market until the exchange confirms), **never after any fill,
  partial included**, and only before `valid_until`. Each new attempt is a new number and a
  new `cloid`; the previous one is never reused.
- **At most one position per recommendation, ever.** A recommendation with a fill — partial
  or whole — is executed; its events close with the trade's exit (stop, Target, closed by
  hand) and no attempt follows. « Trade again » (D4b) of the former plans is **withdrawn**
  for recommendations: a trade closed by hand ends the recommendation; the engine may issue
  a new recommendation at a later close if the rules select the market again (a new signal
  key, hence a new recommendation).
- **One trade per market** still applies across recommendations and strategies: an attempt is
  refused while the market holds a position, a live order or an unconfirmed outcome.
- **Expiry**: every attempt's `not_after` is `valid_until`; past it, Approve and Confirm are
  refused and the attempt expires in the registry; the engine marks the recommendation
  `expired` at its next pass (`_expire`, delivered).

### 3.6 · « Scan now » (PR #859) under this contract

A scan's recommendations are records like the automatic pass's and go through the same
contract: proposed like any other, Approve and Confirm apply, §3.5 applies. « Telegram:
Don't send » means no card is pushed; the web page can still decide (the press opens the
card silently, as today). #859's refusal of « Momentum's v6 (its own engine) » falls with
lot 1 (§6). #859 is merged or rebased before lot 1.

## 4 · Normalising Momentum

| Today (verified 2026-10-10) | After |
|---|---|
| `strategies/engine.py` `OWN_ENGINE = {(momentum.ID, max(momentum.DATES))}` exempts v6 from the document engine; `test_momentum_v6_keeps_its_own_engine` asserts it | `OWN_ENGINE` removed; v6 judged by the document engine like any active version; that test replaced by « Momentum v6 is judged by the document engine and recommends what its detection planned » |
| `momentum_breakout/detect.py` runs at each close (`openinterests-momentum-detect.timer`, 00:00:05) and, with `OI_MOMENTUM_ISSUE_V3=1`, issues plans (`plans.issue_v3`) when v6 is active in the register | the detection keeps running as a **scan record** — its candidates and exclusions on the Screener, the chart candles it saves, the Daily context the engine shares — and **issues no plan any more**: the `issue_plans` path is removed, the unit's `OI_MOMENTUM_ISSUE_V3` with it (a `deploy/` change). Retiring the detection altogether is a later decision, once the Screener's candidates list reads the engine's record |
| `notify.py` proposes Momentum's plans in `intentions.jsonl` under `paper:momentum-breakout-swing` | the proposer proposes **recommendations** of every active strategy (§3.2); it stops proposing plans; it keeps reading the decisions of former plans' proposals until their end |
| former plans (`<root>/plans/`), their follow (`follow_service`), their pages, their Screener rows (grey when not executable on Testnet), their Journal | **preserved to their end, unchanged**: the follow, the pages and the Journal keep rendering them; no new order from a former plan after lot 4 is deployed (its approval path is retired with the circuit's cut-over; a plan still valid then is re-issued as a recommendation by the engine at the next close if its structure still qualifies — one per structure, never twice) |
| Momentum's Telegram scan list (one message per scan, « Open <coin> » buttons) and its plan card | Momentum's recommendations take **the common path** under its name, like any strategy: the list per pass and the card on demand (§10, decision 3, revised 2026-10-10). Visible texts are fixtures validated by Vincent (`tests/fixtures/momentum/ux/`): every change waits his validation at the checkpoint |
| Screener: Momentum's plans as `_row` (Testnet, Mainnet); other strategies as `_rec_row` | one row kind for every open recommendation, Momentum's included, under the strategy's name, with the circuit's state (executable, busy, closed); former plans keep their rows until their end |

**Safety net**: the equivalence proof already delivered —
`tests/test_strategies_engine.py::test_the_engine_recommends_what_momentum_s_engine_planned_on_the_recorded_detections`
(≥ 15 plans of the 32 recorded rules-v3 detections: same worst entry, stop, Target and size;
no market recommended the detection did not select) and `tests/test_strategies_equivalence.py`
(first reasons, ranking, every plan to the last decimal but the named gap). Lot 1 keeps them
green and adds the run through `pass_close` itself.

## 5 · The interim rule — no order until the lot and the GO

- The delivered engine **sends no order** (`scripts/machine/strategies_engine.py` refuses any
  key; `test_no_order_path_a_message_is_not_an_order` stays, for good: the engine writes
  records, the circuit reads them).
- **No order from any recommendation** until lot 5 (§6, shorts — no GO before it, §2) is merged **and** the appropriate GO
  is given: **Testnet** by Vincent's `/checkpoint` on the exact SHA (the GO file's digest
  names the code that runs; the campaign has been stopped since 2026-10-08 and every lot
  touching a pinned module invalidates any older GO anyway); **Mainnet** only after a
  distinct capital decision under `docs/CONTRAT-CAPITAL.md` — not framed here beyond §2.
- Until then the card says why no order can be sent (« the campaign is not open »), as it
  does today for a proposal outside a campaign.

## 6 · Lots, in order — small, sequential, each with its proof

Level per `docs/LIVRAISON.md`. **Pinned** = touches a module whose digest the Testnet GO
names (`campaign.MODULES`: `testnet.py`, `trader.py`, `campaign.py`, `intention.py`,
`follow.py`, `record.py`, `telegram.py`, `indicators.py`; `machine/l4/*`; `execution.py`,
`hl_transport.py`, `safety.py`, `prelive.py`, `wiring.py`, `withdrawal_policy.py`) — a new
GO is required after it, which is the case at the checkpoint anyway.

| Lot | Content | Proof (tests that fall without it) | Level | Pinned | `deploy/` |
|---|---|---|---|---|---|
| 1 | **Momentum on the document engine**: `OWN_ENGINE` removed; `detect.py` issues no plan (`issue_plans` path removed, `OI_MOMENTUM_ISSUE_V3` dropped from the unit); the proposer stops proposing plans; Screener rows and pages of former plans unchanged; #859 rebased (its v6 refusal dropped) | `pass_close` on a recorded detection issues Momentum's recommendations with the identity of v6 and the equivalence numbers; `run_detection(issue_plans=True)` on the same record issues no plan and records why; former plans' follow and pages render as before (existing suites green) | without capital | no | yes (ratified) |
| 2 | **The recommendation as the circuit's input**: a pure adapter recommendation → sealed intention (§3.2), registry key and client id from the strategy's id; the proposer proposes every open recommendation once, expiry at `valid_until`, decide-again kept | one proposal per recommendation, adopted after an interruption; `not_after` = `valid_until`; the intention carries the recommendation id and the rules' identity; a strategy other than Momentum is proposed under its own key | without capital | yes (`intention.py`, `telegram.py` for the view) | no |
| 3 | **Approve then Confirm on a recommendation**: the common card with its buttons, the page's presses through the same responder, the refusals of §3.4 read without a key; former plans' cards untouched | a card of a recommendation renders Approve; the web press and the Telegram press write one decision; each refusal of §3.4 at Approve, with its text; the fixtures of the visible texts (Vincent's validation at the checkpoint) | without capital (no order yet) | yes (`telegram.py`, `machine/l4/rendering.py`, `cards.py`) | no |
| 4 | **The trader consumes recommendations**: §3.3 sizing on the base re-read and dated at Confirm, the limit through the book capped by `worst_entry`, the minimum, the margin check, one trade per market, the price match, the attempt rule of §3.5 (one live attempt, a new one only after a terminal attempt with zero filled size), the events written back, the follow of the position by the Executor's verbs; the circuit's **declaration of confirmed directions** (`long` only at this lot) read by `campaign.read_go` and `store.activate` (the invariant of §2); `campaign.MODULES` extended with the adapter; no plan fiche read on the order path | the targeted mutations of §3.3 and §3.5 killed (`scripts/mutate_execution.py --check`): a size above the risk, a limit above `worst_entry`, a second send of one attempt, a new attempt after a partial fill or while UNKNOWN, a stale base, a short sent; the GO refused with an active short strategy; activation of a short strategy refused while the circuit is open; plus the exact SHA pushed | **testnet** | yes (`trader.py`, `testnet.py`, `campaign.py`, `record.py`) | no |
| 5 | **Shorts** — merged **before any GO** (§2 invariant): sell entry, stop above, reduce-only buy protection and Target; `short` added to the declaration of confirmed directions | a short recommendation sends a sell IOC, is protected by a buy stop, sold at its Target; the mutation « stop on the wrong side » killed; with `short` declared, the GO and the activation are no longer refused for a short strategy | testnet | yes | no |
| 6 | **Units**: the trader reads `recommendations/`, the network a constant of the script, the installer; nothing enabled by the installer | `tests/test_momentum_deploy_units.py` extended: the unit reads no key but its environment file, enables nothing | without capital | no | yes (ratified) |
| 7 | **Checkpoint** (Vincent's act, `/checkpoint` on the exact SHA, **after lot 5 is merged** — no GO while shorts are not delivered): the Testnet GO; one recommendation of a non-Momentum strategy and one of Momentum, approved then confirmed, each one Testnet order, protected, followed to its exit; real screens at 400 and 1 280 px — the card, the page, the Screener — no sentence of explanation | the GO file; the execution journal; the screens filed in `openinterests-reviews/` | Vincent's act | — | — |

Mainnet: a distinct lot under a distinct capital decision, with its own GO, its complete
mutation campaign and its independent review (`LIVRAISON.md`, « capital réel »). Not framed
here.

Budget (an estimate, not a commitment): 7 lots, about 9–12 PRs, 1 400–2 000 lines with
tests; stop line day 10 — past it, report the exact head and what is missing, and wait. One
corrective cycle per PR; a second red of the same cause is a stop.

## 7 · Permissions

**The builder may, without coming back**: lots 1–6 under `LIVRAISON.md`; merge lots 2–5
when their CI is green and no `stop` label is set (lots 1 and 6 carry a `deploy/` change:
ratified by Vincent before merge); run the engine and the proposer on this Mac against
Mainnet reads and a copy of the production store; deploy `main` to the VPS under the
standing rule (deploy and check, never enable the trader, never open a campaign).

**The builder may not**: activate, deactivate or archive a strategy in production; send any
order on any network; write or alter a GO file; disarm the breaker; start the trader's unit;
touch a key, a token or a secret; change a strategy's rules; change Momentum's former plans,
their follow or their records; change `docs/CONTRAT-CAPITAL.md`; change a validated visible
text without Vincent's validation (`tests/fixtures/momentum/ux/`, `…/web/`).

**Vincent's acts, and his alone**: ratifying this mandate; ratifying each `deploy/` PR; the
Testnet GO at the checkpoint (`/checkpoint`); activating a strategy; any Mainnet decision
(capital contract); validating the visible texts.

## 8 · Proofs owed (each observable)

1. **The engine never orders**: `test_no_order_path_a_message_is_not_an_order` green at every
   lot; `scripts/machine/strategies_engine.py` refuses a key.
2. **One circuit**: no module on the order path imports `momentum_breakout.record` or reads a
   plan fiche; the registry key, prefix and client id derive from the strategy's id (a test
   on a non-Momentum strategy and on Momentum give the same path).
3. **Identity carried**: the intention, the decision line, the journal's `sent` line and the
   trade record name the recommendation's id and the rules' `{id, version, sha256}`.
4. **Momentum normalised**: `OWN_ENGINE` gone; on a recorded detection, `pass_close` issues
   Momentum's recommendations with v6's fingerprint and the equivalence numbers;
   `run_detection` issues no plan; the detection record is still written.
5. **Former plans preserved**: on a copy of the production store, after lot 1 and lot 4, every
   former plan's page, Screener row and Journal line render as before and its follow still
   runs (the local trial of #851 proof 11, repeated).
6. **Sizing at Confirm**: the size equals `per_plan × base ÷ |limit − stop|` on the base RE-READ
   at the send and noted with its date; an unread base, an undated one or one dated after now
   refuses; under $10 refuses, never raised; the limit never above `worst_entry` (never under it for
   a short). *Clarified at the review before the Testnet GO (2026-10-10)*: the reference amount is a
   figure Vincent enters, not a market reading — **no age limit is set**; « stale » means undated or
   dated ahead. A maximum age is Vincent's decision, not the builder's.
7. **Refusals said**: each reason of §3.4, at Approve and at Confirm, written to `events` and
   rendered.
8. **Uniqueness of attempts** (§3.5): one live attempt per recommendation across an
   interruption; one decision per intention; a second Confirm on the same attempt sends
   nothing (journal `cloid` check); **decide again after « not filled » gives a new number
   and a new `cloid`**, the previous one never reused; a new attempt is **refused after a
   partial fill and while the previous outcome is UNKNOWN**; at most one position per
   recommendation, ever; no attempt past `valid_until`.
9. **Expiry**: past `valid_until`, Approve and Confirm refused, the proposal expired, the
   recommendation `expired`.
10. **Network declared, never inferred**: the trader refuses without a GO naming its network,
    account and code digest; Mainnet refused without `i_know_this_is_real` (existing tests of
    `hl_transport` and `campaign.read_go` stay).
11. **Shorts** (lot 5): sell IOC, buy stop above, buy Target below; the wrong-side mutation
    killed.
11b. **No Active strategy the circuit cannot confirm** (§2 invariant): with a short strategy
    active and `short` not declared, `campaign.read_go` refuses the GO with the strategy's
    name; with the circuit open and `short` not declared, `store.activate` refuses a short
    strategy with the same reason; with `short` declared (lot 5), both pass.
12. **Real screens** at 400 and 1 280 px at the checkpoint, no sentence of explanation.
13. **Pinned digest**: `campaign.modules_digest()` covers the machine layer and the order path's
    WHOLE import closure in the `openinterests` package, imports inside functions included, computed
    from the source (review before the Testnet GO, 2026-10-10: a hand list missed `template.py` and
    `targets.py`); and (BLOCKER on 5beb1b33) every script a unit of `deploy/` runs, read from its
    ExecStart, with its own import closure, and the versioned data beside the closure's modules
    (`binance_usdm.json`, …); a change of any of them — a Target's, an entry point's, the Binance
    table's — refuses the former GO; the new GO names the checkpoint's SHA.

## 9 · Out of scope

- Any Mainnet order, GO, key or capital: a distinct decision under `docs/CONTRAT-CAPITAL.md`.
- The capital base's source (allocated capital, account value, margin by DEX): the capital
  mandate (`CAPITAL-PROFILE-MANDATE.md`); this circuit reads whatever base that mandate
  delivers, dated.
- A 1h clock for the engine; new data sources; any change to a strategy's rules or to
  Momentum's former plans.
- Retiring Momentum's detection and its scan list altogether; the Screener's candidates list
  from the engine's record.
- Several trades per market, trailing stops, partial exits (frozen decisions of 2026-10-05
  and 2026-10-07 stand). « Trade again » (D4b) stands for the former plans only: for
  recommendations it is withdrawn by the rule « at most one position per recommendation »
  (§3.5).

## 10 · Decisions taken at the review of 2026-10-10 (accepted at review, ratified by Vincent 2026-10-10)

1. **Former plans still valid at the cut-over** (lot 4): no new order from a plan fiche; a
   structure still qualifying is re-issued as a recommendation at the next close.
2. **Momentum's detection is kept as a scan record**, not retired: it still feeds the
   Screener's candidates and the chart candles; its retirement is a later decision.
3. **Momentum's validated Telegram path for every strategy** — *revised by Vincent on
   2026-10-10* (« tous les parcours de Momentum sont standardisés pour être appliqués à toutes
   les stratégies ; Momentum était simplement un premier exemple »), replacing « one card per
   recommendation, no scan list »: one **list** per pass (a 4h close, or a scan with « Send »)
   in the validated grammar with « Open <coin> » buttons, and each recommendation's **card
   opened on demand** by the approval service in the validated card grammar; Approve then
   Confirm join that card when the circuit can send an order. Delivered first (#864),
   ahead of lot 1.
4. **Shorts (lot 5) are delivered before any GO**: no Testnet GO and no circuit opening
   before the lot delivering shorts is merged, and the invariant of §2 is checked by code —
   the GO refused while a short strategy is active and shorts are not declared, the
   activation of a short strategy refused while the circuit is open and shorts are not
   declared. No interim « short proposed, Approve refused » behaviour exists (§3.3).
5. **The circuit's network is a constant of the trader's script, set by the GO**: no
   selector anywhere in the UI.
6. **Uniqueness of attempts** stated exactly (§3.5): one live attempt per recommendation,
   each a new number and a new client order id, sent at most once; a new attempt only after
   a terminal attempt with zero filled size, never while UNKNOWN, never after any fill; at
   most one position per recommendation; « trade again » withdrawn for recommendations.
