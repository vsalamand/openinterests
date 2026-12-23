"""THE ASSET PAGE'S CHART BAR IN A REAL BROWSER, FRAMING 106, LOT 2 (the independent review of #1818, head dbfc4801): the
journeys its favourites, its fullscreen and its Heikin Ashi could break.

- A page opened on an interval that is no favourite (a Daily idea, 1d unstarred) draws its chart on it.
- The favourites are the asset page's bar alone: a plan's or a position's chart keeps its five buttons.
- In the overlay fullscreen (an iPhone, or the browser's refused), the interval menu opens over it and changes the
  interval: on a phone it is the only way to.
- On Heikin Ashi the legend says the HA candle of the price just received, never the one before it."""
from __future__ import annotations

import json
import re

import pytest

from openinterests.app import market_page as market
from openinterests.market import chart
from tests.test_asset_page import Served, browser, scene  # noqa: F401 — the fixture
from tests.test_chart_network_without_candles import MAIN, candles, payload
from tests.test_chart_unit_fallback import Reads
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

pytestmark = [pytest.mark.render, pytest.mark.journey]
PAGE = "http://oi.test/"
SEC = dict((tf, s) for _, tf, s in chart.TIMEFRAMES)


def _chart(browser, p, store: dict):
    """The chart of `p` alone on a page, Mainnet's candles answered at every interval, the chart's store as `store`."""
    page = browser.new_page(viewport={"width": 1280, "height": 900})

    def info(route):
        req = json.loads(route.request.post_data)["req"]
        route.fulfill(status=200, content_type="application/json", body=json.dumps(candles(req, SEC[req["interval"]])))
    page.route(MAIN, info)
    page.route("**/lwc.js", lambda r: r.fulfill(status=200, content_type="application/javascript", body=chart.library()))
    page.route(PAGE, lambda r: r.fulfill(status=200, content_type="text/html",
                                         body=f'<!doctype html><base href="{PAGE}">{market.chart_html(p)}'))
    page.route(re.compile(r"^(?!http://oi\.test/|https://api\.hyperliquid\.xyz/).*"), lambda r: r.abort())
    page.add_init_script(f"try{{localStorage.setItem('oi.chart', {json.dumps(json.dumps(store))});}}catch(e){{}}")
    page.goto(PAGE)
    page.wait_for_function("document.getElementById('oichart').oiChart")
    return page


def _asset(**kw) -> dict:
    return dict(payload(), net="main", indicators=True, legend=True, **kw)


def test_an_asset_page_opened_on_an_interval_that_is_no_favourite_draws_it(browser):
    page = _chart(browser, _asset(open_tf="1d"), {"v": 1, "seen": {}, "favs": ["15m", "1h", "4h", "1w"]})
    page.wait_for_function("document.getElementById('oichart').oiChart.oiTfS === 86400", timeout=8000)
    assert page.get_attribute("#oitf button.on", "data-tf") == "1d"
    page.close()


def test_a_plan_s_chart_keeps_its_five_buttons_whatever_was_starred_on_the_asset_page(browser):
    page = _chart(browser, dict(payload(), net="main"), {"v": 1, "seen": {}, "favs": ["4h"]})
    tfs = "[...document.querySelectorAll('#oitf button[data-tf]')].map(b => b.dataset.tf)"
    before = page.evaluate(tfs)
    assert before == ["15m", "1h", "4h", "1d", "1w"]
    for tf, s in (("1h", 3600), ("1d", 86400)):
        page.click(f'#oitf [data-tf="{tf}"]')
        page.wait_for_function(f"document.getElementById('oichart').oiChart.oiTfS === {s}", timeout=8000)
        assert page.evaluate(tfs) == before
    page.close()


def test_on_heikin_ashi_the_legend_says_the_candle_of_the_price_just_received(browser):
    page = _chart(browser, _asset(open_tf="4h"), {"v": 1, "seen": {}, "ct": "heikin", "lg": True})
    c = "document.getElementById('oichart').oiChart"
    page.wait_for_function(f"{c}.oiHa && {c}.oiSeries.data().slice(-1)[0].time > Date.now() / 1000 - 86400",
                           timeout=8000)
    page.evaluate("document.dispatchEvent(new CustomEvent('oi-mid', {detail: {net: 'main', mids: {ZEC: '1300'}}}))")
    ha = page.evaluate(f"{c}.oiHa[{c}.oiHa.length - 1].close")
    legend = page.inner_text("#oichart .ohlc")
    assert "HA" in legend
    said = float(re.search(r"\bC \$([\d,.]+)", legend).group(1).replace(",", ""))
    assert ha > 1210 and abs(said - ha) < 0.6, (legend, ha)
    page.close()


def test_in_the_overlay_fullscreen_a_phone_changes_its_interval_through_the_menu(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 400, "height": 760}, has_touch=True, is_mobile=True)
    Reads(p, serve=True)
    #: AN IPHONE: no Fullscreen API for an element, the chart's own overlay
    p.add_init_script("Element.prototype.requestFullscreen = undefined; Element.prototype.webkitRequestFullscreen = undefined;")
    p.goto(srv.url())
    p.wait_for_function("document.getElementById('oichart').oiChart", timeout=15000)
    p.tap(".tvb [data-full]")
    p.wait_for_selector(".chartcard.oifull")
    p.tap(".tvb .tfdd")
    chip = '.cpop [data-tfl="1h"]'
    p.wait_for_selector(chip)
    on_top = p.evaluate(f"""() => {{ const b = document.querySelector('{chip}'), r = b.getBoundingClientRect();
        return b.contains(document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2)); }}""")
    assert on_top, "the interval menu opened under the overlay"
    p.tap(chip)
    p.wait_for_function("document.getElementById('oichart').oiChart.oiTfS === 3600", timeout=8000)
    assert p.locator(".chartcard.oifull").count() == 1
    srv.server.shutdown()


def test_volume_s_visibility_is_judged_at_the_unit_drawn_and_its_eye_says_what_it_does(browser):
    """The review of 06fe11754 (lot 3): Volume unchecked on Days was drawn on D and hidden back on 4h, judged at the unit
    of the chart before; its eye said « Show » while it was the Visibility that hid it."""
    page = _chart(browser, _asset(open_tf="4h"), {"v": 1, "seen": {}, "indp": {"vol": {"v": {"d": {"a": 1, "b": 366, "off": True}}}, "rsi": None}})
    for tf, shown in (("4h", True), ("1d", False), ("4h", True), ("1d", False)):
        page.click(f'#oitf [data-tf="{tf}"]')
        page.wait_for_function(f"(c => c && c.oiTfS === {SEC[tf]} && c.oiP)(document.getElementById('oichart').oiChart)", timeout=8000)
        assert page.evaluate("document.getElementById('oichart').oiChart.oiVol.options().visible") is shown, tf
        assert page.get_attribute('.ilg[data-lk="vol"] [data-i3="eye"]', "aria-label").startswith("Hide")
    page.close()


# -- the drawing bar and the chart's settings (framing 106, lots 4 and 5) ----------------------------------------------

DRAWN = "oiDrState().d"


@pytest.fixture()
def served(tmp_path, sdk_types, browser):  # noqa: F811
    """The asset page itself, its style with it: `served(unit)` opens it at 1280."""
    s = scene(tmp_path)
    srv, pages = Served(s, tmp_path), []

    def open_(tf, **kw):
        p = browser.new_page(viewport={"width": 1280, "height": 900}, service_workers="block", **kw)
        pages.append(p)
        Reads(p, serve=True)
        p.goto(srv.url())
        p.wait_for_function("(c => c && c.oiSeries.data().length)(document.getElementById('oichart').oiChart)", timeout=15000)
        if tf != "4h":
            p.click(f'#oitf [data-tf="{tf}"]')
            p.wait_for_function(f"document.getElementById('oichart').oiChart.oiTfS === {SEC[tf]}", timeout=8000)
        return p
    yield open_
    for p in pages:
        p.close()
    srv.server.shutdown()


def _at(page, x, y):
    """The point at these shares of the price pane."""
    r = page.evaluate("(c => { const b = c.chartElement().getBoundingClientRect(), z = c.paneSize();"
                      " return [b.left, b.top, z.width, z.height]; })(document.getElementById('oichart').oiChart)")
    return r[0] + r[2] * x, r[1] + r[3] * y


def _drag(page, a, b):
    page.mouse.move(*_at(page, *a))
    page.mouse.down()
    page.mouse.move(*_at(page, *b), steps=5)
    page.mouse.up()


def test_a_trend_line_drawn_moved_undone_and_kept_for_its_asset_the_chart_still(served):
    page = served("4h")
    view = "JSON.stringify(document.getElementById('oichart').oiChart.timeScale().getVisibleLogicalRange())"
    #: THE TOOLS ARE SET UP ON THE FIRST USE, never before
    assert page.evaluate("!window.oiDt")
    page.click('#oidb [data-dt="lines"]')
    page.wait_for_function("window.oiDt && oiDrState().tool === 'trend'")
    before = page.evaluate(view)
    _drag(page, (.3, .6), (.6, .3))
    page.wait_for_function(f"{DRAWN}.length === 1 && oiDrState().tool === 'cross'")
    assert page.evaluate(view) == before, "drawing never moves the chart"
    first = page.evaluate(f"{DRAWN}[0].p")
    _drag(page, (.45, .45), (.45, .55))
    page.wait_for_function(f"{DRAWN}[0].p[0].v < {first[0]['v']}")
    page.keyboard.press("Control+z")
    page.wait_for_function(f"{DRAWN}[0].p[0].v === {first[0]['v']}")
    #: KEPT FOR THIS ASSET ALONE, read again with the page
    key = page.evaluate("oiDrKey(document.getElementById('oichart').oiChart)")
    assert key.startswith("oi.dr.") and len(json.loads(page.evaluate(f"localStorage.getItem('{key}')"))) == 1
    page.reload()
    page.wait_for_function(f"window.oiDrState && {DRAWN}.length === 1", timeout=8000)
    page.mouse.click(*_at(page, .45, .45))
    page.keyboard.press("Delete")
    page.wait_for_function(f"{DRAWN}.length === 0")


def test_a_locked_drawing_stays_and_a_key_typed_in_a_field_never_removes_one(served):
    page = served("4h")
    page.keyboard.press("Alt+KeyH")
    page.wait_for_function("window.oiDt && oiDrState().tool === 'hline'")
    page.mouse.click(*_at(page, .5, .4))
    page.wait_for_function(f"{DRAWN}.length === 1")
    v = page.evaluate(f"{DRAWN}[0].p[0].v")
    page.click('#oidb [data-dt="dlk"]')
    _drag(page, (.5, .4), (.5, .6))
    assert page.evaluate(f"{DRAWN}[0].p[0].v") == v
    page.click('#oidb [data-dt="dlk"]')
    page.click(".indb")
    page.fill(".iq input", "rsi")
    page.keyboard.press("Backspace")
    assert page.evaluate(f"{DRAWN}.length") == 1


def test_the_settings_apply_live_cancel_gives_back_what_was_and_ok_keeps(served):
    page = served("4h")
    up = "document.getElementById('oichart').oiChart.oiSeries.options().upColor"
    was = page.evaluate(up)
    for end, then in (("cancel", was), ("ok", "#4F86F7")):
        page.click(".tvb [data-cset]")
        page.click('.cset [data-csw="bu"]')
        page.click('.cset [data-v="#4F86F7"]')
        assert page.evaluate(up) == "#4F86F7"
        page.click(f'.cset [data-sx="{end}"]:not(.dx)')
        page.wait_for_function("!document.querySelector('.cset')")
        assert page.evaluate(up) == then
    page.reload()
    page.wait_for_function(f"document.getElementById('oichart').oiChart && {up} === '#4F86F7'")


def test_the_clock_pressed_puts_the_axis_in_local_time_a_day_changing_at_its_own_midnight(served):
    page = served("1h", timezone_id="Asia/Tokyo")
    c = "document.getElementById('oichart').oiChart"
    page.click("#oiclk")
    page.wait_for_function("document.getElementById('oiclk').textContent.endsWith('UTC+9')")
    page.wait_for_function(f"{c} && {c}.oiSeries.data().length")
    #: THE LIBRARY'S OWN WEIGHTS (`fillWeightsForPoints`), on the points it holds: a day's mark at Tokyo's midnight
    page.evaluate("""() => { const L = Object.assign({}, LightweightCharts), make = L.createChartEx;
        window.OI_W = []; window.LightweightCharts = L;
        L.createChartEx = (el, b, o) => { const f = b.fillWeightsForPoints;
          b.fillWeightsForPoints = (p, i) => { f.call(b, p, i); window.OI_W = p; }; return make(el, b, o); };
        document.getElementById('oichart').oiRedraw(); }""")
    page.wait_for_function("window.OI_W.length > 48", timeout=8000)
    got = page.evaluate("OI_W.filter(x => x.timeWeight >= 50).map(x => new Date(x.originalTime * 1000).getUTCHours())")
    assert len(got) >= 2 and set(got[1:]) == {15}, got
    assert page.evaluate("oiTzTick(Date.UTC(2026, 11, 21, 15) / 1000, 2)") == "22"
    assert page.evaluate("oiTzTime(Date.UTC(2026, 11, 21, 15) / 1000)") == "Tue 22 Dec '26 00:00"


def test_escape_still_closes_the_table_after_a_drawing_and_the_values_on_the_scale_apply_to_an_open_pane(served):
    page = served("4h")
    page.click('#oidb [data-dt="lines"]')
    page.wait_for_function("window.oiDt && oiDrState().tool === 'trend'")
    _drag(page, (.3, .6), (.6, .3))
    page.keyboard.press("Escape")
    page.wait_for_function("!oiDrState().sel")
    page.click('.dpos .btabs [data-tab="Positions"]')
    page.wait_for_selector(".dpos.open")
    page.keyboard.press("Escape")
    page.wait_for_function("!document.querySelector('.dpos.open')", timeout=3000)
    page.evaluate("oiI3Set('rsi', true)")
    tag = "(c => c.oiRsi && c.oiRsi.options().lastValueVisible)(document.getElementById('oichart').oiChart)"
    page.wait_for_function(f"{tag} === false")
    page.click(".tvb [data-cset]")
    assert page.get_attribute(".tvb [data-cset]", "aria-pressed") == "true"
    page.click(".cset [data-tab=Scales]")
    page.click('.cset [data-cs="iv"]')
    #: a pane under 60 px keeps its curve alone, whatever the setting
    page.wait_for_function(f"{tag} === !document.getElementById('oichart').oiChart.oiRsi.oiSm")
    assert page.evaluate(tag) is True
    page.click('.cset [data-cs="iv"]')
    page.wait_for_function(f"{tag} === false")
