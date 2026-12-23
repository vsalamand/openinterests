"""THE CHART HALF OF THE TICKET, FRAMING 106, LOT 6b, IN A BROWSER (`openinterests-reviews/106-asset-page`, Vincent,
2026-12-21: « j'adore, bravo. Je valide ! »; shots `ticket-review-1280`, `limit-1280`, `position-open-1280`,
`position-stop-1280`; BUILD-NOTES, build rule 6 and the rules of the axis), on the signed stack of
`tests/test_orders_enable_journey` (AVAX on Hyperliquid's double, mid $10.5):

- the order's lines tagged as TradingView's: each price on the axis, its word beside it at the same height
  (« Stop −$0.96 », « Target +$2.86 », « Liq. price »), the P&L the block's own figure;
- the Limit's entry handle dragged: the line, the box and the ticket's Price follow; Escape or a cancelled pointer puts
  it back; nothing sent to Hyperliquid during the drag;
- an open position's stop dragged: the proposal in the block — the Stop's P&L struck then new, RR struck then new,
  « Move stop » and « Keep $10.000 » —; Keep sends nothing; « Move stop » goes through « Move stop »'s served window and
  its Confirm, the one relay call.

Behaviour, and the captures of each state under `OI_SHOTS` (dark, 1280 and 400)."""
from __future__ import annotations

import json
import os
from decimal import Decimal as D

import pytest

from tests.test_asset_page import browser  # noqa: F401 — the fixture
from tests.test_drag_position_stop import (CHART, GRIP, LINE_Y, PRICE_AT, TAGGED, _candles, _drag, _field, _position,
                                           _shown, _y)
from tests.test_orders_enable_journey import GO, PLACE, _trading, stack  # noqa: F401 — the fixture
from tests.test_terminal_manage_journey import _free, _toast
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

#: THE SIGNED STACK'S TESTS NAME THEIR ACCOUNT AS PRODUCTION DOES (`real_account`); the Limit's scene is the desk's own
pytestmark = [pytest.mark.render, pytest.mark.journey]
STACK = pytest.mark.real_account

#: THE TAGS SHOWN: each word beside the axis, its top, and the axis tag laid at its height (the chart's own record)
TAGS = (f"(() => {{ const c = {CHART}, el = document.getElementById('oichart'), t = c.oiTagPrim;"
        " if (!t) return null; const r = el.getBoundingClientRect();"
        " return {words: [...el.querySelectorAll(':scope > .oitag')].filter(n => !n.hidden).map(n => {"
        "   const b = n.getBoundingClientRect(); return [n.textContent, b.top - r.top + b.height / 2, b.right - r.left]; }),"
        " axis: t.items.map(x => [x.key, x.text, x.at, x.price]),"
        " box: (() => { const b = el.querySelector(':scope > .oibox'); return b && !b.hidden ? b.textContent : null; })(),"
        " pane: c.paneSize().width}; })()")
#: EVERY REQUEST THAT COULD SEND, MOVE OR CANCEL AN ORDER: the page's own routes and the relay's
SENDS = ("/api/asset/place", "/api/asset/approve", "/api/asset/cancel", "/api/cancel", "/api/confirm",
         "/api/orders/prepare")


def _shot(p, name):
    if os.environ.get("OI_SHOTS"):
        p.screenshot(path=os.path.join(os.environ["OI_SHOTS"], name))


def _spy(p):
    """Every request to a sending route from now on, let through."""
    sent = []
    p.on("request", lambda r: sent.append(r.url) if any(s in r.url for s in SENDS) else None)
    return sent


def _tags(p):
    p.wait_for_function(f"(() => {{ const t = {TAGS}; return t && t.axis.length > 0; }})()", timeout=20000)
    p.wait_for_timeout(300)
    return p.evaluate(TAGS)


def _word(t, start):
    xs = [w for w in t["words"] if w[0].startswith(start)]
    assert len(xs) == 1, t
    return xs[0]


def _block_hat(p, row):
    return p.inner_text(f'#oiprep [data-row="{row}"] .hat')


@pytest.mark.parametrize("width", (1280, 400))
@STACK
def test_a_position_s_lines_say_their_p_and_l_beside_the_axis(stack, browser, width):
    """`position-open-1280`: the position's stop and Target tagged with the block's own P&L, the Liq. price tagged, the
    entry's price on the axis without a word, the box labelled with the side and size held; each word at the height of
    its axis tag, right against the axis."""
    p = _position(stack, browser, width)
    t = _tags(p)
    stop, target = _word(t, "Stop "), _word(t, "Target ")
    assert stop[0] == "Stop " + _block_hat(p, "stop") and target[0] == "Target " + _block_hat(p, "target"), t
    size = D(p.get_attribute("#oiprep", "data-size"))
    assert t["box"] == f"Long {size.normalize():f}", t
    by = {x[0]: x for x in t["axis"]}
    assert {"Entry", "Stop", "Target"} <= set(by), t
    #: RULE 4: THE WORD AT THE HEIGHT OF ITS AXIS TAG, against the axis (4 px)
    for w, k in ((stop, "Stop"), (target, "Target")):
        assert abs(w[1] - by[k][2]) <= 1, (w, by[k])
        assert abs(w[2] - (t["pane"] - 4)) <= 1, (w, t["pane"])
    _shot(p, f"position-open-{width}.png")


# --- the Limit's entry handle (`limit-1280`) ---------------------------------------------------------------------------

def _plan(tmp_path, browser, width):
    from tests.test_asset_page import scene
    from tests.test_drag_plan_lines import _open
    _, p = _open(scene(tmp_path), tmp_path, browser, width)
    return p


def _posts(p):
    """Every POST the page sends from now on (a ticket's change included), let through."""
    sent = []
    p.on("request", lambda r: sent.append(r.url) if r.method == "POST" and r.url.startswith("http://127.0.0.1") else None)
    return sent


@pytest.mark.parametrize("width,how", ((1280, "escape"), (400, "cancel")))
def test_the_limit_s_entry_handle_dragged_follows_and_escape_or_a_cancel_puts_it_back(tmp_path, sdk_types, browser, width,
                                                                                     how):
    """Build rule 6: the Limit's entry taken by its handle (a square at the box's left edge) — the line and the ticket's
    Price follow while it moves —; Escape (a keyboard) or a cancelled pointer (a finger) before the release puts the line
    and the ticket's Price back; nothing posted, nothing sent."""
    p = _plan(tmp_path, browser, width)
    t = _tags(p)
    assert [x for x in t["axis"] if x[0] == "Entry"], t
    entry0 = p.inner_text('#oiprep [data-menu="entry"]')
    sent = _posts(p)
    x, y = p.evaluate("""() => { const g = document.querySelector('#oichart .oigrip[data-k="Entry"]');
      if (!g || g.hidden) return [null, null]; const b = g.getBoundingClientRect();
      return [b.left + b.width / 2, b.top + b.height / 2]; }""")
    assert x is not None
    cdp = p.context.new_cdp_session(p) if how == "cancel" else None
    if cdp:
        cdp.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 1})
        cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
        for i in range(1, 7):
            cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x, "y": y - 7 * i}]})
    else:
        p.mouse.move(x, y)
        p.mouse.down()
        for i in range(1, 7):
            p.mouse.move(x, y - 7 * i)
    p.wait_for_timeout(200)
    assert p.evaluate(f"{CHART}.oiHeld.Entry.options().price") > 10.2
    assert p.inner_text('#oiprep [data-menu="entry"]') != entry0
    _shot(p, f"limit-handle-dragged-{width}.png")
    if cdp:
        cdp.send("Input.dispatchTouchEvent", {"type": "touchCancel", "touchPoints": []})
    else:
        p.keyboard.press("Escape")
        p.mouse.up()
    p.wait_for_function(f"{CHART}.oiHeld.Entry.options().price === 10.2", timeout=3000)
    assert p.inner_text('#oiprep [data-menu="entry"]') == entry0
    p.wait_for_timeout(500)
    assert sent == [], sent
    _shot(p, f"limit-{width}.png")


# --- an open position's stop dragged (`position-stop-1280`) -------------------------------------------------------------

BLOCK = ("(() => { const P = document.getElementById('oiprep'), r = P.querySelector('[data-row=\"stop\"]'),"
         " rr = [...P.querySelectorAll('.hr')].filter(x => x.querySelector('span')"
         " && x.querySelector('span').textContent === 'RR')[0],"
         " mv = P.querySelector('[data-oi-move]'), kp = P.querySelector('[data-oi-keep]'),"
         " acts = [...P.querySelectorAll(':scope > .acts')].filter(x => !x.hidden).length;"
         " return {struck: [...r.querySelectorAll('s .hat')].map(x => x.textContent),"
         " hats: [...r.querySelectorAll(':scope > b > .hat')].map(x => x.textContent),"
         " price: r.querySelector('[data-menu=\"stop\"]').firstChild.nodeValue,"
         " rr: rr ? [rr.querySelector('b s') ? rr.querySelector('b s').textContent : null,"
         "  rr.querySelector('b').lastChild.textContent] : null,"
         " move: mv && mv.offsetParent ? mv.textContent : null, keep: kp && kp.offsetParent ? kp.textContent : null,"
         " acts}; })()")


def _offered(stack, browser, width):
    """The position's stop dragged to $10.40 and released: the proposal in the block."""
    p = _position(stack, browser, width)
    before = {"hat": _block_hat(p, "stop"), "price": p.inner_text('#oiprep [data-menu="stop"]').strip()}
    sent = _spy(p)
    want = _drag(p, to=_y(p, 10.4), touch=width < 900)
    p.wait_for_selector("#oiprep [data-oi-move]", state="visible", timeout=5000)
    p.wait_for_timeout(500)                                     # a phone: the sheet opened takes no press for 400 ms
    from playwright.sync_api import Error as PlaywrightError
    try:
        p.wait_for_function(SETTLED, arg="#oiprep [data-oi-move]", polling=100, timeout=8000)
    except PlaywrightError:                     # never held 600 ms: `_press_point` finds it again at its press
        print("SETTLE-MISS", p.evaluate("window.__oiSettleN"))
    return p, want, before, sent


#: THE BLOCK REDRAWN UNDER THE TEST (full proof 51138573624, 400: « Move stop » found, then detached before its scroll):
#: the proposal's button the same element for 600 ms — the block's redraws after the release over (its place is not
#: watched: under a saturated CPU the phone's sheet settles slower than any fixed wait, `_press_point` reads it at press)
SETTLED = """sel => {
  const e = document.querySelector(sel);
  if (!e || window.__oiSettleE !== e) { window.__oiSettleN = (window.__oiSettleN || 0) + 1; window.__oiSettleE = e; window.__oiSettleT = performance.now(); return false; }
  return performance.now() - window.__oiSettleT > 600;
}"""


def _press_point(p, sel):
    """The centre of `sel` scrolled into view, found again if the block was redrawn between the find and the scroll."""
    from playwright.sync_api import Error as PlaywrightError
    for _ in range(10):
        try:
            loc = p.locator(sel)
            loc.scroll_into_view_if_needed(timeout=2000)
            box = loc.bounding_box(timeout=2000)
            if box:
                return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        except PlaywrightError:
            pass
        p.wait_for_timeout(200)
    raise AssertionError(f"{sel} never held still in the page")


@pytest.mark.parametrize("width", (1280, 400))
@STACK
def test_a_position_s_stop_dragged_is_proposed_in_the_block_and_keep_sends_nothing(stack, browser, width):
    """`position-stop-1280`: released, nothing sent and no window; the block says the Stop's P&L from the entry struck
    then new (the chart's tag says the new one), its price the one dragged, RR struck then new, « Move stop » and « Keep
    $10.000 » in Reduce's and Close position's place; the stop in force dotted. « Keep »: the proposal gone, the block as
    it was, nothing sent."""
    p, want, before, sent = _offered(stack, browser, width)
    b = p.evaluate(BLOCK)
    qty, at = D(p.get_attribute("#oiprep", "data-size")).copy_abs(), D(p.get_attribute("#oiprep", "data-entry"))
    new = (qty * (D(str(want)) - at)).quantize(D("0.01"))
    new = ("−$" if new < 0 else "+$") + f"{abs(new):,.2f}"
    assert b["struck"] == [before["hat"]] and b["hats"] == [new], (b, new)
    assert b["price"] == "$" + _field(want) and b["move"] == "Move stop" and b["keep"] == "Keep " + before["price"], b
    assert b["rr"][0] is not None and b["rr"][0] != b["rr"][1] and b["acts"] == 0, b
    assert p.query_selector(".pm") is None
    t = _tags(p)
    assert _word(t, "Stop ")[0] == "Stop " + new, t
    assert p.evaluate(f"{CHART}.oiHeld.Stop.options().lineStyle") == 1        # the stop in force dotted
    _shot(p, f"position-stop-{width}.png")
    p.click("#oiprep [data-oi-keep]")
    p.wait_for_function("!window.oiProposal", timeout=3000)
    b = p.evaluate(BLOCK)
    assert b["move"] is None and b["struck"] == [] and b["hats"] == [before["hat"]] and b["acts"] == 1, b
    assert p.evaluate(f"{CHART}.oiHeld.Stop.options().lineStyle") != 1
    p.wait_for_timeout(500)
    assert sent == [] and stack.hl.sent == []


@pytest.mark.parametrize("width", (1280, 400))
@STACK
def test_move_stop_goes_through_the_move_stop_window_and_its_confirm_once(stack, browser, width):
    """« Move stop » pressed twice (a double click): the « Move stop » window open on the price proposed — the second
    press never lands on its Confirm (lesson of lot 6) —, nothing sent; Confirm: one relay call `move_stop` at that
    price, Hyperliquid's one modify."""
    from tests.test_drag_position_stop import _prepares
    p, want, _, _ = _offered(stack, browser, width)
    sent = _prepares(p)
    x, y = _press_point(p, "#oiprep [data-oi-move]")
    p.mouse.click(x, y, click_count=2, delay=40)
    p.wait_for_selector(".pm .pin", state="visible", timeout=5000)
    assert p.input_value(".pm .pin") == _field(want) and p.inner_text(".pm h3").startswith("Stop")
    p.wait_for_timeout(700)
    assert sent == [] and stack.hl.sent == []
    _shot(p, f"position-stop-window-{width}.png")
    p.click(".pm .pmt .pgo")
    _toast(p, "Stop updated")
    _free(p)
    assert len(sent) == 1 and sent[0]["gesture"] == "move_stop" and sent[0]["coin"] == "AVAX", sent
    (move,) = [x["action"] for x in stack.hl.sent]
    assert move["type"] == "batchModify" and D(move["modifies"][0]["order"]["t"]["trigger"]["triggerPx"]) == D(str(want))


@STACK
def test_escape_takes_the_stop_proposed_away_as_keep(stack, browser):
    p, _, before, sent = _offered(stack, browser, 1280)
    p.keyboard.press("Escape")
    p.wait_for_function("!document.querySelector('#oiprep [data-oi-move]')", timeout=3000)
    assert p.evaluate(BLOCK)["hats"] == [before["hat"]] and not p.evaluate("window.oiProposal")
    p.wait_for_timeout(300)
    assert sent == [] and stack.hl.sent == []


@STACK
def test_a_drawing_s_bar_pressed_over_the_stop_never_moves_it(stack, browser):
    """Review of framing 106, lots 4 and 5: the selected drawing's bar standing over a position's stop, a press on it that
    slips took the stop's line behind it and proposed a new stop."""
    p = _position(stack, browser, 1280)
    _tags(p)
    y = _y(p, p.evaluate(f"{CHART}.oiHeld.Stop.options().price"))
    x0, x1 = p.evaluate(f"(() => {{ const r = {CHART}.chartElement().getBoundingClientRect(), w = {CHART}.paneSize().width;"
                        " return [r.left + w * .3, r.left + w * .5]; })()")
    p.click('#oidb [data-dt="lines"]')
    p.wait_for_function("window.oiDt && oiDrState().tool === 'trend'")
    p.mouse.move(x0, y + 34)
    p.mouse.down()
    p.mouse.move(x1, y + 34, steps=4)
    p.mouse.up()
    b = p.locator('.dfl [data-df="w"]').bounding_box()
    assert b["y"] < y < b["y"] + b["height"], (b, y)
    p.mouse.move(b["x"] + 14, y)
    p.mouse.down()
    p.mouse.move(b["x"] + 14, y - 9, steps=3)
    assert not p.evaluate("window.oiProposal")
    p.mouse.up()
    p.wait_for_timeout(300)
    assert not p.evaluate("window.oiProposal") and p.query_selector("#oiprep [data-oi-move]") is None


@STACK
def test_escape_closes_the_chart_s_settings_alone_the_stop_proposed_stays(stack, browser):
    p, _, _, sent = _offered(stack, browser, 1280)
    p.click(".tvb [data-cset]")
    p.wait_for_selector(".cset")
    p.keyboard.press("Escape")
    p.wait_for_selector(".cset", state="detached")
    assert p.evaluate("!!window.oiProposal") and p.query_selector("#oiprep [data-oi-move]")
    p.keyboard.press("Escape")
    p.wait_for_function("!document.querySelector('#oiprep [data-oi-move]')", timeout=3000)
    assert sent == [] and stack.hl.sent == []


# --- review of #1837 (Opus and Fable, head 37361446) ----------------------------------------------------------------------

#: THE ORDER NETWORK'S MARK AS THE PAGE'S STREAM HANDS IT OVER (`ui.LIVE_JS`, « oi-mid »): the price the relay judges a
#: stop by (`orders/moves.stop_refusal`, `mark`)
MID = ("px => { const P = document.getElementById('oiprep'); document.dispatchEvent(new CustomEvent('oi-mid',"
       " {detail: {net: P.dataset.net, mids: {[P.dataset.coin]: px}}})); }")
#: « MOVE STOP » HELD, AND WHY
HELD = ("(() => { const m = document.querySelector('#oiprep [data-oi-move]'), w = document.querySelector("
        "'#oiprep .oiofr .why'); return m ? [m.disabled, w ? w.textContent : null] : null; })()")
SHEET = "document.documentElement.classList.contains('oisheet')"


@STACK
def test_a_stop_past_the_mark_is_judged_again_as_the_mark_moves_and_opens_no_window_by_any_path(stack, browser):
    """Review of #1837, findings 1 and 2: « Wrong side of the price » judged against the order network's mark — the
    relay's price —, again at each mark the stream brings while the proposal is shown; held, neither « Move stop » nor
    the stop's price button opens the window; the mark back under it, « Move stop » given back."""
    p, want, _, sent = _offered(stack, browser, 1280)
    assert want == 10.4 and p.evaluate(HELD) == [False, None]
    p.evaluate(MID, "10.3")
    p.wait_for_function(f"(() => {{ const h = {HELD}; return h && h[0]; }})()", timeout=2000)
    assert p.evaluate(HELD) == [True, "Wrong side of the price"]
    p.click('#oiprep [data-row="stop"] [data-menu="stop"]')
    p.wait_for_timeout(700)
    assert p.query_selector(".pm") is None and p.evaluate("window.oiProposal")
    p.evaluate(MID, "10.5")
    p.wait_for_function(f"(() => {{ const h = {HELD}; return h && !h[0]; }})()", timeout=2000)
    assert p.evaluate(HELD) == [False, None]
    assert sent == [] and stack.hl.sent == []


@STACK
def test_a_short_s_stop_is_judged_against_the_mark_not_the_last_candle(stack, browser):
    """Review of #1837, finding 2, a short: its stop (11) dragged down to $10.40 — over the mark $10.30, under the last
    candle's close ($10.495): « Move stop » offered; the mark up to $10.45, held: « Wrong side of the price »."""
    from tests.test_drag_position_stop import _candles as candles
    from tests.test_orders_enable_journey import _head
    candles(stack)
    p = _trading(stack, browser, 1280, {"direction": "short", "kind": "market", "stop": "11", "target": "9"})
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    p.click(GO)
    _head(p, "Short", timeout=45000)
    stack.hl.sent.clear()
    with stack.desk.trading._lock:
        stack.desk.trading._given.clear()
    p = _shown(p)
    p.evaluate("document.querySelectorAll('.oitoast').forEach(t => t.remove())")
    assert p.get_attribute("#oiprep", "data-dir") == "short"
    sent = _spy(p)
    p.evaluate(MID, "10.3")
    want = _drag(p, to=_y(p, 10.4))
    p.wait_for_selector("#oiprep [data-oi-move]", state="visible", timeout=5000)
    assert want == 10.4 and p.evaluate(HELD) == [False, None]
    p.evaluate(MID, "10.45")
    p.wait_for_function(f"(() => {{ const h = {HELD}; return h && h[0]; }})()", timeout=2000)
    assert p.evaluate(HELD) == [True, "Wrong side of the price"]
    assert sent == [] and stack.hl.sent == []


@STACK
def test_on_a_phone_the_sheet_closed_by_any_way_takes_the_proposal_away(stack, browser):
    """Review of #1837, findings 3 and 4, at 400: the block's sheet a dragged stop opened, closed by « Keep », by its
    scrim, its handle, Escape, the system's back, or once « Move stop »'s window is closed: the sheet shut, the proposal
    gone — the stop in force tagged again on the chart —, nothing sent."""
    p = _position(stack, browser, 400)
    sent = _spy(p)

    def offer():
        p.evaluate("document.getElementById('oichart').scrollIntoView({block: 'center'})")
        p.wait_for_function(f"{GRIP} !== null", timeout=3000)
        _drag(p, to=_y(p, 10.4), touch=True)
        p.wait_for_selector("#oiprep [data-oi-move]", state="visible", timeout=5000)
        assert p.evaluate(SHEET)
        p.wait_for_timeout(500)                                 # the sheet opened takes no press for 400 ms

    for way in ("keep", "scrim", "handle", "escape", "back", "window"):
        offer()
        if way == "keep":
            p.click("#oiprep [data-oi-keep]")
        elif way == "scrim":
            p.click(".pscrim", position={"x": 200, "y": 20})
        elif way == "handle":
            p.click(".phandle")
        elif way == "escape":
            p.keyboard.press("Escape")
        elif way == "back":
            p.evaluate("history.back()")
        else:
            p.click("#oiprep [data-oi-move]")
            p.wait_for_selector(".pm .pin", state="visible", timeout=5000)
            assert p.evaluate(SHEET)                            # the window over the sheet, as served
            p.wait_for_timeout(650)
            p.click(".pm .pno")
        gone = (f"(() => {{ const t = {TAGGED}; return !{SHEET} && !window.oiProposal"
                " && !document.querySelector('#oiprep [data-oi-move]') && t.indexOf('Proposed') < 0"
                " && t.indexOf('Stop') >= 0; })()")
        for _ in range(30):
            if p.evaluate(gone):
                break
            p.wait_for_timeout(100)
        assert p.evaluate(gone), (way, p.evaluate(SHEET), p.evaluate("!!window.oiProposal"), p.evaluate(TAGGED))
        p.wait_for_timeout(800)                                 # Keep's and Move stop's own 600 ms
    assert sent == [] and stack.hl.sent == []


@STACK
def test_keep_double_pressed_never_lands_on_close_position(stack, browser):
    """Review of #1837, finding 5: « Keep » pressed twice (a double click): the block back, the second press on nothing
    — never « Close position »'s review under it —, nothing sent."""
    p, _, before, sent = _offered(stack, browser, 1280)
    x, y = _press_point(p, "#oiprep [data-oi-keep]")
    p.mouse.click(x, y, click_count=2, delay=40)
    p.wait_for_function("!window.oiProposal", timeout=3000)
    p.wait_for_timeout(700)
    assert p.query_selector(".wz") is None and p.query_selector(".pm") is None
    assert p.evaluate(BLOCK)["hats"] == [before["hat"]]
    assert sent == [] and stack.hl.sent == []


#: A WIDE FONT (full proof 51132800345: on the runner's Linux fonts the Stop row's price stood 16.5 px out of the block):
#: Verdana on a Mac, DejaVu Sans on Linux — the row holds on any font the page falls back to, not on the Mac's alone
WIDE = 'Verdana, "DejaVu Sans", sans-serif'


@pytest.mark.parametrize("width,font", ((1280, None), (400, None), (1280, WIDE), (400, WIDE)))
@STACK
def test_the_stop_row_s_figures_each_hold_on_one_line(stack, browser, width, font):
    """Review of #1837, finding 7 (`position-stop-1280`): the P&L struck and the new one beside the stop's price, each on
    one line — never « − » alone over « $0.96 » —: the lines its text's own boxes stand on, one for each."""
    p, _, _, _ = _offered(stack, browser, width)
    if font:
        p.evaluate("f => document.documentElement.style.setProperty('--oi-font', f)", font)
        p.wait_for_timeout(300)
    h = p.evaluate("""() => [...document.querySelectorAll('#oiprep [data-row="stop"] .hat')].map(x => {
      const r = document.createRange(); r.selectNodeContents(x);
      return [x.textContent, new Set([...r.getClientRects()].map(b => Math.round(b.top))).size]; })""")
    assert len(h) == 2 and all(n == 1 for _, n in h), h
    #: « STOP » NEVER AGAINST THE P&L STRUCK (the recapture at 1280): 8 px between them at least
    gap = p.evaluate("""() => { const r = document.querySelector('#oiprep [data-row="stop"]');
      return r.querySelector('s .hat').getBoundingClientRect().left - r.querySelector('span').getBoundingClientRect().right; }""")
    assert gap >= 8, gap
    #: AND THE STOP'S PRICE INSIDE THE BLOCK, as the Target's
    out = p.evaluate("""() => { const P = document.getElementById('oiprep'), f = s => P.querySelector(s).getBoundingClientRect();
      return [f('[data-row="stop"] [data-menu="stop"]').right, f('[data-row="target"] [data-menu="target"]').right]; }""")
    assert out[0] <= out[1] + 0.5, out
    _shot(p, f"position-stop-{width}{'-wide' if font else ''}.png")

