"""Indicative technical levels of a plan — Vincent's GO, 2026-10-01.

Observed on the Hyperliquid contract's Daily candles (previous ISO week and
calendar month, confirmed weekly swings, the contract's all-time high) and
one projected level (the 20-day-base extension). Indicative only.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal as D

from openinterests.research.momentum_breakout import levels as lv
from openinterests.research.momentum_breakout import record as rec

DAY = 86_400_000
MONDAY = int(datetime(2026, 6, 1, tzinfo=timezone.utc).timestamp() * 1000)   # a Monday


def series(highs, lows=None, closes=None, start=MONDAY):
    lows = lows or [h - 10 for h in highs]
    closes = closes or [h - 2 for h in highs]
    return [{"t": start + i * DAY, "o": str(lo + 1), "h": str(hi), "l": str(lo), "c": str(c),
             "v": "1"} for i, (hi, lo, c) in enumerate(zip(highs, lows, closes))]


def kinds(levels, kind):
    return [(x["price"], x["at"][:10]) for x in levels if x["kind"] == kind]


def test_previous_week_and_month_are_calendar_periods_from_daily_candles():
    highs = [100 + i for i in range(70)]                      # 2026-06-01 → 2026-08-09
    cs = series(highs)
    decision = cs[-1]["t"] + DAY                              # Mon 2026-08-10 00:00 UTC
    out = lv.observed(cs, decision)
    assert kinds(out, "previous week high") == [("169", "2026-08-09")]     # Mon 3 → Sun 9 Aug
    assert kinds(out, "previous week low") == [("153", "2026-08-03")]
    assert kinds(out, "previous month high") == [("160", "2026-07-31")]    # July
    assert kinds(out, "previous month low") == [("120", "2026-07-01")]


def test_a_weekly_swing_high_is_confirmed_two_weeks_later():
    # seven weeks; week 3 holds the highest high, weeks around lower
    week_highs = [110, 115, 150, 120, 118, 117, 116]
    highs = [w for w in week_highs for _ in range(7)]
    cs = series(highs)
    end_of_week5 = MONDAY + 5 * 7 * DAY                      # weeks 4 and 5 closed
    assert kinds(lv.observed(cs[:35], end_of_week5), "weekly swing high") == [("150", "2026-06-15")]
    assert kinds(lv.observed(cs[:34], end_of_week5 - DAY), "weekly swing high") == []


def test_the_all_time_high_is_the_highest_daily_high_of_the_history():
    cs = series([100, 130, 120, 125])
    assert kinds(lv.observed(cs, cs[-1]["t"] + DAY), "Hyperliquid all-time high") == [
        ("130", "2026-06-02")]


def test_the_projection_extends_the_20_day_base_before_the_breakout():
    highs = [100] * 10 + [110] * 10 + [130]                   # breakout day last
    lows = [90] * 5 + [80] + [90] * 14 + [120]
    cs = series(highs, lows)
    p = lv.projected(cs)
    assert (p["low"], p["high"]) == ("80", "110")
    assert (p["x1"], p["x1618"]) == ("140", "159")            # 110 + 30; 110 + 48.54 → 159
    assert p["low_at"] == rec.iso(MONDAY + 5 * DAY)


def test_a_degenerate_or_short_base_reads_no_reliable_objective():
    flat = series([100] * 21, [100] * 21, [100] * 21)
    assert lv.projected(flat) is None
    assert lv.projected(series([100] * 15)) is None
    out = lv.compute(series([100] * 15), decision_ms=MONDAY + 20 * DAY)
    assert out["projected"] is None and out["projected_why"] == "no reliable technical objective"


def test_levels_around_the_entry_nearest_first_and_price_discovery():
    cs = series([100 + i for i in range(70)])
    levels = lv.compute(cs, decision_ms=cs[-1]["t"] + DAY)
    above, below = lv.around(levels, "150")
    assert [x["price"] for x in above] == ["153", "160", "169"]
    assert [x["price"] for x in below][0] == "120"
    above, _ = lv.around(levels, "200")                        # above every Daily high
    assert above == []


def test_a_computed_fiche_conforms_to_the_plan_format():
    import json
    from pathlib import Path
    f = json.loads((Path(__file__).parent / "fixtures" / "momentum" / "plan_example.json").read_text())
    cs = series([100 + i for i in range(70)])
    f["levels"] = lv.compute(cs, decision_ms=cs[-1]["t"] + DAY)
    assert rec.validate(f) == []


def test_two_levels_at_one_price_keep_the_more_telling_name():
    levels = {"observed": [
        {"price": "97.999", "kind": "previous week high", "at": "2026-09-23T00:00:00.000Z"},
        {"price": "97.999", "kind": "Hyperliquid all-time high", "at": "2026-09-23T00:00:00.000Z"}]}
    above, _ = lv.around(levels, "89.05")
    assert [x["kind"] for x in above] == ["Hyperliquid all-time high"]
