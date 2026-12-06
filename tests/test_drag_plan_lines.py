"""A PREPARATION'S LINES DRAGGED ON THE CHART (framing 61, lot 6: « glisser Entry, Stop, Target sur le graphique change
le prix dans le ticket, et inversement »): before Review order, the Entry, Stop and Target lines of the ticket follow
the pointer — mouse or touch —, their price on the market's grid in the ticket's field while they move; released, the
ticket's own change is sent, its figures exactly as a price typed. A drag on its wrong side returns; the chart pans
off the lines as before; a resting order's lines stay where they are."""
from __future__ import annotations

import os
import re
from decimal import Decimal as D

import pytest

from openinterests.orders import manual
from openinterests.market import chart
from openinterests.app import ui
from tests.test_asset_chart_in_place import _candles
from tests.test_asset_page import Served, _confirmed, browser, scene, text  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

#: IN THE CI'S JOURNEYS LANE (Vincent, 2026-11-14: « intégrer les six nouveaux tests à la voie CI navigateur »)
pytestmark = [pytest.mark.render, pytest.mark.journey]
PLAN = {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"}
CHART = "document.getElementById('oichart').oiChart"
LINE_Y = f"k => {{ const c = {CHART}; return c.chartElement().getBoundingClientRect().top" \
         " + c.oiSeries.priceToCoordinate(c.oiHeld[k].options().price); }"
PRICE_AT = f"y => {{ const c = {CHART}; return c.oiSeries.coordinateToPrice(y - c.chartElement().getBoundingClientRect().top); }}"
VIEW = f"() => {{ const c = {CHART}; return [c.timeScale().getVisibleLogicalRange(), c.priceScale('right').options().autoScale]; }}"
IDLE = "() => !document.getElementById('oiprep').hasAttribute('aria-busy')"


def _open(s, tmp_path, browser, width=1280, plan=PLAN):
    if plan:
        s.desk.prepare("AVAX", plan)
    _candles(s)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": width, "height": 860}, has_touch=width < 900, is_mobile=width < 900)
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.wait_for_function(f"() => {{ const c = {CHART}; return c && c.oiHeld && c.oiHeld.Stop; }}", timeout=15000)
    p.wait_for_timeout(400)
    return srv, p


def _x(p):
    b = p.locator("#oichart").bounding_box()
    return b["x"] + b["width"] * 0.4


def _gx(p, role):
    """WHERE A FINGER TAKES A LINE (brief C2, mock-up 1796555864-7b22, GO of 2026-12-06: « la poignée est la seule cible
    du glisser, sur une bande tactile de 44 px »): its handle's centre, at the left beside its name."""
    return p.evaluate("""r => { const g = document.querySelector(`#oichart .oigrip[data-k="${r}"]`);
      if (!g || g.hidden) return null; const b = g.getBoundingClientRect(); return b.left + b.width / 2; }""", role)


def _drag(p, key, dy, *, touch=False, shot=None, dx=0.0, y=None):
    """Press on `key`'s line (or at `y`), move by (dx, dy) in steps, release; the price under the pointer at the end on
    the market's grid (Hyperliquid's five significant figures), and what the ticket's field showed before the release."""
    x, y = (_gx(p, key) if touch and y is None else _x(p)), p.evaluate(LINE_Y, key) if y is None else y
    cdp = p.context.new_cdp_session(p) if touch else None

    def at(kind, px, py):
        if touch:
            cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [] if kind == "touchEnd" else [{"x": px, "y": py}]})
        else:
            {"touchStart": lambda: (p.mouse.move(px, py), p.mouse.down()), "touchMove": lambda: p.mouse.move(px, py),
             "touchEnd": p.mouse.up}[kind]()
    at("touchStart", x, y)
    for i in range(1, 7):
        at("touchMove", x + dx * i / 6, y + dy * i / 6)
    raw = p.evaluate(PRICE_AT, y + dy)
    want = round(raw, chart.price_decimals(D(str(raw))))
    if shot and os.environ.get("OI_DRAG_SHOTS"):
        p.screenshot(path=os.path.join(os.environ["OI_DRAG_SHOTS"], shot))
    shown = p.inner_text(f'#oiprep [data-menu="{key.lower()}"]') if key else None
    at("touchEnd", x + dx, y + dy)
    return want, shown


def _px(x):
    return ui.price_text(D(str(x)))


def _saved(p, s, key, want):
    p.wait_for_function(f"() => Math.abs(+document.querySelector('#oiprep [data-menu=\"{key}\"]').dataset.v - {want}) < 1e-9")
    p.wait_for_function(IDLE)
    assert abs(float(manual.draft(s.root, "AVAX")[key]) - want) < 1e-9


@pytest.mark.parametrize("width", [1280, 400])
def test_the_stop_dragged_down_is_the_ticket_s_price_its_figures_as_typed(tmp_path, sdk_types, browser, width):
    s = scene(tmp_path)
    srv, p = _open(s, tmp_path, browser, width)
    if width >= 900:
        #: POINTED, THE LINE SAYS IT MOVES
        p.mouse.move(_x(p), p.evaluate(LINE_Y, "Stop"))
        assert p.evaluate("([x, y]) => getComputedStyle(document.elementFromPoint(x, y)).cursor",
                          [_x(p), p.evaluate(LINE_Y, "Stop")]) == "ns-resize"
    view, scroll = p.evaluate(VIEW), p.evaluate("window.scrollY")
    want, shown = _drag(p, "Stop", 30, touch=width < 900, shot=f"drag-stop-{width}.png")
    assert want < 10 and shown == _px(want)                       # the field, live, on the market's grid
    _saved(p, s, "stop", want)
    assert p.evaluate(VIEW) == view and p.evaluate("window.scrollY") == scroll   # the chart and the page held still
    assert abs(p.evaluate(f"{CHART}.oiHeld.Stop.options().price") - want) < 1e-9
    dragged = _figures(p)
    assert "RR 9.0" not in dragged and "Risk $50.00" in dragged
    #: THE SAME PRICE TYPED: the same figures, to the character
    p.click('#oiprep [data-menu="stop"]')
    p.fill(".pm .pin", str(want))
    p.click(".pm .pgo")
    p.wait_for_selector(".pm", state="detached")
    p.wait_for_function(IDLE)
    assert _figures(p) == dragged
    srv.server.shutdown()



def _figures(p) -> str:
    """THE TICKET'S FIGURES, its live « Testnet price » aside: the order network's stream may tick between two reads
    (CI reached Testnet's, 2026-11-14: the row a skeleton, then $7.0779) — what the drag and the typed price must agree
    on is the rest."""
    return re.sub(r"Testnet price( \$[\d,.]+)?", "Testnet price", text(p.inner_html("#oiprep")))

def test_the_entry_and_the_target_dragged(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    srv, p = _open(s, tmp_path, browser)
    want, _ = _drag(p, "Entry", 12)
    _saved(p, s, "entry", want)
    assert 10 < want < 10.2
    want, shown = _drag(p, "Target", -25, shot="drag-target-1280.png")
    assert want > 12 and shown == _px(want)
    _saved(p, s, "target", want)
    srv.server.shutdown()


def test_a_stop_dragged_over_a_long_s_entry_reads_as_that_price_typed(tmp_path, sdk_types, browser):
    """THE SAME PATH AS A PRICE TYPED: saved, the block saying the desk's reason — never a rule of the page's own."""
    s = scene(tmp_path)
    srv, p = _open(s, tmp_path, browser)
    want, shown = _drag(p, "Stop", p.evaluate(LINE_Y, "Entry") - p.evaluate(LINE_Y, "Stop") - 25)
    assert want > 10.2 and shown == _px(want)
    _saved(p, s, "stop", want)
    dragged = _figures(p)
    assert "is not under the entry" in dragged and p.is_disabled('#oiprep [data-go="place"]'), dragged
    p.click('#oiprep [data-menu="stop"]')
    p.fill(".pm .pin", str(want))
    p.click(".pm .pgo")
    p.wait_for_selector(".pm", state="detached")
    p.wait_for_function(IDLE)
    assert _figures(p) == dragged
    srv.server.shutdown()


def test_off_the_lines_the_chart_still_pans(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    srv, p = _open(s, tmp_path, browser)
    y = (p.evaluate(LINE_Y, "Entry") + p.evaluate(LINE_Y, "Target")) / 2
    view = p.evaluate(VIEW)
    _drag(p, None, 0, dx=-200, y=y)
    assert p.evaluate(VIEW)[0] != view[0]
    assert p.evaluate(f"{CHART}.oiHeld.Stop.options().price") == 10
    srv.server.shutdown()


def test_a_resting_order_s_lines_are_not_dragged(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    _confirmed(s)
    srv, p = _open(s, tmp_path, browser, plan=None)
    y = p.evaluate(LINE_Y, "Stop")
    p.mouse.move(_x(p), y)
    assert p.evaluate("([x, y]) => getComputedStyle(document.elementFromPoint(x, y)).cursor", [_x(p), y]) != "ns-resize"
    _drag(p, "Stop", 30)
    p.wait_for_timeout(300)
    assert p.evaluate(f"{CHART}.oiHeld.Stop.options().price") == 10
    srv.server.shutdown()
