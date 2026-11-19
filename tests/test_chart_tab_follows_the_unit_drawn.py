"""THE CHART'S TAB SAYS THE UNIT DRAWN (independent review of 54c1f15a, 2026-10-20): a page opening on its 1H unit
whose 1H candles cannot be read draws its 4h ones — the 4H tab is then the selected one, never the 1H over 4h candles.
In a real browser, Hyperliquid unreachable."""
from __future__ import annotations

import re

import pytest

from openinterests.research.momentum_breakout import chart
from openinterests.app import market_page as market


@pytest.mark.render
def test_a_failed_read_leaves_the_tab_of_the_unit_drawn_selected():
    playwright = pytest.importorskip("playwright.sync_api")
    close = 1_790_000_000_000 // 14_400_000 * 14_400_000
    bars = [{"t": close - (60 - i) * 14_400_000, "o": "3.3", "h": "3.5", "l": "3.2", "c": str(3.3 + i / 400)}
            for i in range(60)]
    from openinterests.research import recommendations as recs
    from tests.test_recommendations_trader import a_rec
    f = recs.as_fiche(a_rec(close // 1000), now_ms=close)
    p = dict(chart.payload(f, bars, mode="pre", until_ms=close), open_tf="1h", net="main")
    page = ('<!doctype html><html><head><meta charset="utf-8"></head><body>' + market.chart_html(p) + "</body></html>")
    with playwright.sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.route(re.compile(r"https://.*"), lambda r: r.abort())                     # Hyperliquid unreachable
        pg.route("http://oi.test/lwc.js", lambda r: r.fulfill(status=200, content_type="application/javascript",
                                                               body=chart.library()))
        pg.route("http://oi.test/", lambda r: r.fulfill(status=200, content_type="text/html", body=page))
        pg.goto("http://oi.test/")
        pg.wait_for_timeout(1500)
        on = pg.eval_on_selector_all("#oitf button.on", "bs => bs.map(b => b.dataset.tf)")
        b.close()
    assert errors == [] and on == ["4h"]
