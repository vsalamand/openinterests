"""A CLOSED CHART OPENS ON ITS PERIOD AT EVERY TIMEFRAME (2026-10-08, AVAX #25): switched to
1h or 15m, a plan ended on 7 Oct showed candles of 8 Oct, almost alone on the left — the
switch read up to now and kept the 4h frame. It now reads from sixteen candles before the
plan's start to the candle of its end, keeps none after it, and frames those it drew."""
from __future__ import annotations

import json

import pytest

from openinterests.market import chart
from openinterests.app import market_page as market

H4 = 14400
START = 1791345600                                  # 7 Oct 2026 04:00 UTC, a 4h close
END_MS = (START + 10 * 3600 + 35 * 60) * 1000       # ended 14:35 UTC
NOW = START + 3 * 86400                             # the page opened three days later


def _payload():
    bars = [{"time": START - (120 - i) * H4, "open": 10.0, "high": 10.5, "low": 9.5, "close": 10.2} for i in range(130)]
    p = {"coin": "AVAX", "mode": "pre", "bars": bars, "tf": "4H", "tf_s": H4, "stop": 9.0, "target": 12.0,
         "target_kind": "level", "entry": 10.0, "entry_label": "Plan price", "limit": 10.5, "from": START,
         "dec": 3, "levels": [], "keys": [], "abc": []}
    return chart.closed(p, exit_ms=END_MS)


@pytest.mark.render
@pytest.mark.parametrize("tf,sec", [("1h", 3600), ("15m", 900)])
def test_a_closed_chart_switched_shows_its_period_and_nothing_after(tf, sec):
    playwright = pytest.importorskip("playwright.sync_api")
    p = _payload()
    asked = []

    def serve(route):
        req = json.loads(route.request.post_data)["req"]
        asked.append(req)
        rows = [{"t": t * 1000, "o": "10", "h": "10.6", "l": "9.4", "c": "10.1"}
                for t in range(req["startTime"] // 1000 // sec * sec, NOW, sec)]      # served up to « now »
        route.fulfill(status=200, content_type="application/json", body=json.dumps(rows))
    with playwright.sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={"width": 1280, "height": 900})
        page.route("https://api.hyperliquid.xyz/info", serve)
        page.route("**/lwc.js", lambda r: r.fulfill(status=200, content_type="application/javascript", body=chart.library()))
        page.set_content(f'<!doctype html><base href="http://localhost/">{market.chart_html(p)}')
        page.wait_for_function("document.getElementById('oichart').oiChart")
        page.click(f"#oitf button[data-tf='{tf}']")
        base_first = START - 120 * H4
        page.wait_for_function(f"(function () {{ var d = document.getElementById('oichart').oiChart.oiSeries.data(); "
                               f"return d.length && d[0].time > {base_first}; }})()")
        page.wait_for_timeout(300)
        data = page.evaluate("document.getElementById('oichart').oiChart.oiSeries.data().map(function (k) { return k.time; })")
        visible = page.evaluate("document.getElementById('oichart').oiChart.timeScale().getVisibleRange()")
        b.close()
    last = (END_MS // 1000) // sec * sec
    assert asked[-1]["startTime"] == (START - 16 * sec) * 1000 and asked[-1]["endTime"] == (last + sec) * 1000
    assert data[-1] == last and all(t <= last for t in data)                       # nothing after the end
    assert data[0] == START - 16 * sec
    assert visible["from"] <= data[0] and visible["to"] >= data[-1]                 # framed on what it drew


@pytest.mark.render
def test_an_open_chart_still_reads_up_to_now():
    playwright = pytest.importorskip("playwright.sync_api")
    p = {k: v for k, v in _payload().items() if k not in ("to", "end", "frame")}
    asked = []

    def serve(route):
        asked.append(json.loads(route.request.post_data)["req"])
        route.fulfill(status=200, content_type="application/json", body="[]")
    with playwright.sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page()
        page.route("https://api.hyperliquid.xyz/info", serve)
        page.route("**/lwc.js", lambda r: r.fulfill(status=200, content_type="application/javascript", body=chart.library()))
        page.set_content(f'<!doctype html><base href="http://localhost/">{market.chart_html(p)}')
        page.wait_for_function("document.getElementById('oichart').oiChart")
        page.click("#oitf button[data-tf='1h']")
        page.wait_for_timeout(500)
        b.close()
    one_h = [a for a in asked if a["interval"] == "1h"]
    #: ALL THE HISTORY HYPERLIQUID SERVES (2026-11-25), up to now
    assert one_h and one_h[-1]["endTime"] - one_h[-1]["startTime"] == 3600 * 1000 * 5000
