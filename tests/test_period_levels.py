"""THE LEVELS THEME'S FACTS (framing 93-markets-levels, lot 2a; decision bmad/design-direction-home-swing, 2026-12-14):
each market's previous day, week and month highs and lows, this and last quarter's, this and last year's, from its closed
daily candles, read by the hourly facts pass; a period that a split cuts is never read across the cut."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal as D

from openinterests.ideas.strategies import evaluate as ev
from openinterests.market import markets_facts as mf

DAY = 86_400_000


def ms(y, m, d):
    return int(dt.datetime(y, m, d, tzinfo=dt.timezone.utc).timestamp() * 1000)


def series(first, last, at=lambda t: (100, 100)):
    """Closed daily candles from `first` to `last` (both included), each `at(t)` → (high, low)."""
    out, t = [], first
    while t <= last:
        h, low = at(t)
        mid = (D(h) + D(low)) / 2
        out.append({"t": t, "o": mid, "h": D(h), "l": D(low), "c": mid, "v": D(1)})
        t += DAY
    return out


def reading(coin, daily, now):
    return ev.Reading(coin=coin, signal_candle_ms=now, at_ms=now, daily=daily, closed_at_ms=now)


#: Wednesday 2026-12-16 10:00 UTC: yesterday is Tuesday the 15th, last week 7 to 13 December, last month November,
#: this quarter Q4 (from 1 October), last quarter Q3, this year 2026, last year 2025
NOW = ms(2026, 12, 16) + 10 * 3_600_000

MARKS = {ms(2026, 12, 15): (130, 125),  # yesterday
         ms(2026, 12, 10): (140, 90),   # last week
         ms(2026, 11, 3): (150, 80),    # last month
         ms(2026, 10, 2): (160, 70),    # this quarter, before last month
         ms(2026, 8, 5): (170, 60),     # last quarter
         ms(2026, 2, 5): (180, 50),     # this year, before last quarter
         ms(2025, 6, 1): (190, 40)}     # last year


def test_each_period_gives_its_own_high_and_low():
    daily = series(ms(2025, 1, 1), ms(2026, 12, 15), lambda t: MARKS.get(t, (110, 105)))
    got, why = mf.period_levels_of(reading("BTC", daily, NOW))
    hi, lo = got["period_high"], got["period_low"]
    assert (D(hi["day"]), D(lo["day"])) == (D(130), D(125))
    assert (D(hi["week"]), D(lo["week"])) == (D(140), D(90))
    assert (D(hi["month"]), D(lo["month"])) == (D(150), D(80))
    assert (D(hi["quarter"]), D(lo["quarter"])) == (D(160), D(70))      # Q4 through yesterday
    assert (D(hi["quarter_prev"]), D(lo["quarter_prev"])) == (D(170), D(60))
    assert (D(hi["year"]), D(lo["year"])) == (D(180), D(50))            # 2026 through yesterday
    assert (D(hi["year_prev"]), D(lo["year_prev"])) == (D(190), D(40))
    assert why == {}


def test_today_never_counts_only_closed_days():
    daily = series(ms(2025, 1, 1), ms(2026, 12, 16), lambda t: (999, 1) if t == ms(2026, 12, 16) else (110, 105))
    got, _ = mf.period_levels_of(reading("BTC", daily, NOW))
    assert D(got["period_high"]["year"]) == D(110) and D(got["period_low"]["quarter"]) == D(105)


def test_a_split_inside_a_period_leaves_that_period_unread_never_a_mixed_level():
    #: xyz:SNDK, 2026-11-20: an 8-for-1 split opens the day at an eighth of the close before (series_break, GAP)
    split = ms(2026, 11, 20)
    daily = series(ms(2025, 1, 1), ms(2026, 12, 15), lambda t: (800, 760) if t < split else (100, 95))
    r, cut = mf.unbroken(reading("xyz:SNDK", daily, NOW))
    got, why = mf.period_levels_of(r, cut="series|1D" in cut)
    assert D(got["period_high"]["week"]) == D(100) and D(got["period_high"]["day"]) == D(100)
    for p in ("month", "quarter", "quarter_prev", "year", "year_prev"):
        assert p not in got.get("period_high", {}) and p not in got.get("period_low", {})
        assert "split" in why[f"period_high|{p}"]
    #: SAID UNREAD TO THE PAGE (review of 5e3cd4fc), its group then unknown, never judged on the others
    assert got["period_unread"] == dict.fromkeys(("month", "quarter", "quarter_prev", "year", "year_prev"), "split")


def test_a_market_listed_inside_a_period_reads_the_days_it_has():
    listed = ms(2026, 12, 9)
    got, why = mf.period_levels_of(reading("NEW", series(listed, ms(2026, 12, 15), lambda t: (12, 10)), NOW))
    assert D(got["period_high"]["year"]) == D(12) and D(got["period_low"]["week"]) == D(10)
    assert "year_prev" not in got["period_high"] and why["period_high|year_prev"] == "no daily candle in the period"
    #: NOT LISTED IS NO LEVEL, NOT AN UNKNOWN ONE: the others judge
    assert "period_unread" not in got


def test_the_facts_pass_writes_them():
    daily = series(ms(2025, 1, 1), ms(2026, 12, 15), lambda t: MARKS.get(t, (110, 105)))
    out, _ = mf.facts_of(reading("BTC", daily, NOW))
    assert D(out["period_high"]["day"]) == D(130) and D(out["period_low"]["year_prev"]) == D(40)
    #: THE UTC DAY THE PERIODS ARE COUNTED FROM, for a page to read them only that day
    assert out["period_of"] == {"": str(NOW - NOW % 86_400_000)}


def test_a_period_whose_last_day_is_not_served_yet_is_not_read():
    #: Monday 2026-12-21 00:10 UTC, Sunday's candle not served yet: last week is not Monday to Saturday
    now = ms(2026, 12, 21) + 600_000
    daily = series(ms(2025, 1, 1), ms(2026, 12, 19), lambda t: (150, 90) if t == ms(2026, 12, 19) else (110, 105))
    got, why = mf.period_levels_of(reading("BTC", daily, now))
    assert "week" not in got.get("period_high", {}) and "not served" in why["period_high|week"]
    assert "day" not in got.get("period_high", {})
    assert got["period_unread"]["week"] == "late"
    assert D(got["period_high"]["month"]) == D(110)        # November, whole
