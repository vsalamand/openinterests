# MVP 1 paper — the contract

*Versioned apart from the specification (technical plan revision 2,
2026-09-22, GO Vincent). UX contract: the mobile-first Design canvas
validated on 2026-09-23. Specification cells touched: `docs/MACHINE-V2.md`
§2quater.3, three cells qualified "in paper" (size of the driver table; fees
of the `paper` mode; the exit rule, which gains a take profit).*

**Revision of 2026-09-23 — exit rule with a take profit, ratified by
Vincent.** Every new signal carries a target at 2 R, recalculated with the
entry and the stop at the confirmation. A trade closes on the first event
observed: target, stop, or an opposite EMA cross at an hourly decision. When
the stop and the target are touched in the same hourly candle, the stop
wins. The ratio 1:2 and the potential profit are PLANNED, before costs; the
net result counts fees, funding and slippage. This is a new driver version,
`driver-ema-v2`, with its own file and its own hash: the trades of
`driver-ema-v1` keep their rules, without a target, and are never rewritten
or recomputed.*

## 0 · The product is mainnet; this pilot is a test bench

**Transversal principle, Vincent, 2026-09-24 — it governs every surface
and every piece of work that follows.**

OpenInterests will never ship as a paper-trading product. The paper pilot
is a test bench: **its one-minute cadence and its simulated opening do not
define the final UX**, and no screen is designed around them.

Every surface — Telegram, Positions, Journal, Performance, a trade's page —
is designed for the MAINNET product. Two consequences bind immediately:

- **An order that has not been sent is never described as filled.** No
  message, label or state may borrow the vocabulary of an execution that
  did not happen.
- **A position is never declared open on the strength of a timer.** What
  opens a position is an observed fact — an execution on the exchange in
  mainnet, a price read by the engine in paper — never the passing of a
  cycle.

**The execution texts are therefore provisional.** `Opening in about a
minute` describes the pilot's cycle and holds only until the mainnet
contract says whether the product sends a **market** or a **limit** order,
and which real states are shown between the decision and the execution —
sent, resting, partially filled, filled, rejected, cancelled. Those texts
are frozen then, not before.

This principle is neither a choice between market and limit, nor an
authorisation to send a real order or to touch the executor.

## 1 · What it is

An hourly pilot on the VPS turns `driver-ema-v1` into BTC signals, proposes
each one in Telegram through the existing approval registries, records every
decision, simulates every signal with ONE engine from two instants, follows
the paper positions until they close, and regenerates a static dashboard
read from the Mac through an SSH tunnel on `http://localhost:8787`. No key,
no capital, no order, no pull request per signal.

The strategy is **exploratory** and claims **no edge**: its results are
recorded, never evaluated.

## 2 · Pre-registration of the driver, and its versions

Each version holds its parameters in its own file, committed on `main`
before it runs, with `exploratory: true` and `edge_claimed: false`.

    sha256(DRIVER-v1.json) = c2da42d46afcacfc49feb10b00d327a66a54e626979662629f349ca6bbeccd06
    sha256(DRIVER.json)    = 89193ca710079500f380c39c5f32cdb71298f632d401b66b5bbb31203079e52b   (driver-ema-v2, active)

A test holds each file, its hash and the code constants equal. Any change of
rules is a new version, with its own file and its own hash.

`model_version` of a simulation = sha256 of its version's file and of the
engine constants its rules use (`paper/model.py`, `model_version`). A version
without a take profit carries no target constant, so the model version of
`driver-ema-v1` is the one it always had:
`7047affb754638aebdec2db878add8594f617f27a3eab35e9f0a79462842f1e2`.

**A replay says what it can prove.** A checkpoint is the sha256 of the
snapshot derived at that point, and it carries the derivation that wrote it.
When the derivation itself changes, an older checkpoint cannot be reproduced:
the replay copies it unchanged — so the journal's own chain still matches —
counts it as written by an earlier derivation, and compares only the ones
this derivation wrote. It never calls that a mismatch, and it never rewrites
the journal.

**Segments, not a reset.** The journal is never truncated or rewritten. The
pilot records one `driver` line when the active version changes, which opens
a new SEGMENT; every signal carries the version it was born under and is
simulated under those rules for ever. A journal with no `driver` line at all
is a `driver-ema-v1` segment, by construction. The journal shows both
versions, and a trade's detail states the rule that applied to it.

## 3 · Simulation (one engine, `paper/engine.py`)

| | rule |
|---|---|
| reference entry | close of the signal candle × (1 ± 0.04 %), adverse |
| recorded entry | mid (`allMids`) read by the pilot when it consumes the confirmed decision × (1 ± 0.04 %); the read is a recorded input (value, hour, source) |
| size and risk | 1 R = 10 $; stop distance = 2 % of the fill; size = 10 $ / distance, rounded down to 0.00001 BTC; recomputed at each starting instant |
| stop | intrabar on the low (long) or high (short); exit at the level × (1 ∓ 0.10 %); never moved |
| take profit (v2) | a target at 2 R — 4 % from the fill, above for a long, below for a short — touched intrabar on the high (long) or low (short); exit AT the level, a limit fill, no slippage |
| rule exit | opposite cross at a decision `H`; exit at the open of the candle starting at `H` × (1 ∓ 0.04 %) |
| precedence in one hour | the stop first — when the stop and the target are touched in the same candle, the stop wins; then the target, reached before the close that decides a cross; then the rule exit, which happens at the next open |
| planned vs net | risk, potential profit and the 1:2 ratio are PLANNED values, before costs; every result counts fees, funding and slippage, which is why a target reached pays a little under its planned 2 R |
| starting candle | evaluated in full, including the part of the hour before a confirmation (pessimistic) |
| funding | recorded hourly `fundingHistory` rates, strictly after the start and up to the exit, `side × rate × entry notional` |
| fees | `userFees.userCrossRate` of the machine account, on the entry and exit notionals (taker) |
| arithmetic | `Decimal`, quantized at every boundary; every recorded number is a string |

**Fees, exactly.** The address is the machine account of the existing
configuration — the `account` of the committed mainnet canary plan
(`data/canary/mainnet/2026-09-22/CANARY-PLAN-mn2.json`), a public address —
copied alone into the paper environment: the pilot's environment holds no key, and it refuses to start
if it sees one. Each read records address, value, hour and source. An
execution is priced by a read of the SAME UTC day (the latest at or before
it, else the first later that day). No read that day: the simulation is
**incomplete** until one exists; a read of the next day is never back-dated.
A replay re-reads the recorded values and never the network.

## 4 · Decisions and identities

- A signal is valid 60 minutes, until the next decision. Approve then
  Confirm (within 60 seconds of Approve), or Reject with an optional reason
  (`Market context`, `Risk`, `Signal quality`, `Existing exposure`,
  `Unavailable`, `Other`) that never changes the strategy or its outcome.
- Approved, Rejected, Expired and Invalidated are never merged; an opposite
  cross before a decision invalidates the pending signal (the L4 proposer
  writes `invalidée`). Invalidated signals have no outcome.
- Every decided or expired signal gets a **reference simulation** from the
  signal instant; an approved signal also gets the **recorded paper trade**
  from the consumption of its confirmation. Delay impact = recorded R minus
  reference R, when both are closed and complete. **These three figures are
  computed and journalled, and no screen shows them** (Vincent, 2026-09-24):
  comparing « from the signal » with « from my confirmation », and the cost
  of a delay, are not decisive journeys for an amateur trader. They are
  DEFERRED by product decision, never validated, and MVP 1 closes without
  them. The calculation does not change.
- **If that comparison comes back**, it is ONE element in the detail of a
  CLOSED trade, readable in ten seconds: the result of the trade taken, the
  result simulated from the signal, and the gap named as a simulation.
  Nothing about it appears at the first level of Positions, Journal or
  Performance.
- Telegram and the dashboard carry the same L4 `intention_id`
  (`paper-ema-<n>-<UTC minute>`) and the same short id `#<n>`.
- The take profit travels inside the fiche's CLOSED whitelist: `objective`
  carries `take profit <price> (<n> R) · …` and `expected_return` the planned
  gain before costs. No field is added to the fiche (§2quinquies.2).
- A closed trade reads **Won** or **Lost** by the SIGN of its net result,
  with the cause beside it (take profit, stop, exit rule). A trade still open
  is neither; a rejected or expired signal keeps a HYPOTHETICAL result and
  never enters the P&L, the win rate, the drawdown or the curve.
- The first press (Approve) is kept in the approval service's memory only,
  by the L4 rule; "approved but not confirmed" is therefore not derivable and
  such a signal simply expires.
- The confirmation instant shown is the instant the pilot consumed the
  decision (the pilot runs every minute).

## 5 · Missing data and pause

No new opening; open paper positions kept and shown as **Status unknown**; on
recovery the missed candles are evaluated in chronological order, stop first
on each; no exposure and no close is invented. A loud Telegram alert at the
third consecutive decision without data, repeated every six. Registries that
cannot be read pause the system: no proposal, no simulation, positions
neither evaluated nor closed, one loud alert.

## 6 · Isolation

- The pilot never writes `decisions.jsonl`: the approval service remains its
  single writer. The pilot writes `intentions.jsonl` (propose, expire,
  consume, local issue `non_envoyée`) under the registry's exclusive lock.
- Rejection reasons are written by the approval service, the single writer
  of `motifs.jsonl`.
- No consumer able to send a real order consumes a fiche whose network is
  `paper`: `ApprovedOrderRunner.envoyer` refuses it before any effect.
- The paper package imports no order transport, no wiring and no SDK.
- Journals live outside any git tree (the registry writer refuses one).

## 6bis · What the product shows (UX contract, 2026-09-23)

Three destinations, nothing else: **Positions** — what is open and what it
risks, **Journal** — what was decided, **Performance** — what it gave.

**The design is a budget, not a taste** (Vincent, after four rounds of
subtraction): one question per screen, two figures in a header, three items
per line, and NO explanatory sentence at the first level. Everything else —
the price used and its instant, the entry, the R, the size, the approval
time and every sentence about the paper stop and the costs — lives one
touch away, on the trade's own page.

- **Readable without zooming**: body text 17 px, secondary 14 px, amounts
  24 px and 40 px on a trade's page, touch targets 48 px. The only smaller
  type on a screen is the `PAPER` and `TEST` mark, a section label and a
  desktop table header — marks, not prose.
- **Three words name the nature of every amount, and they are the only
  ones**: `unrealised` (open), `realised` (closed), `simulated` (a signal
  that was not taken). **A signal not taken never shows dollars.**
- **Every line carries its number and its TEST mark** (`BTC LONG · #6 ·
  TEST`), so a line and its Telegram card are the same trade.
- **Which unit leads which screen** (Vincent, 2026-09-24): **dollars on
  Positions** — the unrealised P&L and the planned loss at stops are read
  first; **net R in the Journal and in Performance's analysis**, because R
  compares two decisions when the risk of a trade differs; **both units on
  a trade's page**. Performance also keeps the net P&L in dollars as a
  distinct economic measure of the trades taken, and **never sums it with
  the hypothetical results** of the signals not taken.
- **Every net R comes from the net result and the costs of THAT
  simulation** — the trade's own when it was taken, the reference
  simulation's own when it was not — never a conversion from a rounded
  figure. A simulation still running has no result: it reads `running`.
  Note that a net R is the net divided by the contractual unit `1 R = $10`
  (`RISK_USD`), not by the planned loss at that trade's own stop, which is
  a cent or two lower because the size is rounded down.
- **Positions**: how many are open, the `Planned loss at stops`, then one
  line per position — market and side, the amount with its nature, and
  `stop … · target …` underneath.
- **Journal**: one decision per line, filtered by `All / Taken / Not taken`;
  the counter counts decisions and its two categories add up to it. A simple
  table replaces the list on a desktop.
- **Performance**: the TEST results first when there are any — closed, open,
  not taken — then the paper trades outside tests, which say `nothing closed
  yet` rather than a row of zeros. One sentence closes the page: test
  results never qualify the strategy.
- **No chart, and no link to one**: a generic chart beside a trade does not
  help to read that trade.
- Green and red appear on a P&L or a risk figure and nowhere else, and each
  one also carries its sign, so colour is never the only cue. Amber is a
  state that needs a look.
- A banner appears only when the system needs a look: data unavailable, or
  paused. Both say what is kept and what will happen.

### How a paper screen is drawn (Vincent, 2026-09-24)

This replaces the drawing rules of 2026-09-23: the state now dominates, and
the experience is named once.

- **The state is the first thing every screen says**, alone on its line and
  in bold: `TO APPROVE`, `TO CONFIRM`, `APPROVED`, `OPEN`, `CLOSED`,
  `NOT TAKEN`, `NO PRICE DATA`, `PAUSED` in Telegram; `To approve`, `Open`,
  `Closed`, `Not taken` on the dashboard. Then the signal, then when.
- **A signal awaiting a decision is never « Not taken »** (Vincent,
  2026-09-24): while its card sits in Telegram it says `To approve`, shows
  no result — neither its own nor its reference simulation's — carries its
  deadline instead of a qualifier, and belongs to neither category of the
  Journal's filter. **It enters no performance figure**: nothing has been
  decided.
- **No screen says « paper stop »** (Vincent, 2026-09-24). The closing
  cause of a trade is `stop`, `take profit` or `opposite EMA cross`, and an
  open trade's state is `Open`. The experience is named once per screen, by
  the context word, and that word never comes back in a line of values.
- **No context word on any screen** (Vincent, 2026-09-24): `PREVIEW` left
  the dashboard, whose top-left corner carries the product's name
  `OpenInterests`, and then left the Telegram cards, whose market line
  carries the market, the side and — on a proposal — the strategy, nothing
  else. That nothing is real — no order, no key, no capital — is no longer
  written in the interface: it lives in the journals, in the sealed fiche
  (`account`, `order_type`, `funded_capital`) and in this contract.
- **The card starts from the price it was built on** (Vincent,
  2026-09-24): `Current price: 83 623 (1h close)`, read back from
  `reason` — the fiche's whitelist is closed and the price is not added to
  it. And **nothing that can be deduced from the figures**: no
  risk/reward ratio on the card, no cumulative risk either. The
  cumulative risk stays on the confirmation screen, where the decision is
  sealed, as `All stops: −$19.97`.
- **The approval screen leaves the thread** (Vincent, 2026-09-24): once
  `OPEN` has been sent, the card that became `APPROVED · #n` is deleted —
  it was a state of passage, and `OPEN` says the same plan. It is deleted
  ONLY after `OPEN` has gone out: if the position never opens, the screen
  stays, the one visible witness of the decision. Nothing durable is lost —
  the decision lives in the registries.
- **An open position speaks only for itself**: its plan, and nothing about
  the number of positions or the loss at all the stops. The link to its
  page is separated from the plan by a blank line.
- **On Positions, an open trade shows its entry** under its name, and the
  price on the bar is the MARKET's last close, labelled `current price` —
  never the entry of a position opened since that close.
- **Under the state, four figures and nothing else**: `Entry`, `Stop`,
  `Take profit`, `Size`, each with its number. No `planned`, no
  `Next check`, no added pedagogy to compensate for the design.
- **The proposal, and it alone, ends on one exit line**: `Exit: target ·
  stop · opposite EMA cross` (Vincent, 2026-09-24). The opposite cross is
  part of the trade's plan and cannot be deduced from the four figures. No
  other state repeats it.
- **A result carries its qualifier**: `current` while the trade runs,
  `final` once closed, `simulated` for a signal nobody took — and a signal
  not taken never shows dollars outside its own page.
- **An approval says when the position opens, in plain time**: « Opening in
  about a minute » (Vincent, 2026-09-24), which is the pilot's real cadence
  — `openinterests-paper.timer` fires every minute. « Opens at the next
  price check » named a mechanism the reader has no reason to know. When the
  market gives no closed candle nothing opens, and that state is said by its
  own screen, `NO PRICE DATA`.
- **A signal that ends without a decision says only that**: « No position
  opened. » (Vincent, 2026-09-24) — expired, invalidated or rejected. It
  never explains that the outcome goes on being simulated; that belongs to
  the Journal.
- **The cumulative risk is a label and a figure**: `All stops: −$19.97` on
  the card and on the confirmation, in the shape of every other bullet —
  short name, colon, exact amount, never a rounded one (Vincent,
  2026-09-24). No sentence describes what will happen if the signal is
  confirmed. **The figure is never removed** — it is what orients a
  decision taken while a position is already open.
- **A closed trade leads with its outcome** (Vincent, 2026-09-24): a
  coloured mark and one word, `🟢 WON` or `🔴 LOST`, in place of a state —
  `CLOSED` added nothing a final result did not already say. Then four
  lines and no more: the result in dollars, the same in R on its own line,
  where it went out (`Take profit at 86 875`), when and on which side it
  was closed (`Closed LONG at 13:00:00`, on its own line), and how long it
  was held. No qualifier, and **nothing about the rest of the
  book** — neither `Still open: …` nor `Flat`.
- **The « position open » and « closed » messages carry a link** to that
  trade's page on the dashboard, labelled `View position ›` and
  `View trade ›` (Vincent, 2026-09-24): a call to action that names its
  destination, never the network condition of the tunnel. The
  address comes from `OI_PAPER_DASHBOARD_URL` in `/etc/openinterests/paper.env`
  — set by hand, since it is the private address of the Mac that carries the
  tunnel; **without it, no link at all**, never a dead one. The dashboard is
  never exposed publicly.
- **Every open position is DRAWN between its stop and its target**
  (Vincent, 2026-09-24): the entry marked, the current price as the dot,
  the ground travelled coloured by its sign. It uses three figures already
  in the data and invents nothing — a driver version without a take profit
  has no axis, so the bar does not appear and the figures stay. The bar
  carries the two prices; the lines below it then carry the money alone.
- **ONE PRODUCT ON SCREEN** (Vincent, 2026-09-24): the scenarios test the
  final product, they are never commented on inside its interface. No
  `TEST` mark on a line of Positions, of the Journal or of a trade's page,
  and Performance shows ONE figure — every trade the product took — rather
  than `TEST RESULTS` above `PAPER TRADES`. No other label takes their
  place. The source of a signal and the three scopes
  (`performance.live`, `.test`, `.all`) stay in the journal and in the
  snapshot, for diagnostics and replay.
- **Rows, not stacked rounded cards**: full-width lines, a hairline, a
  chevron on whatever opens a page, at least 44 px for anything pressed.
  Figures are tabular, never a typewriter face, which reads as a log.
- **NO TECHNICAL METADATA ON A USER SCREEN** (Vincent, 2026-09-24): no
  footer naming the absence of a key or of capital, no intention
  identifier, no driver name, no registry file in a banner. They live in
  the journal and in diagnostics. A screen says what a state means for its
  reader — a pause says the positions are frozen and nothing will be
  closed, not which file is inconsistent.
- **Back goes back, and the tab bar follows**: a trade's page keeps the
  destination it was opened from.
- **The scenario pages under `/test/`** are the real interface on a
  controlled journal. They carry one context line — « Scenario · not live
  data » — and are never dressed as a product page: their purpose is to
  show a rare state, not to be evaluated as an interface of their own.

### The Telegram decision, in two presses (Vincent's review, 2026-09-23)

- **The card decides first, the model explains after**: market and side with
  the notional, what the paper stop costs, what the take profit pays with the
  ratio, the deadline — then the estimated entry, why now, the exit rule and
  the planned-before-costs sentence. Nothing is said twice.
- **The stop is named a paper stop** wherever the product says it is in
  force or was hit — in Telegram and in a trade's state on the dashboard
  (« Open · paper stop », where « Open · Stop active » read as an order
  resting on Hyperliquid). « Stop Loss » stays the name of the LEVEL on the
  dashboard, beside « Take Profit », as the validated canvas has it.
- **Every press is answered immediately** with what happened — « Approve
  received — nothing decided yet. Confirm before HH:MM:SS. », then
  « Received — recording your decision… » — and never with a blocking
  pop-up of the signal's prices.
- **The second screen does not repeat the card**: what is being confirmed,
  and the exact second the 60 s window closes. A press after it says the
  window closed and puts the card and its button back.
- **The decided screen separates the estimate from the position**: the
  decision, then where the final values come from (the « Open » message),
  then the signal's prices, named as estimates. A write that fails says so
  on the message itself, and gives the button back.
- **A close speaks for its own position, never for the book**: while
  another paper position is open, the closing message names it (« Still
  open: #2 LONG. ») instead of announcing « Flat » (Vincent, 2026-09-23).
- **A repeated press names the durable state**: « Already approved. » or
  « Already rejected. », never « no longer open ».
- **A card that arrives while a paper position is open** states that
  exposure and the total risk at stop before the decision. That total is an
  ESTIMATE including this signal, at its estimated entry; the dashboard's
  own line counts the positions actually open, at their recorded fills.
- **Several test positions may be open at once** (Vincent, 2026-09-23).
  « One open test position per driver version » was a constraint of the
  pilot, not a product limit, and it blocked a validation session for as
  long as the market kept a test trade open. What replaces it is
  visibility: the card above, and on Home, above the open cards, « 2 open
  paper positions · total risk at stop −19.98 $ » — shown beside a waiting
  signal too, since that is the exposure the decision adds to. Test signals keep their
  own identities and results and stay out of the ordinary performance.
  Nothing here touches the cumulation rules of real orders.

## 7 · Hors MVP 1

Embedded TradingView widget, a second strategy, failure states produced by
the engine (`Partially filled` and `Stop not confirmed` are interface
fixtures only), rejection-reason analysis, any real-time, database, index or
configuration, testnet, mainnet, key, capital.

### The capitalised paper portfolio — a milestone for MVP 2 (Vincent, 2026-09-24)

MVP 1 keeps its risk contract **unchanged**: a fixed 1 R = 10 $ budget per
trade, a stop at 2 % of the fill, a size of 10 $ / stop distance rounded
down, never adjusted to a capital or to past results, and a net R that is
the net divided by that 10 $ unit. Recorded trades and their R stay exactly
as they are.

Sizing a trade from a paper capital and a risked fraction — the ordinary
trading convention, where 1 R is the trade's own initial planned loss at
its stop and the return on capital is a separate percentage — is a
**distinct economic delivery, placed at the start of MVP 2**, after the UX
validation of MVP 1. It needs three values that no code can derive and that
nobody may invent: the paper capital, the fraction risked per trade and the
rule by which that capital follows the results. It would also need:

- a dated revision of `MACHINE-V2.md` §2quater.3, which states today that a
  paper size is « jamais ajustée au capital ni aux résultats » ;
- a declaration that the chosen fraction is a PAPER convention, which never
  feeds the real sizing — `ROADMAP-V5.2.md` §3.1, frozen, derives the real
  `r` from a drawdown tolerance and forbids choosing it ;
- a paper capital named as an object of its own, never `C_micro` (frozen in
  `CONTRAT-CAPITAL.md` §2bis.2 as `UNKNOWN` until its mechanical
  derivation) and never read from a mainnet balance ;
- a new driver version for the new trades only, each one recording its
  reference capital, its risk budget, its size and its initial 1 R, so that
  a replay never depends on a current balance.

The sealed whitelist already carries `funded_capital` and `risk_to_stop`:
that delivery adds no field to a fiche.
