"""THE SPOT CVD UNDER THE PRICE CHART (Vincent, 2026-10-14, validated with the product designer's amendments): a pane
on the chart's time axis and timeframe, cumulative from the first loaded candle of that timeframe, its last point the
last CLOSED candle, one neutral line, a dashed zero, values only on the axis, the watermark « CVD · Binance spot ·
4H »; read by the browser from Binance spot's public klines; hidden without a Binance spot pair. The tile: « CVD 24h ·
Binance spot », « −$2.0M · −8 % of volume »."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D

import pytest

from openinterests.market import chart
from openinterests.app import trade_view
from openinterests.app import market_page as market

NOW = 1791898800000
H4 = 4 * 3_600_000


def test_the_tile_reads_the_delta_and_its_share_of_the_window_s_volume():
    spot = {"covered": True, "cvd": {"usd": "-2012345", "volume": "25700000", "close_ms": NOW // H4 * H4},
            "book": None}
    page = trade_view.context(spot, None, venues="Binance, Coinbase", cvd_source="Binance spot", at_ms=NOW, now_ms=NOW)
    t = [x.strip() for x in re.sub(r"<[^>]+>", "|", page).split("|") if x.strip()]
    assert t[1:4] == ["CVD 24h", "−$2.0M", "−8% of volume"]
    assert '<b class="neg">−$2.0M <em>−8% of volume</em></b>' in page        # small and grey, as the hourly funding
    assert '<b class="neg">−$2.0M' in page                    # the colour describes the datum (Vincent, 2026-10-14)
    assert trade_view.share_of_volume("700", "10000") == "+7%" and trade_view.share_of_volume("1", "0") is None


def test_the_pane_exists_only_with_a_binance_spot_pair():
    assert 'id="oicvd"' in market.chart_html({"bars": [], "cvd": {"symbol": "ZROUSDT"}})
    assert 'id="oicvd"' not in market.chart_html({"bars": []})                  # SPCX: no pane, never an empty one
    css = trade_view.CSS
    assert ".v6 .cvdbox{height:90px" in css and ".v6 .cvdbox{height:120px" in css


def test_the_pane_s_drawing_is_the_browser_s_on_binance_spot():
    js = chart.CVD_JS
    assert "https://data-api.binance.vision/api/v3/klines" in js and "#9299A3" in js and '(span ? "Binance spot + Coinbase" : "Binance spot") + " \\u00b7 "' in js
    assert "oiCvd(" in chart.SWITCH_JS and "lineStyle: 2" in js and "oiCvdDone(el, false)" in js     # the dashed zero, hidden on failure
    assert "Math.min(0, r.priceRange.minValue)" in js                          # the zero always in view
    assert chart.shipped(chart.CVD_JS) in chart.library()


@pytest.mark.render
def test_the_points_are_cumulative_from_the_first_loaded_candle_closed_ones_only():
    from playwright.sync_api import sync_playwright
    kl = lambda t, q, b: [t, "1", "1", "1", "1", "0", t + H4 - 1, str(q), 0, "0", str(b), "0"]   # noqa: E731
    rows = [kl(0, 100, 60), kl(H4, 100, 40), kl(2 * H4, 50, 50), kl(3 * H4, 1e9, 1e9)]          # the last still forming
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page()
        page.set_content("<script>" + chart.CVD_JS + "</script>")
        got = page.evaluate(f"oiCvdPoints({json.dumps(rows)}, {3 * H4 + 60_000})")
        b.close()
    assert got == [{"time": 0, "value": 20}, {"time": H4 // 1000, "value": 0}, {"time": 2 * H4 // 1000, "value": 50}]


@pytest.mark.render
def test_the_zero_reads_0_and_a_tile_s_value_wraps_never_overlaps():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page()
        page.set_content("<script>" + chart.CVD_JS + "</script>")
        got = page.evaluate("[oiCvdMoney(0), oiCvdMoney(-2412345), oiCvdMoney(349700)]")
        b.close()
    assert got == ["0", "−$2.4M", "$349.7K"]
    #: ITS VALUE ON ITS OWN LINE, UNDER ITS NAME (the type scale's tokens since 114ac38f)
    assert ".v6 .ctx .row4 b{display:block;font-size:var(--oi-fs-md);font-weight:600;color:var(--oi-text);" \
           "font-variant-numeric:tabular-nums}" in trade_view.CSS


def test_a_closed_trade_s_pane_ends_with_its_period():
    assert "&endTime=" in chart.CVD_JS and "q.to ? ((q.end || q.to)" in chart.SWITCH_JS
