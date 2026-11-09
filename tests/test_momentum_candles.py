"""Hyperliquid candle reads for Momentum Breakout Swing — mandate §3bis.

Written before the module, on a real recorded answer
(`tests/fixtures/momentum/jup_1d.json`: JUP Daily candles 2026-09-23 to
2026-09-29, read at 2026-09-29 01:00 UTC, the last one still open).
"""
from __future__ import annotations

import copy
import json
from decimal import Decimal
from pathlib import Path

import pytest

from openinterests.research.momentum_breakout import candles as cd
from openinterests.research.paper.market import Unavailable

FIXTURE = Path(__file__).parent / "fixtures" / "momentum" / "jup_1d.json"
DAY_MS = 86_400_000
SEP29 = 1_790_640_000_000                 # 2026-09-29 00:00 UTC


def answer():
    return json.loads(FIXTURE.read_text())


def read(reply=None, now_ms=SEP29 + 3_600_000, **kw):
    return cd.read("JUP", "1d", SEP29 - 6 * DAY_MS, now_ms,
                   post=lambda _b: answer() if reply is None else reply, **kw)


def test_only_closed_candles_are_returned_in_decimal():
    cs = read()
    assert [k["t"] for k in cs] == [SEP29 - d * DAY_MS for d in range(6, 0, -1)]
    assert all(isinstance(k[f], Decimal) for k in cs for f in "ohlcv")
    raw = answer()[5]
    assert cs[-1]["c"] == Decimal(raw["c"]) and cs[-1]["v"] == Decimal(raw["v"])


def test_the_daily_candle_of_the_last_utc_midnight_must_be_served():
    cd.require_last_daily(read(), now_ms=SEP29 + 30_000)   # Sep 28 closed at 00:00
    with pytest.raises(cd.NotServed):
        cd.require_last_daily(read()[:-1], now_ms=SEP29 + 30_000)


def test_a_gap_in_the_history_is_named():
    cs = read()
    del cs[2]
    with pytest.raises(cd.Gap):
        cd.require_contiguous(cs, "1d")
    cd.require_contiguous(read(), "1d")


@pytest.mark.parametrize("field,value", [
    ("s", "BTC"), ("i", "4h"), ("t", SEP29 - 6 * DAY_MS + 1), ("T", 1), ("l", "99"), ("v", "-1"),
    ("c", "abc"),
])
def test_a_candle_that_is_not_understood_makes_the_read_unavailable(field, value):
    reply = copy.deepcopy(answer())
    reply[0][field] = value
    with pytest.raises(Unavailable):
        read(reply)


def test_a_failed_read_is_unavailable():
    def boom(_b):
        raise OSError("down")
    with pytest.raises(Unavailable):
        cd.read("JUP", "1d", SEP29 - DAY_MS, SEP29, post=boom)


@pytest.mark.parametrize("items,w", [(0, 20), (1, 21), (60, 21), (61, 22), (200, 24),
                                     (1440, 44), (1920, 52)])
def test_the_weight_of_a_read_is_20_plus_one_per_60_items(items, w):
    assert cd.weight(items) == w


class Clock:
    def __init__(self):
        self.now, self.slept = 0.0, []

    def __call__(self):
        return self.now

    def sleep(self, s):
        self.slept.append(s)
        self.now += s


def test_the_pacer_keeps_a_rolling_minute_under_its_budget():
    clock = Clock()
    pacer = cd.Pacer(budget_per_min=100, clock=clock, sleep=clock.sleep)
    pacer.spend(60)
    clock.now = 10
    pacer.spend(30)
    assert clock.slept == []
    pacer.spend(30)                       # 120 > 100: waits until the 60 leaves at t = 60
    assert clock.now >= 60
    assert pacer.spent_in_last_minute() <= 100


def test_a_read_spends_its_weight_through_the_pacer():
    clock = Clock()
    pacer = cd.Pacer(budget_per_min=900, clock=clock, sleep=clock.sleep)
    read(pacer=pacer)
    assert pacer.total == cd.weight(7)


def test_two_priority_holders_on_one_folder_never_make_each_other_fail(tmp_path):
    """Measured on the VPS on 2026-10-02 at 16:00:05 UTC: two detections took
    the priority of the same read folder in the same second; both wrote the
    flag through ONE temporary name, and the production detection failed with
    FileNotFoundError before reading anything. Each writer now has its own
    temporary file; the flag is still replaced atomically."""
    import threading
    from openinterests.research.momentum_breakout import candles as cd
    a = cd.SharedPacer(tmp_path, "detect", priority=True)
    b = cd.SharedPacer(tmp_path, "rehearsal", priority=True)
    errors = []

    def hammer(p):
        try:
            for _ in range(300):
                p.hold()
                p.release()
        except Exception as exc:                        # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=hammer, args=(p,)) for p in (a, b)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []


# -- the shared read budget (moved from the retired detection's tests, 2026-11-09) --------------

def test_readers_share_one_minute_of_budget_and_leave_a_ledger(tmp_path):
    now = [1000.0]
    waited = []
    a = cd.SharedPacer(tmp_path, "capture", budget_per_min=100, clock=lambda: now[0],
                       sleep=lambda s: (waited.append(s), now.__setitem__(0, now[0] + s)))
    b = cd.SharedPacer(tmp_path, "engine", budget_per_min=100, clock=lambda: now[0],
                       sleep=lambda s: (waited.append(s), now.__setitem__(0, now[0] + s)))
    a.spend(60)
    b.spend(60)                                # must wait for a's spend to leave the minute
    assert waited and now[0] >= 1060
    lines = (tmp_path / "reads-1970-01-01.jsonl").read_text().splitlines()
    assert [l.split('"who": ')[1] for l in lines] == ['"capture"}', '"engine"}']


def test_a_reader_waits_while_the_priority_is_held(tmp_path):
    now = [1000.0]
    holder = cd.SharedPacer(tmp_path, "engine", clock=lambda: now[0], priority=True)
    holder.hold()

    def sleep(s):
        now[0] += s
        if now[0] >= 1030:
            holder.release()
    other = cd.SharedPacer(tmp_path, "capture", clock=lambda: now[0], sleep=sleep)
    other.spend(20)
    assert now[0] >= 1030                         # it waited for the release
