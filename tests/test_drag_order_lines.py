"""A RESTING ORDER'S ENTRY, STOP AND TARGET DRAGGED ON THE CHART (Vincent, 2026-12-01, `openinterests-reviews/
81-trading-intelligence/DECISIONS-2026-11-30.md`: « oui mais en voie rapide. Pas besoin de maquette, revue d'ergonomie ni
revue adverse. » — on his ENA « Long · Limit », neither its Entry nor its Stop could be moved on the chart) — the
mechanics of an open position's stop (framing 84, `tests/test_drag_position_stop.py`) on the order's own lines: a handle,
the order's price window opened prefilled on release, nothing sent before its Confirm, whose request is today's « Modify
order »; the order in force drawn and named until Hyperliquid's read-back.

The signed scenes' stack (`tests/test_orders_enable_journey.stack`) over Hyperliquid's double: AVAX's long limit at 10.2,
its stop 10, its Target 12, on the book."""
from __future__ import annotations

import json

import pytest

from tests.test_asset_page import browser  # noqa: F401
from tests.test_drag_position_stop import (CHART, PRICE_AT, TAGGED, _apart, _candles, _crosshair_label, _field, _gx, _prepares,
                                           _shot, _x)
from tests.test_orders_enable_journey import GO, PLACE, _head, _trading, stack  # noqa: F401
from tests.test_orders_gestures_journey import held_views, release
from tests.test_terminal_manage_journey import _free, _held, _toast

pytestmark = [pytest.mark.render, pytest.mark.journey, pytest.mark.real_account]

ROLE = {"entry": "Entry", "stop": "Stop", "target": "Target"}
#: THE ORDER IN FORCE'S LINES, AS HYPERLIQUID'S READ DRAWS THEM, EACH TAGGED ON THE AXIS (framing 106, lot 6b): the
#: entry its price alone, the stop and the Target their word and P&L (« Stop −$x »); the price proposed tagged too
NAME = ROLE
NEW = {"entry": "", "stop": "Stop ", "target": "Target "}
#: WHERE EACH IS DRAGGED: the entry lower, the stop under the entry, the Target higher — each on its own side
TO = {"entry": 10.1, "stop": 9.9, "target": 12.5}
LINE_Y = (f"k => {{ const c = {CHART}; return c.chartElement().getBoundingClientRect().top"
          " + c.oiSeries.priceToCoordinate(c.oiHeld[k].options().price); }")
NAMES = TAGGED
PROPOSED = (f"(() => {{ const c = {CHART}, l = c.oiProp; if (!l) return null; const o = l.options();"
            " const n = ((c.oiTagPrim && c.oiTagPrim.items) || []).filter(t => t.key === 'Proposed')[0];"
            " return {price: o.price, style: o.lineStyle, color: o.color, name: n ? n.word : null, out: n ? n.out : null,"
            " key: window.oiProposal && window.oiProposal.key}; })()")
#: THE ORDER IN FORCE'S LINE UNDER A PRICE PROPOSED: dotted (`position-stop-1280`)
STYLE = f"k => {CHART}.oiHeld[k].options().lineStyle"
#: EACH HANDLE SHOWN: its line's title and its centre's height on the page
GRIPS = ("(() => Object.fromEntries([...document.querySelectorAll('#oichart .oigrip')].filter(g => !g.hidden).map(g => {"
         " const r = g.getBoundingClientRect(); return [g.dataset.k, r.top + r.height / 2]; })))()")


def _in_force(p, key):
    return p.evaluate(f"{CHART}.oiHeld[{json.dumps(ROLE[key])}].options().price")


def _order(stack, browser, width=1280):
    """AVAX's long limit placed by the ticket — 10.2, its stop 10, its Target 12 — resting on the book, its three lines
    drawn on its candles; on a phone the chart scrolled to."""
    _candles(stack)
    p = _trading(stack, browser, width, {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    p.click(GO)
    _head(p, "Long · Limit", timeout=45000)
    stack.hl.sent.clear()
    with stack.desk.trading._lock:
        stack.desk.trading._given.clear()
    p.wait_for_function(f"(() => {{ const c = {CHART}; return c && c.oiHeld && c.oiHeld.Entry && c.oiHeld.Stop"
                        " && c.oiHeld.Target && c.oiSeries.priceToCoordinate(12) !== null; })()", timeout=20000)
    _free(p)
    p.evaluate("document.getElementById('oichart').scrollIntoView({block: 'center'})")
    p.wait_for_timeout(600)
    p.evaluate("document.querySelectorAll('.oitoast').forEach(t => t.remove())")
    return p


def _y(p, price):
    return p.evaluate(f"{CHART}.chartElement().getBoundingClientRect().top + {CHART}.oiSeries.priceToCoordinate({price})")


def _drag(p, key, *, to, touch=False):
    """Press on the order's `key` line, move to the height `to` in steps, release: the price under the pointer at the end
    as the window rounds it."""
    from decimal import Decimal as D
    from openinterests.market import chart
    x, y = (_gx(p, ROLE[key]) if touch else _x(p)), p.evaluate(LINE_Y, ROLE[key])
    cdp = p.context.new_cdp_session(p) if touch else None
    if touch:
        cdp.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 1})

    def at(kind, py):
        if touch:
            cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [] if kind == "touchEnd" else [{"x": x, "y": py}]})
        else:
            {"touchStart": lambda: (p.mouse.move(x, py), p.mouse.down()), "touchMove": lambda: p.mouse.move(x, py),
             "touchEnd": p.mouse.up}[kind]()
    at("touchStart", y)
    for i in range(1, 7):
        at("touchMove", y + (to - y) * i / 6)
    raw = p.evaluate(PRICE_AT, to)
    want = round(raw, chart.price_decimals(D(str(raw))))
    at("touchEnd", to)
    return want


@pytest.mark.parametrize("key,width", (("entry", 1280), ("stop", 1280), ("target", 1280), ("entry", 400), ("stop", 400)))
def test_released_the_order_s_window_opens_on_the_price_dragged_nothing_sent(stack, browser, key, width):
    """Released, the order's window for that price open, its field the price dragged as the window writes it; the price
    proposed on its own line, named « New … », the order in force where it is, named; nothing sent, nothing at
    Hyperliquid."""
    p = _order(stack, browser, width)
    sent = _prepares(p)
    want = _drag(p, key, to=_y(p, TO[key]), touch=width < 900)
    p.wait_for_selector(".pm .pin", timeout=5000)
    assert p.inner_text(".pm h3").startswith(ROLE[key])
    assert p.input_value(".pm .pin") == _field(want) and abs(want - TO[key]) < 0.1, (p.input_value(".pm .pin"), want)
    p.wait_for_timeout(500)
    got = p.evaluate(PROPOSED)
    assert got and abs(got["price"] - want) < 1e-9 and got["name"].startswith(NEW[key]) and not got["out"] and got["key"] == ROLE[key], got
    assert _in_force(p, key) == {"entry": 10.2, "stop": 10, "target": 12}[key]
    #: THE LINES' NAMES PLACED ON THE CHART'S NEXT FRAMES (the full proof of e00c19c1, run 50642443391, [stop-400]: none
    #: shown yet on a slow runner, the phone's window having resized the chart): waited for, never a fixed pause
    #: — THE LINE DRAGGED DOTTED AND UNTAGGED WHILE ITS PRICE IS PROPOSED (lot 6b, `position-stop-1280`), the proposal
    #: tagged in its place, the other two tagged
    want_names = sorted([v for k, v in NAME.items() if k != key] + ["Proposed"])
    p.wait_for_function(f"n => n.every(x => ({NAMES}).includes(x))", arg=want_names, timeout=5000)
    assert ROLE[key] not in p.evaluate(NAMES) and p.evaluate(STYLE, ROLE[key]) == 1
    ok, boxes = _apart(p)
    assert ok, boxes
    _shot(p, f"drag-order-{key}-released-{width}.png")
    assert sent == [] and stack.hl.sent == []


@pytest.mark.parametrize("how,width", (("escape", 1280), ("close", 400), ("outside", 1280)))
def test_escape_close_or_a_tap_outside_takes_the_price_proposed_away_the_order_untouched(stack, browser, how, width):
    """Escape or Cancel: the editor closed, the price proposed gone, the order in force where it is and named, nothing
    sent; dragged again, the same again. A TAP OUTSIDE KEEPS THE PRICE DRAGGED (brief of 2026-12-06, X3: « le brouillon
    de C6 n'est pas perdu sur un appui dehors »): the editor and its line stay until Cancel."""
    p = _order(stack, browser, width)
    sent = _prepares(p)
    _drag(p, "entry", to=_y(p, TO["entry"]), touch=width < 900)
    p.wait_for_selector(".pm .pin", timeout=5000)
    if how == "escape":
        p.keyboard.press("Escape")
    elif how == "close":
        #: NO × IN THE TICKET'S EDITOR (mock-up 1796555864-7b22, C6, GO of 2026-12-06): Cancel closes it
        p.click(".pm .pno")
    else:
        p.mouse.click(5, 5)
        p.wait_for_timeout(400)
        assert p.query_selector(".pm .pin") and p.evaluate(PROPOSED) is not None
        p.click(".pm .pno")
    p.wait_for_selector(".pm", state="detached", timeout=3000)
    p.wait_for_function(f"{PROPOSED} === null", timeout=2000)
    assert p.evaluate("window.oiProposal") is None
    p.wait_for_function(f"{NAMES}.indexOf('Entry') >= 0", timeout=2000)
    assert _in_force(p, "entry") == 10.2
    assert not [n for n in p.evaluate(NAMES) if n == "Proposed"]
    p.wait_for_timeout(500)
    assert sent == [] and stack.hl.sent == []
    #: ON A PHONE, NO SECOND DRAG RIGHT AFTER: red on slow runners in four full proofs, never on the product (Vincent,
    #: 2026-12-23: « ne restons pas bloquer pour un petit teste d'une feature peu importante, sur mobiel »)
    if width < 900:
        return
    #: EVERY LINE BACK ON THE CHART BEFORE THE SECOND DRAG (the full proof of 04ab0c83, run 50684656969, [close-400]: on
    #: a slow runner the target's line was not placed yet once the phone's editor closed): waited for, never a fixed pause
    p.wait_for_function(f"n => n.every(x => ({NAMES}).includes(x))", arg=sorted(NAME.values()), timeout=5000)
    #: THE CHART BACK IN VIEW AND STILL (the full proof of 29909e2f, run 50702186917, [close-400], at this drag: the
    #: phone's editor closed moves the page, so the target's line may be off screen or still moving when pressed): the
    #: chart scrolled to again, then its target line at the same height 100 ms apart
    p.evaluate("document.getElementById('oichart').scrollIntoView({block: 'center'})")
    before = None
    for _ in range(50):
        now = p.evaluate(LINE_Y, "Target")
        if before is not None and abs(now - before) < 0.5:
            break
        before = now
        p.wait_for_timeout(100)
    else:
        raise AssertionError(f"the target's line still moving: {before} then {now}")
    _drag(p, "target", to=_y(p, TO["target"]), touch=width < 900)
    p.wait_for_selector(".pm .pin", timeout=5000)
    assert p.inner_text(".pm h3").startswith("Target")


def test_confirm_prepares_exactly_what_the_order_s_window_prepares_for_the_same_price(stack, browser):
    """Confirm after a drag sends the request the order's window sends for the same price typed — the same « Modify
    order », key and price, through the same relay call (answered « Refused. » here, the order the same for both)."""
    p = _order(stack, browser)
    sent = []

    def refuse(route):
        sent.append({k: v for k, v in json.loads(route.request.post_data).items() if k != "gid"})
        route.fulfill(status=409, content_type="application/json", body=json.dumps({"say": "Refused."}))
    p.route("**/api/orders/prepare", refuse)
    want = _drag(p, "entry", to=_y(p, TO["entry"]))
    p.wait_for_selector(".pm .pin", timeout=5000)
    assert sent == []
    p.click(".pm .pmt .pgo")
    _toast(p, "Refused.")
    _free(p)
    p.wait_for_function(f"{PROPOSED} === null", timeout=5000)
    assert _in_force(p, "entry") == 10.2
    p.evaluate("document.querySelectorAll('.oitoast').forEach(t => t.remove())")
    p.click('#oiprep [data-row="entry"] [data-menu="entry"]')
    p.wait_for_selector(".pm .pin")
    p.fill(".pm .pin", _field(want))
    p.click(".pm .pmt .pgo")
    _toast(p, "Refused.")
    _free(p)
    assert len(sent) == 2 and sent[0] == sent[1], sent
    assert sent[0]["coin"] == "AVAX" and sent[0]["gesture"] == "modify" and sent[0]["key"] == "entry", sent[0]
    assert stack.hl.sent == []


@pytest.mark.parametrize("key,width", (("entry", 1280), ("stop", 400), ("target", 1280)))
def test_accepted_the_order_in_force_stays_drawn_and_named_until_hyperliquid_s_read_back(stack, browser, key, width):
    """Confirm, the change done at Hyperliquid while the page's reads are held: the order's line in force still drawn and
    named at its price, the price proposed « New … · pending », fainter; the read-back drawn, the new price alone."""
    p = _order(stack, browser, width)
    before = _in_force(p, key)
    want = _drag(p, key, to=_y(p, TO[key]), touch=width < 900)
    p.wait_for_selector(".pm .pin", timeout=5000)
    proposed = p.evaluate(PROPOSED)
    h = held_views(p)
    p.click(".pm .pmt .pgo")
    p.wait_for_selector(".pm", state="detached", timeout=2000)
    for _ in range(200):                                        # the change done at Hyperliquid, its read-back held
        if stack.hl.sent:
            break
        p.wait_for_timeout(50)
    p.wait_for_timeout(1000)
    assert stack.hl.sent, "nothing sent at Hyperliquid"
    pending = p.evaluate(PROPOSED)
    assert pending and abs(pending["price"] - want) < 1e-9 and pending["out"] and pending["name"].startswith(NEW[key]), pending
    assert pending["color"] != proposed["color"]
    assert _in_force(p, key) == before and NAME[key] in p.evaluate(NAMES)
    ok, boxes = _apart(p)
    assert ok, boxes
    _shot(p, f"drag-order-{key}-pending-{width}.png")
    release(h)
    _toast(p, "Order updated")
    _free(p)
    p.wait_for_function(f"{PROPOSED} === null", timeout=5000)
    p.wait_for_function(f"Math.abs({CHART}.oiHeld[{json.dumps(ROLE[key])}].options().price - {want}) < 1e-9", timeout=5000)
    assert not [n for n in p.evaluate(NAMES) if n == "Proposed"]
    _shot(p, f"drag-order-{key}-accepted-{width}.png")


@pytest.mark.parametrize("width", (1280, 400))
def test_refused_the_order_in_force_stays_the_refusal_said_as_the_window_says_it(stack, browser, width):
    """A long's stop dragged over its entry, Confirm: the relay's own refusal said by the order window's toast; the price
    proposed gone, the stop in force where it was, nothing at Hyperliquid."""
    p = _order(stack, browser, width)
    over = (p.evaluate(LINE_Y, "Entry") + p.evaluate(LINE_Y, "Target")) / 2
    want = _drag(p, "stop", to=over, touch=width < 900)
    p.wait_for_selector(".pm .pin", timeout=5000)
    assert want > 10.2
    p.click(".pm .pmt .pgo")
    p.wait_for_selector(".oitoast.no", timeout=30000)
    said = p.inner_text(".oitoast.no")
    _free(p)
    p.wait_for_function(f"{PROPOSED} === null", timeout=5000)
    p.wait_for_function(f"{NAMES}.indexOf('Stop') >= 0", timeout=2000)
    assert _in_force(p, "stop") == 10 and stack.hl.sent == [], said
    assert "The stop and the Target must be either side of the entry." in said, said
    _shot(p, f"drag-order-refused-{width}.png")


def test_refused_its_read_back_late_the_proposal_goes_at_once(stack, browser):
    """Refused while every read of the page is held past the gesture's end: the price proposed gone with the refusal,
    never left « pending »; the order in force where it is."""
    p = _order(stack, browser)
    over = (p.evaluate(LINE_Y, "Entry") + p.evaluate(LINE_Y, "Target")) / 2
    _drag(p, "stop", to=over)
    p.wait_for_selector(".pm .pin", timeout=5000)
    h = held_views(p)
    p.click(".pm .pmt .pgo")
    p.wait_for_selector(".oitoast.no", timeout=30000)
    _free(p)
    p.wait_for_function(f"{PROPOSED} === null", timeout=3000)
    assert _in_force(p, "stop") == 10 and stack.hl.sent == []
    release(h)


@pytest.mark.parametrize("width", (1280, 400))
def test_one_price_on_the_line_in_the_window_and_in_the_request(stack, browser, width):
    """One price: the proposed line's own label on the axis, never under the chart's crosshair label; the window's field;
    the request Confirm sends; Hyperliquid's limit price."""
    from decimal import Decimal as D
    p = _order(stack, browser, width)
    sent = _prepares(p)
    want = _drag(p, "entry", to=_y(p, TO["entry"]), touch=width < 900)
    p.wait_for_selector(".pm .pin", timeout=5000)
    p.wait_for_timeout(600)
    field = p.input_value(".pm .pin")
    got = p.evaluate(PROPOSED)
    assert field == _field(want) and abs(got["price"] - float(field)) < 1e-12, (field, got)
    line = p.evaluate(f"(() => {{ const t = {CHART}.oiTagPrim.items.filter(x => x.key === 'Proposed')[0];"
                      " return t ? [t.price, t.text, t.at !== null] : null; })()")
    assert line == [float(field), "$" + field, True], line     # its tag on the axis (lot 6b)
    assert _crosshair_label(p, got["price"]) == 0
    p.click(".pm .pmt .pgo")
    _toast(p, "Order updated")
    (body,) = sent
    assert body["gesture"] == "modify" and body["key"] == "entry" and str(body["price"]) == field, body
    prices = [D(str(o["p"])) for x in stack.hl.sent for o in
              ([m["order"] for m in x["action"].get("modifies", [])] + x["action"].get("orders", []))]
    assert D(field) in prices, stack.hl.sent


@pytest.mark.parametrize("width", (1280, 400))
def test_a_handle_on_each_of_the_order_s_lines_and_a_finger_takes_it_within_22_px(stack, browser, width):
    """A handle on the Entry, the Stop and the Target of the order in force, none while a price is proposed; a finger
    pressed 18 px from the Target line takes it (a 44 px band)."""
    p = _order(stack, browser, width)
    p.wait_for_function(f"Object.keys({GRIPS}).length === 3", timeout=3000)
    grips = p.evaluate(GRIPS)
    for t, gy in grips.items():
        assert abs(gy - p.evaluate(LINE_Y, t)) <= 1.5, (t, gy)
    x, y = _gx(p, "Target"), p.evaluate(LINE_Y, "Target") + 18
    cdp = p.context.new_cdp_session(p)
    cdp.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 1})
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
    for i in range(1, 7):
        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x, "y": y - 40 * i / 6}]})
    p.wait_for_timeout(200)
    got = p.evaluate(PROPOSED)
    assert p.evaluate(GRIPS) == {} and got and got["key"] == "Target", got
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    p.wait_for_selector(".pm .pin", timeout=5000)
    assert p.inner_text(".pm h3").startswith("Target")
    p.keyboard.press("Escape")
    p.wait_for_function(f"Object.keys({GRIPS}).length === 3", timeout=3000)


def test_not_draggable_while_its_cancel_is_under_way(stack, browser):
    """Only where the change is permitted: « Cancel order » pressed, its gesture under way — no handle, its lines not
    taken: no window, no price proposed."""
    p = _order(stack, browser)
    h = held_views(p)
    p.click('#oiprep [data-go="cancel-order"]')
    p.wait_for_function("document.documentElement.hasAttribute('data-oi-gesture')", timeout=5000)
    p.wait_for_timeout(300)
    assert p.evaluate(GRIPS) == {}
    _drag(p, "entry", to=_y(p, TO["entry"]))
    p.wait_for_timeout(600)
    assert p.query_selector(".pm") is None and p.evaluate(PROPOSED) is None
    release(h)


def test_an_open_position_s_entry_and_target_lines_are_never_taken(stack, browser):
    """A position: its stop alone is dragged (framing 84) — its Entry and its Target carry no handle and are not taken."""
    _candles(stack)
    p = _held(stack, browser)
    p.wait_for_function(f"(() => {{ const c = {CHART}; return c && c.oiHeld && c.oiHeld.Stop && c.oiHeld.Target; }})()",
                        timeout=20000)
    p.evaluate("document.getElementById('oichart').scrollIntoView({block: 'center'})")
    p.wait_for_timeout(600)
    p.wait_for_function(f"JSON.stringify(Object.keys({GRIPS})) === '[\"Stop\"]'", timeout=3000)
    _drag(p, "target", to=_y(p, 12.5))
    p.wait_for_timeout(600)
    assert p.query_selector(".pm") is None and p.evaluate(PROPOSED) is None and stack.hl.sent == []
