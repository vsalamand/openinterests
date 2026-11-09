"""PORTFOLIO'S HEADER (Portfolio mandate §1.2, §1.9, lot A): the account's value — the last point of `portfolio`'s
`accountValueHistory`, perps + spot —, its 7 days as a thin line, « +$2.62 24h »; a read older than 3 minutes, its
value and « Last read HH:MM » (Paris) in amber in place of the curve and of the 24h; never read, « Unknown », never 0. The pill
« New orders paused » unless the trader's state says the new entries open now: `open` false, the state absent,
unreadable or older than 120 s give it — an unknown state is never shown as authorised."""
from __future__ import annotations

import json
import re

import pytest

from openinterests.research.momentum_breakout import portfolio_page as pf, trader

#: 2026-11-09 12:45 UTC = 13:45 Paris
NOW = 1794228300000
DAY = 86_400_000


def answer(week, day_pnl="2.62", at_ms=NOW - 30_000):
    hist = [[NOW - 7 * DAY + i * DAY, v] for i, v in enumerate(week)]
    return {"periods": {"week": {"accountValueHistory": hist, "pnlHistory": [[NOW, "1"]]},
                        "day": {"accountValueHistory": hist[-2:], "pnlHistory": [[NOW - DAY, "0.0"], [NOW, day_pnl]]}},
            "at_ms": at_ms, "fresh": True}


OPEN = {"open": True, "at_ms": NOW}


def test_fresh_the_value_its_seven_days_and_the_24h():
    h = pf.header(answer(["960.0", "961.5", "967.58"]), OPEN, now_ms=NOW)
    assert '<div class="pbal">$967.58</div>' in h
    assert '<polyline class="pos" points="0.0,38.0 150.0,30.9 300.0,2.0"' in h
    assert '<div class="p24"><b class="pos">+$2.62</b> 24h</div>' in h
    assert "Last read" not in h and "ppill" not in h and "today" not in h


def test_a_week_that_ends_lower_is_red_and_a_loss_is_signed():
    h = pf.header(answer(["970.0", "967.58"], day_pnl="-0.89"), OPEN, now_ms=NOW)
    assert '<polyline class="neg"' in h and '<b class="neg">−$0.89</b> 24h' in h


def test_a_read_older_than_three_minutes_says_its_hour_in_amber_in_place_of_the_24h():
    h = pf.header(answer(["960.0", "967.58"], at_ms=NOW - 4 * 60_000), OPEN, now_ms=NOW)
    assert '<div class="pbal">$967.58</div>' in h and '<div class="p24 amb">Last read 13:41</div>' in h
    assert "24h" not in h and "spark" not in h
    #: at three minutes exactly, still the 24h
    assert "Last read" not in pf.header(answer(["960.0", "967.58"], at_ms=NOW - 3 * 60_000), OPEN, now_ms=NOW)


def test_a_read_of_another_day_names_its_day():
    h = pf.header(answer(["967.58"], at_ms=NOW - DAY), OPEN, now_ms=NOW)
    assert "Last read Sun 13:45" in h


@pytest.mark.parametrize("got", [None, {"periods": {}, "at_ms": NOW, "fresh": True}])
def test_never_read_is_unknown_never_zero(got):
    h = pf.header(got, OPEN, now_ms=NOW)
    assert '<div class="pbal unk">Unknown</div>' in h and "$" not in h and "24h" not in h


@pytest.mark.parametrize("state, shown", [(OPEN, False), ({"open": False, "why": "update"}, True), (None, True),
                                          ({"at_ms": NOW}, True), ({"open": "yes"}, True)])
def test_the_pill_unless_the_trader_says_open(state, shown):
    h = pf.header(answer(["967.58"]), state, now_ms=NOW)
    assert ('<div class="ppill"><i></i>New orders paused</div>' in h) is shown
    assert "update" not in h                                     # never a cause


def _state(root, text):
    p = trader.paths(root)["state"]
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


@pytest.mark.parametrize("written, shown", [
    (json.dumps({"open": True, "at_ms": NOW - 10_000}), False),          # open and fresh: no pill
    (json.dumps({"open": False, "at_ms": NOW - 10_000}), True),          # closed
    (None, True),                                                        # absent
    ("{not json", True),                                                 # unreadable
    (json.dumps({"open": True, "at_ms": NOW - 121_000}), True)])         # older than 120 s
def test_the_pill_from_the_trader_s_state_file(tmp_path, written, shown):
    if written is not None:
        _state(tmp_path, written)
    periods = answer(["967.58"])["periods"]
    h = pf.head_of(tmp_path, "0xabc", now_ms=NOW, read=lambda body: [[k, v] for k, v in periods.items()])
    assert ("New orders paused" in h) is shown


def test_the_header_reads_portfolio_once_and_carries_it_to_the_four_views(tmp_path):
    asked = []

    def read(body):
        asked.append(body)
        a = answer(["960.0", "967.58"])["periods"]
        return [[k, a.get(k, a["week"])] for k in ("day", "week", "month", "allTime")]
    with pf.scope(tmp_path, "0xabc", now_ms=NOW, read=read):
        pages = [pf.page(v, "") for v in ("Positions", "History", "Risk", "Playbook")]
    assert asked == [{"type": "portfolio", "user": "0xabc"}]
    assert all('<div class="pbal">$967.58</div>' in p for p in pages)
    #: the order: the header, then the bar of views
    assert all(p.index('class="phead"') < p.index('class="pviews"') for p in pages)
    assert pf.HEAD == "" and "phead" not in pf.page("Positions", "")


def test_a_failed_first_read_is_unknown_and_paused(tmp_path):
    def down(body):
        raise OSError("down")
    h = pf.head_of(tmp_path, "0xabc", now_ms=NOW, read=down)
    assert "Unknown" in h and "New orders paused" in h and not re.search(r"\$0", h)
