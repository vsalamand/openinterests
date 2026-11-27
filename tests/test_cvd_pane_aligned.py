"""THE CVD PANE ON THE PRICE CHART'S BARS (Vincent, 2026-10-15, on #975): the same instants at the same horizontal
positions — the pane's points are the price chart's bar times, a value where the CVD is known and a whitespace bar
where it is not (a venue's gap, a candle Coinbase lacks, the forming candle), never interpolated nor collapsed —; zoom
and pan synchronised both ways on the logical range, both price scales of one width; each segment green when the CVD
rises, red when it falls, whatever its side of zero. One rule for every page that carries the pane (`chart.CVD_JS`)."""
from __future__ import annotations

import json

import pytest

from openinterests.market import chart
from openinterests.app import market_page as market

H4 = 14400
UP, DOWN, FLAT = "#4ADE80", "#FB7185", "#9A9A96"         # the candles' palette; the pane's neutral line


def kl(t, quote, taker_quote):
    """A Binance kline at `t` seconds: 7 quote volume, 10 taker buy quote."""
    ms = t * 1000
    return [ms, "1", "1", "1", "1", "0", ms + H4 * 1000 - 1, str(quote), 0, "0", str(taker_quote), "0"]


def _series(times, rows, now_s, cb):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page()
        page.set_content("<script>" + chart.CVD_JS + "</script>")
        got = page.evaluate(f"oiCvdSeries({json.dumps(times)}, {json.dumps(rows)}, {now_s * 1000}, "
                            f"{json.dumps(cb)}, {H4})")
        b.close()
    return got


@pytest.mark.render
def test_every_bar_of_the_price_chart_has_its_point_a_gap_stays_a_whitespace_bar():
    times = [i * H4 for i in range(8)]
    #: Binance: +20, +40, −40, candle 3 not served, +60, 0, candle 6 still forming, candle 7 not read
    rows = [kl(0, 100, 60), kl(H4, 100, 70), kl(2 * H4, 100, 30), kl(4 * H4, 100, 80), kl(5 * H4, 100, 50),
            kl(6 * H4, 1e9, 1e9)]
    got = _series(times, rows, 6 * H4 + 60, None)
    assert got == {"agg": False, "data": [
        {"time": 0, "value": 20, "color": FLAT}, {"time": H4, "value": 60, "color": UP},
        {"time": 2 * H4, "value": 20, "color": DOWN}, {"time": 3 * H4},
        {"time": 4 * H4, "value": 80, "color": FLAT}, {"time": 5 * H4, "value": 80, "color": FLAT},
        {"time": 6 * H4}, {"time": 7 * H4}]}


#: BINANCE SPOT ALONE UNLESS BOTH VENUES COVER THE WHOLE LOADED RANGE (Vincent, 2026-10-16: Coinbase collected since
#: 2026-10-14 17:00 UTC, the 4H pane drew its last two days only and looked cut): the aggregate only when the venues'
#: common run holds every closed bar Binance spot holds; else Binance spot alone, every bar — never two sources in one
#: cumulative curve
BINANCE_ALONE = [{"time": i * H4, "value": 20 * (i + 1), "color": FLAT if i == 0 else UP} for i in range(6)]


@pytest.mark.render
@pytest.mark.parametrize("flows", [[100, None, 1, 2, -50],            # a hole at 1; 5 not collected
                                   [None, None, None, 1, 2, 3],       # the last three closes only
                                   [1, 2, 3, 4, 5]])                  # all but the last close
def test_a_common_coverage_short_of_the_loaded_range_is_binance_spot_alone_on_every_bar(flows):
    times = [i * H4 for i in range(7)]
    rows = [kl(i * H4, 100, 60) for i in range(6)] + [kl(6 * H4, 1e9, 1e9)]        # +20 each, the last forming
    got = _series(times, rows, 6 * H4 + 60, {"14400": {"from": 0, "flows": flows}})
    assert got == {"agg": False, "data": BINANCE_ALONE + [{"time": 6 * H4}]}


@pytest.mark.render
def test_a_common_coverage_of_every_loaded_bar_is_the_aggregate():
    times = [i * H4 for i in range(7)]
    rows = [kl(i * H4, 100, 60) for i in range(6)] + [kl(6 * H4, 1e9, 1e9)]        # +20 each, the last forming
    #: Coinbase on every closed bar; a bar before Binance spot's first one is no part of the range it draws
    got = _series([-H4] + times, rows, 6 * H4 + 60, {"14400": {"from": 0, "flows": [100, 1, 2, -50, 0, 7, 9]}})
    assert got == {"agg": True, "data": [
        {"time": -H4}, {"time": 0, "value": 120, "color": FLAT}, {"time": H4, "value": 141, "color": UP},
        {"time": 2 * H4, "value": 163, "color": UP}, {"time": 3 * H4, "value": 133, "color": DOWN},
        {"time": 4 * H4, "value": 153, "color": UP}, {"time": 5 * H4, "value": 180, "color": UP},
        {"time": 6 * H4}]}


START = 1791345600                                   # 7 Oct 2026 04:00 UTC


def _payload():
    bars = [{"time": START - (130 - i) * H4, "open": 10.0, "high": 10.5, "low": 9.5, "close": 10.2} for i in range(130)]
    return {"coin": "ZRO", "mode": "pre", "bars": bars, "tf": "4H", "tf_s": H4, "stop": 9.0, "target": 12.0,
            "target_kind": "level", "entry": 10.0, "entry_label": "Plan price", "limit": 10.5, "from": START - 3 * H4,
            "dec": 3, "levels": [], "keys": [], "abc": [], "net": "main", "cvd": {"symbol": "ZROUSDT", "coinbase": None}}


@pytest.mark.render
@pytest.mark.parametrize("width", [400, 1280])
def test_zoom_and_pan_keep_both_panes_on_the_same_bars(width):
    from playwright.sync_api import sync_playwright
    p = _payload()
    rows = [kl(b["time"], 100, 50 + (i % 7) * 5) for i, b in enumerate(p["bars"][75:])]   # Binance from bar 75 on
    css = ".chartbox{height:300px}.cvdbox{height:120px}"
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={"width": width, "height": 900})
        page.route("https://api.hyperliquid.xyz/info", lambda r: r.fulfill(status=200, content_type="application/json",
                                                                         body="[]"))
        page.route("https://data-api.binance.vision/**", lambda r: r.fulfill(status=200, content_type="application/json",
                                                                   body=json.dumps(rows)))
        page.route("**/lwc.js", lambda r: r.fulfill(status=200, content_type="application/javascript",
                                                   body=chart.library()))
        page.set_content(f'<!doctype html><base href="http://localhost/"><style>{css}</style>{market.chart_html(p)}')
        page.wait_for_function("document.getElementById('oicvd').oiCvdChart")
        page.wait_for_timeout(300)
        state = """(function () { var m = document.getElementById('oichart').oiChart,
            c = document.getElementById('oicvd').oiCvdChart, t = %d;
          return {m: m.timeScale().getVisibleLogicalRange(), c: c.timeScale().getVisibleLogicalRange(),
                  xm: m.timeScale().timeToCoordinate(t), xc: c.timeScale().timeToCoordinate(t),
                  wm: m.priceScale('right').width(), wc: c.priceScale('right').width(),
                  //: a bar the pane holds as whitespace (Binance from bar 75 on) sits on the same x too
                  xm0: m.timeScale().timeToCoordinate(%d), xc0: c.timeScale().timeToCoordinate(%d)}; })()"""
        seen = {}
        for step, act in (("open", None),
                          ("zoom", "document.getElementById('oichart').oiChart.timeScale()"
                                   ".setVisibleLogicalRange({from: 80, to: 125})"),
                          ("pan", "document.getElementById('oicvd').oiCvdChart.timeScale()"
                                  ".setVisibleLogicalRange({from: 60, to: 105})")):
            if act:
                page.evaluate(act)
                page.wait_for_timeout(300)
            seen[step] = page.evaluate(state % (p["bars"][100]["time"], p["bars"][70]["time"],
                                                p["bars"][70]["time"]))
        b.close()
    for step, s in seen.items():
        assert s["xm0"] is not None and abs(s["xm0"] - s["xc0"]) < 0.5, step
        assert abs(s["m"]["from"] - s["c"]["from"]) < 1e-6 and abs(s["m"]["to"] - s["c"]["to"]) < 1e-6, step
        assert s["xm"] is not None and abs(s["xm"] - s["xc"]) < 0.5, step     # the same instant, the same x
        assert s["wm"] == s["wc"], step                              # both plots of one width
    assert abs(seen["zoom"]["c"]["from"] - 80) < 1e-6 and abs(seen["pan"]["m"]["from"] - 60) < 1e-6


def test_the_pane_scrolls_and_scales_and_links_both_ways():
    js = chart.CVD_JS
    assert "subscribeVisibleLogicalRangeChange" in js and "minimumWidth" in js and "oiCvdSeries(" in js
    assert "handleScroll: true" in js and "handleScale: true" in js


#: THE LINE'S COLOURED PIXELS in the pane's canvas: the first column holding one, how many columns, and where the
#: line's first bar is, in canvas pixels
INK = """(function () { var cv = document.querySelectorAll('#oicvd canvas')[0], g = cv.getContext('2d'),
  d = g.getImageData(0, 0, cv.width, cv.height).data, xs = [];
  for (var x = 0; x < cv.width; x++) { for (var y = 0; y < cv.height; y++) { var i = (y * cv.width + x) * 4;
    if (Math.abs(d[i] - d[i + 1]) > 40) { xs.push(x); break; } } }
  var c = document.getElementById('oicvd').oiCvdChart, e = c.oiCvdSeries.data();
  return {first: xs.length ? xs[0] : null, n: xs.length,
          at: c.timeScale().timeToCoordinate(e[0].time) * cv.width / c.paneSize().width}; })()"""


@pytest.mark.render
def test_the_line_is_drawn_under_its_own_bars_only_even_panned_off_them():
    from playwright.sync_api import sync_playwright
    p = _payload()
    rows = [kl(b["time"], 100, 50 + (i % 7) * 5) for i, b in enumerate(p["bars"][75:])]   # Binance from bar 75 on
    css = ".chartbox{height:300px}.cvdbox{height:120px}"
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={"width": 700, "height": 900})
        page.route("https://api.hyperliquid.xyz/info", lambda r: r.fulfill(status=200, content_type="application/json",
                                                                         body="[]"))
        page.route("https://data-api.binance.vision/**", lambda r: r.fulfill(status=200, content_type="application/json",
                                                                   body=json.dumps(rows)))
        page.route("**/lwc.js", lambda r: r.fulfill(status=200, content_type="application/javascript",
                                                   body=chart.library()))
        page.set_content(f'<!doctype html><base href="http://localhost/"><style>{css}</style>{market.chart_html(p)}')
        page.wait_for_function("document.getElementById('oicvd').oiCvdChart")
        page.wait_for_timeout(300)
        seen = {}
        for name, rng in (("across", "{from: 50, to: 110}"), ("before", "{from: 5, to: 65}"),
                          ("back", "{from: 60, to: 120}")):
            page.evaluate(f"document.getElementById('oichart').oiChart.timeScale().setVisibleLogicalRange({rng})")
            page.wait_for_timeout(300)
            seen[name] = page.evaluate(INK)
        b.close()
    for name in ("across", "back"):                      # the line starts at its first bar, never left of it
        assert seen[name]["n"] > 0 and seen[name]["first"] >= seen[name]["at"] - 3, (name, seen[name])
    assert seen["before"]["n"] == 0, seen["before"]      # panned off its bars: nothing drawn, never a stale line


@pytest.mark.render
@pytest.mark.parametrize("width", [400, 1280])
@pytest.mark.parametrize("since, name", [(118, "CVD · Binance spot · 4H"),               # Coinbase two days only
                                         (0, "CVD · Binance spot + Coinbase · 4H")])     # Coinbase on every bar
def test_the_pane_spans_the_chart_s_whole_range_named_by_the_venues_it_sums(width, since, name):
    """The 4H pane of a page whose Coinbase flows cover the last two days only (2026-10-16): Binance spot alone from
    the first loaded bar to the last closed one, its watermark naming it; the aggregate once Coinbase covers every
    bar — the panes aligned either way."""
    from playwright.sync_api import sync_playwright
    p = _payload()
    p["cvd"]["coinbase"] = {"14400": {"from": p["bars"][since]["time"] * 1000, "flows": [5.0] * (130 - since)}}
    rows = [kl(b["time"], 100, 50 + (i % 7) * 5) for i, b in enumerate(p["bars"])]
    css = ".chartbox{height:300px}.cvdbox{height:120px}"
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={"width": width, "height": 900})
        page.route("https://api.hyperliquid.xyz/info", lambda r: r.fulfill(status=200, content_type="application/json",
                                                                         body="[]"))
        page.route("https://data-api.binance.vision/**", lambda r: r.fulfill(status=200, content_type="application/json",
                                                                   body=json.dumps(rows)))
        page.route("**/lwc.js", lambda r: r.fulfill(status=200, content_type="application/javascript",
                                                   body=chart.library()))
        page.set_content(f'<!doctype html><base href="http://localhost/"><style>{css}</style>{market.chart_html(p)}')
        page.wait_for_function("document.getElementById('oicvd').oiCvdChart")
        page.wait_for_timeout(300)
        got = page.evaluate("""(function () { var m = document.getElementById('oichart').oiChart,
            c = document.getElementById('oicvd').oiCvdChart, e = c.oiCvdSeries.data().filter(function (x) {
              return x.value !== undefined; }), t0 = %d, t1 = %d;
          return {name: c.oiCvdName, n: e.length, first: e[0].time, last: e[e.length - 1].time,
                  x0: [m.timeScale().timeToCoordinate(t0), c.timeScale().timeToCoordinate(t0)],
                  x1: [m.timeScale().timeToCoordinate(t1), c.timeScale().timeToCoordinate(t1)]}; })()"""
                            % (p["bars"][100]["time"], p["bars"][125]["time"]))
        b.close()
    assert got["name"] == name
    assert (got["n"], got["first"], got["last"]) == (130, p["bars"][0]["time"], p["bars"][-1]["time"])
    for xm, xc in (got["x0"], got["x1"]):
        assert xm is not None and abs(xm - xc) < 0.5
