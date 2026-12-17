"""THE RATE IN FORCE BEFORE EACH HOUR (epic-spotting-notifications, AD-6): kept by the capture for the wanted markets,
from its last captures before the hour, 48 hours kept — the newest hour's stand-in when its paid rate is not yet kept."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.market import kept_series as series

H = series.H
HOUR = 1_765_897_200_000  # 2026-12-16 15:00 UTC


def _capture(t, rate="0.0000125"):
    return {"t_ms": t, "ctx": {"SOL": ["1", "2", "2", rate, "3"], "ETH": ["1", "2", "2", "0.00002", "3"]}}


def test_the_last_captures_before_the_hour_keep_its_rate_in_force_for_wanted_markets(tmp_path):
    series.want(tmp_path, "SOL", now_ms=HOUR - 30 * 60_000)
    assert series.keep_in_force(tmp_path, _capture(HOUR - 33 * 60_000)) == 0
    assert series.keep_in_force(tmp_path, _capture(HOUR - 8 * 60_000, "0.00001")) == 1
    assert series.keep_in_force(tmp_path, _capture(HOUR - 3 * 60_000, "0.000011")) == 1
    got = series._rows(tmp_path, series.IN_FORCE_DIR, "SOL", HOUR - H, HOUR)
    assert got == {HOUR: [D("0.000011")]}
    assert series._rows(tmp_path, series.IN_FORCE_DIR, "ETH", HOUR - H, HOUR) == {}


def test_48_hours_are_kept(tmp_path):
    for i in range(60):
        t = HOUR + i * H
        series.want(tmp_path, "SOL", now_ms=t - 3 * 60_000)
        series.keep_in_force(tmp_path, _capture(t - 3 * 60_000))
    got = series._rows(tmp_path, series.IN_FORCE_DIR, "SOL", 0, HOUR + 100 * H)
    assert min(got) == HOUR + 59 * H - 48 * H and max(got) == HOUR + 59 * H
