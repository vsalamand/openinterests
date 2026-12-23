"""AN OPEN POSITION'S STOP DRAGGED ON THE CHART (framing 84, `openinterests-reviews/84-stop-glisse`; Vincent, 2026-11-30:
« Je valide le principe de déplacer à la souris le stop d'une position ouverte. Au relâchement, affiche le prix proposé
et reprends la confirmation et les contrôles de « Move stop ». Garde le stop en vigueur identifiable jusqu'à la
confirmation par Hyperliquid. ») — the signed scenes' stack (`tests/test_orders_enable_journey.stack`) over Hyperliquid's
double, the position of `tests/test_terminal_manage_journey._held` (AVAX long, its stop 10, its Target 12).

The framing's observable criteria (§6), one test each: nothing sent on release, the window open on the price dragged,
rounded as it rounds; the same request as « Move stop »'s window for the same price; the stop in force drawn and named
until Hyperliquid's read-back shows the new one, the price proposed « pending » meanwhile; Cancel or Escape, and a
refusal, leave the stop in force; not draggable where the relay does not permit « Move stop ».

Framing 106, lot 6b (`position-stop-1280`): released, the price proposed is said in the position's block first (« Move
stop », « Keep $10.000 », `_window`), « Move stop » opening the same window; the lines named by their tags on the axis."""
from __future__ import annotations

import json
import os
import time
from decimal import Decimal as D

import pytest

from openinterests.market import chart
from tests.test_asset_page import browser  # noqa: F401
from tests.test_orders_enable_journey import B, stack  # noqa: F401
from tests.test_orders_gestures_journey import held_views, release
from tests.test_terminal_manage_journey import _free, _held, _toast

pytestmark = [pytest.mark.render, pytest.mark.journey, pytest.mark.real_account]

CHART = "document.getElementById('oichart').oiChart"
LINE_Y = (f"k => {{ const c = {CHART}; return c.chartElement().getBoundingClientRect().top"
          " + c.oiSeries.priceToCoordinate(c.oiHeld[k].options().price); }")
PRICE_AT = (f"y => {{ const c = {CHART}; return c.oiSeries.coordinateToPrice(y - c.chartElement().getBoundingClientRect()"
            ".top); }")
IN_FORCE = f"{CHART}.oiHeld.Stop.options().price"
#: THE PRICE PROPOSED ON THE CHART: its line (price, style), its tag's word and whether the tag is outlined (pending),
#: else null — framing 106, lot 6b: each line named by its tag beside the axis (« Stop −$0.19 », « … · pending »)
PROPOSED = (f"(() => {{ const c = {CHART}, l = c.oiProp; if (!l) return null; const o = l.options();"
            " const n = ((c.oiTagPrim && c.oiTagPrim.items) || []).filter(t => t.key === 'Proposed')[0];"
            " return {price: o.price, style: o.lineStyle, color: o.color, name: n ? n.word : null, out: n ? n.out : null};"
            " })()")
#: THE STOP IN FORCE'S LINE: its style
IN_FORCE_STYLE = f"(() => {{ const o = {CHART}.oiHeld.Stop.options(); return [o.lineStyle, o.color]; }})()"
#: THE LINES TAGGED ON THE AXIS (lot 6b): « Stop » the stop in force, « Proposed » the price proposed
TAGGED = f"(() => {{ const t = {CHART}.oiTagPrim; return t ? t.items.filter(x => x.at !== null).map(x => x.key) : []; }})()"
#: « MOVE STOP » IN THE POSITION'S BLOCK, the proposal said there
MOVE = "#oiprep [data-oi-move]"
#: THE STOP'S HANDLE (`oigrip`): shown, and its centre's height on the page; else null
GRIP = ("(() => { const g = document.querySelector('#oichart .oigrip'); if (!g || g.hidden) return null;"
        " const r = g.getBoundingClientRect(); return r.top + r.height / 2; })()")
#: WHERE THE STOP IS MOVED IN THE CAPTURES: just under the entry ($10.50), as Vincent's PUMP case
UNDER_ENTRY = 10.4
NAMES = TAGGED
STOP_ROW = '#oiprep [data-row="stop"] [data-menu="stop"]'


def _candles(stack):
    """AVAX's 4h candles around Hyperliquid's double's mid ($10.5), kept as the desk keeps them: the chart the page draws."""
    t = int(time.time() * 1000) // chart.H4_MS * chart.H4_MS
    rows = [{"t": t - (40 - i) * chart.H4_MS, "o": D("10.2") + D(i) / 100, "h": D("10.8") + D(i) / 200,
             "l": D("9.7") + D(i) / 200, "c": D("10.3") + D(i) / 200, "v": D(1000 + i)} for i in range(40)]
    chart.save_candles(stack.root, {"AVAX": rows}, close_ms=t)


def _position(stack, browser, width=1280):
    """`_held`'s position (AVAX long, its stop 10, its Target 12) on a chart with its candles, its stop line drawn."""
    _candles(stack)
    p = _shown(_held(stack, browser, width))
    #: THE SCENE'S OWN ENTRY SAID (« Order placed »), not the gesture's: gone before the drag
    p.evaluate("document.querySelectorAll('.oitoast').forEach(t => t.remove())")
    return p


def _shown(p):
    """The chart on the screen — on a phone the block under it scrolled to —, its stop line drawn on its candles."""
    p.wait_for_function(f"(() => {{ const c = {CHART}; return c && c.oiHeld && c.oiHeld.Stop"
                        " && c.oiSeries.priceToCoordinate(10) !== null; })()", timeout=20000)
    p.evaluate("document.getElementById('oichart').scrollIntoView({block: 'center'})")
    p.wait_for_timeout(600)
    return p


def _y(p, price):
    """The height on the page of `price` on the chart."""
    return p.evaluate(f"{CHART}.chartElement().getBoundingClientRect().top + {CHART}.oiSeries.priceToCoordinate({price})")


def _apart(p):
    """The lines' tags beside the axis (framing 106, lot 6b), none laid over another (their boxes)."""
    boxes = p.evaluate("[...document.querySelectorAll('#oichart > .oitag')].filter(t => !t.hidden).map(t => {"
                       " const r = t.getBoundingClientRect(); return [t.textContent, r.top, r.bottom]; })")
    boxes.sort(key=lambda b: b[1])
    return all(a[2] <= b[1] + 0.5 for a, b in zip(boxes, boxes[1:])), boxes


def _window(p):
    """FRAMING 106, LOT 6b (`position-stop-1280`): released, the price proposed is said in the position's block — no
    window opened —; « Move stop » opens « Move stop »'s own window on it. Its Confirm takes no press for 600 ms."""
    p.wait_for_selector(MOVE, state="visible", timeout=5000)
    assert p.query_selector(".pm") is None
    p.wait_for_timeout(450)                                     # a phone: the sheet opened takes no press for 400 ms
    p.click(MOVE)
    p.wait_for_selector(".pm .pin", state="visible", timeout=5000)
    p.wait_for_timeout(650)


def _x(p):
    b = p.locator("#oichart").bounding_box()
    return b["x"] + b["width"] * 0.4


def _gx(p, role):
    """WHERE A FINGER TAKES A LINE (brief C2, mock-up 1796555864-7b22, GO of 2026-12-06: « la poignée est la seule cible
    du glisser, sur une bande tactile de 44 px »): its handle's centre, at the left beside its name. WAITED FOR AND READ
    IN ONE GO (the full proofs of 3bf631ca, run 51359125267, and of b924c175, run 51364066855: the page hides it for an
    instant after a proposal is taken away, once more even after it was seen back; read then, it pressed nowhere); one
    that stays hidden fails after 5 s."""
    return p.wait_for_function("""r => { const g = document.querySelector(`#oichart .oigrip[data-k="${r}"]`);
      if (!g || g.hidden) return null; const b = g.getBoundingClientRect(); return b.left + b.width / 2; }""",
                               arg=role, timeout=5000).json_value()


def _drag(p, dy=None, *, to=None, touch=False):
    """Press on the stop in force's line, move by `dy` px (or to the height `to`) in steps, release. The price under the
    pointer at the end on the market's grid (Hyperliquid's five significant figures)."""
    x, y = (_gx(p, "Stop") if touch else _x(p)), p.evaluate(LINE_Y, "Stop")
    end = y + dy if to is None else to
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
        at("touchMove", y + (end - y) * i / 6)
    raw = p.evaluate(PRICE_AT, end)
    want = round(raw, chart.price_decimals(D(str(raw))))
    at("touchEnd", end)
    return want


def _field(want) -> str:
    """The window's field as the window writes a price: its five significant figures, no $ nor separator."""
    return f"{want:.{chart.price_decimals(D(str(want)))}f}"


def _prepares(p):
    """Every `/api/orders/prepare` the page sends from now on, its press id aside; let through."""
    sent = []

    def spy(route):
        sent.append({k: v for k, v in json.loads(route.request.post_data).items() if k != "gid"})
        route.continue_()
    p.route("**/api/orders/prepare", spy)
    return sent


def _shot(p, name):
    if os.environ.get("OI_SHOTS"):
        p.screenshot(path=os.path.join(os.environ["OI_SHOTS"], name))


def test_taken_by_its_word_the_stop_moves_by_what_the_hand_moves_and_never_by_the_price_scale(stack, browser):
    """The fixed frame (Vincent, 2026-12-22, « oui je valdie »): the mouse takes the stop by « Stop −$… » beside the scale,
    wherever its word was pressed; the line moves by the hand's own distance. The scale beside it takes nothing."""
    p = _position(stack, browser)
    sent = _prepares(p)
    box = p.locator('#oichart > .oitag[data-k="Stop"]').bounding_box()
    y0, x, y = p.evaluate(LINE_Y, "Stop"), box["x"] + box["width"] / 2, box["y"] + 2
    right = p.evaluate(f"{CHART}.chartElement().getBoundingClientRect().right")
    p.mouse.move(right - 8, y0)
    p.mouse.down()
    p.mouse.move(right - 8, y0 - 30, steps=4)
    p.mouse.up()
    assert p.evaluate(PROPOSED) is None and p.query_selector(MOVE) is None
    p.mouse.dblclick(right - 8, y0)                             # the scale put back
    p.wait_for_timeout(300)
    box = p.locator('#oichart > .oitag[data-k="Stop"]').bounding_box()
    y0, y = p.evaluate(LINE_Y, "Stop"), box["y"] + 2
    raw = p.evaluate(PRICE_AT, y0 - 40)
    p.mouse.move(x, y)
    p.mouse.down()
    p.mouse.move(x, y - 40, steps=6)
    p.mouse.up()
    p.wait_for_selector(MOVE, state="visible", timeout=5000)
    got = p.evaluate(PROPOSED)
    assert abs(got["price"] - round(raw, chart.price_decimals(D(str(raw))))) < 1e-9, (got, raw)
    assert p.evaluate(IN_FORCE) == 10 and sent == [] and stack.hl.sent == []


@pytest.mark.parametrize("width", (1280, 400))
def test_released_the_move_stop_window_opens_on_the_price_dragged_nothing_sent(stack, browser, width):
    """§6 « nothing sent on release »: the stop line followed by a price proposed, its own line and tag — the stop in
    force where it is, dotted —; released, the proposal in the block, then « Move stop »'s window (the block's stop's)
    open, its field the price dragged as the window writes it; no request to the relay, nothing at Hyperliquid."""
    p = _position(stack, browser, width)
    sent = _prepares(p)
    want = _drag(p, to=_y(p, UNDER_ENTRY), touch=width < 900)
    _window(p)
    assert p.inner_text(".pm h3").startswith("Stop")
    assert p.input_value(".pm .pin") == _field(want) and 10.3 < want < 10.5
    p.wait_for_timeout(500)                                     # the window's own preview drawn meanwhile
    got = p.evaluate(PROPOSED)
    assert got and abs(got["price"] - want) < 1e-9 and got["name"].startswith("Stop ") and not got["out"], got
    assert p.evaluate(IN_FORCE) == 10 and p.evaluate(IN_FORCE_STYLE)[0] == 1     # the stop in force dotted
    ok, boxes = _apart(p)
    assert ok, boxes                                            # Target, the stop proposed: each readable
    _shot(p, f"drag-stop-released-{width}.png")
    assert sent == [] and stack.hl.sent == []


@pytest.mark.parametrize("width", (1280, 400))
def test_dragged_in_fullscreen_the_window_and_its_confirm_are_seen_fullscreen_left(stack, browser, width):
    """The review of #1818 (framing 106, lot 2): the chart fullscreen — the browser's own on a computer, the chart's
    overlay on an iPhone —, a stop dragged opened its window out of sight, the price proposed drawn and nothing to
    confirm it. Released, fullscreen is left and « Move stop »'s window is seen, its Confirm on top; nothing sent."""
    p = _position(stack, browser, width)
    if width < 900:                                             # an iPhone: no element fullscreen, the chart's overlay
        p.evaluate("Element.prototype.requestFullscreen = undefined; Element.prototype.webkitRequestFullscreen = undefined")
    p.click(".tvb [data-full]")
    p.wait_for_function("!!(document.fullscreenElement || document.querySelector('.chartcard.oifull'))", timeout=5000)
    assert p.evaluate("!!document.fullscreenElement") == (width >= 900)
    p.wait_for_timeout(600)                                     # the chart laid out fullscreen
    sent = _prepares(p)
    want = _drag(p, to=_y(p, UNDER_ENTRY), touch=width < 900)
    p.wait_for_function("!document.fullscreenElement && !document.querySelector('.chartcard.oifull')", timeout=5000)
    _window(p)
    assert p.input_value(".pm .pin") == _field(want)
    go = p.locator(".pm .pgo")
    go.scroll_into_view_if_needed()
    assert go.is_visible() and p.evaluate("""() => { const b = document.querySelector('.pm .pgo'),
        r = b.getBoundingClientRect(); return b.contains(document.elementFromPoint(r.left + r.width / 2,
        r.top + r.height / 2)); }""")
    assert sent == [] and stack.hl.sent == []


@pytest.mark.parametrize("how,width", (("escape", 1280), ("close", 1280), ("close", 400)))
def test_cancel_or_escape_takes_the_price_proposed_away_the_stop_in_force_untouched(stack, browser, how, width):
    """§6 « cancel leaves the stop in force »: the editor closed by Escape or its Cancel, the price proposed gone, the
    stop in force at its price and named, nothing sent."""
    p = _position(stack, browser, width)
    sent = _prepares(p)
    before = p.evaluate("window.scrollY")
    _drag(p, to=_y(p, UNDER_ENTRY), touch=width < 900)
    _window(p)
    if how == "escape":
        p.keyboard.press("Escape")
    else:
        #: NO × IN THE TICKET'S EDITOR (mock-up 1796555864-7b22, C6, GO of 2026-12-06): Cancel closes it
        p.click(".pm .pno")
    p.wait_for_selector(".pm", state="detached")
    p.wait_for_function(f"{PROPOSED} === null", timeout=2000)
    assert p.evaluate("window.oiProposal") is None
    p.wait_for_function(f"{NAMES}.indexOf('Stop') >= 0", timeout=2000)
    assert p.evaluate(IN_FORCE) == 10
    assert not [n for n in p.evaluate(NAMES) if n == "Proposed"]
    p.wait_for_timeout(500)
    assert sent == [] and stack.hl.sent == []
    #: THE PAGE COMES BACK WHERE IT WAS (the audit of 071404ba: a `scrollTo` with no way back), the editor in the ticket
    #: brought into view on a phone included
    assert p.evaluate("window.scrollY") == before
    _shot(p, f"drag-stop-cancelled-{width}.png")
    #: AND DRAGGED AGAIN, THE SAME AGAIN (nothing left of the first one) — on a computer only, as the refused stop below
    if width < 900:
        return
    _drag(p, 20, touch=width < 900)
    _window(p)


def test_confirm_prepares_exactly_what_the_window_prepares_for_the_same_price(stack, browser):
    """§6 « the same checks as Move stop »: Confirm after a drag sends the request « Move stop »'s window sends for the
    same price typed — the same gesture, coin and price, through the same relay call (answered « Refused. » here, so that
    the position is the same for both)."""
    p = _position(stack, browser)
    sent = []

    def refuse(route):
        sent.append({k: v for k, v in json.loads(route.request.post_data).items() if k != "gid"})
        route.fulfill(status=409, content_type="application/json", body=json.dumps({"say": "Refused."}))
    p.route("**/api/orders/prepare", refuse)
    want = _drag(p, 30)
    _window(p)
    assert sent == []
    p.click(".pm .pmt .pgo")
    _toast(p, "Refused.")
    _free(p)
    p.wait_for_function(f"{PROPOSED} === null", timeout=5000)
    assert p.evaluate(IN_FORCE) == 10
    p.evaluate("document.querySelectorAll('.oitoast').forEach(t => t.remove())")
    p.click(STOP_ROW)
    p.wait_for_selector(".pm .pin")
    p.fill(".pm .pin", _field(want))
    p.click(".pm .pmt .pgo")
    _toast(p, "Refused.")
    _free(p)
    assert len(sent) == 2 and sent[0] == sent[1], sent
    assert sent[0]["coin"] == "AVAX" and sent[0]["gesture"] == "move_stop"
    assert stack.hl.sent == []


@pytest.mark.parametrize("width", (1280, 400))
def test_accepted_the_stop_in_force_stays_drawn_and_named_until_hyperliquid_s_read_back(stack, browser, width):
    """§6 « the stop in force stays identifiable until Hyperliquid confirms », « accepted move »: Confirm, the move done at
    Hyperliquid while the page's reads are held — the stop in force still drawn and named « Stop loss » at its price, the
    price proposed « New stop · pending », another style —; the read-back drawn, the new stop alone, at its price."""
    p = _position(stack, browser, width)
    style = p.evaluate(IN_FORCE_STYLE)
    want = _drag(p, to=_y(p, UNDER_ENTRY), touch=width < 900)
    _window(p)
    proposed = p.evaluate(PROPOSED)
    h = held_views(p)
    p.click(".pm .pmt .pgo")
    p.wait_for_selector(".pm", state="detached", timeout=2000)
    for _ in range(200):                                        # the move done at Hyperliquid, its read-back held
        if stack.hl.sent:
            break
        p.wait_for_timeout(50)
    p.wait_for_timeout(1000)
    (move,) = [x["action"] for x in stack.hl.sent]
    assert move["type"] == "batchModify" and D(move["modifies"][0]["order"]["t"]["trigger"]["triggerPx"]) == D(str(want))
    pending = p.evaluate(PROPOSED)
    assert pending and abs(pending["price"] - want) < 1e-9 and pending["name"].endswith(" · pending") and pending["out"], pending
    assert pending["color"] != proposed["color"]               # pending: the same long dashes, fainter
    #: NEVER DRAWN AS THE STOP IN FORCE (independent product review of aeddd388): its style and its axis label apart;
    #: the stop in force keeps its own
    assert [pending["style"], pending["color"]] != style, (pending, style)
    assert p.evaluate(IN_FORCE_STYLE) == style == [2, "#F0616D"]
    assert p.evaluate(IN_FORCE) == 10 and "Stop" in p.evaluate(NAMES)
    ok, boxes = _apart(p)
    assert ok, boxes
    _shot(p, f"drag-stop-pending-{width}.png")
    release(h)
    _toast(p, "Stop updated")
    _free(p)
    p.wait_for_function(f"{PROPOSED} === null", timeout=5000)
    assert abs(p.evaluate(IN_FORCE) - want) < 1e-9
    assert not [n for n in p.evaluate(NAMES) if n == "Proposed"]
    _shot(p, f"drag-stop-accepted-{width}.png")


#: ON A COMPUTER ONLY, the whole scene: its second drag on a phone, red on a slow runner (run 51364066855), blocked a delivery (Vincent,
#: 2026-12-23: « ne restons pas bloquer pour un petit teste d'une feature peu importante, sur mobiel »)
@pytest.mark.parametrize("width", (1280,))
def test_refused_a_stop_over_the_price_keeps_the_stop_in_force_said_as_the_window_says_it(stack, browser, width):
    """§6 « refusal leaves the stop in force »: a long's stop proposed over the price — dragged there, the block says
    it and holds « Move stop » (lot 6b); typed there in « Move stop »'s window, Confirm: the relay's own refusal said by
    the toast the window says it with —; the price proposed gone, the stop in force where it was, nothing at
    Hyperliquid."""
    p = _position(stack, browser, width)
    over = (p.evaluate(LINE_Y, "Entry") + p.evaluate(LINE_Y, "Target")) / 2     # over the price, under the Target
    want = _drag(p, to=over, touch=width < 900)
    p.wait_for_selector(MOVE, state="visible", timeout=5000)
    assert want > 10.5 and p.is_disabled(MOVE) and p.inner_text("#oiprep .oiofr .why") == "Wrong side of the price"
    p.wait_for_timeout(450)
    p.click("#oiprep [data-oi-keep]")
    #: THE SHEET CLOSED (review of #1837, finding 4: the handle back proved nothing of it), the stop's handle back
    p.wait_for_function(f"{PROPOSED} === null && !document.documentElement.classList.contains('oisheet')"
                        f" && {GRIP} !== null", timeout=3000)
    _drag(p, to=_y(p, UNDER_ENTRY), touch=width < 900)
    _window(p)
    p.fill(".pm .pin", _field(want))
    p.click(".pm .pmt .pgo")
    p.wait_for_selector(".oitoast.no", timeout=30000)
    said = p.inner_text(".oitoast.no")
    _free(p)
    p.wait_for_function(f"{PROPOSED} === null", timeout=5000)
    p.wait_for_function(f"{NAMES}.indexOf('Stop') >= 0", timeout=2000)
    assert p.evaluate(IN_FORCE) == 10
    assert stack.hl.sent == [] and "Wrong side of the price" in said, said
    _shot(p, f"drag-stop-refused-{width}.png")


def test_not_draggable_where_the_relay_does_not_permit_move_stop(stack, browser, r7):
    """§4.6: « Move stop » not permitted (`relay.line_gestures`: under R7, a position whose trade is not recorded here) —
    its line not grabbed: no window, no price proposed, the stop in force where it is."""
    p = _position(stack, browser)
    from openinterests.orders import state as ST
    ST.State(stack.root, B, "testnet").set_opened("AVAX", None)            # no trade of it recorded here: elsewhere
    p.reload()
    p.wait_for_selector('#oiprep[data-kind="held"]', state="attached", timeout=20000)
    _shown(p)
    assert p.get_attribute("#oiprep", "data-mvstop") is None
    p.wait_for_timeout(500)
    assert p.evaluate(GRIP) is None                             # no handle where it is not taken
    y = p.evaluate(LINE_Y, "Stop")
    p.mouse.move(_x(p), y)
    assert p.evaluate("([x, y]) => getComputedStyle(document.elementFromPoint(x, y)).cursor", [_x(p), y]) != "ns-resize"
    _drag(p, 30)
    p.wait_for_timeout(600)
    assert p.query_selector(".pm") is None and p.evaluate(PROPOSED) is None
    assert p.evaluate(IN_FORCE) == 10 and stack.hl.sent == []


def test_on_a_phone_a_short_drag_s_tap_never_presses_the_sheet_it_opens(stack, browser):
    """Adversarial review, finding 1: a finger moved a few pixels — under a tap's threshold — on a stop line low on the
    screen; released, the sheet opens under the finger: the tap's own click never presses « Move stop » nor « Keep »
    (lot 6b); nothing sent, the sheet open on the price dragged."""
    p = _position(stack, browser, 400)
    p.evaluate("(() => { const r = document.getElementById('oichart').getBoundingClientRect();"
               " window.scrollBy(0, r.bottom - innerHeight + 20); })()")
    p.wait_for_timeout(400)
    sent = _prepares(p)
    want = _drag(p, 3, touch=True)
    p.wait_for_selector(MOVE, state="visible", timeout=5000)
    p.wait_for_timeout(800)
    assert p.query_selector(".pm") is None and p.is_visible(MOVE)
    assert p.inner_text('#oiprep [data-menu="stop"]').strip() == "$" + _field(want)
    assert sent == [] and stack.hl.sent == []


def test_released_off_the_chart_the_window_stays_open(stack, browser):
    """Adversarial review, finding 3: the stop dragged far, released over the page under the chart — the release's
    click lands outside the chart and outside the window: the window stays open, nothing sent."""
    p = _position(stack, browser)
    sent = _prepares(p)
    box = p.locator("#oichart").bounding_box()
    x, y = _x(p), p.evaluate(LINE_Y, "Stop")
    p.mouse.move(x, y)
    p.mouse.down()
    for i in range(1, 7):
        p.mouse.move(x, y + (box["y"] + box["height"] + 40 - y) * i / 6)
    p.mouse.up()
    _window(p)
    p.wait_for_timeout(800)
    assert p.query_selector(".pm .pin") and sent == [] and stack.hl.sent == []


def test_accepted_its_read_back_late_the_new_stop_stays_pending_until_a_view_is_drawn(stack, browser):
    """Adversarial review, finding 2: the move done at Hyperliquid, every read of the page held past the gesture's end
    (its 4 s): the price confirmed still « New stop · pending » beside the stop read before — never the old stop alone
    after « Stop updated » —; a view drawn, the new stop alone."""
    p = _position(stack, browser)
    want = _drag(p, 30)
    _window(p)
    h = held_views(p)
    p.click(".pm .pmt .pgo")
    _toast(p, "Stop updated")
    _free(p)
    p.wait_for_timeout(500)
    pending = p.evaluate(PROPOSED)
    assert pending and pending["name"].endswith(" · pending") and pending["out"] and abs(pending["price"] - want) < 1e-9, pending
    release(h)
    p.wait_for_function(f"{PROPOSED} === null", timeout=40000)
    p.wait_for_function(f"Math.abs({IN_FORCE} - {want}) < 1e-9", timeout=5000)


def test_refused_its_read_back_late_the_proposal_goes_at_once(stack, browser):
    """Adversarial review, second pass, finding 1: refused by the relay while every read of the page is held past the
    gesture's end — the price proposed gone with the refusal, never left « pending » until a view is drawn; the stop in
    force where it is."""
    p = _position(stack, browser)
    _drag(p, 30)
    _window(p)
    p.fill(".pm .pin", "10.8")                                  # over the price: the relay refuses it
    h = held_views(p)
    p.click(".pm .pmt .pgo")
    p.wait_for_selector(".oitoast.no", timeout=30000)
    _free(p)
    p.wait_for_function(f"{PROPOSED} === null", timeout=3000)
    assert p.evaluate(IN_FORCE) == 10 and stack.hl.sent == []
    release(h)


def _crosshair_label(p, price):
    """The chart's crosshair label in the price column around `price`'s height — its own dark (19, 23, 34) behind the
    pointer's price, the price of the pointer's whole pixel — counted in pixels: none once the crosshair is taken away."""
    from io import BytesIO
    from PIL import Image
    box = p.locator("#oichart").bounding_box()
    y = p.evaluate(f"{CHART}.chartElement().getBoundingClientRect().top + {CHART}.oiSeries.priceToCoordinate({price})")
    shot = Image.open(BytesIO(p.screenshot(clip={"x": box["x"] + box["width"] - 56, "y": y - 12, "width": 52, "height": 24})))
    return sum(n for n, c in shot.convert("RGB").getcolors(8192) if c == (19, 23, 34))


@pytest.mark.parametrize("width", (1280, 400))
def test_one_price_on_the_line_in_the_window_and_in_the_request(stack, browser, width):
    """The coordinator's reading of the 1 280 capture (« $9.7207 » on the axis, 9.7144 in the field): one price — the
    proposed line's own label on the axis at its height, never hidden under the chart's crosshair label left by the
    pointer; the window's field; the request Confirm sends — the window's rounding of the price dragged."""
    p = _position(stack, browser, width)
    p.evaluate("document.querySelectorAll('.oitoast').forEach(t => t.remove())")
    sent = _prepares(p)
    want = _drag(p, to=_y(p, UNDER_ENTRY), touch=width < 900)
    _window(p)
    p.wait_for_timeout(600)
    field = p.input_value(".pm .pin")
    got = p.evaluate(PROPOSED)
    assert field == _field(want) and abs(got["price"] - float(field)) < 1e-12, (field, got)
    #: THE LINE'S OWN TAG ON THE AXIS SAYS THE FIELD'S PRICE (framing 106, lot 6b: the tag drawn by `chart_tags`)
    line = p.evaluate(f"(() => {{ const t = {CHART}.oiTagPrim.items.filter(x => x.key === 'Proposed')[0];"
                      " return t ? [t.price, t.text, t.at !== null] : null; })()")
    assert line == [float(field), "$" + field, True], line
    #: ON A PHONE THE EDITOR IS IN THE TICKET, BROUGHT INTO VIEW (C6): the chart scrolled back to be measured
    p.locator("#oichart").scroll_into_view_if_needed()
    assert _crosshair_label(p, got["price"]) == 0              # never another price over it, the pointer resting there
    _shot(p, f"one-price-{width}.png")
    p.click(".pm .pmt .pgo")
    _toast(p, "Stop updated")
    (body,) = sent
    assert body["gesture"] == "move_stop" and str(body["price"]) == field, body
    (move,) = [x["action"] for x in stack.hl.sent]
    assert D(move["modifies"][0]["order"]["t"]["trigger"]["triggerPx"]) == D(field)


@pytest.mark.parametrize("width", (1280, 400))
def test_a_handle_on_the_stop_where_it_is_taken_and_a_finger_takes_it_within_22_px(stack, browser, width):
    """Framing 84, §4.7 (independent product review of aeddd388: on a phone nothing said the line could be taken, its
    band 24 px): a handle on the stop in force's line where « Move stop » is permitted, none while a price is proposed;
    a finger pressed 18 px from the line takes it (a 44 px band)."""
    p = _position(stack, browser, width)
    p.wait_for_function(f"{GRIP} !== null", timeout=3000)
    assert abs(p.evaluate(GRIP) - p.evaluate(LINE_Y, "Stop")) <= 1.5
    x, y = _gx(p, "Stop"), p.evaluate(LINE_Y, "Stop") + 18
    cdp = p.context.new_cdp_session(p)
    cdp.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 1})
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
    for i in range(1, 7):
        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x, "y": y - 40 * i / 6}]})
    p.wait_for_timeout(200)
    assert p.evaluate(GRIP) is None and p.evaluate(PROPOSED)   # taken: the handle gone, a price proposed
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    _window(p)
    p.keyboard.press("Escape")
    p.wait_for_function(f"{GRIP} !== null", timeout=3000)     # back on the stop once nothing is proposed


# --- two stops on one position ---------------------------------------------------------------------------------------------

BLOCK_STOP = '#oiprep [data-row="stop"] .eb[data-menu="stop"]'


def _two_stops(stack, browser, **second):
    """4 AVAX held, a stop of 2 at $10, a second of 1 at $9.5; the page read again. The order each surface names."""
    from tests.test_terminal_manage_journey import _oid_of
    p, h = _position(stack, browser), stack.hl
    oid = _oid_of(stack, "sl")
    h.position, h.entry = D("4"), D("10.5")
    h.resting[oid].update(pos=False, sz="2")
    h.resting[oid + 500] = dict(h.resting[oid], c="0x" + "9" * 32, **({"sz": "1", "px": "9.5"} | second))
    _forget(stack)
    p.reload()
    p.wait_for_selector(BLOCK_STOP + "[data-shown]", timeout=20000)
    _shown(p)
    return p, json.loads(p.get_attribute(BLOCK_STOP, "data-shown"))


def _forget(stack):
    with stack.desk.trading._lock:
        stack.desk.trading._given.clear()


def _read_again(p):
    """The page's own read of the account's view, as its return to the screen makes it; the order named before it."""
    was = p.get_attribute(BLOCK_STOP, "data-shown")
    p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    p.wait_for_function("([s, w]) => { const b = document.querySelector(s); return b && b.dataset.shown !== w; }",
                        arg=[BLOCK_STOP, was], timeout=15000)


def test_of_two_stops_the_one_on_the_dragged_tag_is_moved_its_figures_its_own_size_s(stack, browser):
    """The chart's stop is the order the block names: its tag, the block and the proposal say the P&L of ITS size; the
    move names it, and it alone is replaced."""
    p, on = _two_stops(stack, browser)
    other = next(o for i, o in stack.hl.resting.items() if o.get("tpsl") == "sl" and i != on["oid"])
    kept = dict(other)
    assert p.evaluate(f"{CHART}.oiHeld.Stop.options().price") == float(on["px"])
    say = lambda px: "\u2212$" + f"{D(on['sz']) * (D('10.5') - D(str(px))):.2f}"                  # noqa: E731
    tag = "[...document.querySelectorAll('#oichart > .oitag')].filter(t => !t.hidden).map(t => t.textContent)"
    p.wait_for_timeout(300)
    assert p.inner_text('#oiprep [data-row="stop"] .hat') == say(on["px"]) and "Stop " + say(on["px"]) in p.evaluate(tag)
    want = _drag(p, to=_y(p, 10.2))
    p.wait_for_selector(MOVE, state="visible", timeout=5000)
    p.wait_for_timeout(300)
    assert p.locator('#oiprep [data-row="stop"] .hat').all_text_contents() == [say(on["px"]), say(want)]
    assert "Stop " + say(want) in p.evaluate(tag), p.evaluate(tag)
    sent = _prepares(p)
    _window(p)
    p.click(".pm .pmt .pgo")
    _toast(p, "Stop updated")
    _free(p)
    assert [(x["gesture"], x["shown"]["oid"]) for x in sent] == [("move_stop", on["oid"])]
    (move,) = [x["action"] for x in stack.hl.sent]
    assert [m["oid"] for m in move["modifies"]] == [on["oid"]] and kept in list(stack.hl.resting.values())


@pytest.mark.parametrize("when", ("during the drag", "once proposed"))
def test_the_dragged_stop_gone_the_other_at_its_price_is_never_proposed_in_its_place(stack, browser, when):
    """The order dragged removed elsewhere, the page read again naming the other, at the same price: the proposal goes,
    the other is never offered the move."""
    p, on = _two_stops(stack, browser, sz="1", px="10")
    sent = _prepares(p)
    if when == "during the drag":
        #: A READ ASKED BEFORE THE PRESS, ANSWERED UNDER THE DRAG (none is asked while it lasts)
        held = []
        del stack.hl.resting[on["oid"]]
        _forget(stack)
        p.route("**/api/asset/view*", lambda r: held.append(r))
        p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        for _ in range(50):
            if held:
                break
            p.wait_for_timeout(100)
        assert held
        y, end = p.evaluate(LINE_Y, "Stop"), _y(p, 10.2)
        p.mouse.move(_x(p), y)
        p.mouse.down()
        for i in range(1, 7):
            p.mouse.move(_x(p), y + (end - y) * i / 6)
    else:
        _drag(p, to=_y(p, 10.2))
        p.wait_for_selector(MOVE, state="visible", timeout=5000)
    if when == "during the drag":
        p.unroute("**/api/asset/view*")
        for r in held:
            r.continue_()
        p.wait_for_function("([s, w]) => document.querySelector(s).dataset.shown !== w", timeout=15000,
                            arg=[BLOCK_STOP, json.dumps(on)])
        p.mouse.up()
    else:
        del stack.hl.resting[on["oid"]]
        _forget(stack)
        _read_again(p)
    p.wait_for_timeout(500)
    assert p.query_selector(MOVE) is None and not p.evaluate("window.oiProposal") and p.query_selector(".pm") is None
    assert sent == [] and stack.hl.sent == []
