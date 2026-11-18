"""THE DAY'S CLOSE FIRST (Portfolio mandate revision 3, §1.6): an order is sized only on the Daily candle just closed;
the pass after midnight reads every market's Daily tail before the rest, so that no market waits for the pass to reach
it. Measured on the timed simulation (`tests/markets_facts_simulation.py`): the instant the last market holds the day
just closed, in minutes after midnight."""
from __future__ import annotations

import pytest

#: HEAVY (Vincent, 2026-11-18): nightly, and in a PR touching its perimeter — tests.yml, browser-nightly.yml
pytestmark = pytest.mark.heavy

from openinterests.market import daily_cache
from openinterests.market import markets_facts as mf
from tests.markets_facts_simulation import DAY, MIN, night


def _last_daily_minute(tmp_path, monkeypatch, **kw) -> float:
    held = {}
    real = daily_cache._save

    def spy(root, coin, *, to_day, **k):
        real(root, coin, to_day=to_day, **k)
        if coin not in held and to_day * DAY >= spy.midnight:
            held[coin] = spy.sim_t()
    spy.midnight = 1_793_664_000_000 // DAY * DAY
    sims = []
    spy.sim_t = lambda: sims[0].t
    monkeypatch.setattr(daily_cache, "_save", spy)
    real_sim = __import__("tests.markets_facts_simulation", fromlist=["Sim"]).Sim
    monkeypatch.setattr(__import__("tests.markets_facts_simulation", fromlist=["Sim"]), "Sim",
                        lambda *a: sims.append(real_sim(*a)) or sims[-1])
    sim = night(tmp_path, monkeypatch, **kw)
    assert len(held) == len(sim.coins)
    return (max(held.values()) - spy.midnight) / MIN


def test_every_market_holds_the_day_just_closed_early_in_the_heavy_pass(tmp_path, monkeypatch):
    minute = _last_daily_minute(tmp_path, monkeypatch)
    print("LAST DAILY at %.1f min after midnight" % minute)
    assert minute < 40                                         # the whole heavy pass, read market by market, ran to ~74


def test_without_it_the_last_market_waits_for_the_pass_to_reach_it(tmp_path, monkeypatch):
    monkeypatch.setattr(mf, "DAILY_FIRST", False)
    minute = _last_daily_minute(tmp_path, monkeypatch)
    print("LAST DAILY without daily-first at %.1f min" % minute)
    assert minute > 60


def test_a_market_already_holding_the_day_is_not_read_again(tmp_path):
    reads = []

    def daily_read(coin, iv, start, now, **k):
        reads.append(coin)
        return []
    day = 1_793_664_000_000 // DAY
    daily_cache._save(tmp_path, "A", from_day=day - 800, to_day=day, full_day=day, rows=[])
    daily_cache._save(tmp_path, "B", from_day=day - 800, to_day=day - 1, full_day=day, rows=[])
    n = mf.daily_close_first(tmp_path, ["A", "B", "C"], now_ms=day * DAY + 20 * MIN, daily_read=daily_read,
                             stop=lambda: False)
    assert reads == ["B"] and n == 1                           # C has no series: the pass reads it whole, in its turn


def test_the_deadline_stops_it(tmp_path):
    day = 1_793_664_000_000 // DAY
    for c in "AB":
        daily_cache._save(tmp_path, c, from_day=day - 800, to_day=day - 1, full_day=day, rows=[])
    assert mf.daily_close_first(tmp_path, ["A", "B"], now_ms=day * DAY, daily_read=lambda *a, **k: [],
                                stop=lambda: True) == 0
