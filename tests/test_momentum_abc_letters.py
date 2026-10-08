"""THE A·B·C LETTERS ON THE CANDLE THAT CARRIES THE PIVOT (Strategy Builder v3 mandate §1ter,
lot 7): the engine's selection was right on the 27 rules-v3 plans of 2026-09-30 → 10-08; the
letters below 4H were not — each sat at its 4h candle's first hour, the pivot's price unused
(27 of 81 right on 1h). Now, on 1h and on 15m, every letter sits on the sub-candle whose high
(B) or low (A, C) is the pivot's price; on 4H it stays on the pivot's candle."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from openinterests.research.momentum_breakout import chart

PLANS = json.loads((Path(__file__).parent / "fixtures" / "momentum" / "abc_letters.json").read_text())


@pytest.mark.render
def test_every_letter_sits_on_the_sub_candle_that_carries_its_pivot():
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page()
        p.set_content("<script>" + chart.DRAW_JS + "</script>")
        right = {"1h": 0, "15m": 0}
        for plan in PLANS:
            for tf, step in (("1h", 3600), ("15m", 900)):
                marks = p.evaluate("([a, bars, tfs]) => oiAbcMarkers(a, bars, tfs)", [plan["abc"], plan["bars"][tf], step])
                for m, mk in zip(plan["abc"], marks):
                    bar = next(x for x in plan["bars"][tf] if x["time"] == mk["time"])
                    carried = bar["high"] if m["name"] == "B" else bar["low"]
                    assert abs(carried - m["price"]) <= 1e-9 * abs(m["price"]), (plan["plan_id"], tf, m["name"])
                    assert m["time"] <= mk["time"] < m["time"] + 14400 and mk["text"] == m["name"]
                    right[tf] += 1
            pivots_4h = [{"time": m["time"], "high": m["price"], "low": m["price"]} for m in plan["abc"]]
            four = p.evaluate("([a, bars, tfs]) => oiAbcMarkers(a, bars, tfs)", [plan["abc"], pivots_4h, 14400])
            assert [mk["time"] for mk in four] == [m["time"] for m in plan["abc"]]          # 4H: the pivot's candle
        assert right == {"1h": 81, "15m": 81}
        b.close()


@pytest.mark.render
def test_no_letter_on_a_candle_that_does_not_carry_its_pivot():
    """Vincent, 2026-10-08 (AVAX #25 on 15m): with a short window of candles, A and B sat on
    the first visible candle, which does not carry their prices. A letter is drawn only on the
    candle that carries its pivot's price; a pivot whose window is not loaded, or whose price no
    candle carries (another network's candles), draws no letter; on 4H, only if its candle is there."""
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page()
        p.set_content("<script>" + chart.DRAW_JS + "</script>")
        marks = lambda a, bars, tfs: p.evaluate("([a, bars, tfs]) => oiAbcMarkers(a, bars, tfs)", [a, bars, tfs])  # noqa: E731
        for plan in PLANS:
            c_time = plan["abc"][2]["time"]
            for tf, step in (("1h", 3600), ("15m", 900)):
                after = [x for x in plan["bars"][tf] if x["time"] >= c_time]      # A's and B's windows not loaded
                got = marks(plan["abc"], after, step)
                assert [m["text"] for m in got] == ["C"], (plan["plan_id"], tf)
                bar = next(x for x in after if x["time"] == got[0]["time"])
                assert abs(bar["low"] - plan["abc"][2]["price"]) <= 1e-9 * plan["abc"][2]["price"]
            assert marks(plan["abc"], [], 900) == []                               # nothing loaded: no letter
        abc = [{"name": "B", "price": 100.0, "time": 14400 * 10}]
        other = [{"time": 14400 * 10 + 3600 * i, "high": h, "low": 90.0} for i, h in enumerate((99.0, 99.6, 99.2, 98.0))]
        assert marks(abc, other, 3600) == []                                      # no candle carries 100: none
        assert marks(abc, [{"time": 14400 * 11, "high": 101.0, "low": 90.0}], 14400) == []   # 4H: its candle absent
        assert [m["time"] for m in marks(abc, [{"time": 14400 * 10, "high": 99.0, "low": 90.0}], 14400)] == [14400 * 10]
        b.close()
