"""THE TICKET OF FRAMING 106, LOT 6, IN A BROWSER (`openinterests-reviews/106-asset-page`, Vincent, 2026-12-21:
« j'adore, bravo. Je valide ! »), on the signed stack of `tests/test_orders_enable_journey` (AVAX on Hyperliquid's
double, mid $10.5):

- the Margin follows the size as it is typed, to the cent: the size × the ticket's price ÷ the leverage;
- over the largest size, the gauge's figure goes on (« 113% » in `down`), the knob held at the end;
- the account's foot says Hyperliquid's Available and Margin used once its account is read;
- on a phone (build rule 13): Long and Short at the bottom while nothing is held, a press choosing that side by the
  ticket's own gesture and opening the ticket as a sheet — no order ever sent by the bar —, closed by Escape; a position
  held, one « Position » button that opens its block as the sheet;
- signed out, the ticket every visitor first meets: the Size box whole, its bottom edge drawn, the gauge under it
  (Vincent, 2026-12-22: « il y a un bug au niveau du champs Size non ? en plus je ne vois pas le slider »).

Behaviour only otherwise: the column's layout is seen on the captures (`scripts/test_impact_guard.py`)."""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal as D

import pytest

from openinterests.app import account_bar
from tests.test_asset_page import browser  # noqa: F401 — the fixture
from tests.test_orders_enable_journey import GO, NO_SIZE_YET, PLACE, _trading, stack  # noqa: F401 — the fixture

DRAFT = {"kind": "market", "stop": "10", "target": "12"}


def _ready(p):
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=20000)


def _text_is(p, sel, want, timeout=10000):
    p.wait_for_function("([s, w]) => { const e = document.querySelector(s); return e && e.textContent.trim() === w; }",
                        arg=[sel, want], timeout=timeout)


#: THE SIZE BOX AND ITS GAUGE MEASURED IN THE PAGE: the box's four edges inside every box that clips it, the next row
#: below its bottom border, the gauge drawn
SIZE_BOX = """() => {
  const r = document.querySelector('#oiprep .hr.szr'), g = document.querySelector('#oiprep .sgz');
  if (!r) return {box: false};
  const b = r.getBoundingClientRect(), cut = [];
  for (let e = r.parentElement; e && e !== document.documentElement; e = e.parentElement) {
    const c = getComputedStyle(e), q = e.getBoundingClientRect();
    if (c.overflowX !== 'visible' || c.overflowY !== 'visible' || c.clipPath !== 'none') {
      if (b.bottom > q.bottom + 0.5 || b.top < q.top - 0.5 || b.left < q.left - 0.5 || b.right > q.right + 0.5)
        cut.push(e.className.toString());
    }
  }
  const n = r.nextElementSibling, nb = n ? n.getBoundingClientRect() : null;
  const gb = g ? g.getBoundingClientRect() : null;
  return {box: true, cut, under: nb ? nb.top - b.bottom : null,
          border: getComputedStyle(r).borderBottomWidth,
          gauge: !!gb && gb.height > 0 && getComputedStyle(g).visibility === 'visible'};
}"""


@pytest.mark.render
@pytest.mark.journey
@pytest.mark.parametrize("width", (1280, 400))
def test_a_visitor_s_size_box_is_whole_its_gauge_under_it(stack, browser, width):
    """Vincent, 2026-12-22, on the served page signed out: « il y a un bug au niveau du champs Size non ? en plus je ne
    vois pas le slider »; `signedout-1280` (framing 106) draws the whole Size box, the gauge at 0 % under it. On a phone,
    the ticket's sheet opened by Long."""
    p = browser.new_page(viewport={"width": width, "height": 900})
    p.goto(stack.origin + "/asset/avax/")
    p.wait_for_function("() => { const b = document.querySelector('#oiprep .go'); "
                        "return b && b.textContent === 'Connect to trade'; }", timeout=20000)
    if width < 600:
        p.click('.pbar [data-pb="long"]')
        p.wait_for_function(SHEET)
        p.wait_for_function("(() => { const r = document.querySelector('.tri .v6 .dright'); "
                            "return r && r.getAnimations().length === 0; })()")
    got = p.evaluate(SIZE_BOX)
    assert got["box"] and got["border"] != "0px", f"the Size box's bottom edge: {got}"
    assert not got["cut"], f"the Size box cut by {got['cut']}"
    assert got["under"] is not None and got["under"] >= 0, f"the next row over the Size box's bottom: {got}"
    assert got["gauge"], "the size gauge under Size"


@pytest.mark.render
@pytest.mark.journey
@pytest.mark.parametrize("width", (1280, 400))
def test_the_margin_and_the_gauge_follow_the_size_typed(stack, browser, width):
    stack.hl.withdrawable = "1000.0"
    p = _trading(stack, browser, width, DRAFT)
    _ready(p)
    row = p.locator('#oiprep [data-row="margin"]')
    lev, at = D(row.get_attribute("data-lev")), D(row.get_attribute("data-at"))
    for typed in ("1", "1.5"):
        p.fill("#oiszi", typed)
        want = (D(typed) * at / lev).quantize(D("0.01"), ROUND_HALF_UP)
        _text_is(p, '#oiprep [data-row="margin"] [data-mg]', f"${want:,}")
    #: OVER THE LARGEST SIZE: the figure goes on, in `down`, the knob at the end
    smax = D(p.get_attribute("#oiprep .sgz", "data-smax"))
    big = (smax * D("1.13")).quantize(D("0.01"))
    p.fill("#oiszi", str(big))
    pct = (big * 100 / smax).quantize(D(1), ROUND_HALF_UP)
    assert pct > 100
    _text_is(p, "#oiprep .sgp b", str(pct))
    assert "over" in p.get_attribute("#oiprep .sgz", "class")
    assert p.evaluate("document.querySelector('#oiprep .sgt').style.getPropertyValue('--p')") == "100%"
    p.fill("#oiszi", "1")
    p.wait_for_function("!document.querySelector('#oiprep .sgz').classList.contains('over')")
    assert not stack.hl.sent, "nothing sent by typing"


@pytest.mark.render
@pytest.mark.journey
def test_the_account_s_foot_says_available_and_margin_used(stack, browser):
    stack.hl.withdrawable = "1000.0"
    p = _trading(stack, browser, 1280, DRAFT)
    _ready(p)
    p.click(GO)
    p.wait_for_selector('#oiprep [data-go="close"]', timeout=45000)
    #: THE DOUBLE STATES ITS POSITION'S MARGIN USED, $1 (`tests/test_orders_relay.Hyperliquid`)
    used = account_bar._usd(D("1"))
    p.wait_for_selector("#oiacc:not([hidden])", timeout=20000)
    _text_is(p, "#oiacc [data-mu]", used, timeout=20000)
    assert p.inner_text("#oiacc [data-av]").startswith("$")


@pytest.mark.render
@pytest.mark.journey
def test_on_a_phone_long_and_short_open_the_ticket_as_a_sheet_then_one_position_button(stack, browser):
    stack.hl.withdrawable = "1000.0"
    p = _trading(stack, browser, 400, DRAFT)
    _ready(p)
    bar = p.locator(".pbar")
    assert bar.is_visible() and bar.locator("button").all_inner_texts() == ["Long", "Short"]
    #: SHORT: the ticket's own side gesture, then the sheet
    bar.locator('[data-pb="short"]').click()
    p.wait_for_function("document.documentElement.classList.contains('oisheet')")
    p.wait_for_function("document.querySelector('#oiprep').classList.contains('sh')", timeout=20000)
    assert p.evaluate("getComputedStyle(document.querySelector('.dright')).position") == "fixed"
    assert p.locator("#oiprep .go").is_visible() and not bar.is_visible()
    p.keyboard.press("Escape")
    p.wait_for_function("!document.documentElement.classList.contains('oisheet')")
    assert bar.is_visible()
    #: LONG again, the sheet's handle closes it
    bar.locator('[data-pb="long"]').click()
    p.wait_for_function("!document.querySelector('#oiprep').classList.contains('sh')", timeout=20000)
    p.click(".dright .phandle")
    p.wait_for_function("!document.documentElement.classList.contains('oisheet')")
    assert not stack.hl.sent, "the bar never sends an order"
    #: A POSITION HELD (its stop and Target left with the side changed: a size alone, R8): one « Position » button,
    #: its block as the sheet
    p.wait_for_function(NO_SIZE_YET, timeout=20000)
    p.fill("#oiszi", "1")
    p.press("#oiszi", "Enter")
    _ready(p)
    p.click(GO)
    p.wait_for_selector('#oiprep [data-go="close"]', state="attached", timeout=45000)
    p.wait_for_function("(() => { const b = document.querySelectorAll('.pbar button');"
                        " return b.length === 1 && b[0].textContent === 'Position'; })", timeout=20000)
    bar.locator("button").click()
    p.wait_for_function("document.documentElement.classList.contains('oisheet')")
    assert p.locator('#oiprep [data-go="close"]').is_visible()


#: EVERY REQUEST THAT COULD SEND OR CANCEL AN ORDER: the page's own routes, and the signer's
SENDS = ("/api/asset/place", "/api/asset/approve", "/api/asset/cancel", "/api/cancel", "/api/confirm")
SHEET = "document.documentElement.classList.contains('oisheet')"


def _sends(stack, p):
    got = []
    p.on("request", lambda r: got.append(r.url) if r.method == "POST" and (
        any(s in r.url for s in SENDS) or r.url.startswith(stack.signer)) else None)
    return got


@pytest.mark.render
@pytest.mark.journey
@pytest.mark.parametrize("held", ("ticket", "limit"))
def test_on_a_phone_a_double_tap_on_the_bar_never_presses_the_sheet(stack, browser, held):
    """Review of c66b352d, finding 1: the sheet opens under the finger — its « Place order », or a resting limit's
    « Cancel order », right under the bar's band. The second tap of a double tap never presses anything in it."""
    stack.hl.withdrawable = "1000.0"
    p = _trading(stack, browser, 400, DRAFT if held == "ticket" else
                 {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    _ready(p)
    if held == "limit":
        p.click(GO)
        p.wait_for_selector('#oiprep [data-go="cancel-order"]', state="attached", timeout=45000)
        p.wait_for_function("(() => { const b = document.querySelectorAll('.pbar button');"
                            " return b.length === 1 && b[0].textContent === 'Order'; })", timeout=20000)
        stack.hl.sent.clear()
    #: A TICKET: THE FOOT HIDDEN (an account not read), « Place order » lower, under the band; A LIMIT: the foot shown,
    #: « Cancel order » under the band
    if held == "ticket":
        p.evaluate("document.getElementById('oiacc').hidden = true")
    sent = _sends(stack, p)
    p.dblclick(".pbar button" if held == "limit" else '.pbar [data-pb="long"]')
    p.wait_for_timeout(1500)
    assert p.evaluate(SHEET), "the sheet open"
    assert not sent and not stack.hl.sent, (sent, stack.hl.sent)


@pytest.mark.render
@pytest.mark.journey
def test_on_a_phone_a_side_corrected_before_the_desk_answers_is_the_side_kept(stack, browser):
    """Review of c66b352d, finding 2: Short tapped, the sheet closed, then Long tapped before the desk answers the
    first change — the ticket ends Long, the side last asked, never the side drawn at the time."""
    stack.hl.withdrawable = "1000.0"
    p = _trading(stack, browser, 400, DRAFT)
    _ready(p)
    held = []
    p.route("**/api/asset/prepare", lambda r: held.append(r) if not held else r.continue_())
    p.click('.pbar [data-pb="short"]')
    p.wait_for_function(SHEET)
    for _ in range(50):
        if held:
            break
        p.wait_for_timeout(100)
    assert held, "the first change in flight"
    p.keyboard.press("Escape")
    p.wait_for_function("!" + SHEET)
    p.wait_for_timeout(500)
    p.click('.pbar [data-pb="long"]')
    held[0].continue_()
    p.wait_for_timeout(3000)
    p.wait_for_function("!document.querySelector('#oiprep').classList.contains('sh')", timeout=20000)
    assert p.get_attribute('#oiprep .lsx [data-v="long"]', "class") == "l"


@pytest.mark.render
@pytest.mark.journey
def test_on_a_phone_the_leverage_and_risk_sheets_draw_above_the_ticket_sheet(stack, browser):
    """Review of c66b352d, finding 3: the Leverage and Risk sheets opened from the ticket's sheet are the topmost
    element where they are drawn, and their Confirm works."""
    stack.hl.withdrawable = "1000.0"
    p = _trading(stack, browser, 400, DRAFT)
    _ready(p)
    p.click('.pbar [data-pb="long"]')
    p.wait_for_function(SHEET)
    p.wait_for_timeout(600)
    top = ("(() => { const c = document.querySelector('.cpop'); if (!c) return false; const r = c.getBoundingClientRect();"
           " const e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !!e && c.contains(e); })()")
    p.click('#oiprep [data-sheet="oilev"]')
    p.wait_for_selector(".cpop #oilv")
    assert p.evaluate(top), "the Leverage sheet on top"
    p.fill("#oilv", "5")
    p.click(".cpop .lvok", timeout=5000)
    p.wait_for_selector(".cpop", state="detached")
    _text_is(p, '#oiprep [data-row="lev"] .eb', "5× isolated", timeout=20000)
    _ready(p)
    p.click('#oiprep [data-sheet="oirisk"]')
    p.wait_for_selector(".cpop #oirk")
    assert p.evaluate(top), "the Risk sheet on top"
    p.click(".cpop .rkok", timeout=5000)
    p.wait_for_selector(".cpop", state="detached")
    assert p.evaluate(SHEET), "the ticket's sheet still open"


def _drawn(state):
    """A ticket's state drawn by the page's own server code (`asset_page.panel`), on the stack's network."""
    import os
    from unittest import mock
    from openinterests.app import asset_page
    with mock.patch.dict(os.environ, {"OI_NETWORK": "testnet"}):
        return asset_page.panel(state)


#: STATES WITH NO LIVE SIDE BUTTON (adversarial review of 97ce57ad, finding A): the Confirm step, a position's Reduce
#: under review — the bar's one button, named by what the block holds
NO_SIDE = {
    "confirm": ({"coin": "AVAX", "panel": "confirming", "plan_id": "p1",
                 "trade": {"direction": "long", "kind": "market", "stop": "10", "target": "12"}}, "Order"),
    "reduce": ({"coin": "AVAX", "panel": "filled", "plan_id": "p1", "trade": {"direction": "long"}, "signed": True,
                "held": {"held": {"entry": "10.5", "size": "4", "risk": "2", "liq": "5"},
                         "rows": [["P&L", "+$1.00", "", "pos", ""]],
                         "block": {"stop": "10", "target": "12", "mark": "10.5", "stop_sizes": ["4"], "sale": True,
                                   "leverage": 10}},
                "pending": {"kind": "reduce", "value": "0.5"}}, "Position"),
}


@pytest.mark.render
@pytest.mark.journey
@pytest.mark.parametrize("state", tuple(NO_SIDE))
def test_on_a_phone_a_ticket_with_no_side_to_choose_shows_one_button_that_sends_nothing(stack, browser, state):
    """Adversarial review of 97ce57ad, finding A: Long and Short only while the ticket's own side buttons are live — at
    the Confirm step, or a Reduce under review, one button, « Order » or « Position », that opens the sheet and sends
    nothing."""
    import json
    stack.hl.withdrawable = "1000.0"
    p = _trading(stack, browser, 400, DRAFT)
    _ready(p)
    html, word = NO_SIDE[state]
    panel = _drawn(html)

    def view(route):
        got = route.fetch()
        j = got.json()
        j["panel"] = panel
        route.fulfill(response=got, body=json.dumps(j))
    p.route("**/api/asset/view*", view)
    p.wait_for_selector("#oiprep.conf, #oiprep [data-go=move_confirm]", state="attached", timeout=20000)
    p.wait_for_function("(() => { const b = document.querySelectorAll('.pbar button');"
                        " return b.length === 1 && b[0].textContent === %s; })()" % json.dumps(word), timeout=20000)
    sent = _sends(stack, p)
    p.click(".pbar button")
    p.wait_for_function(SHEET)
    p.wait_for_timeout(1000)
    assert not sent and not stack.hl.sent, (sent, stack.hl.sent)
    p.keyboard.press("Escape")
    p.wait_for_function("!" + SHEET)
    assert p.locator(".pbar button").all_inner_texts() == [word]


@pytest.mark.render
@pytest.mark.journey
def test_on_a_phone_a_change_queued_after_a_side_corrected_keeps_that_side_not_the_idea_s(stack, browser):
    """Adversarial review of 97ce57ad, finding D: a blank ticket opened from a Short idea (`data-side`), Long tapped on
    the bar, then Limit before the desk answers — the queued change carries the side chosen, and the ticket ends Long."""
    stack.hl.withdrawable = "1000.0"
    p = _trading(stack, browser, 400, {"kind": "market", "direction": "short", "stop": "11", "target": "9"})
    _ready(p)
    p.wait_for_function("document.querySelector('#oiprep').classList.contains('sh')")
    p.evaluate("document.querySelector('#oiprep').dataset.side = 'short'")
    held = []
    p.route("**/api/asset/prepare", lambda r: held.append(r) if not held else r.continue_())
    p.click('.pbar [data-pb="long"]')
    p.wait_for_function(SHEET)
    for _ in range(50):
        if held:
            break
        p.wait_for_timeout(100)
    assert held, "the first change in flight"
    p.wait_for_timeout(500)
    p.click('#oiprep [data-set="kind"][data-v="limit"]')
    held[0].continue_()
    p.wait_for_selector('#oiprep [data-row="entry"]', timeout=20000)
    p.wait_for_timeout(2000)
    assert not p.evaluate("document.querySelector('#oiprep').classList.contains('sh')"), "the ticket ends Long"
    assert p.get_attribute('#oiprep .lsx [data-v="long"]', "class") == "l"
