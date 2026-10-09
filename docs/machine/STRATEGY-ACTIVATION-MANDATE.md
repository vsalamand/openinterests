# Strategy activation — recommendations on Mainnet (draft mandate)

*Draft, 2026-10-09, after Vincent's framing of the same day: « le but du chantier est de
gérer des stratégies qui recommandent des trades sur Mainnet. Testnet sert à tester avant
livraison ; les plans papier ne sont pas la destination du produit. » Nothing here is
built before Vincent ratifies it. Authority for delivery: `docs/LIVRAISON.md`; for
capital: `docs/CONTRAT-CAPITAL.md`.*

## 0 · What it is, and what it is not

**The journey.** A strategy saved in the Builder is **activated** for detection. At each
close it judges the markets on Hyperliquid **Mainnet** data and, for every market that
passes, issues a **recommendation**: direction, entry (reference price and worst allowed
entry price), stop, Target, validity, and risk (the share of the capital base, the size
and the loss at the stop). The recommendation appears on the Screener and in Telegram,
under the strategy's name. **Deactivating** the strategy stops new recommendations at the
next close; the recommendations already issued are followed to their end.

**Every recommendation keeps the identity and the fingerprint of the rules that produced
it**: the strategy's id, name, version and the sha256 of that version's rules. A
recommendation can always be traced to the exact rules, and a change of rules is a new
version, never a silent rewrite.

**Testnet comes first.** A strategy version is activated on Testnet, its recommendations
validated there end to end — through the existing decision path, orders on Testnet under
the campaign GO — and only then activated for Mainnet recommendations.

**Not in this mandate.**
- **No automatic Mainnet order.** Recommendation and execution stay two separate
  decisions. Both decision channels — Telegram and the web — can send orders (Approve, then
  Confirm); the same rule binds both: no order without those two presses.
- **No Mainnet order at all from this mandate.** On Mainnet, a recommendation is shown in
  Telegram and on the web; opening its execution on Mainnet is a capital decision under
  `docs/CONTRAT-CAPITAL.md` (agent key, explicit consent in the code, `B_acc` ceiling, full
  mutation campaign, independent review, Vincent's GO). Until then the Mainnet
  recommendation carries no order button, in either channel.
- No change to Momentum Breakout Swing's detection or rules in service.
- No new data source.

## 1 · What exists today (verified in the code, 2026-10-09)

| Today | Where |
|---|---|
| The detection runs Momentum's own code at each 4h close and reads Mainnet only | `deploy/openinterests-momentum-detect.timer` · `momentum_breakout/detect.py` · `paper/market.py` (`api.hyperliquid.xyz`) |
| No strategy document is read by the detection; « In service » is a constant in code | `strategies/store.py` `RUNNING` |
| A plan records only `specialist` and `version = 3` — no name, no version of the document, no fingerprint | `momentum_breakout/record.py` `FICHE`, `plans._fiche_v3` |
| A plan's decision: Approve then Confirm, in Telegram or on the web; orders on Testnet only, under the campaign GO and the circuit breaker | `notify.py`, `approval` service, `web_decide.py`, `trader.py` (`NETWORK = "testnet"`), `campaign.py` |
| Any strategy document can already be evaluated on a reading and its plan computed | `strategies/evaluate.py`, `composer.py`, `preview.readings` (Mainnet, ≤ 10 markets) |
| Versions are stored immutable with their sha256 | `strategies/store.py`, `document.fingerprint` |

**Pinned by the Testnet GO** (`campaign.MODULES`): `testnet.py`, `trader.py`,
`campaign.py`, `intention.py`, `follow.py`, `record.py`, `telegram.py`, `indicators.py`,
plus `machine/l4/*` and its listed modules. Any lot that touches them needs a new GO.

## 2 · The design

### 2.1 · Activation, a record of decisions

An append-only register, `strategies/activations.jsonl`: `{strategy, version, sha256,
network: testnet | mainnet, event: activate | deactivate, by: "Vincent", via: web |
telegram, at}`. The strategy « in service » is read from it (`store.RUNNING` stops being a
constant). **Activation binds a version and its fingerprint**: editing an active strategy
makes a draft, then a new version; the activated version keeps running until a new
activation. Momentum Breakout Swing's register starts with its version in service.

**In the Builder**: the state pill by the name becomes the activation control — Off ·
Testnet · Mainnet — with « Activate on Testnet », « Activate on Mainnet » (enabled only
once that version passed its Testnet validation, §2.4) and « Deactivate »; each is
confirmed (a sheet, then Confirm) and written to the register. A draft cannot be activated:
Save first.

### 2.2 · The document engine

A detection for active documents, beside Momentum's (which stays its own code): at each
4h close, for each active version, the universe read once (asset contexts, Daily and 4h
candles of the liquid markets — the reads Momentum already makes, shared, never twice),
`evaluate` on every market, `composer.plan` for those selected. One recommendation per
(strategy, market, signal) — never two for the same signal. The clock is the 4h close;
1h signals are a later lot. Compute stays light: one pass per close, no backtest on the VPS.

### 2.3 · The recommendation

A record of its own, `strategy-recommendation/1`, in `<root>/recommendations/`:
`strategy {id, name, version, sha256}`, `network`, `instrument`, `direction`,
`entry {reference_price, worst_entry, how}`, `stop`, `target {price, kind}`,
`valid_until`, `risk {per_plan, base, capital, size, loss}`, the verdicts that selected it
(each criterion's value and instant), `issued_at`, `status`, `events`. Shown on the Screener
with the strategy's name and in Telegram (the same card design as today's plans), with
every reason it would not be executable.

For **Momentum**, the same identity is added to its own plans (`specialist`, the document's
version and sha256) — a change to `record.py` and `telegram.py`, both pinned: done at the
Testnet lot, under its GO.

### 2.4 · Validation on Testnet, then Mainnet

**Testnet stage.** An active-on-Testnet recommendation becomes a proposal through the
existing path (Telegram or web: Approve, then Confirm; the trader sends on Testnet under the
campaign GO and the circuit breaker). **Passed** when, for that exact version and sha256:
at least one recommendation approved, filled on Testnet, its stop and Target placed as
recommended, and followed to its end, the record and the Testnet journal agreeing on
every price — the criterion to be set by Vincent (§6).

**Mainnet stage.** « Activate on Mainnet » then issues Mainnet recommendations — shown,
recorded, followed — with no order button (§0).

**Long and short.** The composer recommends both; the trader executes long only. A short
recommendation is shown on Mainnet; its Testnet validation waits for short execution, a
separate mandate.

## 3 · Lots, in order

| Lot | Content | Level (`LIVRAISON.md`) |
|---|---|---|
| 1 | Activation register, `store.RUNNING` read from it, Momentum's entry; the Builder's control (confirmed, written, refused on a draft) | without capital |
| 2 | The document engine at each 4h close (shared reads, evaluate, compose, one per signal) writing recommendations — no surface yet | without capital |
| 3 | Recommendation surfaces: Screener rows and the page, by strategy name; Telegram card without order buttons | without capital |
| 4 | Deactivation end to end: no new recommendation at the next close, the issued ones followed | without capital |
| 5 | Testnet path: an active-on-Testnet recommendation as a proposal (Approve, Confirm), the identity on Momentum's plans — `record.py`, `telegram.py`, `intention.py` | **testnet**: new GO, targeted mutations |
| 6 | The validation check per version; « Activate on Mainnet » enabled only after it | without capital |
| 7 | Checkpoint: one strategy activated on Testnet, validated, activated on Mainnet; real screens | Vincent's GO at each step |

Budget: 7 lots, about 10–14 PRs, 1 800–2 600 lines with tests; stop line day 12 — past
it, report the exact head and what is missing, and wait.

## 4 · Proofs owed

1. **Identity**: every recommendation's `strategy.sha256` equals the fingerprint of the
   activated version; a test edits the strategy after activation and shows the next
   recommendation still carries the activated version until a new activation.
2. **Equivalence**: a document reproducing Momentum v6, run by the document engine on the
   32 recorded detections, selects the same markets and computes the same plans (the
   evaluator's equivalence proof, extended to the engine).
3. **Deactivation**: no recommendation at the close after it; the issued ones followed.
4. **One per signal**: two closes with the same signal give one recommendation.
5. **No Mainnet order path**: a guard test — nothing in the engine, the register or the
   recommendation surfaces imports a transport or builds an order; the trader's network
   stays `testnet`; a Mainnet recommendation renders no Approve/Confirm in Telegram or on
   the web.
6. **Testnet lot**: the targeted mutations of the touched pinned modules killed, the exact
   SHA pushed, the GO renewed.
7. **Real screens** at 400 and 1 280 px, no sentence of explanation (Vincent, 2026-10-09).

## 5 · Permissions

**Opus may, without coming back**: lots 1–4 and 6 under `LIVRAISON.md`; merge them; run
the engine on this Mac against Mainnet reads; deploy `main` to the VPS under the standing
rule (deploy and check, never activate).

**Opus may not**: activate or deactivate a strategy (Vincent's act, through the control);
touch a pinned module before lot 5's GO; open any Mainnet order path; change Momentum's
rules or detection; resume Testnet without a new GO; add a data source.

## 6 · Decisions left to Vincent

1. **Ratify this mandate.**
2. **The Testnet validation criterion** (§2.4): one recommendation followed to its end, or
   a number of them, or a period.
3. **Confirming an activation**: in the Builder only, or confirmed in Telegram as well.
4. **Short recommendations on Mainnet** while their Testnet validation waits: shown, or held.
5. **Momentum's own plans** keep their engine (recommended: unchanged rules, the identity
   added at lot 5) — or Momentum moves to the document engine later, by its own mandate.
