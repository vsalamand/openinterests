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
            four = p.evaluate("([a, bars, tfs]) => oiAbcMarkers(a, bars, tfs)", [plan["abc"], [], 14400])
            assert [mk["time"] for mk in four] == [m["time"] for m in plan["abc"]]          # 4H: the pivot's candle
        assert right == {"1h": 81, "15m": 81}
        b.close()


@pytest.mark.render
def test_another_network_s_candles_take_the_window_s_extreme():
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page()
        p.set_content("<script>" + chart.DRAW_JS + "</script>")
        abc = [{"name": "B", "price": 100.0, "time": 14400 * 10}]
        bars = [{"time": 14400 * 10 + 3600 * i, "high": h, "low": 90.0} for i, h in enumerate((99.0, 99.6, 99.2, 98.0))]
        [mk] = p.evaluate("([a, bars, tfs]) => oiAbcMarkers(a, bars, tfs)", [abc, bars, 3600])
        assert mk["time"] == 14400 * 10 + 3600 and mk["position"] == "aboveBar"
        b.close()
