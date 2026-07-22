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
        ]},
        "structure": {"vp_week": {"poc": 64100, "val": 63700, "vah": 66100,
                                  "buckets": [{"price": 63700, "vol": 100},
                                              {"price": 64100, "vol": 300},
                                              {"price": 66100, "vol": 150}]}},
        "levels": {"bull_trigger_usd": 66100, "bear_trigger_usd": 63700},
        "orderbook": {"top_bid_wall_price": 66000, "top_ask_wall_price": 66100},
        "liquidations": {"top_long_price": 63750, "top_short_price": 67000},
        "options": {"max_pain": 65500, "flip_usd": 61719},
    }


def test_chart_levels_reads_correct_fields_and_skips_none():
    lv = chart_levels(_state())
    titles = {x["title"]: x for x in lv}
    assert titles["Gamma flip"]["price"] == 61719.0   # from flip_usd, NOT gamma_flip
    assert titles["Max pain"]["price"] == 65500.0
    assert titles["Long liq (est)"]["dashed"] is True
    assert titles["Long liq (est)"]["role"] == "liq"
    # a missing field is skipped, not rendered as None
    st = _state()
    del st["options"]["flip_usd"]
    assert "Gamma flip" not in {x["title"] for x in chart_levels(st)}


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
