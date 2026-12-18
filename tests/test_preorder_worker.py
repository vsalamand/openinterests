"""THE MAP'S WORKER (epic-pre-order-review, S1.2; technical design AD-31, AD-49, AD-65): the nine watched markets' maps
at a close within the background's budget, measured; a restart serves the cache; a review never reads; the map one
close old while the new one is built; the levels' spent state from spotting's run when it judged the close, else the
worker's own run of `detect`, warmed once."""
from __future__ import annotations

import json
import time

import pytest

from openinterests.market import candles as cd, daily_cache, kept_candles
from openinterests.preorder import map as pm
from openinterests.preorder import worker as wk
from openinterests.spotting import detect, store
from tests.test_preorder_map import CLOSE, walk

H, H4, DAY = pm.H, pm.H4, pm.DAY
#: THE NINE MARKETS SPOTTING WATCHES (PRD « Volume », Mary's replay)
NINE = ("BTC", "ETH", "ZEC", "PUMP", "AAVE", "xyz:META", "xyz:MSTR", "xyz:CL", "xyz:XYZ100")
#: THE INSTANT: a minute and a half after the close
NOW = CLOSE + 90_000


class Clock:
    """A clock that moves only when the pacer sleeps."""

    def __init__(self, ms: int):
        self.t = ms / 1000

    def __call__(self) -> float:
        return self.t

    def sleep(self, s: float) -> None:
        self.t += max(s, 0.001)


class Venue:
    """Hyperliquid's `candleSnapshot` over each market's whole history; every call counted."""

    def __init__(self, truth: dict):
        self.truth, self.calls = truth, []

    def __call__(self, body: dict):
        req = body["req"]
        coin, iv = req["coin"], req["interval"]
        self.calls.append((coin, iv, req["startTime"], req["endTime"]))
        step = cd.INTERVAL_MS[iv]
        return [{"t": k["t"], "T": k["t"] + step - 1, "s": coin, "i": iv, **{f: str(k[f]) for f in "ohlcv"}}
                for k in self.truth[(coin, iv)] if req["startTime"] <= k["t"] <= req["endTime"]]


def _keep(root, coins, *, hours_behind: int = 1) -> dict:
    """Markets' pass's files for `coins`: the 1h kept `hours_behind` closes before CLOSE, the 4h and Daily current."""
    truth = {}
    for i, coin in enumerate(coins):
        hours = walk(721 + 4, H, CLOSE, seed=100 + i)
        four = walk(340, H4, CLOSE // H4 * H4, seed=200 + i)
        daily = walk(800, DAY, CLOSE // DAY * DAY, seed=300 + i)
        truth[(coin, "1h")], truth[(coin, "4h")], truth[(coin, "1d")] = hours, four, daily
        kept = hours[:len(hours) - hours_behind] if hours_behind else hours
        kept_candles._save(root, coin, "1h", kept[-721:], NOW - DAY, writer="markets")
        kept_candles._save(root, coin, "4h", four, NOW - DAY, writer="markets")
        end = NOW // DAY
        daily_cache._save(root, coin, from_day=end - 800, to_day=end, full_day=end, rows=daily)
    return truth


@pytest.fixture
def mainnet(monkeypatch):
    monkeypatch.setenv("OI_NETWORK", "mainnet")


def _worker(root, truth, clock):
    venue = Venue(truth)
    reads = wk.Reads(root, clock=clock, sleep=clock.sleep, post=venue)
    return wk.Worker(root, reads=reads, clock=clock, sleep=clock.sleep), venue, reads


def test_the_nine_watched_markets_maps_at_a_close_fit_the_background_budget(tmp_path, mainnet):
    truth = _keep(tmp_path, NINE)
    clock = Clock(NOW)
    w, venue, reads = _worker(tmp_path, truth, clock)
    for coin in NINE:
        assert w.map(coin) is None                     # nothing held: pending, queued
    t0 = time.process_time()
    assert w.run_once() == len(NINE)
    cpu = time.process_time() - t0
    for coin in NINE:
        m = w.map(coin)
        assert m["close_ms"] == CLOSE and m["inputs"][pm.CANDLES] == {"state": "read", "age_s": 0, "why": None}
        assert m["inputs"][pm.CANDLES_4H]["state"] == "read" and m["inputs"][pm.DAILY]["state"] == "read"
    #: THE READS: one 1h tail per market, the 4h and Daily from the files (the hours composed); 21 each
    assert sorted(c for c, iv, *_ in venue.calls) == sorted(NINE) and {iv for _, iv, *_ in venue.calls} == {"1h"}
    assert reads.pacer.total == len(NINE) * cd.weight(3) == 189
    #: WITHIN THE BACKGROUND'S CEILING ON MAINNET (192 a minute): every spend admitted in the first minute
    assert clock() - NOW / 1000 < 60
    #: THE CPU, the cold builds of the nine and their first warming of `detect`: far under the 300 ms each AD-31 aims at
    assert cpu < 9 * 0.3, cpu
    ledger = [json.loads(x) for p in (tmp_path / "reads").glob("reads-*.jsonl") for x in p.read_text().splitlines()]
    #: EVERY READ WRITTEN IN THE SHARED LEDGER AS « preorder », a background reader
    assert {x["who"] for x in ledger} == {wk.WHO} and sum(x["w"] for x in ledger) == 189
    assert wk.WHO in cd.BACKGROUND
    #: NO COIN MARKED WANTED BY THE WORKER: no reads of the funding's filler added, no writer of `series/wanted.json`
    #: beside the pages' and spotting's (adversarial review of 38cf7abe)
    assert not (tmp_path / "series" / "wanted.json").exists()


@pytest.mark.parametrize("coin", ["BTC", "xyz:META", "xyz:GOLD", "xyz:EUR", "xyz:SP500", "xyz:NEW", "flx:TSLA"])
def test_the_markets_sessions_are_the_historys_rule(tmp_path, coin):
    from openinterests.account import context
    categories = {"xyz:META": "stocks", "xyz:GOLD": "commodities", "xyz:EUR": "fx", "xyz:SP500": "indices",
                  "flx:TSLA": "preipo"}
    reads = wk.Reads(tmp_path)
    reads._categories = (NOW // H, categories)
    assert reads.sessions(coin, NOW) == context.sessions_of(coin, categories)


def test_a_restart_serves_the_cache_without_reading(tmp_path, mainnet):
    truth = _keep(tmp_path, ("ETH", "BTC"))
    clock = Clock(NOW)
    w, _venue, _ = _worker(tmp_path, truth, clock)
    w.map("ETH")
    w.run_once()
    built = w.map("ETH")
    assert (tmp_path / "preorder" / "map-cache" / "ETH.json").is_file()

    class Refuses:
        def __getattr__(self, name):
            raise AssertionError(f"a read at a restart: {name}")
    again = wk.Worker(tmp_path, reads=Refuses(), clock=clock)
    assert again.map("ETH") == json.loads(json.dumps(built, default=str))
    assert again.status()["queue"] == 0


def test_the_map_one_close_old_serves_while_the_new_one_is_queued(tmp_path, mainnet):
    truth = _keep(tmp_path, ("ETH", "BTC"))
    clock = Clock(NOW)
    w, _venue, _ = _worker(tmp_path, truth, clock)
    w.map("ETH")
    w.run_once()
    clock.t += 3600                                     # the next close
    old = w.map("ETH")
    assert old["close_ms"] == CLOSE and w.status()["queue"] == 1
    clock.t += 3600                                     # two closes later: the old map no longer serves
    assert w.map("ETH") is None
    #: ONE JOB PER COIN: the newer close replaces the older one
    assert w.status()["queue"] == 1 and w.status()["oldest_close_ms"] == CLOSE + 2 * H


def test_a_review_never_reads_never_builds(tmp_path):
    class Refuses:
        def __getattr__(self, name):
            raise AssertionError(f"a read on the review's path: {name}")
    w = wk.Worker(tmp_path, reads=Refuses(), clock=Clock(NOW))
    assert w.map("ETH") is None and w.map("ETH") is None
    assert w.status()["queue"] == 1                     # queued once


def test_a_failed_build_keeps_serving_and_is_retried_at_most_once_a_minute(tmp_path, mainnet):
    clock = Clock(NOW)

    class Fails:
        def candles(self, *a, **k):
            raise RuntimeError("disk full")
    w = wk.Worker(tmp_path, reads=Fails(), clock=clock)
    w.map("ETH")
    assert w.run_once() == 0 and "disk full" in w.status()["last_error"]
    assert w.want("ETH", CLOSE) is False
    clock.t += 61
    assert w.want("ETH", CLOSE) is True


def test_the_levels_spent_state_is_spottings_when_it_judged_the_close(tmp_path, mainnet):
    truth = _keep(tmp_path, ("ETH", "BTC"))
    reclaim = {"id": "a" * 16, "coin": "ETH", "kind": "reclaim", "close_ms": CLOSE - 2 * H,
               "levels": [{"name": "PDL", "price": "1"}], "close": "1", "extreme": "1", "move": "up",
               "mean_rate": None, "bridged_hour_ms": None}
    store.write_events(tmp_path, [reclaim])
    store.save_markets(tmp_path, {"ETH": {"last_close_ms": CLOSE, "spent": []}})
    clock = Clock(NOW)
    w, _venue, _ = _worker(tmp_path, truth, clock)
    w.map("ETH")
    w.run_once()
    m = w.map("ETH")
    assert m["events"] == [{"kind": "reclaim", "level": "PDL", "price": "1", "close_ms": CLOSE - 2 * H}]
    assert not (tmp_path / "preorder" / "spent" / "ETH.json").exists()


def test_else_its_own_detect_warmed_once_from_the_months_start_then_one_close_at_a_time(tmp_path, monkeypatch):
    hours = walk(721, H, CLOSE, seed=5)
    daily = walk(800, DAY, CLOSE // DAY * DAY, seed=6)
    calls = []
    real = detect.detect

    def counted(state, coin, cs, d, f, c):
        calls.append(c)
        return real(state, coin, cs, d, f, c)
    monkeypatch.setattr(detect, "detect", counted)
    first = wk.own_events(tmp_path, "ETH", CLOSE - H, hours, daily)
    month = 1_796_083_200_000                           # 2026-12-01 00:00 UTC
    assert calls[0] == month + H and calls[-1] == CLOSE - H and len(calls) == (CLOSE - H - month) // H
    calls.clear()
    second = wk.own_events(tmp_path, "ETH", CLOSE, hours, daily)
    assert calls == [CLOSE] and second[:len(first)] == first
    #: THE SAME EVENTS AS ONE RUN OVER THE SAME CLOSES
    st, want = {}, []
    for c in range(month + H, CLOSE + 1, H):
        got, st = real(st, "ETH", hours, daily[-wk.DETECT_DAILY_DAYS:], {}, c)
        want += got
    assert json.loads(json.dumps(second, default=str)) == json.loads(json.dumps(want, default=str))
    doc = json.loads((tmp_path / "preorder" / "spent" / "ETH.json").read_text())
    assert doc["last_close_ms"] == CLOSE and doc["state"] == json.loads(json.dumps(st, default=str))


def test_a_close_whose_candle_is_not_served_yet_is_judged_later_never_marked_done(tmp_path):
    """Review of 38cf7abe: spotting's run's rule, « never marked done unjudged »."""
    hours = walk(721, H, CLOSE, seed=5)
    daily = walk(800, DAY, CLOSE // DAY * DAY, seed=6)
    wk.own_events(tmp_path, "ETH", CLOSE, hours[:-1], daily)
    path = tmp_path / "preorder" / "spent" / "ETH.json"
    assert json.loads(path.read_text())["last_close_ms"] == CLOSE - H
    calls = []
    real = detect.detect

    def counted(state, coin, cs, d, f, c):
        calls.append(c)
        return real(state, coin, cs, d, f, c)
    import unittest.mock
    with unittest.mock.patch.object(detect, "detect", counted):
        wk.own_events(tmp_path, "ETH", CLOSE, hours, daily)
    assert calls == [CLOSE] and json.loads(path.read_text())["last_close_ms"] == CLOSE


def test_spottings_events_of_one_market_are_read_across_months(tmp_path):
    nov30, dec2 = 1_796_000_000_000, 1_796_200_000_000
    evs = [{"id": f"{i:016x}", "coin": coin, "kind": "reclaim", "close_ms": t, "levels": []}
           for i, (coin, t) in enumerate((("ETH", nov30), ("ETH", dec2), ("SOL", dec2)))]
    store.write_events(tmp_path, evs)
    assert [e["close_ms"] for e in store.events_of(tmp_path, "ETH", nov30 - DAY, dec2)] == [nov30, dec2]
    assert store.events_of(tmp_path, "ETH", nov30 + 1, dec2 - 1) == []
