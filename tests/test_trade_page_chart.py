"""THE CHART OF A RECOMMENDATION'S TRADE PAGE (Vincent, 2026-10-13, reviews 17-designer-review v3): it opens at
the signal's timeframe (a Daily divergence opens on 1D); it draws the trigger the engine recorded — a divergence's
two pivots joined, with their RSI above them, a swept level's segment from where it comes from to the rejection
candle, a structure's A·B·C, the signal candle's arrow without a word — on the timeframe that carries them, never on
a wider one; and the price column holds prices only: no « Stop », « Entry », « Target » or key level's name. A
record written before the engine recorded its trigger draws nothing more."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research.momentum_breakout import chart
from openinterests.app import market_page as market
from tests.test_trade_page_signal import NOW, io, zro

H4, DAY = 4 * 3_600_000, 86_400_000


def test_a_divergence_s_pivots_and_its_signal_candle():
    trig = {"timeframe": "4h", "signal_close_ms": 1791820800000, "pivots_timeframe": "Daily",
            "pivots": [{"t_ms": 1791244800000, "price": "0.17964", "rsi": "67.7"},
                       {"t_ms": 1791763200000, "price": "0.1832", "rsi": "64.1"}]}
    p = chart.trigger_payload(trig, short=True)
    assert p == {"side": "short", "signal": {"time": (1791820800000 - H4) // 1000, "tf_s": 14400},
                 "pivots": [{"time": 1791244800, "price": 0.17964, "text": "RSI 67.7"},
                            {"time": 1791763200, "price": 0.1832, "text": "RSI 64.1"}], "pivots_tf_s": 86400}


def test_a_sweep_s_segment_and_a_structure_s_letters():
    trig = {"timeframe": "4h", "signal_close_ms": 30 * H4,
            "level": {"price": "2.2042", "from_ms": 20 * H4, "candle_ms": 29 * H4, "timeframe": "4h"},
            "abc": [{"name": "A", "price": "1.9641", "t_ms": 10 * H4}, {"name": "B", "price": "2.49", "t_ms": 14 * H4},
                    {"name": "C", "price": "1.9728", "t_ms": 18 * H4}]}
    p = chart.trigger_payload(trig, short=False)
    assert p["level"] == {"price": 2.2042, "from": 20 * H4 // 1000, "to": 29 * H4 // 1000, "tf_s": 14400}
    assert p["abc"] == [{"name": "A", "price": 1.9641, "time": 10 * H4 // 1000},
                        {"name": "B", "price": 2.49, "time": 14 * H4 // 1000},
                        {"name": "C", "price": 1.9728, "time": 18 * H4 // 1000}]


def test_an_old_record_draws_nothing_more():
    assert chart.trigger_payload(None, short=False) is None


def _page(f, sig_tf):
    candles = [{"t": NOW // H4 * H4 - (60 - i) * H4, "o": D("0.17"), "h": D("0.171"), "l": D("0.169"), "c": D("0.17")}
               for i in range(60)]
    top = {"sig": {"words": "x", "values": "y", "timeframe": "Daily", "chart_tf": sig_tf, "when": "", "element": "divergence"},
           "alerts": []}
    return market.plan_view(f, candles=candles, capture=None, marks={}, account=None, now_ms=NOW, top=top)


def test_the_chart_opens_at_the_signal_s_timeframe_and_carries_the_trigger():
    f = io()
    f["rec_signal"]["trigger"] = {"timeframe": "4h", "signal_close_ms": 1791820800000, "pivots_timeframe": "Daily",
                                  "pivots": [{"t_ms": 1791244800000, "price": "0.17964", "rsi": "67.7"},
                                             {"t_ms": 1791763200000, "price": "0.1832", "rsi": "64.1"}]}
    page = _page(f, "1d")
    assert '"open_tf":"1d"' in page and '"pivots_tf_s":86400' in page
    assert '"open_tf":"4h"' in _page(zro(), "4h") and '"trigger":null' in _page(zro(), "4h")


def test_the_price_column_holds_prices_only():
    js = chart.DRAW_JS
    #: the position's lines and the key levels keep their price on the axis, never a name, on the web
    assert js.count('title: web ? "" : title') == 4 and 'axisLabelVisible: true, title: k.title' not in js
    assert "oiTriggerMarks" in js and "LineSeries" in js
    assert "p.open_tf" in chart.SWITCH_JS
