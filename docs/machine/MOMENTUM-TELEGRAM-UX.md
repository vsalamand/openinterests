# Momentum Breakout in Telegram — the mobile UX contract

One reference for the list, the card, the confirmation and every message after a decision.
Each state's exact text is a file in `tests/fixtures/momentum/ux/`, rendered from the real
HBAR plan of 2026-10-02 by `tests/test_momentum_ux_contract.py`.

**A visible change of this contract is Vincent's decision.** The files change only with it;
`OI_UX_GOLDENS=write` rewrites them, and the diff is what he validates. An internal correction
leaves them untouched.

## 1 · Decisions, their source, and what changed (2026-10-02)

| Decision | Source | Before (the HBAR card) | Now |
|---|---|---|---|
| The entry is the order at Confirm: a limit IOC at the plan's max price, no crossing of the pivot | Vincent 2026-10-02 (Testnet MVP) | « Entry above 0.11021 … you enter by hand above it and declare your fill » | « At Confirm: buy 442 at ≤ 0.11290, at once; the rest is cancelled » |
| No order possible → said before any action; no button that makes one wait for an order | Vincent 2026-10-02 (HBAR card) | « Approve trade » on a recommendation; « approved · No order sent » | ⛔ line on the list and the card; no button; Approve refused if pressed |
| The card decides fast: price now with its time, the order and its limit, SL, Target, risk, validity, Plan link | Vincent 2026-10-02 (HBAR card); #682 card top block | about 40 lines: convention, obstacles, +2R, Mainnet risk, four criteria groups | about 10 lines |
| Criteria and secondary levels on the plan's page, with useful rounded numbers | Vincent 2026-10-02; mandate §7 (Screener fold) | on the card; raw values on the page (EMA 50 0.0842087986…) | the plan's page, four groups, rounded (EMA 50 0.084209, RSI 60) |
| One list per detection, one line per plan, comparable indicators, ⏰ Valid until, Open button, Screener link | #682, #683 | « to entry +4.0 % » (distance to the pivot); a legend line | « Target +1.6R · ΔOI 24h +10 % »; no legend (Vincent 2026-10-02) |
| The Target, a third sold there; ONE prudent R, at the order's limit, on the Target line | Vincent 2026-10-02 (rules v3; #711 review) | R at the entry B, at the zone's top, and now; 2 decimals | « Target 0.13096 (+1.6R) »; no R scenarios on the card |
| The risk, plainly, computed at the stop | Vincent 2026-10-02 (#711 review) | « Risk −$5 · 1.00 % of capital » | « Risk −$4.99 at the stop · 1 % of capital » — never « ≤ », which reads as a guaranteed maximum loss |
| Mainnet risk benchmarks alert, never refuse; Testnet trades are no Mainnet risk | Vincent 2026-10-02 | a 3-line block on every card | one ⚠️ line, only when a benchmark is gone over |
| The price's network is named | Vincent 2026-10-02 (two networks) | « Price now » without its source | « · Testnet » on an order card, « · Mainnet » on a recommendation |
| A click is never a fill; the real cycle in its own messages | Vincent 2026-10-02 (Testnet MVP) | — | « confirmed · the order is being sent » on the card; then sent, filled, protected, Target sale, exit |
| English; Approve trade → Confirm / Reject; 60 s confirmation; one card per plan opened on demand | ux arbitrages 2026-09-16; #682 | unchanged | unchanged |

Kept from before, unchanged: the closed card (« closed … The Target was reached »), the
expired card, the position card after a fill (#682: a position only once an execution exists).

## 2 · The states, what is visible, the buttons, the real effect

| State | Visible (reference file) | Buttons | Effect of a press |
|---|---|---|---|
| List, no order possible | `list-orders-off` | Open <coin> | opens the card |
| List, Testnet orders open | `list-orders-on` | Open <coin> | opens the card |
| Card, no order possible (trader stopped, campaign closed, contract not listed, size under $10) | `card-orders-off` | none | — (an old button press is refused: « Recommendation only ») |
| Card, order possible | `card-order-possible` | Approve trade · Reject | Approve → confirmation; Reject → `decided-rejected` |
| Card, contract busy | `card-contract-busy` | Approve trade · Reject | Approve refused with the reason |
| Card, price above the max price / no price | `card-above-max-price`, `card-no-price` | Approve trade · Reject | Approve refused while it lasts |
| Card, plan closed for good | `card-plan-closed` | none | — |
| Confirmation (60 s) | `confirmation` | Confirm · Reject | Confirm → the trader sends ONE limit IOC; the card becomes `decided-confirmed` |
| After the decision | `decided-confirmed`, `decided-rejected`, `expired` | none | — |
| The order's cycle | `order-sent`, `filled`, `partly-filled`, `not-executed`, `rejected`, `no-trade`, `protected`, `target-sale-placed`, `a-third-sold`, `exit` | none | — |
| Position open | `position-open` (the card, edited) | none | link to the plan's page |
| Alerts | `alert-not-protected`, `trader-stopped` | none | — |

## 3 · Rules every state keeps

- **The entry is never manual.** No text says « enter above », « by hand », or « declare your
  fill ».
- **The price shown is dated and names its network.**
- **The risk is the order's risk at the stop.** It is never written « ≤ ». The fill sets the
  real risk, said in the fill message.
- **One R per plan on every screen:** the Target's, at the order's limit, from exact prices
  rounded once to a tenth (`targets.r_shown`). No legend and no R scenarios: conventions and
  price scenarios live on the plan's page.
- **The absence of an order is said before any action**, on the list and on the card.
