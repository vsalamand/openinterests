"""LOT 1 OF THE USABILITY MANDATE (§2.4): the three criteria Vincent could not read are
named by what they detect, explained in one plain line, badged with the direction they
serve and drawn as a small schematic — wording only, ids, parameters and verdicts
untouched. And the funding criterion's failure reason follows its comparison: a rule
asking for a funding ABOVE a value never fails with « funding above threshold »."""
from __future__ import annotations

from openinterests.research.strategies import catalogue, words
from openinterests.research.strategies import evaluate as ev
from tests.test_strategies_evaluate import crit, reading


def test_a_funding_above_rule_fails_in_its_own_words():
    """Found at step 0 (2026-10-08): « above 0.01 %/h » failing on 0.001 %/h read
    « funding above threshold » — the opposite of what happened."""
    v = ev.judge(crit("ctx.funding", "above", "0.0001"), reading())
    assert (v.state, v.reason) == (ev.FAIL, "funding below threshold")
    v = ev.judge(crit("ctx.funding", "below", "0.0001"),
                 reading(ctx={"day_notional": "1", "oi_now": "1", "mark": "1", "funding": "0.00012"}))
    assert (v.state, v.reason) == (ev.FAIL, "funding above threshold")   # the engine's words, unchanged


def _metrics():
    return {m["id"]: (f["name"], m) for f in catalogue.payload()["families"] for m in f["metrics"]}


def test_the_three_criteria_are_named_by_what_they_detect():
    assert words.LABELS["divergence"][0] == "Divergence"                      # the validated mockup's name (v4)
    assert words.LABELS["m.structure_abc"][0] == words.LABELS["4h.structure_abc"][0] == "Pullback in an uptrend (A–B–C)"
    assert (words.LABELS["m.body"][0], words.LABELS["m.upper_wick"][0]) == ("Decisive candle", "Closed near its high")
    ms = _metrics()
    assert ms["divergence"][0] == "Divergence" and ms["m.body"][0] == ms["m.upper_wick"][0] == "Candle"
    assert ms["divergence"][1]["what"].startswith("Price makes a higher high but RSI 14 a lower one")
    assert ms["m.structure_abc"][1]["what"].startswith("A high B, a higher low C, price between them")
    assert ms["m.body"][1]["what"].startswith("A candle whose body fills most of its range")
    assert ms["m.upper_wick"][1]["what"].startswith("The close sits near the top of the candle")


def test_each_carries_its_direction_badge_and_a_small_schematic():
    """The structure's badge describes today's engine, never a choice: « Long only » is never said."""
    ms = _metrics()
    want = {"divergence": "Bearish → Short · Bullish → Long", "m.body": "Long or Short",
            "m.upper_wick": "Long or Short", "m.structure_abc": "Long today — Short under study"}
    assert {e: ms[e][1]["badge"] for e in want} == want
    for e in want:
        svg = ms[e][1]["schematic"]
        assert svg.startswith("<svg") and svg.endswith("</svg>") and len(svg.encode()) <= 1024, e
    assert all("Long only" not in str(m) for _f, m in ms.values())
    assert all(not m.get("badge") for e, (_f, m) in ms.items() if e not in want)
