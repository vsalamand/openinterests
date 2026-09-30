"""Why a plan ranks where it does — Vincent, 2026-09-30.

Each plan shows its rank by setup quality and ONE fact from its six real
factors, chosen to explain its place: the first plan its largest lead over
the others, every other plan its largest lead when it has one, else its
largest gap. The fact is never the same on every card; the points stay on
the Screener.
"""
from __future__ import annotations

import copy
import json
import re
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


def test_the_first_plan_shows_its_largest_lead():
    got = why.explain([C, A, B])
    assert got["p-COINA"] == {"rank": 1, "of": 3, "facts": ["📊 volume 2.9×"]}


def test_another_plan_shows_its_lead_or_else_its_gap():
    got = why.explain([A, B, C])
    assert got["p-COINB"] == {"rank": 2, "of": 3, "facts": ["📈 trend ADX 38"]}
    # COINC's one lead over the others is its open-interest rise
    assert got["p-COINC"]["facts"] == ["🧲 open interest +6 % in 3 d"]


def test_a_plan_that_leads_on_nothing_shows_its_largest_gap():
    d = plan("COIND", "30.0", {"relative_volume": 2, "cleanliness": 10, "outperformance": 10,
                               "adx": 6, "open_interest": 3, "funding": 5}, volume="1.9")
    assert why.explain([A, B, d])["p-COIND"]["facts"] == ["📊 volume 1.9×"]


def test_the_facts_are_not_the_same_on_every_plan():
    got = why.explain([A, B])
    assert got["p-COINA"]["facts"] != got["p-COINB"]["facts"]


def test_a_plan_alone_shows_its_strongest_factor():
    got = why.explain([A])["p-COINA"]
    assert got == {"rank": 1, "of": 1, "facts": ["📊 volume 2.9×"]}


def test_every_factor_reads_its_recorded_value_never_its_points():
    f = EXAMPLE
    assert why.fact(f, "relative_volume") == "📊 volume 2.3×"
    assert why.fact(f, "cleanliness") == "🕯️ clean candle, wick 15 %"
    assert why.fact(f, "outperformance") == "🏁 beats BTC, +31 % in 7 d"
    assert why.fact(f, "adx") == "📈 trend ADX 29"
    assert why.fact(f, "open_interest") == "🧲 open interest +6 % in 3 d"
    assert why.fact(f, "funding") == "💸 funding 0.004 %/h"
    assert not any(re.search(r"\d+/\d+|pts", why.fact(f, k)) for k in why.MAX)
