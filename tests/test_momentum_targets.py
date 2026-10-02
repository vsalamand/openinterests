"""The Target of a rules-v3 plan (`targets.py`): the nearest level met above
the signal candle's high; in price discovery a Fibonacci extension on
confirmed anchors only; otherwise none — never invented."""
from decimal import Decimal as D

from openinterests.research.momentum_breakout import record as rec, targets

DAY = 86_400_000
#: Monday 2026-08-03 00:00 UTC: ISO weeks start on the candles' days.
MON = rec.ms("2026-08-03T00:00:00.000Z")


def day(i, h, l=None, c=None):
    h = D(str(h))
    return {"t": MON + i * DAY, "o": h - 1, "h": h, "l": D(str(l)) if l is not None else h - 2,
            "c": D(str(c)) if c is not None else h - 1, "v": D(1)}


def flat(n, h=100):
    return [day(i, h) for i in range(n)]


def test_the_nearest_level_above_the_candle_high_without_any_R_floor():
    cs = flat(42)
    cs[10] = day(10, 130)                       # a weekly swing high (week 2), far
    cs[37] = day(37, 108)                       # the previous ISO week's high, near
    t = targets.select(cs, decision_ms=MON + 42 * DAY, candle_high="104", plan_price="103",
                       stop="99")
    assert t["price"] == "108" and t["r_from_plan"] == "1.25"
    assert t["share"] == "1/3" and t["source"] == "Hyperliquid Daily candles"
    assert t["kind"] in targets.KINDS and t["anchors"] is None


def test_a_level_the_breakout_candle_already_reached_is_not_the_target():
    cs = flat(42)
    cs[37] = day(37, 103.5)                     # under the 4h candle's high 104
    cs[10] = day(10, 120)
    t = targets.select(cs, decision_ms=MON + 42 * DAY, candle_high="104", plan_price="103",
                       stop="99")
    assert t["price"] == "120"


def discovery():
    """Rising: A a confirmed low 80 (day 5), B the confirmed high 100 (day
    12), C the lowest low 90 after B; every close and high stays under 100
    after B, the breakout lives on 4h above."""
    cs = [day(i, 95, l=90, c=94) for i in range(20)]
    cs[5] = day(5, 85, l=80, c=84)
    cs[12] = day(12, 100, l=95, c=96)
    for i in range(13, 20):
        cs[i] = day(i, 97, l=91, c=95)
    cs[15] = day(15, 96, l=90, c=94)
    return cs


def test_in_price_discovery_the_first_fibonacci_extension_on_confirmed_anchors():
    t = targets.select(discovery(), decision_ms=MON + 20 * DAY, candle_high="101",
                       plan_price="100.5", stop="98")
    #: C 90 + 1.272 × (100 − 80) = 115.44 — the first above the high 101.
    assert t["kind"] == "Fibonacci 1.272 extension" and t["price"] == "115"
    assert t["anchors"]["a"] == "80" and t["anchors"]["b"] == "100" and t["anchors"]["c"] == "90"


def test_without_confirmed_anchors_there_is_no_target():
    cs = [day(i, 90 + i) for i in range(10)]   # rising every day: no confirmed high
    out = targets.select(cs, decision_ms=MON + 10 * DAY, candle_high="200", plan_price="199",
                         stop="190")
    assert out == "no defensible Target: price discovery, Fibonacci anchors not confirmed"


def test_the_distance_from_a_declared_fill():
    assert targets.r_from({"price": "108"}, "104", "99") == "0.80"
