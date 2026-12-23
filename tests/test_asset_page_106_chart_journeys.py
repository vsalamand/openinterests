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
