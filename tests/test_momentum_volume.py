"""Quote-volume bounds of Momentum Breakout Swing — mandate §1, §3bis.

Written before the module; every number below is computed by hand. Every
trade inside a candle traded between its low and high, so over a day's
candles Σ v × low ≤ quote volume ≤ Σ v × high. A day counts only if its
intraday base volumes add up exactly to its Daily candle's.
"""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.research.momentum_breakout import volume as vol

DAY = 86_400_000


def k(t, l, h, v):
    return {"t": t, "o": D(l), "h": D(h), "l": D(l), "c": D(h), "v": D(v)}


def test_a_day_is_bounded_by_its_candles_lows_and_highs():
    # 2 × 10 + 3 × 11 = 53 ≤ Q ≤ 2 × 12 + 3 × 12 = 60
    day = [k(0, "10", "12", "2"), k(60_000, "11", "12", "3")]
    assert vol.day_bounds(day, daily_v=D("5")) == (D("53"), D("60"))


def test_a_day_whose_candles_do_not_add_up_is_incomplete():
    day = [k(0, "10", "12", "2")]
    with pytest.raises(vol.Incomplete):
        vol.day_bounds(day, daily_v=D("5"))


def test_a_day_without_any_candle_is_incomplete_unless_its_volume_is_zero():
    with pytest.raises(vol.Incomplete):
        vol.day_bounds([], daily_v=D("1"))
    assert vol.day_bounds([], daily_v=D("0")) == (D("0"), D("0"))


def bounds(low, high):
    return (D(low), D(high))


def test_the_ratio_bounds_cross_the_extremes():
    # breakout [190, 200]; previous days [95, 105] and [100, 110]
    # low  = 190 / mean(105, 110) = 190 / 107.5
    # high = 200 / mean(95, 100)  = 200 / 97.5
    r = vol.ratio_bounds(bounds(190, 200), [bounds(95, 105), bounds(100, 110)])
    assert r == (D(190) / D("107.5"), D(200) / D("97.5"))


@pytest.mark.parametrize("ratio,verdict", [
    ((D("1.80"), D("1.95")), "pass"),          # lower bound at the threshold
    ((D("1.70"), D("1.79")), "fail"),          # upper bound below it
    ((D("1.79"), D("1.81")), "undetermined"),  # straddles 1.8
])
def test_the_filter_reads_the_bounds_never_a_point(ratio, verdict):
    assert vol.verdict(ratio) == verdict


def test_the_score_input_is_the_midpoint_labelled_an_estimate():
    est = vol.estimate((D("2.0"), D("2.2")))
    assert est == {"value": D("2.1"), "kind": "estimate", "low": D("2.0"), "high": D("2.2")}


def test_previous_days_without_volume_leave_the_ratio_undetermined():
    r = vol.ratio_bounds(bounds(10, 12), [bounds(0, 0)])
    assert r is None
    assert vol.verdict(r) == "undetermined"


def test_quote_volume_ratio_reads_1m_for_the_breakout_day_and_15m_before():
    """Twenty previous days of two 15-minute candles, a breakout day of two
    1-minute candles; reads are served by a fake `fetch`."""
    b_day = 30 * DAY
    daily = {b_day - d * DAY: D("2") for d in range(1, 21)}
    daily[b_day] = D("4")
    fifteen = [k(b_day - d * DAY + j * 900_000, "10", "11", "1")
               for d in range(1, 21) for j in range(2)]
    one = [k(b_day + j * 60_000, "20", "21", "2") for j in range(2)]

    def fetch(interval, start_ms, end_ms):
        src = {"1m": one, "15m": fifteen}[interval]
        return [c for c in src if start_ms <= c["t"] < end_ms]

    r = vol.quote_volume_ratio(b_day, daily, fetch)
    # breakout [80, 84]; each previous day [20, 22] → low 80/22, high 84/20
    assert r == (D(80) / D(22), D(84) / D(20))
