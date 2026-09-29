"""The three openings of Momentum Breakout Swing — mandate §2, §7.

Written before the module. Local time zones and their daylight-saving
changes apply: London leaves summer time on Sunday 2026-10-25, New York on
Sunday 2026-11-01; Tokyo has none. Labels give the market's local time,
then Paris time (§7).
"""
from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from openinterests.research.momentum_breakout import sessions as se


def utc(*a):
    return int(datetime(*a, tzinfo=timezone.utc).timestamp() * 1000)


@pytest.mark.parametrize("session,day,expected", [
    ("asia", date(2026, 10, 2), utc(2026, 10, 2, 0, 0)),          # 09:00 Tokyo
    ("london", date(2026, 10, 2), utc(2026, 10, 2, 7, 0)),        # 08:00 BST
    ("london", date(2026, 10, 26), utc(2026, 10, 26, 8, 0)),      # 08:00 GMT
    ("us", date(2026, 10, 2), utc(2026, 10, 2, 13, 30)),          # 09:30 EDT
    ("us", date(2026, 11, 2), utc(2026, 11, 2, 14, 30)),          # 09:30 EST
])
def test_each_opening_in_its_local_time_across_daylight_saving(session, day, expected):
    assert se.scan_instant(session, day) == expected


@pytest.mark.parametrize("session,day,runs", [
    ("asia", date(2026, 10, 2), True), ("asia", date(2026, 10, 3), False),      # Fri, Sat
    ("london", date(2026, 10, 4), False), ("london", date(2026, 10, 5), True),  # Sun, Mon
    ("us", date(2026, 10, 3), True), ("us", date(2026, 10, 4), True),           # every day
])
def test_asia_and_london_on_weekdays_the_united_states_every_day(session, day, runs):
    assert se.runs_on(session, day) is runs


def test_there_are_exactly_three_sessions():
    assert set(se.SESSIONS) == {"asia", "london", "us"}


@pytest.mark.parametrize("session,t,label", [
    ("london", utc(2026, 10, 2, 7, 0), "London open · Fri 2 Oct, 08:00 London (09:00 Paris)"),
    ("asia", utc(2026, 10, 2, 0, 0), "Asia open · Fri 2 Oct, 09:00 Tokyo (02:00 Paris)"),
    ("us", utc(2026, 11, 2, 14, 30), "US open · Mon 2 Nov, 09:30 New York (15:30 Paris)"),
])
def test_labels_give_the_local_time_then_paris(session, t, label):
    assert se.label(session, t) == label
