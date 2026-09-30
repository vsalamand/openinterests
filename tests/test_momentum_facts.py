"""Why a plan ranks where it does — Vincent, 2026-09-30.

Each plan shows its rank by setup quality and one or two facts from its six
real factors, chosen so they explain the difference in score: the first
plan its two largest leads over the others, every other plan its largest
lead and its largest gap. The facts are never the same on every card.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from openinterests.research.momentum_breakout import facts as why

EXAMPLE = json.loads((Path(__file__).parent / "fixtures" / "momentum" /
                      "plan_example.json").read_text())


def plan(coin, total, factors, volume="2.3", adx="29.0"):
    f = copy.deepcopy(EXAMPLE)
    f.update(plan_id=f"p-{coin}", instrument=coin)
    f["score"] = dict(f["score"], total=total, total_unrounded=total,
                      factors={k: str(v) for k, v in factors.items()},
                      relative_volume_estimate={"value": volume, "kind": "estimate",
                                                "low": volume, "high": volume})
    f["filters"] = [dict(r, value=adx) if r["name"] == "ADX" else dict(r) for r in f["filters"]]
    return f


A = plan("COINA", "71.0", {"relative_volume": 23, "cleanliness": 12, "outperformance": 16,
                           "adx": 10, "open_interest": 5, "funding": 5}, volume="2.9")
B = plan("COINB", "55.0", {"relative_volume": 8, "cleanliness": 14, "outperformance": 12,
                           "adx": 13, "open_interest": 3, "funding": 5}, volume="2.2",
         adx="37.6")
C = plan("COINC", "40.0", {"relative_volume": 4, "cleanliness": 10, "outperformance": 10,
                           "adx": 6, "open_interest": 5, "funding": 5}, volume="2.0")


def test_the_first_plan_shows_its_two_largest_leads():
    got = why.explain([C, A, B])
    assert got["p-COINA"] == {"rank": 1, "of": 3, "facts": [
        "▲ breakout volume 2.9× · 23/25 pts", "▲ beats BTC, up 31 % in 7 d · 16/20 pts"]}


def test_another_plan_shows_its_lead_and_its_gap():
    got = why.explain([A, B, C])
    assert got["p-COINB"]["rank"] == 2
    assert got["p-COINB"]["facts"] == ["▲ trend ADX 38 · 13/15 pts",
                                       "▼ breakout volume 2.2× · 8/25 pts"]
    assert got["p-COINC"]["facts"][-1].startswith("▼ breakout volume 2.0×")


def test_the_facts_are_not_the_same_on_every_plan():
    got = why.explain([A, B, C])
    assert len({tuple(x["facts"]) for x in got.values()}) == 3


def test_a_plan_alone_shows_its_two_strongest_factors():
    got = why.explain([A])["p-COINA"]
    assert got["rank"] == 1 and got["of"] == 1
    assert got["facts"] == ["▲ breakout volume 2.9× · 23/25 pts",
                            "▲ beats BTC, up 31 % in 7 d · 16/20 pts"]


def test_every_factor_reads_its_recorded_value():
    f = EXAMPLE
    assert why.label(f, "cleanliness") == "candle body 75 %, wick 15 %"
    assert why.label(f, "adx") == "trend ADX 29"
    assert why.label(f, "open_interest") == "open interest +6 % in 3 d"
    assert why.label(f, "funding") == "funding 0.004 %/h"
