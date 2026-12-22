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
from tests.test_drag_position_stop import (CHART, LINE_Y, PRICE_AT, _candles, _drag, _field, _position, _shown, _y)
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
    return p, want, before, sent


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
    mv = p.locator("#oiprep [data-oi-move]")
    mv.scroll_into_view_if_needed()
    box = mv.bounding_box()
    p.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, click_count=2, delay=40)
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

