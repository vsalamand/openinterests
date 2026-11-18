"""THE HEAVY HOUR AND THE PASS AFTER IT, SIMULATED IN TIME (review of 2026-11-03): Markets' freshness minute by minute,
not a capacity ratio. `tests/markets_facts_simulation.py` runs the real pass — its order by each market's instant, its
publication every five markets, its yield to the engine, its spread renewals, the engine's Daily cache — on simulated
time and read costs measured on the VPS (536 weight a minute; the engine reading from :02 for 8.2 minutes)."""
from __future__ import annotations

import pytest

#: HEAVY (Vincent, 2026-11-18): nightly, and in a PR touching its perimeter — tests.yml, browser-nightly.yml
pytestmark = pytest.mark.heavy

from tests.markets_facts_simulation import MIN, night


def _unseen(sim, until_h=3) -> int:
    return sum(len(sim.unseen(sim.midnight + m * MIN)) for m in range(-40, until_h * 60))


def test_the_heavy_hour_leaves_markets_that_the_next_pass_retakes_before_they_expire(tmp_path, monkeypatch):
    sim = night(tmp_path, monkeypatch)
    print("NIGHT", sim.result, "margin %.1f min" % sim.margin_min())
    assert sim.result[0]["valued"] < 346                       # the heavy hour does not fit: a real leftover
    assert sim.result[1]["valued"] == 346
    assert _unseen(sim) == 0                                   # yet Markets shows every market, every minute
    assert sim.margin_min() >= 2.5


def test_the_weekly_renewal_night_too(tmp_path, monkeypatch):
    sim = night(tmp_path, monkeypatch, week_old=True)
    print("RENEWAL", sim.result, "margin %.1f min" % sim.margin_min())
    assert _unseen(sim) == 0
    assert sim.margin_min() >= 2.5


def test_the_former_35_minute_window_left_markets_unseen(tmp_path, monkeypatch):
    """The simulation tells a window too short: what made the 54 minutes necessary."""
    sim = night(tmp_path, monkeypatch, deadline=35 * 60_000)
    print("35 MIN", sim.result, "unseen market-minutes", _unseen(sim))
    assert _unseen(sim) > 0
