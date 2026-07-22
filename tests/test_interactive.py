from __future__ import annotations

import json
import re
from pathlib import Path

from openinterests.read import load_read
from openinterests.renderers.interactive import (
    chart_data,
    chart_levels,
    render_interactive_html,
)

FIX = Path(__file__).resolve().parent / "fixtures"
READ = load_read(FIX / "2026-07-16-1228Z-read.json")


def _state():
    return {
        "series": {"candles_4h": [
            {"t": 1784736000, "o": 66014.8, "h": 66363.6, "l": 65877.0, "c": 66035.2, "v": 10131.0},
            {"t": 1784750400, "o": 66035.2, "h": 66500.0, "l": 65900.0, "c": 66400.0, "v": 9000.0},
        ], "avwap": {
            "from_swing_low": [None, 66200.0], "from_swing_high": [66100.0, 66150.0],
            "anchor_low_t": 1784750400, "anchor_low_price": 65877.0,
            "anchor_high_t": 1784736000, "anchor_high_price": 66363.6,
        }},
        "structure": {"vp_week": {"poc": 64100, "val": 63700, "vah": 66100,
                                  "buckets": [{"price": 63700, "vol": 100},
                                              {"price": 64100, "vol": 300},
                                              {"price": 66100, "vol": 150}]}},
        "levels": {"bull_trigger_usd": 66100, "bear_trigger_usd": 63700},
        "orderbook": {"top_bid_wall_price": 66000, "top_ask_wall_price": 66100},
        "liquidations": {"top_long_price": 63750, "top_short_price": 67000},
        "options": {"max_pain": 65500, "flip_usd": 61719},
    }


def test_chart_levels_are_walls_and_options_no_triggers_no_liq():
    lv = chart_levels(_state())
    titles = {x["title"]: x for x in lv}
    assert titles["Gamma flip"]["price"] == 61719.0   # from flip_usd, NOT gamma_flip
    assert titles["Max pain"]["price"] == 65500.0
    assert titles["Bid wall"]["source"] == "order book"
    # liq clusters relocated to the perps panel — NOT on the price chart
    assert "Long liq (est)" not in titles and "Short liq (est)" not in titles
    # triggers/value area are folded into the VPVR, not separate lines here
    assert "Bull trigger" not in titles and "Weekly VAH" not in titles
    # every line names its source (no 'magic lines')
    assert all(x.get("source") for x in lv)
    # a missing field is skipped, not rendered as None
    st = _state()
    del st["options"]["flip_usd"]
    assert "Gamma flip" not in {x["title"] for x in chart_levels(st)}


def test_perps_panel_data_and_liq_relocation():
    st = _state()
    st["series"]["oi_4h"] = [{"t": 1784736000, "oi_btc": 100000.0}, {"t": 1784750400, "oi_btc": 101000.0}]
    st["series"]["funding_hist"] = [{"t": 1784736000, "fr": 1e-5}]
    st["series"]["cvd_4h"] = [{"t": 1784736000, "cvd": 10.0}, {"t": 1784750400, "cvd": -5.0}]
    st["liquidations"] = {"top_long_price": 63750, "top_long_btc": 1049.0,
                          "top_short_price": 67000, "top_short_btc": 940.0}
    d = chart_data(st)
    assert [p["v"] for p in d["perps"]["oi"]] == [100000.0, 101000.0]
    assert [p["v"] for p in d["perps"]["cvd"]] == [10.0, -5.0]
    assert d["perps"]["liq"]["long_price"] == 63750
    html = render_interactive_html(READ, st)
    assert "}, 1)" in html and "}, 2)" in html          # OI/CVD pane 1, funding pane 2
    assert "setStretchFactor" in html
    assert "Liquidation estimate" in html and "63,750" in html  # relocated caption


def test_chart_data_carries_value_area_and_avwap():
    d = chart_data(_state())
    assert d["va"] == {"val": 63700, "vah": 66100, "poc": 64100}
    assert d["avwap"]["from_swing_low"] == [None, 66200.0]
    assert d["avwap"]["anchor_high_price"] == 66363.6


def test_render_has_legend_symbol_avwap_and_no_trigger_wording():
    html = render_interactive_html(READ, _state())
    assert 'class="legend"' in html and 'class="sym">BTC · 4h' in html
    assert "Breakout" in html and "Breakdown" in html and "POC" in html
    assert "addSeries(LC.LineSeries" in html          # AVWAP line series
    assert "from recent swing low" in html            # legend source line
    assert "Bull trigger" not in html and "Bear trigger" not in html


def test_chart_data_none_without_series():
    assert chart_data({"structure": {}}) is None
    assert chart_data({"series": {"candles_4h": []}}) is None


def test_chart_data_marks_value_area_and_poc():
    d = chart_data(_state())
    assert len(d["candles"]) == 2
    by_price = {b["price"]: b for b in d["vp"]}
    assert by_price[64100]["poc"] is True
    assert by_price[64100]["inVA"] is True       # 63700 <= 64100 <= 66100
    assert by_price[63700]["inVA"] is True        # boundary inclusive


def test_render_is_self_contained_no_external_hosts():
    html = render_interactive_html(READ, _state())
    # no <script src=...> / <link href=...> pointing at a remote host
    assert not re.search(r'<(?:script|link)[^>]*(?:src|href)\s*=\s*["\']https?://', html)
    assert "Lightweight Charts" in html          # the vendored lib is inlined
    assert "const DATA = {" in html
    assert "addSeries(LC.CandlestickSeries" in html
    assert "createPriceLine" in html


def test_render_carries_brief_sections():
    html = render_interactive_html(READ, _state())
    assert "The levels that matter" in html
    assert "What changed:" in html
    assert "The story" in html
    assert '<canvas id="vp">' in html             # volume-profile overlay present


def test_render_degrades_without_state():
    html = render_interactive_html(READ, None)
    assert "Chart unavailable" in html
    assert "const DATA = null" in html
    assert "The story" in html                    # brief still renders


def test_render_degrades_when_series_absent():
    st = _state()
    del st["series"]
    html = render_interactive_html(READ, st)
    assert "Chart unavailable" in html
