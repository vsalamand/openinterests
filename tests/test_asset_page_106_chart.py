"""THE ASSET PAGE'S CHART BAR, FRAMING 106, LOT 2 (Vincent, 2026-12-21, on the mock-ups of openinterests-reviews
`106-asset-page`: « j'adore, bravo. Je valide ! »; shots `timeframes-1280`, `charttype-1280`, `heikin-1280`).

- Lightweight Charts 5.4.0, the file npm publishes, its attribution shown as the mock-ups' badge.
- One versioned store (`oi.chart`) reading the eight keys served before it; `oi.tf` still written for the price window.
  A first visit draws EMA 20 and 50, the legend open, a row per indicator (lot 3).
- The bar: favourite intervals and the menu of every interval with its stars; the chart type's one button and its menu
  (Bars, Candles, Hollow candles, Volume candles, Line, Area, Heikin Ashi); Indicators; the camera; fullscreen.
- Heikin Ashi with the real price on the axis, the legend its HA prices only; hollow candles.
- The bottom bar (ranges, date range, UTC clock, %, log, auto) and the countdown under the last price.
- The EMA colours of rule 5: none reuses a meaning.

The page's own functions run in node, as the browser runs them; no browser here (`scripts/test_impact_guard.py`): the
layout is seen on the captures of the pull request."""
from __future__ import annotations

import hashlib
import json
import re

from openinterests.app import asset_page, market_page
from openinterests.market import chart, chart_bar, chart_tools
from tests.test_compact_money_boundary import _fn, _node

LWC_SHA256 = "c46c8cf0ece6dbb2c827220ac3c4f530b839766b3f87ec604c6e4a4587f48cbd"


def _store_js() -> str:
    a = chart.DRAW_JS.index("var OI_STORE = ")
    b = chart.DRAW_JS.index("window.oiStoreGet = oiStoreGet; window.oiStoreSet = oiStoreSet;")
    return chart.DRAW_JS[a:b]


def _browser(items: dict, *, broken: bool = False) -> str:
    """A page's `window` in node: its localStorage holding `items` (or throwing, a private window's)."""
    store = ("var L = {get: function () { throw Error('denied'); }};" if broken else
             "var M = " + json.dumps(items) + ";")
    ls = ("Object.defineProperty(window, 'localStorage', {get: L.get});" if broken else
          "window.localStorage = {getItem: function (k) { return k in M ? M[k] : null; },"
          " setItem: function (k, v) { M[k] = String(v); }, removeItem: function (k) { delete M[k]; }};")
    return "var window = {addEventListener: function () {}};" + store + ls + _store_js()


def run(items: dict, expr: str, *, broken: bool = False):
    return json.loads(_node(_browser(items, broken=broken), expr))


# -- the library -------------------------------------------------------------------------------------------------------

def test_the_library_is_lightweight_charts_5_4_0_as_npm_publishes_it():
    raw = chart.VENDOR.read_bytes()
    assert b"TradingView Lightweight Charts\xe2\x84\xa2 v5.4.0" in raw[:200]
    assert hashlib.sha256(raw).hexdigest() == LWC_SHA256


def test_its_attribution_is_shown_as_the_mock_ups_round_badge():
    assert "attributionLogo: !small" in chart.DRAW_JS, "every chart of a page shows the library's logo link"
    badge = re.search(r"\.tri \.chartbox a#tv-attr-logo\{([^}]*)\}", asset_page.CSS)
    assert badge and "border-radius:50%" in badge.group(1) and "width:28px" in badge.group(1)


# -- the one store -----------------------------------------------------------------------------------------------------

def test_a_first_visit_holds_no_choice_and_draws_ema_20_and_50_the_legend_open():
    assert run({}, "[oiStoreGet('ind', null), oiStoreGet('ct', 'candles'), oiStoreGet('favs', null)]") == [None, "candles", None]
    emas = 'var OI_EMAS = [[20, "a"], [50, "b"], [200, "c"]];'
    assert json.loads(_node(_browser({}) + emas + _fn(chart.SWITCH_JS, "oiIndShown"), "oiIndShown()")) == [20, 50]
    assert 'function lgOpen() { return oiStoreGet("lg", true) !== false; }' in chart.DRAW_JS


def test_the_eight_served_keys_are_read_into_the_one_store():
    old = {"oi.tf": "1h", "oi.ct": "area", "oi.lg": "0", "oi.ind": "[20,200]", "oi.ind3": '{"rsi":1}',
           "oi.ind3h": '{"vr":1}', "oi.ind3r": '{"vr":48}', "oi.candleW": "[[1,20]]"}
    s = run(old, "(oiStoreGet('x'), JSON.parse(window.localStorage.getItem('oi.chart')))")
    assert s["v"] == 1
    assert {k: s[k] for k in ("tf", "ct", "lg", "ind", "ind3", "ind3h", "ind3r", "candleW")} == {
        "tf": "1h", "ct": "area", "lg": False, "ind": [20, 200], "ind3": {"rsi": 1}, "ind3h": {"vr": 1},
        "ind3r": {"vr": 48}, "candleW": [[1, 20]]}
    #: NEVER DELETED: a page of the version before still reads them
    assert run(old, "(oiStoreGet('x'), window.localStorage.getItem('oi.ind'))") == "[20,200]"


def test_the_types_that_became_indicators_read_candles():
    assert run({"oi.ct": "tpo"}, "oiStoreGet('ct')") == "candles"
    assert run({"oi.ct": "svp"}, "oiStoreGet('ct')") == "candles"


def test_the_unit_is_still_written_as_oi_tf_for_the_price_window():
    got = run({}, "(oiStoreSet('tf', '2h'), [window.localStorage.getItem('oi.tf'), oiStoreGet('tf'),"
                  " JSON.parse(window.localStorage.getItem('oi.chart')).tf])")
    assert got == ["2h", "2h", "2h"]


def test_a_key_changed_by_a_page_of_the_version_before_is_applied_removed_meaning_its_default():
    expr = ("(oiStoreGet('x'), oiStoreSet('ind', [50]), OI_STORE_C = null,"
            " window.localStorage.setItem('oi.ind', '[200]'), OI_STORE_C = null, a = oiStoreGet('ind'),"
            " window.localStorage.removeItem('oi.ind'), OI_STORE_C = null, [a, oiStoreGet('ind', 'default')])")
    assert run({"oi.ind": "[20]"}, "(function () { var a; return " + expr + "; })()") == [[200], "default"]
    #: AND A KEY LEFT AS IT WAS NEVER UNDOES A CHOICE MADE SINCE
    assert run({"oi.ind": "[20]"}, "(oiStoreGet('x'), oiStoreSet('ind', [50]), OI_STORE_C = null, oiStoreGet('ind'))") == [50]


def test_storage_unreadable_keeps_every_choice_in_the_page():
    assert run({}, "(oiStoreSet('ct', 'heikin'), [oiStoreGet('ct'), oiStoreGet('ind', 'none')])", broken=True) == [
        "heikin", "none"]


def test_the_indicators_and_the_asset_page_read_the_store():
    from openinterests.market import chart_indicators
    assert 'oiStoreGet(n.replace(/^oi\\./, ""), null)' in chart_indicators.IND_JS
    assert "localStorage" not in chart_indicators.IND_JS + chart.SWITCH_JS + chart_bar.BAR_JS
    assert 'oiStoreGet("tf",null)' in asset_page.SCRIPT and 'localStorage.getItem("oi.tf")' not in asset_page.SCRIPT


# -- Heikin Ashi, hollow candles, the real price on the axis -------------------------------------------------------------

CANDLES = [{"time": 0, "open": 10, "high": 12, "low": 9, "close": 11},
           {"time": 1, "open": 11, "high": 13, "low": 10, "close": 12},
           {"time": 2, "open": 12, "high": 12.5, "low": 9.5, "close": 10}]


def _ha(expr: str):
    return json.loads(_node(_fn(chart.SWITCH_JS, "oiHeikin"), expr))


def test_heikin_ashi_is_tradingview_s_formula():
    ha = _ha("oiHeikin(%s)" % json.dumps(CANDLES))
    assert ha[0] == {"time": 0, "open": 10.5, "high": 12, "low": 9, "close": 10.5}
    assert ha[1] == {"time": 1, "open": 10.5, "high": 13, "low": 10, "close": 11.5}
    assert ha[2]["open"] == 11 and ha[2]["close"] == 11 and ha[2]["high"] == 12.5 and ha[2]["low"] == 9.5
    #: A TICK COMPUTES ONLY THE LAST CANDLE AGAIN, FROM THE ONE BEFORE IT: the same as the whole
    assert _ha("oiHeikin(%s, oiHeikin(%s))" % (json.dumps(CANDLES), json.dumps(CANDLES[:2]))) == ha


def _settings_js(cs=None) -> str:
    """The chart's settings as kept (`cs`), read by the served functions (framing 106, lot 4)."""
    k = chart_tools.KEPT_JS
    return (f"var KEPT = {json.dumps(cs)}; function oiStoreGet(k, d) {{ return k === 'cs' && KEPT ? KEPT : d; }}"
            "function oiRgba(h, a) { return h + '/' + a; }" + k[k.index("var OI_CS0 = "):k.index("//: THE HIGHEST AND THE LOWEST")])


def _chart_js(cs=None) -> str:
    """oiCt with a recording fake chart: its series' options and the series it adds."""
    fns = "".join(_fn(chart.SWITCH_JS, f) for f in ("oiHeikin", "oiLastColour", "oiCtPoint", "oiCt"))
    head = chart.SWITCH_JS[chart.SWITCH_JS.index("var OI_CT = "):chart.SWITCH_JS.index("function oiVcPaint(")]
    return ("var window = {}, T = 'candles', LightweightCharts = {CandlestickSeries: 'candles', BarSeries: 'bars',"
            " AreaSeries: 'area', LineSeries: 'line'};"
            "function oiCtNow() { return T; }"
            "function S(d) { this.d = d || []; this.o = {}; } S.prototype.data = function () { return this.d; };"
            "S.prototype.applyOptions = function (o) { Object.assign(this.o, o); };"
            "S.prototype.setData = function (d) { this.d = d; };"
            f"var main = new S({json.dumps(CANDLES)}), added = [];"
            "var c = {oiSeries: main, addSeries: function (k, o) { var s = new S(); s.kind = k; s.o = o; added.push(s); return s; },"
            " timeScale: function () { return {getVisibleLogicalRange: function () { return null; }}; },"
            " removeSeries: function () {}};" + head + _settings_js(cs) + fns)


def test_heikin_ashi_draws_its_candles_over_the_real_ones_the_real_price_on_the_axis():
    got = json.loads(_node(_chart_js(), "(T = 'heikin', oiCt(c), [main.o, added[0].kind, added[0].o.lastValueVisible,"
                                        " added[0].d, c.oiHa.length])"))
    opts, kind, overlay_label, data, n = got
    assert opts["upColor"] == opts["downColor"] == "rgba(0,0,0,0)", "the real candles drawn transparent"
    #: THE LAST PRICE'S LABEL IS THE REAL CANDLES': the real close, in the real last candle's colour (it fell: 12 -> 10)
    assert opts["priceLineColor"] == "#F0616D"
    assert kind == "candles" and overlay_label is False and n == 3 and data[0]["close"] == 10.5


def test_hollow_candles_draw_a_rising_candle_as_its_outline():
    opts = json.loads(_node(_chart_js(), "(T = 'hollow', oiCt(c), main.o)"))
    assert opts["upColor"] == "rgba(0,0,0,0)" and opts["borderVisible"] is True
    assert opts["borderUpColor"] == "#3DD68C" and opts["downColor"] == "#F0616D"


def test_his_candle_settings_draw_the_parts_and_the_colours_he_keeps():
    """Framing 106, lot 4: no body, a wick of his colour, no border; and coloured on the close before (12 -> 10: down)."""
    o = json.loads(_node(_chart_js({"b": 0, "e": 0, "wu": "#4F86F7"}), "(oiCt(c), main.o)"))
    assert o["upColor"] == o["downColor"] == "rgba(0,0,0,0)" and o["borderVisible"] is False
    assert o["wickUpColor"] == "#4F86F7" and o["wickDownColor"] == "#F0616D"
    d = json.loads(_node(_chart_js({"pc": 1}), "(oiCt(c), main.d)"))
    assert [k["color"] for k in d] == ["#3DD68C", "#3DD68C", "#F0616D"]


def test_on_heikin_ashi_the_legend_says_its_prices_marked_ha_without_the_real_change():
    js = chart.DRAW_JS
    assert "var hb = c.oiHa && c.oiHa[i];" in js and "if (hb) { b = hb; ch = null;" in js
    assert '<span class="oha">HA</span>' in js


# -- the countdown -----------------------------------------------------------------------------------------------------

def test_the_countdown_under_the_last_price_says_the_time_to_the_candle_s_close():
    f = _fn(chart_bar.BAR_JS, "oiCountdown")
    assert json.loads(_node(f, "[oiCountdown(811), oiCountdown(4 * 3600 - 1), oiCountdown(3 * 86400 + 5 * 3600), oiCountdown(-3)]")) == [
        "13:31", "03:59:59", "3d 05h", "00:00"]


def test_the_countdown_is_a_label_of_the_axis_one_label_under_the_last_price_in_its_colour():
    js = (_settings_js() + _fn(chart.SWITCH_JS, "oiLastColour") + "var OI_UP = '#3DD68C', OI_DN = '#F0616D';"
          + "".join(_fn(chart_bar.BAR_JS, f) for f in ("oiCountdown", "oiInk", "oiLastBar", "OiCount"))
          + chart_bar.BAR_JS[chart_bar.BAR_JS.index("OiCount.prototype.priceAxisViews"):
                             chart_bar.BAR_JS.index("//: THE RANGES (TradingView's bottom bar)")]
          + "var now = 1000000; Date.now = function () { return now * 1000; };"
          + "var c = {oiTfS: 14400, oiP: {}, options: function () { return {layout: {fontSize: 12}}; },"
          + " oiSeries: {data: function () { return [{time: now - 3600, open: 5, close: 4}]; },"
          + " priceToCoordinate: function (p) { return 100; }}};"
          + "var v = new OiCount(c).priceAxisViews()[0];")
    got = json.loads(_node(js, "[v.text(), v.coordinate(), v.backColor(), v.textColor(), v.visible(), v.tickVisible()]"))
    assert got == ["03:00:00", 117, "#F0616D", "#FFFFFF", True, False]


# -- the bar and the bottom bar ----------------------------------------------------------------------------------------

def _bar() -> str:
    return market_page.chart_html({"coin": "BTC", "bars": [], "indicators": True})


def test_the_bar_holds_the_favourites_the_interval_menu_with_stars_the_type_indicators_the_camera_and_fullscreen():
    html = _bar()
    bar = html[html.index('<div class="tfrow tvb">'):html.index('<template id="oitfl"')]
    assert re.findall(r'<div class="tfbar" id="oitf">(.*?)</div>', bar)[0].count("data-tf=") == 5
    assert re.findall(r'data-tf="(\w+)"', bar) == ["15m", "1h", "4h", "1d", "1w"]
    names = [re.sub(r"<[^>]+>", "", x) for x in re.findall(r'aria-label="([^"]+)"', bar)]
    for k in ("Intervals", "Chart type", "Take a snapshot", "Fullscreen"):
        assert k in names, (k, names)
    assert 'data-ind aria-haspopup="dialog"' in bar and ">Indicators</button>" in bar
    menu = html[html.index('<template id="oitfl"'):html.index("</template>", html.index('<template id="oitfl"'))]
    assert re.findall(r'<div class="tvg">(\w+)</div>', menu) == ["Minutes", "Hours", "Days"]
    chips = re.findall(r'class="tfc([^"]*)" data-tfl="(\w+)"', menu)
    assert [t for _c, t in chips] == ["1m", "3m", "5m", "15m", "30m", "1h", "2h", "4h", "8h", "12h", "1d", "1w"]
    assert [t for c, t in chips if "fav" in c] == ["15m", "1h", "4h", "1d", "1w"]
    assert menu.count('class="tfst"') == 12


def test_the_chart_type_menu_is_the_mock_up_s():
    html = _bar()
    menu = html[html.index('<template id="oictl"'):]
    menu = menu[:menu.index("</template>")]
    rows = re.findall(r'data-ct="(\w+)".*?</svg>([^<]+)</span>', menu)
    assert rows == [("bars", "Bars"), ("candles", "Candles"), ("hollow", "Hollow candles"),
                    ("vcandles", "Volume candles"), ("line", "Line"), ("area", "Area"), ("heikin", "Heikin Ashi")]
    assert menu.count('<hr class="ctsep">') == 2
    assert [k for k, _n in rows] == json.loads(re.search(r"var OI_CT = (\[[^\]]*\])", chart.SWITCH_JS).group(1))


def test_the_bottom_bar_ranges_date_range_clock_percent_log_auto():
    html = _bar()
    bb = html[html.index('<div class="cbb"'):html.index('<template id="oirng"')]
    assert re.findall(r'data-rng="(\w+)"', bb) == ["1D", "5D", "1M", "3M", "6M", "1Y", "All"]
    assert 'data-sheet="oirng"' in bb and 'id="oiclk"' in bb
    assert re.findall(r'data-scale="(\w+)"', bb) == ["pct", "log"] and "data-auto" in bb
    #: ON A PHONE, A AND L OVER THE CHART
    assert '<div class="cab" data-noshot>' in html
    #: EACH RANGE SETS ITS INTERVAL (TradingView's rule; Hyperliquid keeps 5,000 candles of each)
    assert {k: tf for k, tf, _s in chart_bar.RANGES} == {"1D": "1m", "5D": "5m", "1M": "30m", "3M": "1h", "6M": "2h",
                                                        "1Y": "1d", "All": "1w"}
    for k, tf, s in chart_bar.RANGES:
        if s:
            assert s / {"1m": 60, "5m": 300, "30m": 1800, "1h": 3600, "2h": 7200, "1d": 86400}[tf] <= 5000, k


def test_a_page_without_the_asset_page_s_tools_has_no_bottom_bar():
    assert "oicbb" not in market_page.chart_html({"coin": "BTC", "bars": []})


def test_the_ranges_draw_the_span_back_from_now_once_the_candles_cover_it():
    #: THE CLOCK FROZEN (full proof 51020811932: a millisecond between the candles' `now` and the function's own
    #: `Date.now()` put the candle at exactly `now - span` out of the span, `from` 3 for 2)
    js = (_fn(chart_bar.BAR_JS, "oiRangeApply")
          + "var T0 = Date.now(); Date.now = function () { return T0; };"
          + "var OI_WANT = {tf: '1h', span: 7200, until: Date.now() + 1000}, now = Date.now() / 1000, got = null;"
          + "var document = {querySelector: function () { return {dataset: {tf: '1h'}}; }};"
          + "var d = [0, 1, 2, 3, 4].map(function (i) { return {time: now - (4 - i) * 3600}; });"
          + "var c = {oiSeries: {data: function () { return d; }}, timeScale: function () { return {"
          + " options: function () { return {rightOffset: 10}; }, setVisibleLogicalRange: function (r) { got = r; }}; }};")
    assert json.loads(_node(js, "(oiRangeApply(c), [got, OI_WANT])")) == [{"from": 2, "to": 14}, None]


# -- the EMA colours (rule 5 of the axis) ------------------------------------------------------------------------------

def test_no_ema_colour_reuses_a_meaning():
    assert chart.EMA_COLOURS == {20: "#7FD4FF", 50: "#3B6EF5", 200: "#C9CDD4", 800: "#A78BFA"}
    taken = {"#3DD68C", "#F0616D", "#E9B44C", "#2DD4BF", "#F472B6"}
    assert not taken & set(chart.EMA_COLOURS.values())
