"""THE ARMED MARKETS AND THEIR CYCLE, LOT 5b (timeframe mandate §3.2–§3.4, §4): a pass where only the entry's unit
closed reads the armed markets alone; the cycle — armed, replaced, expired, invalidated, consumed, version retired —
is recorded once each; unknown never disarms. On the hand-derived scene of `test_strategies_arming` (AVAX's Daily
A–B–C confirmed at 00:00) beside two markets with no structure (SOL, DOGE)."""
from __future__ import annotations

from openinterests.research.momentum_breakout import candles as cd
from openinterests.research.strategies import arming, armed, engine, store
from tests.test_strategies_arming import BREAK, CONF, H, _k, b_doc, daily
from tests.test_strategies_hourly_engine import hours, put_in_service, root  # noqa: F401 — the fixture

DAY = engine.DAY
FLAT = [_k(CONF - i * DAY, 10.5, 9.5, 10) for i in range(120, -1, -1)]


def exchange(T, reads, after=()):
    def read(coin, interval, start, end, pacer=None):
        reads.append((coin, interval))
        if interval == "1d":
            return daily(*after) if coin == "AVAX" else FLAT
        if interval == "1h":
            return hours(T)
        raise cd.Unavailable("4h candles not served")

    def contexts(pacer=None, sizes=False):
        return {"t_ms": T + 60_000, "ctx": {c: ("1", "11", "11", "0", "1000000000") for c in ("AVAX", "SOL", "DOGE")},
                "sizes": {"AVAX": 2, "SOL": 2, "DOGE": 0}}
    return read, contexts


def pass_at(root, T, reads=None, after=()):
    read, contexts = exchange(T, [] if reads is None else reads, after)
    return engine.pass_close(root, now_ms=T + 120_000, read=read, contexts=contexts, oi_at=lambda c, t: (None, None))


def test_an_entry_pass_reads_the_armed_markets_alone(root):
    put_in_service(root)
    seen = []
    pass_at(root, CONF, seen)
    assert {c for c, iv in seen if iv == "1h"} == {"AVAX", "SOL", "DOGE"}       # the configuration's close: all
    assert armed.markets(root, store.load(root, "pullback", 1)) == ["AVAX"]
    seen.clear()
    pass_at(root, CONF + H, seen)
    assert {c for c, iv in seen if iv == "1h"} == {"AVAX"}                       # the entry's close: the armed one
    assert [(e["coin"], e["event"]) for e in armed.cycle(root)] == [("AVAX", "armed")]


def test_a_daily_close_under_c_invalidates_and_says_why(root):
    put_in_service(root)
    pass_at(root, CONF)
    pass_at(root, CONF + DAY, after=((11.0, 8.8, 8.95),))
    assert [(e["event"], e.get("why")) for e in armed.cycle(root)] == [
        ("armed", None), ("invalidated", "Daily close 8.95 under C 9.0")]
    assert armed.markets(root, store.load(root, "pullback", 1)) == []


def test_a_version_out_of_service_retires_its_waits(root):
    put_in_service(root)
    pass_at(root, CONF)
    store.deactivate(root, "pullback", now="2026-10-01T00:00:00.000Z")
    pass_at(root, CONF + H)
    assert [e["event"] for e in armed.cycle(root)] == ["armed", "version retired"]
    assert armed.load(root, "pullback") is None


def _state(state, cid=None, confirmed=CONF, why=None):
    return {"state": state, "reasons": [why] if why else [],
            "configuration": None if cid is None else {"id": cid, "confirmed_ms": confirmed}}


def test_the_cycle_each_event_once_unknown_never_disarms(tmp_path):
    d = b_doc()                                          # a Daily structure, a wait of 10 Daily candles
    ev = lambda: [(e["coin"], e["configuration"], e["event"]) for e in armed.cycle(tmp_path)]  # noqa: E731
    armed.update(tmp_path, d, {"AVAX": _state(arming.WAITING, "s1"), "SOL": _state(arming.WAITING, "t1")}, close_ms=CONF)
    armed.update(tmp_path, d, {"AVAX": _state(arming.ENTRY, "s1"), "SOL": _state(arming.UNDECIDABLE, why="1h")},
                 close_ms=CONF + H, consumed=lambda coin, cid: coin == "AVAX")
    armed.update(tmp_path, d, {"AVAX": _state(arming.WAITING, "s1")}, close_ms=CONF + 2 * H,
                 consumed=lambda coin, cid: True)
    assert ev() == [("AVAX", "s1", "armed"), ("SOL", "t1", "armed"), ("AVAX", "s1", "consumed")]
    assert armed.markets(tmp_path, d) == ["SOL"]                                 # consumed: never read again
    armed.update(tmp_path, d, {"SOL": _state(arming.WAITING, "t2", CONF + DAY)}, close_ms=CONF + DAY)
    armed.update(tmp_path, d, {}, close_ms=CONF + 12 * DAY)
    assert ev()[3:] == [("SOL", "t1", "replaced"), ("SOL", "t2", "armed"), ("SOL", "t2", "expired")]
