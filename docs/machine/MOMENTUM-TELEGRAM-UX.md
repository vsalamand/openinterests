# Momentum Breakout in Telegram — the mobile UX contract

One reference for the list, the card, the confirmation and every message after a decision.

- **Where each text lives:** every state's exact text is a file in
  `tests/fixtures/momentum/ux/`. The files are rendered from two real plans, HBAR of
  2026-10-02 and BTC of 2026-10-03, by `tests/test_momentum_ux_contract.py`.
- **What the tests check:** every message the bot sends is held to the grammar of §2.

## 1 · Who decides what (Vincent, 2026-10-03)

- **Vincent validates once** the states (§3) and the principles (§2).
- **Within that frame, Claude corrects on his own**, without a new review: spacing, number
  formats, wording that repeats itself, and any regression against the grammar.
  `OI_UX_GOLDENS=write` rewrites the reference files; the pull request says why.
- **A material change of a rule or of the path goes back to Vincent.** Examples: the minimum
  R, what a button does, a state added or removed, a slot added or removed.

## 2 · The principles and the grammar

1. **Decide in seconds.**
   - A card holds the action and its numbers: Price, Entry, Stop loss, Target, RR, Size,
     Risk.
   - These are labelled lines, in this order, nothing else.
   - The criteria, the levels before the Target, +2R and the conventions live on the plan's
     page.
2. **The entry is the order at Confirm.**
   - Entry is « ≤ buy limit »: a limit order executed at once, the rest cancelled. No
     crossing of the pivot is required, and no entry is ever « by hand ».
   - The buy limit is the lowest of four prices:
     - B + 0.5R;
     - the price where the stop would lie 10 % away;
     - one step under a credible resistance;
     - **the price that leaves 2R to the Target** (`plans.buy_limit`).
   - A plan is never rejected for its distance from the pivot.
3. **Two prices, said apart.**
   - RR and Risk are said at the price now and at the buy limit, the worst price allowed.
   - Size is the order's size: 1 % of the reference capital at risk at the limit.
   - The stop distance is measured from the price now.
4. **The list is stable.**
   - One line per plan, with the figures at the detection's own mark: « RR · stop ·
     ΔOI ».
   - The list's header gives its time.
5. **Numbers read like a trading app.**
   - Prices are shown at the plan's precision, with thousands separators, never « .0 ».
   - Money is shown in dollars, sizes without trailing zeros, the RR to a tenth.
6. **Said once.**
   - The network is named once per message: in the header of an order card, on the price of
     a recommendation.
   - No word repeats what the header says.
7. **Links breathe.** A blank line before every link (Plan ›, Screener ›, View position ›).
8. **No order possible, said first.** The list and the card say it before any action. The
   card then has no button, and an approval is refused.
9. **A click is never a fill.** The real cycle has its own messages: order sent, filled,
   protected, Target sale, exit.

## 3 · The states, what is visible, the buttons, the effect

| State | Reference files | Buttons | Effect of a press |
|---|---|---|---|
| List, no order possible / Testnet orders open | `list-orders-off`, `list-orders-on`, `btc-list-orders-on` | Open <coin> | opens the card |
| Card, no order possible | `card-orders-off`, `btc-card-orders-off` | none | an old button press is refused: « Recommendation only » |
| Card, order possible | `card-order-possible`, `btc-card-order-possible` | Approve trade · Reject | Approve → confirmation; Reject → `decided-rejected` |
| Card, contract busy / price above the buy limit / no price | `card-contract-busy`, `card-above-max-price`, `card-no-price` | Approve trade · Reject | Approve refused while it lasts |
| Card, plan closed for good | `card-plan-closed` | none | — |
| Confirmation (60 s) | `confirmation`, `btc-confirmation` | Confirm · Reject | Confirm → the trader sends ONE limit order; the card becomes `decided-confirmed` |
| After the decision | `decided-confirmed`, `decided-rejected`, `expired` | none | — |
| The order's cycle | `order-sent`, `filled`, `partly-filled`, `not-executed`, `rejected`, `no-trade`, `protected`, `target-sale-placed`, `a-third-sold`, `exit` | none | — |
| Position open (the card, edited) | `position-open` | none | link to the plan's page |
| Alerts | `alert-not-protected`, `trader-stopped` | none | — |

## 4 · Why the regressions came back, and what holds now

**Before:** each review rewrote the texts, and the reference files followed whatever was last
written, good or bad.

**Now:**

- **One renderer.** `telegram.trade_lines` fills the same slots for the card and the
  confirmation; the list uses `facts.deltas_v3`.
- **The grammar is tested on every state:**
  - no « .0 » after a price;
  - no large number without separators;
  - no RR at zero or less;
  - a blank line before every link;
  - « Testnet » once at most;
  - 14 lines at most.
- **The reference files change only within the frame of §1.**
