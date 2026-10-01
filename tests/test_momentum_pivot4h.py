"""Rules v3 — the 4h pivot breakout in a Daily context (`pivot4h.py`).

Candles are built by hand so that each criterion's boundary is visible."""
from decimal import Decimal as D

import pytest

from openinterests.research.momentum_breakout import pivot4h as p4, volume

H4 = p4.FOUR_HOURS_MS


def k(i, h, *, o=None, l=None, c=None, v="10"):
    """A 4h candle opening at i × 4h; o, l, c around its high by default."""
    h = D(str(h))
    return {"t": i * H4, "o": D(str(o)) if o is not None else h - 2,
            "h": h, "l": D(str(l)) if l is not None else h - 3,
            "c": D(str(c)) if c is not None else h - 1, "v": D(v)}


def flat(n, high=100):
    return [k(i, high) for i in range(n)]


def with_pivot(n=50):
    """A pivot high of 110 at candle n − 6, confirmed at n − 4, then lower highs."""
    cs = flat(n)
    cs[n - 6] = k(n - 6, 110, c=108)
    return cs


def test_the_most_recent_confirmed_pivot_known_before_the_last_candle_is_the_level():
    cs = with_pivot()
    assert p4.pivot_level(cs) == (D(110), (len(cs) - 6) * H4)


def test_a_pivot_confirmed_only_by_the_judged_candle_is_not_known_yet():
    cs = flat(50)
    cs[47] = k(47, 110, c=108)       # needs candles 48 and 49: 49 is the judged one
    assert p4.pivot_level(cs) is None


def test_equal_highs_make_no_pivot():
    cs = flat(50)
    cs[44] = k(44, 110, c=108)
    cs[45] = k(45, 110, c=108)
    assert p4.pivot_level(cs) is None


def test_a_pivot_already_closed_above_gives_no_level():
    cs = with_pivot()
    cs[-2] = k(len(cs) - 2, 112, c=111)          # closed above 110 before the judged candle
    assert p4.pivot_level(cs) is None


def test_the_signal_reads_the_close_above_the_pivot_and_the_rolling_changes():
    cs = with_pivot()
    cs[-1] = k(len(cs) - 1, 115, o=105, l=104, c=114)
    s = p4.signal_facts(cs)
    assert (s["level"], s["close"], s["low"]) == (D(110), D(114), D(104))
    assert s["change_24h"] == D(114) / cs[-7]["c"] - 1
    assert s["change_7d"] == D(114) / cs[-43]["c"] - 1
    assert s["body"] == D(9) / D(11)


def inst(**signal):
    base = {"level": D(110), "close": D(114), "change_24h": D("0.10"),
            "change_7d": D("0.20"), "body": D("0.8"), "upper_wick": D("0.1")}
    return {"signal": {**base, **signal}, "oi_now": D(2), "oi_d3": D(1), "funding": D("0.00001")}


@pytest.mark.parametrize("change,why", [
    ({"level": None}, "no confirmed 4h pivot high"),
    ({"close": D(110)}, "no 4h close above the pivot"),
    ({"change_24h": D("0.31")}, "24 h change above 30 %"),
    ({"change_7d": D("0.61")}, "7-day change above 60 %"),
    ({"body": D("0.59")}, "breakout not clean"),
    ({"upper_wick": D("0.31")}, "breakout not clean"),
])
def test_each_signal_criterion_names_its_failure(change, why):
    assert p4.signal_reason(inst(**change)) == why


def test_no_lower_bound_on_the_changes_any_more():
    assert p4.signal_reason(inst(change_24h=D("0.01"), change_7d=D("-0.05"))) is None
    assert p4.signal_reason(inst(change_24h=D("0.30"), change_7d=D("0.60"))) is None


def test_open_interest_and_funding_are_kept_from_v2():
    assert p4.signal_reason({**inst(), "oi_d3": None}) == \
        "Hyperliquid open-interest history missing"
    assert p4.signal_reason({**inst(), "oi_d3": D(2)}) == "open interest not rising"
    assert p4.signal_reason({**inst(), "funding": D("0.0001")}) == "funding above threshold"
    assert p4.signal_reason({**inst(), "funding": D("0.00015")}) == "funding extreme"


def ctx(**over):
    return {"day_ms": 0, "close": D(120), "ema_50": D(100), "rsi_14": D(60),
            "adx_14": D(25), "change_7d": D("0.20"), **over}


@pytest.mark.parametrize("over,comparators,why", [
    ({"close": D(100)}, {"BTC": D("0.01")}, "below the 50 EMA"),
    ({"rsi_14": D("75.1")}, {"BTC": D("0.01")}, "RSI out of band"),
    ({"adx_14": D(22)}, {"BTC": D("0.01")}, "ADX ≤ 22"),
    ({}, {}, "comparator candle not served"),
    ({}, {"BTC": D("0.20"), "ETH": D("0.30")}, "no 7-day outperformance"),
])
def test_each_context_criterion_names_its_failure(over, comparators, why):
    assert p4.context_reason("SOL", ctx(**over), comparators) == why


def test_beating_one_comparator_over_seven_days_is_enough():
    assert p4.context_reason("SOL", ctx(), {"BTC": D("0.25"), "ETH": D("0.10")}) is None
    assert p4.outperformance_7d("SOL", ctx(), {"BTC": D("0.25"), "ETH": D("0.10")}) == \
        {"ETH": D("0.10")}


def fifteen_for(c, *, low, high, v="1"):
    return [{"t": c["t"] + j * p4.FIFTEEN_MS, "o": D(low), "h": D(high), "l": D(low),
             "c": D(high), "v": D(v)} for j in range(16)]


def test_the_4h_volume_is_bounded_exactly_from_fifteen_minute_candles():
    cs = [k(i, 100, v="16") for i in range(21)]
    fifteen = []
    for c in cs[:-1]:
        fifteen += fifteen_for(c, low="10", high="11")
    cs[-1]["v"] = D("32")
    fifteen += fifteen_for(cs[-1], low="10", high="11", v="2")
    lo, hi = p4.volume_ratio(cs, fifteen)
    assert (lo, hi) == (D(320) / D(176), D(352) / D(160))
    assert volume.verdict((lo, hi)) == "pass"


def test_float_noise_in_a_4h_volume_is_not_a_missing_candle_but_a_gap_is():
    c = k(0, 100, v="16.0000000001")
    assert p4.window_bounds(fifteen_for(c, low="1", high="2"), v_4h=c["v"])
    with pytest.raises(volume.Incomplete):
        p4.window_bounds(fifteen_for(c, low="1", high="2")[:-1], v_4h=c["v"])
    with pytest.raises(volume.Incomplete):
        p4.window_bounds(fifteen_for(c, low="1", high="2"), v_4h=D("17"))


def test_the_maximum_price_is_the_lower_bound_and_says_which():
    assert p4.max_price(D("100.4"), D("92.5")) == (D("92.5") / D("0.9"), "10 % stop limit")
    assert p4.max_price(D(100), D(96)) == (D(102), "plan price + 0.5 R")


def test_more_than_six_signals_keep_the_six_with_the_highest_volume():
    sigs = [{"coin": f"C{i}", "volume_bounds": (D(i), D(i + 1)), "day_notional": D(1)}
            for i in range(8)]
    ranked = p4.rank(sigs)
    assert [c["coin"] for c in ranked[:6]] == ["C7", "C6", "C5", "C4", "C3", "C2"]
    assert [c["state"] for c in ranked] == ["plan"] * 6 + ["candidate"] * 2
