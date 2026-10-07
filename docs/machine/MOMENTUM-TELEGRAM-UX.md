# Momentum Breakout in Telegram — the mobile UX contract

One reference for the list, the card, the confirmation and every message after a decision.

- **Where each text lives:** every state's exact text is a file in
  `tests/fixtures/momentum/ux/`. The files are rendered from two real plans, HBAR of
  2026-10-02 and BTC of 2026-10-03, by `tests/test_momentum_ux_contract.py`.
- **What the tests check:** every message the bot sends is held to the grammar of §2.

## 1 · Who decides what (Vincent, 2026-10-03)

**A change of a visible text is validated by Vincent, always.**

1. **The rendered texts are pinned.** Every state's text is pinned by its sha256 in
   `tests/fixtures/momentum/ux/VALIDATED.json`.
2. **A change cannot pass unseen.** If a code change alters any visible text, wanted or not,
   `test_no_visible_text_changes_without_vincent_s_validation` fails.
3. **Validating means updating the file.** The pull request shows the before and after
   renderings. Once Vincent validates them, the file is updated, and that update is the
   record of his validation.
4. **No autonomous merge.** `docs/LIVRAISON.md` (Merger) keeps
   `tests/fixtures/momentum/ux/` out of any autonomous merge: such a pull request waits for
   his ratification.

What stays without him: internal code that changes no visible text.

**The dashboard likewise (Vincent, 2026-10-04).** The Momentum journey's pages — the plan
before its trade and after its fill, the Screener, a scan, Positions and Performance — are
rendered from the real AAVE, BTC and HBAR plans of 2026-10-03/04 and pinned the same way:
`tests/fixtures/momentum/web/*.html`, their sha256 and the chart library's in
`tests/fixtures/momentum/web/VALIDATED.json`, checked by `tests/test_momentum_web_contract.py`,
kept out of any autonomous merge by `docs/LIVRAISON.md`.

**Deciding on the dashboard (Vincent, 2026-10-04).** Approve, Confirm and Reject on the plan's
page are the same decision as the Telegram card: `docs/machine/MOMENTUM-WEB-DECIDE.md`.

## 2 · The principles and the grammar

1. **Decide in seconds.**
   - A card holds the action and its numbers: Price, Entry, Stop loss, Target, RR, Size,
     Risk.
   - These are labelled lines, in this order, nothing else.
   - The Target line names its key level, short (« previous month high »; a projection
     says « price discovery »).
   - The criteria, the levels before the Target and the conventions live on the plan's
     page. The Target sells the whole position (« sell all », Vincent, 2026-10-07).
2. **The entry is the order at Confirm.**
   - Entry is « ≤ buy limit »: a limit order executed at once, the rest cancelled. No
     crossing of the pivot is required, and no entry is ever « by hand ».
   - B recognises the structure A–B–C and nothing else: never the Target, never a
     crossing required, never the base of an R.
   - The Target is the nearest credible resistance above the buy zone **and at least 2 %
     above B** (Vincent, 2026-10-07: « la Target ne doit pas être B, mais le key level
     au-dessus »): a level closer to B is B's own top, shown as an obstacle, never the
     Target (`targets.ABOVE_B`).
   - The buy limit is the lowest of three prices:
     - the price where the stop would lie 10 % away;
     - one step under a credible resistance;
     - **the price that leaves 2R to the Target** (`plans.buy_limit`).
   - A plan is never rejected for its distance from the pivot.
3. **One RR per plan (Vincent, 2026-10-03).**
   - RR = (Target − price) / (price − stop), to a tenth, from one price named on the card:
     the detection price, or the buy limit when the detection price was above it. It is
     set once at issuance (`targets.plan_rr`) and is the same on the list, the card and
     the plan's page.
   - Once filled, the fill's average price replaces it: the fill message, the position
     card and the plan's page say the RR from the fill.
   - The buy limit keeps RR ≥ 2 at any fill at or under it; that minimum is never the RR
     shown.
   - Risk is said at the price now and at the buy limit, the worst price allowed. Size is
     the order's size: 1 % of the reference capital at risk at the limit. The stop
     distance is measured from the price now.
4. **The list is stable.**
   - One line per plan: the instrument, the plan's RR, then three of the
     strategy's own indicators — the 7-day outperformance against its comparator, the
     ADX, and the open interest over 72 h (the filter's window).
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
9. **A click is never a fill.** After Confirm, one message says the trade and is edited in
   place as it goes — order sent, filled, protected, Target sale placed — with the three
   prices apart: the Testnet ask read, the order's limit, the fill — and at its end, the exit
   (« Closed · Target », « Closed · Stop », « Closed by you »). The alerts are messages of their
   own.
10. **The size is set at Confirm** (Vincent, 2026-10-04). The card and the confirmation
   estimate it at the price they show; the order is sized 1 % at risk at the Testnet ask
   read when it leaves; risk and RR are recomputed on the fill.
11. **The card is its 4h chart** when its picture is drawn: the closed candles up to the
   moment it is sent, the plan price, the buy limit, the stop and the Target — never a fill.
   Its text is the caption, edited like a text.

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
| The order's cycle — ONE message, edited in place (2026-10-04): the ask read, the order's limit, the fill | `cycle-order-sent`, `cycle-filled`, `cycle-partly-filled`, `cycle-position-open`, `cycle-not-executed`, `cycle-rejected` | none | — |
| After the cycle, each in its own message | `no-trade`, `exit` | none | — |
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
