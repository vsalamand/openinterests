"""LOT 11 OF THE USABILITY MANDATE (§5): relative strength UNDERPERFORMING — the mirror of
« beats BTC or ETH » on the same windows (4h, 24h, 7d): the change trails BTC's or ETH's
(BTC against ETH only, ETH against BTC only), judged by hand on recorded candles."""
from __future__ import annotations

from openinterests.research.momentum_breakout import indicators
from openinterests.research.strategies import catalogue, words
from openinterests.research.strategies import evaluate as ev
from tests.test_strategies_evaluate import SIGNAL, crit, reading


def test_it_is_a_comparison_of_relative_strength_on_its_three_windows():
    m = {m["id"]: m for f in catalogue.payload()["families"] for m in f["metrics"]}["m.relative_strength"]
    assert [c[0] for c in m["comparisons"]] == ["outperforms", "underperforms"]
    assert m["defaults"]["comparison"] == "outperforms"                       # unchanged
    assert words.rule(crit("m.relative_strength", "underperforms", window="24h")) == "24h change trails BTC or ETH"


def test_by_hand_on_each_window_the_mirror_of_outperforming():
    four = [{"t": SIGNAL - (60 - i) * ev.H4, "o": ev.D(10 + i), "h": ev.D(11 + i), "l": ev.D(9 + i),
             "c": ev.D(10 + i) + ev.D("0.5"), "v": ev.D(1)} for i in range(61)]
    r = reading(comparators={"BTC": (ev.D("0.02"), ev.D("0.50")), "ETH": (ev.D("-0.50"), ev.D("-0.50"))},
                comparators_4h={"BTC": ev.D("0.9"), "ETH": ev.D("-0.9")}, four_hours=four)
    f = ev._Facts(r)
    cs, _ = f.daily()
    mine = {"24h": indicators.change(cs, 1), "7d": indicators.change(cs, 7)}
    for w, theirs in (("24h", {"BTC": ev.D("0.02"), "ETH": ev.D("-0.50")}), ("7d", {"BTC": ev.D("0.50"), "ETH": ev.D("-0.50")})):
        trailed = [k for k, v in theirs.items() if mine[w] < v]
        v = ev.judge(crit("m.relative_strength", "underperforms", window=w), r)
        assert (v.state, v.value) == ((ev.PASS if trailed else ev.FAIL), " · ".join(trailed) or "none"), w
    four = ev._Facts(r).candles("4h")[0]
    trailed = [k for k, v in {"BTC": ev.D("0.9"), "ETH": ev.D("-0.9")}.items() if indicators.change(four, 1) < v]
    v = ev.judge(crit("m.relative_strength", "underperforms", window="4h"), r)
    assert (v.state, v.value) == ((ev.PASS if trailed else ev.FAIL), " · ".join(trailed) or "none")


def test_beating_both_fails_with_its_reason_and_outperforms_is_unchanged():
    r = reading(comparators={"BTC": (ev.D("-0.9"), ev.D("-0.9")), "ETH": (ev.D("-0.9"), ev.D("-0.9"))})
    v = ev.judge(crit("m.relative_strength", "underperforms", window="7d"), r)
    assert (v.state, v.value, v.reason) == (ev.FAIL, "none", "no 7d underperformance")
    v = ev.judge(crit("m.relative_strength", "outperforms", window="7d"), r)
    assert v.state == ev.PASS
