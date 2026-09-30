"""The facts a trader compares — Vincent, 2026-09-30.

The list shows the plans one can act on with the SAME three indicators —
relative volume of the breakout, ADX, change of open interest over three
days — and no score; the card states the signal in two facts. Every value
is the plan's own recorded one.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from openinterests.research.momentum_breakout import facts as why

EXAMPLE = json.loads((Path(__file__).parent / "fixtures" / "momentum" /
                      "plan_example.json").read_text())


def test_the_list_compares_the_three_heaviest_criteria_of_the_score():
    """Volume 25 points, cleanliness 20, outperformance 20 — ADX (15) and
    open interest (10) go to the card."""
    assert why.metrics(EXAMPLE) == "vol 2.3× · body 75 % · 7d +31 %"


def test_the_signal_is_stated_in_two_facts():
    assert why.signal(EXAMPLE) == [
        "Close above its 20-day high on 2.3× average volume",
        "Trend ADX 29 · open interest +6 % in 3 days"]


def test_a_falling_open_interest_keeps_its_sign():
    f = copy.deepcopy(EXAMPLE)
    for r in f["filters"]:
        if r["name"] == "open interest":
            r["value"] = "950000 vs 1000000 at 2026-09-29T00:00:31.000Z"
    assert why.open_interest(f) == "−5 %"


def test_the_plans_keep_the_scans_order():
    a, b = copy.deepcopy(EXAMPLE), copy.deepcopy(EXAMPLE)
    b["score"] = dict(b["score"], total_unrounded="60.0")
    b["rank"] = 2
    assert why.ranked([a, b]) == [b, a]
