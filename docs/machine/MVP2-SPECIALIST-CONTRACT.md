# MVP 2 — the first specialist: the contract

*Addendum 1 (2026-09-25, `MVP2-SPECIALIST-CONTRACT-ADDENDUM-1.md`)
amends §1.2, §1.3, §4, §6 and §7 for the `range-reclaim` family only
(dossier forms per version, the scenario demonstration), and the pilot's
vocabulary of §5 for every specialist.*

*Framing closed with Vincent on 2026-09-24 (green light the same day). This
file is the mandate of the builder: it says what the first delivery is, what
it is not, and the only reasons to come back. Ordinary choices — naming,
file layout, the split into pull requests, the shape of a page — belong to
the builder, inside `docs/LIVRAISON.md`. Product language: French with
Vincent; every user-facing text is in English (rule of 2026-09-16).*

## 0 · The promise, and what this tranche must show

**OpenInterests delegates the watch, never the decision.** A specialist
watches a defined universe, recognises one precise setup, explains in plain
facts why it deserves attention now, shows its plan and its risk, then waits
for the user's choice. The user recruits specialists from a catalogue,
decides each card in two presses, and follows what it gave. A specialist
never places an order on its own initiative; after approval, execution is a
separate contract, not built here.

The catalogue is built and maintained by the team with an **admin tool**;
users choose specialists, they never write or tune strategies. The value of
this tranche is therefore admin-side first: **create the first specialist,
tune it, see the card it would send, activate it, and receive its cards in
the existing Telegram → decision → journal loop** — without touching the
core again for the next specialist.

Not a research machine, not a backtest engine, not a proof machine. No edge
is claimed for the first specialist: it is a complete, intelligible trade
method whose record is kept honestly.

## 1 · Observable result (definition of done)

In one session, on the VPS, with Vincent:

1. The admin creates the specialist in the admin page, picks BTC, changes a
   parameter, and the preview card changes accordingly on real candles.
2. The admin fills the version dossier (backtest summary from a Pine
   strategy run outside production); activation is **refused** while the
   dossier is empty, then accepted. The EMA driver is suspended.
3. A **demonstration** card, built from the latest real setup found in the
   candle history, is sent to Telegram marked `DEMO`, approved with the two
   presses, then read as `Followed since …` and later `Ended · …` with
   exactly the levels its card showed. The product journal contains **no
   line** from it.
4. The catalogue page shows the specialist, its job in one sentence, its
   universe, its risk per trade, and its two counters at zero.
5. A parameter change activated as version 2 produces a `DEMO` card that
   carries `v2`; suspending stops proposals at the next cycle.

The first natural card arrives when the market gives it; it is **not** a
condition of delivery.

## 2 · The first family: value acceptance and pullback

A strategy answers six questions; an indicator answers none. VWAP and the
value area are measurements the family uses.

**Behaviour exploited (the strategy's reading, not a demonstrated fact).**
When the market settles above yesterday's value and holds there, the day
tends to unfold in that direction, and pullbacks to the day's average price
find buyers benchmarked to it. Symmetric for shorts.

| Element | Rule (long side; short is symmetric) | Initial value |
|---|---|---|
| Universe | Hyperliquid perpetuals, closed 1h candles | `BTC` only in this tranche |
| Yesterday's value | yesterday's session VWAP ± 1 volume-weighted standard deviation (`value_source = bands`; a `session_profile` variant is a later family option) | — |
| Acceptance | at least `accept_bars` consecutive 1h closes above yesterday's value high, the latest included | 3 |
| Setup | the candle touches the day's VWAP (at most the −1σ band) and closes above it | — |
| Silence | price inside yesterday's value · acceptance shorter than `accept_bars` · more than `max_crosses` VWAP crossings in the last `cross_window` candles · the first `quiet_hours` hours after 00:00 UTC · stop distance outside [`stop_min`, `stop_max`] · a pending card or an open position on the instrument for this specialist | 2 · 12 · 3 · 0.6 % · 2 % |
| Reference entry | close of the setup candle | — |
| Stop | below the pullback low minus `stop_buffer_atr` × ATR(14) — a market level, never moved | 0.1 |
| Target | `target_r` × the stop distance **from the setup close** — fixed, never recomputed | 2 |
| Rule exit after entry | a 1h close below yesterday's value high (acceptance failed) — level fixed at proposal | — |
| Time stop | `max_bars` candles after the reference entry | 24 |

**VWAP definition.** Session VWAP anchored at 00:00 UTC on closed 1h
candles: Σ(typical price × volume) / Σ volume with typical = (high + low +
close) / 3; bands = volume-weighted standard deviation of the typical price
around it. It is an **estimate on 1h candles**, declared as such once in the
specialist's detail. TradingView's VWAP on a 1h chart uses the same formula
and source, which is what makes the transcription check direct.

**Exit semantics are declared and fixed.** The family declares, for each
exit, whether it is fixed at proposal or recomputed during the trade. This
family fixes every post-entry exit: a trade is fully carried by its levels
and dates (stop, target, rule-exit level, time stop) recorded at proposal,
and the pilot closes it by comparing candles to levels, without calling the
family. A family declaring a recomputed exit **cannot be activated** until
that capability exists; the refusal is explicit.

The initial values above are **not ratified**; they are the defaults the
admin sees and sets at first activation, in the admin page, not in Git.

## 3 · The window: a short card, fixed levels, a re-check

Chosen behaviour, ratified 2026-09-24: **the specialist always issues; the
card is short-lived; a missed card is a missed trade; the specialist never
manufactures a second chance by moving its target.**

| Rule | Value |
|---|---|
| Card validity | `approval_window` = **15 minutes** after the setup close; the card shows `Expires at 14:15`, nothing else — no countdown, no pressure |
| Confirmation | `confirm_window` = 60 s after Approve, as today |
| Entry zone, checked every minute while the card is pending, on the current mid | below: the **day's VWAP as read at the signal** — price back under it means the pullback did not hold → `Invalidated 14:07 · price below the day's average`; above: the price at which the fixed plan yields **less than `min_rr` = 1.5 R** planned → `Invalidated 14:11 · price left the entry zone` |
| At the second press (consumption of the confirmation) | still within validity · fresh mid available · mid inside the entry zone. Any failure = a **clear, terminal refusal** with its one-line reason (`Refused · no fresh price`, `Refused · expired`, `Refused · price left the entry zone`); never a wait that prolongs the card |
| Plan actually followed | entry = the mid read at consumption (with the engine's adverse slippage); stop and target = the fixed levels; size for `risk_usd` = $10 at that entry; the **real ratio** is shown (it may read 1.8 instead of 2) |
| Symmetry | for a short, the bounds are mirrored: price back above the day's average, or down to where the ratio falls under 1.5 |

The invalidation bounds are **materialised at proposal** like the rest of
the plan; the pending card, like the open trade, is a matter of levels and
dates. No rule that only acts at a later 1h close is displayed as a
protection of a card that will not live to see it.

`approval_window` and `confirm_window` become parameters of the specialist
(replacing the pilot's constants).

## 4 · Reference result and executed trade: the two histories

Two readings, never summed, never reconciled on screen:

- **Recommendations issued · reference result** — every card the specialist
  sent (decided or not), simulated by the one engine from the setup close
  with the fixed plan. This is what the backtest measures too, up to fees
  and slippage, which the dossier states. It is never presented as
  executable by the user.
- **Trades executed after decision** — what the user actually followed,
  from the mid read at consumption.

The backtest summary is readable in the specialist's detail, labelled
`Declared backtest · third-party tool`, never on the catalogue's first
level.

## 5 · Vocabulary on user surfaces (English)

| Stage | Pilot (this tranche) | Mainnet product, later |
|---|---|---|
| card sent | `Proposed · expires at 14:15` | same |
| after the presses | `Decided · approved 14:09` / `Decided · rejected` | same, then `Awaiting fill` |
| afterwards | **`Followed since 85 655 · 14:09`** | `Opened at 85 660 · 14:09:32` |
| end | **`Ended · target reached · +$19.40`** | `Closed · target reached · +$19.40` |
| not decided | `Expired` · `Invalidated · <one short reason>` · `Refused · <one short reason>` | same |

`Followed` says what happens: the specialist follows its plan from a
reference price, no order. `Opened` / `Closed` are reserved for an observed
execution. The word `paper` appears on no card and no user page; the
account's mode is a property of the account, visible once in its settings
and in journal fields. `Won` / `Lost` keep the sign of the net result. A
demonstration is marked `DEMO`. The catalogue shows a banner **only** on an
interruption: the pilot has not run for more than ten minutes, or paused
for missing data; nothing in normal operation.

**The card** (judged on the render of this tranche, no separate sign-off):
specialist and instrument; two or three observed facts; one line of the
strategy's reading, labelled as a reading; the plan (reference entry, stop,
target, risk, ratio); `Expires at 14:15`. Invalidation conditions, the rule
exit and the time stop live in the specialist's detail and the signal's
page, not on the card. An invalidated card loses its buttons and gains one
short reason. The two-press flow, the reject reasons and the `#n` short id
are unchanged (`MVP1-PAPER-CONTRACT.md` §4, §6bis).

## 6 · The admin tool (internal, behind the SSH tunnel)

Served beside the dashboard, reached through the existing tunnel
(`deploy/dashboard-tunnel.sh`); nothing public. It knows a family only
through its declaration.

| Operation | Effect |
|---|---|
| create | from an available family, with its defaults; universe from the listed perpetuals (delisted refused) |
| tune | one field per declared parameter: label, default, bounds, unit, help |
| preview | **writes nothing.** Per instrument: the card the specialist would send now, or its silence reason; the latest card it would have sent, searching back through the candle history the API serves (14 days by default, further back until a setup is found — never "wait for the market"); the count of setups over the census window. Cards and counts, no result |
| dossier | see §7; activation refused while empty |
| save draft | version n, state draft |
| activate | the version becomes active at the next pilot cycle, no restart; a changed parameter set is a new version number; the previous version is suspended, its open trades end under their own levels |
| suspend | no proposal from the next cycle; open trades end under their levels |
| send demo | from the preview, sends the latest found setup as a `DEMO` card (§8) |

Agents live as files on the VPS (`/var/lib/openinterests/agents/<id>/`,
one file per version plus a state file); Git holds families, the admin tool
holds agents. Every recommendation carries `agent_id` and `agent_version`;
that is sufficient to preserve its meaning. Single active specialist in this
tranche.

## 7 · The version dossier: transcription once, backtest per version

- **Transcription check — once per family**, when its Pine strategy is
  written, kept with the family: three to five setups from the preview
  compared with the Strategy Tester's trade list on the same instrument and
  days (same candles and sides, entry within 0.05 %, stop and target within
  0.1 %, same count). A deviation is named. It is never redone per tuning.
- **Backtest summary — per version**, typed by the admin, bound to the
  version's hash so it can only describe the parameters actually activated:
  symbol, period, commission, slippage, **fill setting (mandatory: `next
  tick after close` — TradingView's default — or `at the close itself`, a
  simulation option)**, number of trades, hit rate, average R, worst streak,
  script fingerprint. No threshold: presence is the condition, the numbers
  are read by a human. Any parameter change opens a version whose dossier
  is empty until a new summary is typed.

TradingView (or any Pine-capable tool) is used **only** for this, outside
production. Detection and alerts live in OpenInterests on Hyperliquid data.

## 8 · The demonstration is isolated by construction

Reuses mechanisms that exist: the fiche's closed field list carries
`network`; the intentions writer is keyed by `strategy_id`; the pilot only
consumes decisions for intention ids present in **its own** journal; the
approval service is the only writer of decisions; the execution path only
consumes an intention named in a pre-registered plan under its own network,
with keys the paper service refuses to see.

- separate journal directory, strategy key `demo:<agent_id>`, fiche
  `network: demo`, intention ids prefixed `demo-`, `DEMO` in the header;
- the existing `inject` test path is **retired** from the new pilot;
- two tests: a demo decision replayed into the product pilot yields no
  journal line; the execution reader refuses a `network: demo` fiche.

## 9 · Proofs the builder owes

- Family tests: context, setup, each silence reason, plan levels, symmetry.
- **Plan shown = plan followed**: on an end-to-end demonstration, the card's
  numbers, the recorded plan levels, the entry-zone bounds, the refusal at
  confirmation, and the engine's exit reason and price agree; the final plan
  shown after confirmation is recorded before it is displayed.
- The two isolation tests of §8.
- Activation refused without dossier; a family with recomputed exits refused.
- The catalogue shows no `paper`, no dollars for a card not taken, no sum of
  the two histories.
- Existing MVP 1 tests keep passing; the EMA journal is untouched.

## 10 · Deliveries, budget, stop line

Four to five pull requests, roughly 900–1 000 lines, about five days; the
project's tranches have slipped by 1.5–2×, so the **stop line is day 7**: if
the demonstration is not approved end to end by then, reduce the interface
(preview as text, admin page without layout, catalogue as one block) or the
universe — never exactness, the demo isolation, the dossier gate, or the
exact states. Suggested order: family → agent store and pilot reading it
(plan per recommendation, states, window rules) → admin page and dossier →
demo isolation → catalogue block.

Each PR: result · risk level (no capital) · the named tests that fail
without the change; CI green; merge by the rules of `docs/LIVRAISON.md`.

## 11 · Exclusions (not built in this tranche)

Several active specialists; universes beyond BTC; Performance filters; a
journal of every silence; waiting for a natural signal; agent duplication;
`session_profile` value source; a manual family for human recommendations;
public exposure of the admin tool; the full Pine exhibit beyond the summary;
real execution; the pre-trade card ("if price returns to this zone and
confirms, I may propose a long" — no buttons, no history; noted for later);
a promised cadence figure; a permanent "last watch" indicator; a separate
sign-off on card texts before code; any research protocol, qualification
period or cryptographic ledger.

Later tranches, named so that nothing built now has to be undone: **2** —
universe of five instruments, distinct decision and opening events prepared
for the fill, agent and version on the dashboard detail, backup by an
`agent_version` journal event plus a copy command; **3** — catalogue with
per-specialist history, Performance by specialist and version, the second
family; **4** — execution after approval on the canary path under
`docs/CONTRAT-CAPITAL.md`.

## 12 · Start condition, and the only reasons to come back

Start: this contract and `docs/PILOTAGE.md` merged; Vincent has switched the
session to the builder model.

Come back to Vincent only for: a change of contract, risk level, authority,
budget or source of truth; a PR that touches `deploy/` or a secret path
(mechanical ratification, `docs/LIVRAISON.md` "Merger"); the initial
parameter values at first activation; the first activation itself. Everything
else is the builder's.

Existing code the tranche starts from: `src/openinterests/research/paper/`
(`pilot.py`, `engine.py`, `model.py`, `telegram_text.py`, `dashboard.py`),
the L4 proposer and consumability rules in
`src/openinterests/research/machine/l4/`, the services and installer under
`deploy/`, `docs/machine/MVP1-PAPER-CONTRACT.md` for what is kept.
