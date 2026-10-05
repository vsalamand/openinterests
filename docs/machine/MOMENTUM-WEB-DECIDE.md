# Momentum Breakout — deciding on the dashboard

Vincent, 2026-10-04: « je veux Approve, Confirm et Reject directement sur le web. Telegram
demeure une autre interface sur la même décision. Garde les deux appuis explicites, l'état
partagé, l'absence de double ordre et les verrous de campagne existants. Le Mainnet reste hors
de ce mandat. »

Vincent, 2026-10-05: « ne complexifie pas. LE web est le meme partout. La question de la
sécurité viendra plus tard. UNe seule version web identique sur Mac et mobile. »

## 1 · The journey, by the questions one asks on the plan's page

| Question | What the page answers | Where |
|---|---|---|
| Can I decide here? | « Decide this Testnet order » with Approve and Reject, in any browser that opens the dashboard — Mac or phone, nothing to sign in to | the decision panel, under the card's lines |
| What will Approve do? | Nothing is sent: it shows the order to confirm | the panel's first line |
| What exactly would be bought? | The card's lines at the price now: price, entry ≤ the buy limit, stop, Target and its level, the plan's RR, the size and its value, the risk and its real share of capital | the confirmation |
| What do I risk? | « Risk −$5.00 at 102.73 (1 %) » — the real share: « (0.7 %) » when the order's value is capped at the capital | the card's Risk line |
| Is the price still right? | The price read now; a price above the buy limit, at the stop or at the Target refuses Approve and says why | the refusal line (⛔) |
| Why can't I execute it? | The reason, plainly: no order possible (campaign closed, trader stopped), a trade already active on the contract, the contract not on Testnet, or Testnet's own price outside the plan's levels (BRENTOIL, 2026-10-04: « Testnet refuses this order now: the price 99.32 is at or under the stop 102.03 ») | the panel |
| Did I already answer on Telegram? | One decision: a press begun on Telegram is finished here and the reverse; a plan decided on one shows « Confirmed » or « Rejected » on the other | the panel; the Telegram card follows every web press |
| How long do I have? | The plan's validity; Confirm reads the Testnet ask again when the order leaves | « Valid until »; the confirmation's note |
| Did it work? | « Confirmed — the order is sent by the trader within seconds »; then the page becomes the position: fill, stop, Target sale | the panel, then the plan's page |
| Can I undo? | Before Confirm: Reject sends nothing. After Confirm: no undo — the stop protects the position | the confirmation's note, the confirmed panel |
| Is it safe? | The dashboard is reached only through Vincent's own SSH tunnel; no sign-in for now (accounts come with a production deployment); Testnet orders only — Mainnet is never decided here | — |

## 2 · What holds it

- **One decision.** A web press is a press of the approval service's own responder, under its
  lock, on the plan's Telegram card (opened silently if it was not): the same two presses, the
  same registries (`decisions.jsonl`), the same refusals (`momentum_breakout/web_decide.py`).
- **No double order.** The decision is written once; the trader alone consumes it and sends one
  order per approved intention; the campaign's GO and breaker stay its locks. A second Confirm,
  from either interface, is refused: « Already approved ».
- **One web, the same everywhere (2026-10-05).** No sign-in: the Mac and the phone decide alike.
  Every press carries a header a foreign page cannot add without a preflight the API never
  answers. The API listens on 127.0.0.1:8789; the dashboard's own server (127.0.0.1:8787, brought
  to the Mac and the phone by the SSH tunnel) forwards `/api/` to it
  (`scripts/machine/dashboard_server.py`). The `/web` pairing of 2026-10-04 decides nothing any
  more; the bot's `/web` command leaves the approval service at its next change (that file is in
  the campaign's GO digest).
- **A recommendation becomes an order again.** A plan proposed while orders were impossible (the
  campaign closed, the trader stopped) is proposed anew as a Testnet order once they are possible:
  a new number on the same list, whose button opens it; its former card says « replaced by #n ».

## 3 · The chart on the page

4H by default, from the detection's candles; 1H, 1D and 1W read by the phone itself from
Hyperliquid (no read from the VPS). No horizontal line doubles the position: the entry, the stop,
the Target and the buy limit are read on the box and named on the axis; the key levels keep their
line. A·B·C are named up to 4H.
