# Momentum Breakout on Hyperliquid Testnet — the execution contract

Decided by Vincent on 2026-10-02: the MVP executes on Hyperliquid **Testnet**. Moving to
Mainnet is a separate decision, with its own code and its own GO. This document is the
contract the code holds (`momentum_breakout/testnet.py`, `trader.py`, `campaign.py`).
The tests that prove each point are in `tests/test_momentum_testnet_trader.py`.

**Testnet since Mainnet has its own machine (2026-12-21).** The product runs on Mainnet's machine, everything it reads
included. The Testnet machine keeps three roles: the watch of Mainnet from outside (`openinterests-outside-watch`), the
receiving end of backup.yml's Testnet leg, and occasional order trials without money under this contract.
`deploy/testnet-stop.sh` stops its product (refused unless Mainnet's app answers from its own machine); `restore` brings
it back for a trial, `stop` again after it. While stopped, `scripts/deploy_testnet.sh` only fast-forwards the code and runs the outside watch once on it.

## 1 · Entry at Confirm

- « Approve » prepares the decision; « Confirm » authorizes **one** order.
- The order is a limit IOC (executed at once) **0.2 % over the Testnet ask** read when it
  leaves, never above the plan's **buy limit** (Vincent, 2026-10-07: an IOC at the exact ask
  found nothing when the book moved a tick, AVAX #24), on Testnet. The
  buy limit leaves at least **2R to the Target** (Vincent, 2026-10-03): it is the lowest of
  B + 0.5R, the 10 % stop limit, one step under a credible resistance, and
  (Target + 2 × stop) / 3. The reference outcome enters at the first price at or under it.
  Any quantity not filled at once is cancelled. No crossing of the entry level is required.
- The confirmation screen shows:
  - the Testnet price with its time;
  - the maximum price, the stop and the Target;
  - the R to the Target at the price now, marked indicative.
- **Size:** 1 % of the reference capital at risk **at the maximum price**:
  `risk / (max − stop)`, rounded down to the contract's step. A fill lower in the zone
  risks less. A size under Hyperliquid's $10 minimum gives no Testnet order: the card stays a
  recommendation.
- **Only the fill sets** the entry, the size and the risk taken. A click is never a fill.
- **No trade**, said with its reason, when:
  - the Target is already reached;
  - the price is at or under the stop;
  - nothing fills within the limit;
  - Testnet orders are not authorized (§6);
  - the contract is busy (see §2);
  - the two networks' prices differ (see §4).
- **A stale confirmation sends nothing** and asks for a new card. Stale means confirmed while
  the trader was stopped, or paused more than 60 s.

### 1bis · Isolated margin for every new position (Vincent, 2026-10-08, re-confirmed 2026-10-12)

Every new position opens in isolated margin, never cross, long or short. Positions already
open are not converted. A market's existing setting is never reused (`xyz:BRENTOIL` reads
cross 20× today): the setting is sent before every order. The rules live in
`momentum_breakout/margin.py`; its tests are `tests/test_momentum_margin.py` and
`tests/test_momentum_isolated_margin.py`.

Before the order, after the confirmed quote is re-checked:

1. **The leverage** (Vincent, 2026-10-13) is the highest whole leverage, at most 10× (`MAX_LEVERAGE`,
   to optimize later) and the contract's maximum, whose estimated liquidation at the order's limit
   lies strictly beyond the stop on the losing side (under a long's stop, above a short's). The
   estimate is Hyperliquid's published isolated formula,
   `liq = price − side × margin_available / size / (1 − l × side)`, `l = 1 / (2 × max
   leverage)`, without funding or fees — `price × (1 − 1/L) / (1 − l)` for a long,
   `price × (1 + 1/L) / (1 + l)` for a short. When even 1× does not put it beyond the stop, there
   is no trade, with its reason.
2. **The margin** at that leverage, `notional / L`, must be covered by the account's free margin
   (`withdrawable`), 2 % of it kept for the entry's fee and the price moving before the fill —
   else no trade; the leverage never rises to fit the margin.
3. **The setting** goes to Testnet (`update_leverage(leverage, name, is_cross=False)`) and is
   **read back** (`activeAssetData`). Without a read-back of isolated at that leverage, no
   order is sent.

**The quote is unchanged**: the order is the limit and the size Confirm submitted. A margin
refusal is a « no trade » with its reason, nothing filled.

After the fill, once the stop protects it, the position is read: its mode must be isolated,
and the liquidation price Hyperliquid reports must lie strictly beyond the stop. A
position without it is closed — the close tried again while some is held, at most five
times — and an alert says why. A position that cannot be read is read again next cycle.

HIP-3 markets (`xyz:`) stay out: they are not listed on Testnet's main market, and their
collateral is a later decision.

## 2 · One active trade per contract and account

Before sending, the trader reads the Testnet account and the execution journal. The contract
must hold:

- no position;
- no live order;
- no order whose outcome is still uncertain.

Otherwise nothing is sent and the reason is said. The card says it too, and « Approve » is
refused. A new trade on the contract becomes possible as soon as the exit and every order of
the previous trade are confirmed: reconciled, closed or rejected. There is no waiting time.

## 3 · Protection of what is held

- Any filled quantity, **a partial fill included**, is protected at once by a reduce-only stop
  resting on Testnet.
- The stop is sized to the position. That position is the journal's, which is reconciled with
  the exchange every cycle.
- A stop that no longer fits is **replaced**: the new one is placed and accepted, then the old
  one is cancelled. A stop no longer fits when the size changed after a partial close.
- A stop that disappeared at the exchange is placed again.
- The **Target sale** is a reduce-only limit order resting at the Target, for the **whole**
  filled quantity (Vincent, 2026-10-07: « tout vendre à la Target »). It is a sale **only once
  filled**: a Target touched without a fill is not a sale. Its fill is the exit « Target »; the
  stop is then cancelled.
- The stop never moves: **no trailing stop** (Vincent, 2026-10-07: « on supprime le stop
  suiveur »). The trade ends at the Target, at the stop, or by « Close position ».
- A **triggered** stop is an exit only once Testnet confirms its fill. Until then the contract
  is uncertain, an alert is sent, and nothing new happens on it.
- Every point above holds across a restart; the scenes replay them through restarts.

## 4 · Two networks, one contract

| | Source |
|---|---|
| Levels: stop, Target, maximum price | **Mainnet**, by the recommendation's own rule |
| Orders, crossings (stop, Target), fills, result | **Testnet** |
| Contract | the same name on both; it must be listed on Testnet |
| Prices at the send | Testnet and Mainnet within **1 %**, else no trade |
| Prices during the trade | beyond **2 %**, one alert per episode; the levels stay and Testnet executes them on its own prices |

## 5 · Messages

The real cycle, each message once:

- order sent;
- filled or partly filled;
- not executed or rejected;
- protected;
- Target sale placed;
- exit (the Target, the stop, or closed by you), with the result from the Testnet fills, fees included and funding not counted.

**Alerts** go out at once when:

- a position is not protected;
- a stop could not be replaced;
- the Target sale was not placed;
- an order's outcome is uncertain;
- the contract is unlisted;
- the two networks' prices drift apart;
- the trader cannot manage a trade.

**Delivery** is recorded for every message: sent, failed (retried), or unknown. Unknown means
the process stopped between the note and the send.

- An **alert** whose delivery is unknown is sent again at restart, marked as a possible
  repeat.
- Another message is never repeated; its unknown delivery stays recorded.
- The plan page shows each delivery that is not « sent ».

## 6 · Testnet, the permanent test environment, and the risk

**Vincent, 2026-11-02: qualification campaigns are abandoned.** Testnet is the product's permanent test environment:
Vincent chooses his trades and gestures when he wants, with no window, no imposed list and no new GO at each change of
code. A campaign or its review is no longer a prerequisite to anything; the ordinary delivery checks still apply.

- **The standing authorization** (`go.json` in `testnet/`) names three closed fields: `authorization` (its name),
  `network` (`testnet`) and `account`. No window, no campaign, no digest. Any other field, another account, or the
  Mainnet network is a refusal (`campaign.read_go`). It never opens Mainnet, whose GO keeps its campaign, digest and
  window.
- **Opening still requires all of:**
  - the standing authorization;
  - the operator's disarming of the journal, naming that authorization — a disarming never recycles from another;
  - no active strategy of a direction the circuit cannot confirm, and no trade open or unknown on the other network;
  - **the code's traceability:** the checkout is a commit whose tracked files under `src/` and `scripts/` are
    unchanged (`campaign.code_identity`; unread is never clean). The trader journals `code_running` with the commit
    and the fingerprint of the order path's digest;
  - the key, an agent of the named account (public `userRole`);
  - the withdrawal gate, replayed: the agent key must be refused a withdrawal.
- **Code changed under the running trader** opens nothing more until the trader is restarted: the restart journals the
  new commit and digest. A deployment is therefore `deploy/update.sh`, then the trader's restart — no new GO, no
  re-pinning.
- **Unchanged:** Approve and Confirm on every order, the Profile's risk and allocated capital, the stop and Target on
  the exchange, the breaker armed by the withdrawal gate or by an unreadable authorization, the position managed
  reduce-only when nothing may open.
- **No Mainnet risk:** a plan executed on Testnet, or approved as a Testnet order, adds nothing to the Mainnet risk
  counter.

## 7 · A reboot of the VPS

The Testnet agent key lives in `/run/openinterests-momentum/testnet.env`, in memory, for a
campaign. It is put there by `scripts/machine/momentum_testnet_key.sh` from the key and
account the Testnet campaigns already use, and no value is ever printed. A reboot erases it:

1. **The trader stays stopped, visibly.** It is started by hand and never enabled at boot, and
   its unit does not start without the file.
2. **The protection stays on Testnet.** The stop and the Target sale are resting orders. What
   waits for the trader: the reconciliation and the messages.
3. **The operator is alerted.** The watch runs every minute and holds no key. Once per stop
   of the trader, it reads the Testnet account publicly and says in Telegram:
   - what is held;
   - whether a stop covers it (protected, partly protected, or NOT protected);
   - the Target sale.

   It says it again if what it reads changes, and once more when the trader runs again.
4. **Resume.** The key is put back with the same script, then the trader is started:
   - the same GO and the operator's disarming in the journal still hold;
   - the key must sign as an agent of the GO's account on Testnet (public `userRole`);
   - the withdrawal gate is replayed;
   - the trader reconciles, protects again what is not, takes up the messages left
     unknown, and goes on.

## 8 · Two installers, two acts

- `deploy/install-momentum.sh` is **the v3 recommendations' go-live** (#696). It:
  - installs and enables the detection after each 4h close;
  - stops plan issuance by the opening scans;
  - moves the captures to 2 minutes past the 5-minute grid;
  - restarts the reference follow and the approval service;
  - renders the pages;
  - runs one capture.

  Telegram then receives the v3 plan lists.
- `deploy/install-momentum-trader.sh` **only prepares the trader**. It:
  - copies its unit and the watch's units;
  - builds `.venv-trader` from the pinned SDK closure;
  - enables the watch timer, which stays silent until the trader has run.

  It restarts no service, changes no recommendation or card, and never starts the trader.
