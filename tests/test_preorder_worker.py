"""THE MAP'S WORKER (epic-pre-order-review, S1.2; technical design AD-31, AD-49, AD-65): the nine watched markets' maps
at a close within the background's budget, measured; a restart serves the cache; a review never reads; the map one
close old while the new one is built; the levels' spent state from spotting's run when it judged the close, else the
worker's own run of `detect`, warmed once."""
from __future__ import annotations

import json
import time

import pytest

from openinterests.market import candles as cd, daily_cache, kept_candles
from openinterests.preorder import catalogue as cm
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


def _outside(url):
    """Binance's and Deribit's GET in these tests: refused, the kept files standing (none: « not read »)."""
    raise OSError("no outside read in this test")


def _worker(root, truth, clock):
    venue = Venue(truth)
    reads = wk.Reads(root, clock=clock, sleep=clock.sleep, post=venue, get=_outside)
    return wk.Worker(root, reads=reads, clock=clock, sleep=clock.sleep), venue, reads


def _with_firsts(root, truth, clock, monkeypatch):
    """The worker as the decisions service starts it, its first maps read from the files alone: any request they would
    make outside is counted in `asked`."""
    monkeypatch.setattr(wk, "reads_profiles", lambda: True)
    asked = []

    def refused(x):
        asked.append(x)
        raise OSError("asked outside")
    w, _venue, reads = _worker(root, truth, clock)
    w.files = wk.Reads(root, clock=clock, sleep=clock.sleep, until=0, post=refused, get=refused)
    return w, reads, asked


def test_the_nine_watched_markets_maps_at_a_close_fit_the_background_budget(tmp_path, mainnet, monkeypatch):
    #: v0004'S READS (no profile, no outside series); v0005's below
    monkeypatch.setattr(cm, "PACKAGED", "v0004")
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


def test_v0005_s_nine_maps_at_a_close_read_one_tail_of_each_fine_series_within_the_background_s_minutes(tmp_path,
                                                                                                      mainnet):
    """Design 2.8.0, AD-111 (S6's fine candles, read for v0005): their whole reads made, a close reads one tail of 5m
    and one of 15m per market beside its 1h tail, 63 of weight each, every spend on the background's pacer and
    admitted within four minutes on Mainnet's ceiling (192 a minute); Binance and Deribit refused: « not read », the
    maps built all the same."""
    from openinterests.preorder import catalogue as cm2
    assert cm2.load().reads("profiles") and cm2.load().reads("ratio")
    truth = _keep(tmp_path, NINE)
    for i, coin in enumerate(NINE):
        for interval, step in (("5m", 300_000), ("15m", 900_000)):
            n = kept_candles.keep(interval)
            cs = walk(n + 1, step, CLOSE // step * step, seed=400 + i)
            truth[(coin, interval)] = cs
            kept_candles._save(tmp_path, coin, interval, cs[-n - 1:-1], NOW - DAY, writer="markets")
    clock = Clock(NOW)
    w, venue, reads = _worker(tmp_path, truth, clock)
    for coin in NINE:
        assert w.map(coin) is None
    assert w.run_once() == len(NINE)
    assert sorted({iv for _, iv, *_ in venue.calls}) == ["15m", "1h", "5m"]
    assert reads.pacer.total == len(NINE) * 3 * cd.weight(3) == 567
    assert clock() - NOW / 1000 < 240
    for coin in NINE:
        m = w.map(coin)
        assert m["inputs"]["Profile"]["state"] == "read", (coin, m["inputs"]["Profile"])
        if coin in ("BTC", "ETH"):
            assert m["inputs"]["DVOL"]["state"] == "not_read"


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
            if name in ("flow", "flow_hours"):                          # the facts pass's file, looked at for the hour's flows
                return lambda coin: "no row of the facts pass for the coin"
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


@pytest.mark.parametrize("behind", [0, 1])
def test_a_first_review_reads_the_files_alone_and_waits_for_nothing(tmp_path, mainnet, monkeypatch, behind):
    """Mainnet, 2026-12-23 12:27 UTC, BTC: the 5m read (weight 88) waited two minutes for its room in the background's
    minute and the whole review with it. A coin nothing serves has its first map from the files at once, at the close
    they reach (`behind`: the hours kept stop one close before), then the whole one."""
    truth = _keep(tmp_path, ("ETH", "BTC"), hours_behind=behind)
    clock = Clock(NOW)
    w, _reads, asked = _with_firsts(tmp_path, truth, clock, monkeypatch)
    assert w.map("ETH") is None and w.map("ETH") is None and len(w._firsts) == 1
    w.run_firsts()
    m = w.map("ETH")
    assert m["partial"] is True and m["close_ms"] == CLOSE - behind * H
    assert {m["inputs"][k]["state"] for k in (wk.pmap.CANDLES, wk.pmap.CANDLES_4H, wk.pmap.DAILY)} == {"read"}
    assert m["inputs"][wk.pmap.PROFILE]["state"] == "not_read" and m["inputs"][wk.pmap.LEVELS]["state"] == "read"
    #: NOTHING ASKED, NOTHING WAITED, NOTHING WRITTEN TO THE CACHE
    assert asked == [] and clock.t == NOW / 1000 and not (tmp_path / wk.CACHE).exists()
    #: THE WHOLE ONE STILL QUEUED, then in its place, held and kept
    assert w.status()["queue"] == 1 and w.run_once() == 1
    whole = w.map("ETH")
    assert "partial" not in whole and whole["close_ms"] == CLOSE and (tmp_path / wk.CACHE / "ETH.json").exists()
    #: A PARTIAL ONE FINISHED AFTER IT never takes its place, and none is asked while a map one close old serves
    w.first("ETH", CLOSE)
    assert "partial" not in w.map("ETH")
    clock.t += 3600
    assert w.map("ETH")["close_ms"] == CLOSE and not w._firsts


def test_the_service_s_worker_reads_its_first_maps_from_the_files_alone(tmp_path, mainnet, monkeypatch):
    """`Worker(root)` as the decisions service builds it: with hours missing, its first maps ask nothing outside."""
    asked = []
    monkeypatch.setattr(cd, "read", lambda *a, **k: asked.append(a))
    _keep(tmp_path, ("ETH", "BTC"), hours_behind=3)
    clock = Clock(NOW)
    w = wk.Worker(tmp_path, clock=clock, sleep=clock.sleep)
    assert isinstance(w.files.candles("ETH", "1h", NOW), str) and w._first_series("ETH", CLOSE) is None
    assert asked == [] and clock.t == NOW / 1000


@pytest.mark.parametrize("interval", ["4h", "1d"])
def test_a_first_map_and_the_whole_one_keep_the_same_series_at_once(tmp_path, mainnet, monkeypatch, interval):
    """Review of 7f050f67: woken together, both compose the 4h or the Daily tail the files lack and keep it; one
    temporary name for the two, and the slower one's replace found no file, its map lost."""
    import threading
    truth = _keep(tmp_path, ("ETH",), hours_behind=0)
    if interval == "4h":
        kept_candles._save(tmp_path, "ETH", "4h", truth[("ETH", "4h")][:-1], NOW - DAY)
    else:
        end = NOW // DAY
        daily_cache._save(tmp_path, "ETH", from_day=end - 800, to_day=end - 1, full_day=end - 1,
                          rows=truth[("ETH", "1d")][:-1])
    clock = Clock(NOW)
    w = wk.Worker(tmp_path, clock=clock, sleep=clock.sleep)

    def read(reads):
        return reads.candles("ETH", "4h", NOW) if interval == "4h" else reads.daily("ETH", NOW)
    module = kept_candles if interval == "4h" else daily_cache
    replace, inside = module.os.replace, []

    def meanwhile(src, dst):
        if not inside:                                  # the whole one's file written, not yet in place
            inside.append(True)
            t = threading.Thread(target=lambda: inside.append(read(w.files)))
            t.start()
            t.join()
        replace(src, dst)
    monkeypatch.setattr(module.os, "replace", meanwhile)
    rows = read(w.reads)
    assert len(inside) == 2 and rows == inside[1] and rows[-1]["t"] == truth[("ETH", interval)][-1]["t"]


def test_the_first_review_is_answered_with_its_first_map_never_pending(tmp_path, mainnet, monkeypatch):
    """Vincent, 2026-12-23: « La revue doit être quasi instantanée »: a page told « pending » asks again 3 s later only.
    The service's worker holds that one answer until the first map is served, FIRST_WAIT_S at most; one that fails or
    lasts leaves it pending."""
    import threading
    truth = _keep(tmp_path, ("ETH", "BTC"))
    clock = Clock(NOW)
    w, reads, _asked = _with_firsts(tmp_path, truth, clock, monkeypatch)
    go = threading.Event()

    def held(*a):
        go.wait(30)
        raise RuntimeError("released")
    monkeypatch.setattr(reads, "candles", held)         # the whole ones' reads never come
    monkeypatch.setattr(wk, "FIRST_WAIT_S", 20.0)
    w.start()
    try:
        assert w.map("ETH")["partial"] is True and w.map("BTC")["partial"] is True
        #: ONE THAT FAILS: pending at once, its wait not run out
        def broken(*a):
            raise RuntimeError("unreadable")
        monkeypatch.setattr(w, "_first_series", broken)
        t0 = time.monotonic()
        assert w.map("ZEC") is None and time.monotonic() - t0 < 10
        #: ONE THAT LASTS: pending after the bound
        monkeypatch.setattr(wk, "FIRST_WAIT_S", 0.2)
        monkeypatch.setattr(w, "_first_series", held)
        t0 = time.monotonic()
        assert w.map("AAVE") is None and 0.15 < time.monotonic() - t0 < 10
    finally:
        go.set()
        w.stop()


def test_a_partial_map_whose_whole_one_failed_is_built_again(tmp_path, mainnet, monkeypatch):
    truth = _keep(tmp_path, ("ETH", "BTC"))
    clock = Clock(NOW)
    w, reads, _asked = _with_firsts(tmp_path, truth, clock, monkeypatch)
    candles = reads.candles

    def broken(*a):
        raise RuntimeError("disk full")
    monkeypatch.setattr(reads, "candles", broken)
    w.map("ETH")
    w.run_firsts()
    assert w.run_once() == 0
    assert w.map("ETH")["partial"] is True and w.status()["queue"] == 0      # it serves, the whole one a minute on
    assert w.map("ETH")["failed"] is True                                    # what it lacks « Not read », no « Checking… »
    clock.t += 61
    monkeypatch.setattr(reads, "candles", candles)
    assert w.map("ETH")["partial"] is True and w.status()["queue"] == 1
    assert w.run_once() == 1 and "partial" not in w.map("ETH")


def test_a_first_map_is_served_while_another_coin_s_whole_one_waits(tmp_path, mainnet, monkeypatch):
    """The two threads as started: the whole ones' held inside a read, the first one served all the same."""
    import threading
    import time
    truth = _keep(tmp_path, ("ETH", "BTC"))
    clock = Clock(NOW)
    w, reads, _asked = _with_firsts(tmp_path, truth, clock, monkeypatch)
    go = threading.Event()

    def held(*a):
        go.wait(30)
        raise RuntimeError("released")
    monkeypatch.setattr(reads, "candles", held)
    w.start()
    try:
        for coin in ("BTC", "ETH"):
            until = time.monotonic() + 20
            while w.map(coin) is None:
                assert time.monotonic() < until, f"no first map of {coin}"
                time.sleep(0.02)
            assert w.map(coin)["partial"] is True
    finally:
        go.set()
        w.stop()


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


# -- S2: the facts pass's row, the open interest and the premium, from files only (design 2.1.0, AD-72 to AD-74) --------

def _cap(root, t_ms, ctx, categories=None):
    from openinterests.market import capture
    capture.append(root, {"t_ms": t_ms, "ctx": ctx, **({"categories": categories} if categories else {})})


def test_the_flows_are_the_asset_page_s_row_spotting_s_newer_one_first_read_again_only_on_change(tmp_path):
    from openinterests.market import markets_facts
    row = {"cvd_perps_pct": {"1h": "-3.1"}, "cvd_perps_volume": {"1h": "5000000"}}
    (tmp_path / markets_facts.FILE).write_text(json.dumps({"markets": {"ETH": row}, "at": {"ETH": CLOSE - H}}))
    reads = wk.Reads(tmp_path)
    assert reads.flow("ETH") == {"row": row, "t_ms": CLOSE - H}
    assert reads.flow("SOL") == "no row of the facts pass for the coin"
    newer = dict(row, cvd_perps_pct={"1h": "-4"})
    (tmp_path / "spotting").mkdir()
    (tmp_path.joinpath(*markets_facts.CLOSED_HOURS)).write_text(
        json.dumps({"markets": {"ETH": newer}, "at": {"ETH": CLOSE + 60_000}}))
    assert reads.flow("ETH") == {"row": newer, "t_ms": CLOSE + 60_000}


def test_the_open_interest_is_the_captures_at_the_close_and_a_window_before(tmp_path):
    for back, oi in ((0, "1100"), (H, "1000"), (4 * H, "1100"), (DAY, "900")):
        _cap(tmp_path, CLOSE - back + 30_000, {"ETH": [oi, "150", "149.9", "0.00001", "1e8"]})
    #: A CAPTURE OUTSIDE ±10 MINUTES OF ITS INSTANT IS NONE
    _cap(tmp_path, CLOSE - 2 * DAY, {"ETH": ["1", "1", "1", "0", "1"]})
    reads = wk.Reads(tmp_path)
    got = reads.oi("ETH", CLOSE)
    assert got == {"source": "Hyperliquid", "t_ms": CLOSE + 30_000, "now": "1100", "mark": "150",
                   "before": {"1h": "1000", "4h": "1100", "24h": "900"}}
    assert reads.oi("SOL", CLOSE) == "no capture of the coin by the close"
    m, state = pm.open_interest(got, CLOSE)
    assert m["change"]["1h"] == "10.0" and m["usd"]["24h"] == "30000" and state["state"] == "read"


def test_the_premium_s_7_days_are_one_capture_an_hour_decoded_once_for_every_coin(tmp_path, monkeypatch):
    for i in range(pm.PREMIUM_HOURS + 1):
        _cap(tmp_path, CLOSE - i * H, {"ETH": ["1", str(100 + i % 10), "100", "0", "1"], "SOL": None})
    reads = wk.Reads(tmp_path)
    decoded = []
    real = wk.nearest_capture
    monkeypatch.setattr(wk, "nearest_capture", lambda root, t, **k: decoded.append(t) or real(root, t, **k))
    got = reads.premium("ETH", CLOSE)
    assert got["now"] == "0" and got["t_ms"] == CLOSE and len(got["hours"]) == pm.PREMIUM_HOURS
    assert max(map(float, got["hours"])) == 0.09
    assert reads.premium("SOL", CLOSE) == "no capture of the coin at the close"
    assert len(decoded) == pm.PREMIUM_HOURS + 1                     # the second coin decoded nothing again
    reads.premium("ETH", CLOSE + H)
    assert len(decoded) == pm.PREMIUM_HOURS + 2                     # the next close: one hour more
    assert min(reads._premiums) == CLOSE + H - pm.PREMIUM_HOURS * H  # the hour past the 7 days dropped


def test_the_listing_says_binance_s_contract_the_spot_venue_and_the_type(tmp_path):
    from openinterests.market import capture
    _cap(tmp_path, NOW - 60_000, {"BTC": ["1", "1", "1", "0", "1"]}, {"xyz:MSTR": "stocks"})
    reads = wk.Reads(tmp_path)
    assert reads.listing("BTC", NOW) == {"perps_market": True, "spot_market": True, "type": "Crypto"}
    stock = reads.listing("xyz:MSTR", NOW)
    assert stock == {"perps_market": True, "spot_market": False, "type": capture.CATEGORY["stocks"]}
    assert stock["type"] != "Crypto"


def _fine(truth, coin):
    for interval, step in (("5m", 300_000), ("15m", 900_000)):
        truth[(coin, interval)] = walk(kept_candles.keep(interval), step, CLOSE // step * step, seed=500)


def test_a_new_coin_s_day_profile_is_read_first_short_and_served_before_the_week_s(tmp_path, mainnet, monkeypatch):
    """Mainnet, 2026-12-23: BTC's profile came two minutes late, both fine series read whole (131 of weight) before
    either served. The day's from yesterday's open first, served at once to the review that waits; then the week's from
    the previous Monday."""
    truth = _keep(tmp_path, ("ETH", "BTC"))
    _fine(truth, "ETH")
    clock = Clock(NOW)
    w, reads, _asked = _with_firsts(tmp_path, truth, clock, monkeypatch)
    w.map("ETH")
    w.run_firsts()
    assert w.map("ETH")["profiles"] is None
    seen, candles, spent = [], reads.candles, []

    def watched(coin, interval, now_ms, since_ms=None):
        if since_ms is not None:
            w.run_firsts()                              # the first maps' thread, woken by the day's read
            seen.append(sorted(w.map("ETH")["profiles"] or {}))
        before = reads.pacer.total
        out = candles(coin, interval, now_ms, since_ms)
        if since_ms is not None:
            spent.append(reads.pacer.total - before)
        return out
    monkeypatch.setattr(reads, "candles", watched)
    assert w.run_once() == 1
    assert seen == [[], ["day"]]                        # before the day's read, before the week's
    whole = w.map("ETH")
    assert "partial" not in whole and sorted(whole["profiles"]) == ["day", "week"]
    assert spent[0] <= 30 and sum(spent) <= 105, spent


def test_a_series_asked_from_an_instant_is_read_from_there_and_never_again_for_a_market_listed_later(tmp_path):
    step, asked = 300_000, []
    truth = walk(400, step, CLOSE, seed=7)

    def read(coin, interval, start, end):
        asked.append(start)
        return [k for k in truth if start <= k["t"] <= end]

    def kept(since, now=NOW):
        return kept_candles.kept(tmp_path, "NEW", "5m", now_ms=now, read=read, renew=False, since_ms=since)
    day, listed = truth[200]["t"], truth[0]["t"]
    assert kept(day)[0]["t"] == day and asked == [day]
    assert kept(day)[0]["t"] == day and len(asked) == 1
    #: FROM EARLIER, BEFORE ITS LISTING: read whole once, then never again for candles that do not exist
    assert kept(listed - DAY)[0]["t"] == listed and asked[1:] == [listed - DAY]
    kept(listed - DAY), kept(day)
    assert len(asked) == 2
    #: A NEW CANDLE: its tail alone, the instant it was asked from kept
    truth.append(dict(truth[-1], t=truth[-1]["t"] + step))
    kept(listed - DAY, NOW + step)
    assert asked[2:] == [truth[-2]["t"]]
    kept(listed - DAY, NOW + step)
    assert len(asked) == 3


def test_a_page_left_open_reads_its_day_once_a_close_and_never_builds_a_map(tmp_path, mainnet, monkeypatch):
    """Review of 00b826f0: the map built at the hour's turn by an open page held the flows of the close before until the
    next one."""
    truth = _keep(tmp_path, ("ETH", "ZEC", "BTC"))
    for coin in ("ETH", "ZEC"):
        _fine(truth, coin)
    w, reads, _asked = _with_firsts(tmp_path, truth, Clock(NOW), monkeypatch)
    asked, candles = [], reads.candles
    monkeypatch.setattr(reads, "candles", lambda *a: asked.append(a) or candles(*a))
    w.opened("ZEC"), w.opened("ETH")                    # the last page alone
    assert w.run_once() == 0 and w._held("ETH") is None
    interval, since = pm.fine_needs(CLOSE)["day"]
    assert asked == [("ETH", interval, CLOSE, since)]
    w.opened("ETH")                                     # the view read again, every 15 to 60 s
    assert w.run_once() == 0 and len(asked) == 1


def test_a_week_waiting_for_its_room_lets_a_coin_opened_meanwhile_read_its_day(tmp_path, mainnet, monkeypatch):
    truth = _keep(tmp_path, ("ETH", "ZEC", "BTC"))
    for coin in ("ETH", "ZEC"):
        _fine(truth, coin)
    clock = Clock(NOW)
    w, reads, _asked = _with_firsts(tmp_path, truth, clock, monkeypatch)
    w.weeks = wk.Reads(tmp_path, clock=clock, sleep=clock.sleep, post=Venue(truth), get=_outside, within=0)
    order = []
    for name, r in (("day", reads), ("week", w.weeks)):
        def watched(coin, interval, start, end, name=name, read=r.read):
            if interval in pm.FINE:
                order.append((name, coin))
            return read(coin, interval, start, end)
        monkeypatch.setattr(r, "read", watched)
    tries, room = [], w.weeks.pacer._try

    def full(weight):                                   # no room twice, ZEC's page opened meanwhile
        tries.append(weight)
        if len(tries) == 1:
            w.opened("ZEC")
        return 30.0 if len(tries) < 3 else room(weight)
    monkeypatch.setattr(w.weeks.pacer, "_try", full)
    w.map("ETH")
    assert w.run_once() == 1
    assert [x for i, x in enumerate(order) if x != order[i - 1] or not i] == [
        ("day", "ETH"), ("week", "ETH"), ("day", "ZEC"), ("week", "ETH")]
    assert sorted(w.map("ETH")["profiles"]) == ["day", "week"]


def test_a_day_read_before_a_5m_close_still_serves_a_review_after_it(tmp_path, mainnet, monkeypatch):
    """The architect's round 4 (2026-12-23): the page opened, the day read; the review five minutes later asked the
    files up to its own instant, refused them and waited for the week's read."""
    truth = _keep(tmp_path, ("ETH", "BTC"), hours_behind=0)
    _fine(truth, "ETH")
    clock = Clock(NOW)
    w, reads, asked = _with_firsts(tmp_path, truth, clock, monkeypatch)
    interval, since = pm.fine_needs(CLOSE)["day"]
    assert not isinstance(reads.candles("ETH", interval, CLOSE, since), str)
    clock.t += 700
    w.map("ETH")
    w.run_firsts()
    m = w.map("ETH")
    assert m["partial"] is True and sorted(m["profiles"]) == ["day"] and not asked


def test_a_day_read_while_the_first_map_is_built_is_served_by_one_more(tmp_path, mainnet, monkeypatch):
    truth = _keep(tmp_path, ("ETH", "BTC"))
    _fine(truth, "ETH")
    clock = Clock(NOW)
    w, reads, _asked = _with_firsts(tmp_path, truth, clock, monkeypatch)
    premium = w.files.premium

    def during(coin, close):                            # the files read, the first map under way
        if not isinstance(reads.candles("ETH", *_day()), str):
            w._first_again("ETH", CLOSE)
        w.files.premium = premium
        return premium(coin, close)
    w.files.premium = during
    w.map("ETH")
    w.run_firsts()
    assert sorted(w.map("ETH")["profiles"]) == ["day"] and not w._firsts


def _day():
    interval, since = pm.fine_needs(CLOSE)["day"]
    return interval, CLOSE, since


def test_a_coin_seen_again_after_days_reads_the_day_alone_and_a_second_coin_s_day_goes_before_the_first_s_week(
        tmp_path, mainnet, monkeypatch):
    truth = _keep(tmp_path, ("ETH", "ZEC", "BTC"))
    for coin in ("ETH", "ZEC"):
        _fine(truth, coin)
    old = [k for k in truth[("ETH", "5m")] if k["t"] < CLOSE - 7 * DAY]
    kept_candles._save(tmp_path, "ETH", "5m", old, NOW - 7 * DAY, writer="markets")
    clock = Clock(NOW)
    w, reads, _asked = _with_firsts(tmp_path, truth, clock, monkeypatch)
    order, read = [], reads.read

    def watched(coin, interval, start, end):
        if interval in pm.FINE:
            order.append((coin, start))
        return read(coin, interval, start, end)
    monkeypatch.setattr(reads, "read", watched)
    w.map("ETH"), w.map("ZEC")
    assert w.run_once() == 2
    day, week = pm.fine_needs(CLOSE)["day"][1], pm.fine_needs(CLOSE)["week"][1]
    assert order == [("ETH", day), ("ZEC", day), ("ETH", week), ("ZEC", week)]



def test_a_day_whose_read_breaks_never_stops_the_thread_nor_the_coins_behind(tmp_path, mainnet, monkeypatch):
    """The architect's round 6 (2026-12-23): a full disk while a page's day is saved ended the maps' thread."""
    truth = _keep(tmp_path, ("ETH", "BTC"))
    _fine(truth, "ETH")
    w, reads, _asked = _with_firsts(tmp_path, truth, Clock(NOW), monkeypatch)
    candles = reads.candles

    def broken(coin, *a):
        if coin == "ZEC":
            raise OSError("disk full")
        return candles(coin, *a)
    monkeypatch.setattr(reads, "candles", broken)
    w.opened("ZEC")
    assert w.run_once() == 0 and "disk full" in w.status()["last_error"]
    w.map("ETH")
    w.opened("ZEC")
    assert w.run_once() == 1 and "partial" not in w.map("ETH")


def test_a_page_opened_before_the_close_never_reads_its_old_day_after_a_newer_one(tmp_path):
    asked = []

    class Days:
        later = None

        def candles(self, coin, interval, close_ms, since):
            asked.append((coin, close_ms))
            return "not read"
    clock = Clock(NOW)
    w = wk.Worker(tmp_path, clock=clock, sleep=clock.sleep)
    w.days = Days()
    w.opened("ETH")
    w._days()
    close = asked[0][1]
    w._day("ETH", close + H)                            # a review of the next close
    assert w._days() is None and asked == [("ETH", close), ("ETH", close + H)]


def test_a_day_read_in_the_background_s_room_whose_save_breaks_is_not_read_again_at_once(tmp_path):
    """The adversarial review of 3f0a0094 (D1): a full disk after a paid read, the pages' share taken, and the day was
    read again without a pause."""
    asked = []

    class Pages:
        later = 5.0

        def candles(self, *a):
            return "not read"

    class Background:
        later = None

        def candles(self, coin, *a):
            asked.append(coin)
            raise OSError("disk full")
    clock = Clock(NOW)
    w = wk.Worker(tmp_path, clock=clock, sleep=clock.sleep)
    w.days, w.weeks = Pages(), Background()
    w.opened("ETH")
    w._days()
    assert asked == ["ETH"] and w._days() is None and asked == ["ETH"]
    assert "disk full" in w.status()["last_error"]


def test_a_map_built_before_the_hour_s_flows_takes_them_once_the_facts_pass_has_them(tmp_path, mainnet, monkeypatch):
    """Vincent's review of 2026-12-23, 12:49 UTC: « Flows » and « Flow hours » not read, the map built before the facts
    pass had valued the coin and kept as it was until the next close."""
    from openinterests.market import markets_facts as mf
    monkeypatch.setattr(cm, "PACKAGED", "v0004")
    truth = _keep(tmp_path, ("ETH", "BTC"))

    def facts(at, share):
        (tmp_path / mf.FILE).write_text(json.dumps({"t_ms": at, "at": {"ETH": at},
                                                    "markets": {"ETH": {"cvd_perps_pct": {"1h": share}}}}))
    facts(CLOSE - 3 * H, "1")
    w, _venue, reads = _worker(tmp_path, truth, Clock(NOW))
    w.map("ETH")
    assert w.run_once() == 1
    first = w.map("ETH")
    assert first["inputs"][pm.FLOWS]["state"] == "not_read" and w.run_once() == 0      # nothing newer: built once
    spent = reads.pacer.total
    facts(CLOSE + 1, "-7.25")
    assert w.map("ETH") is first                                                      # served while it is built again
    assert w.run_once() == 1
    got = w.map("ETH")
    assert got["inputs"][pm.FLOWS]["state"] == "read" and got["flow"]["row"]["cvd_perps_pct"]["1h"] == "-7.25"
    assert {k: v for k, v in got.items() if k not in ("flow", "inputs", "built_ms")} == {
        k: v for k, v in first.items() if k not in ("flow", "inputs", "built_ms")}
    assert reads.pacer.total == spent and w.run_once() == 0                           # no read added, once a close
    #: SPOTTING'S ROW FIRST, THE PASS'S HOURS LATER (Opus's review of 0f059b2c): D11's hours taken then too
    assert got["inputs"][pm.FLOW_HOURS]["state"] == "not_read"
    (tmp_path / mf.HOURS_FILE).write_text(json.dumps({"t_ms": CLOSE, "hours": {"ETH": {"t_ms": CLOSE, "delta": ["1"] * 100}}}))
    w.map("ETH")
    assert w.run_once() == 1 and w.map("ETH")["inputs"][pm.FLOW_HOURS]["state"] == "read"
    assert reads.pacer.total == spent and w.run_once() == 0


@pytest.mark.parametrize("reader", cd.ASIDE_FOR_REVIEWS)
@pytest.mark.parametrize("minute,within", (({"markets-facts": 40}, 15), (
    #: the minute behind xyz:GOOGL's opening, as Mainnet's ledger has it
    {"markets-facts": 126, "preorder": 38, cd.PROPOSED: 20, cd.REVIEW: 21}, 35)))
def test_a_review_s_candles_go_before_the_markets_pass_which_stands_aside_while_they_wait(tmp_path, mainnet, minute,
                                                                                          within, reader):
    """Vincent, xyz:GOOGL, 2026-12-23, 20:00 UTC, a 4h candle just closed: its 1h, its 4h, its day and BTC's 4h read one
    behind the other at the background's rate, the markets' pass asking all along: over 100 s for the whole map."""
    clock = Clock(NOW)
    (tmp_path / "reads").mkdir()
    spends = [[clock.t - 60 * (i + 1) / (w + 1), 1, who] for who, w in minute.items() for i in range(w)]
    (tmp_path / "reads" / "window.json").write_text(json.dumps(sorted(spends)))
    facts = cd.pacer_for(tmp_path, reader, clock=clock)         # spotting's scan as the pass (framing 109)
    turns = []

    def sleep(s):
        end = clock.t + s
        while clock.t < end:                            # the pass asks at every turn, before them
            turns.append(facts._try(21))
            clock.t = min(clock.t + 0.5, end)
    w = wk.Worker(tmp_path, clock=clock, sleep=sleep)
    for i, weight in enumerate((21, 21, 29, 21)):
        w.reads.pacer.spend(weight)
        assert i > 2 or within > 15 or clock.t == NOW / 1000        # a quiet minute: the first three at once
    took = clock.t - NOW / 1000
    print(f"the four reads: {took:.1f} s")
    assert took <= within
    assert "spotting-scan" in cd.ASIDE_FOR_REVIEWS and all(wait is not None for wait in turns)
    clock.t += cd.REVIEWING_S                           # nothing waits any longer: the pass reads again
    assert not cd.reviewing(tmp_path / "reads", clock.t)


def test_the_accounts_ratio_reaches_the_review_while_the_candles_wait_for_their_room(tmp_path, mainnet, monkeypatch):
    """Vincent, xyz:GOOGL, 2026-12-23, 20:00:47 UTC: « Checking… Funding, Accounts ratio », Binance's ratio, which costs
    no room, read behind every candle's wait."""
    import threading
    truth = _keep(tmp_path, ("ETH", "BTC"))
    clock = Clock(NOW)
    w, reads, _asked = _with_firsts(tmp_path, truth, clock, monkeypatch)
    monkeypatch.setattr(reads, "_get", lambda url: [
        {"timestamp": CLOSE - i * H, "longShortRatio": "1.5"} for i in range(40, 0, -1)] if "binance" in url else _outside(url))
    go, candles = threading.Event(), reads.candles

    def held(*a):
        go.wait(30)
        return candles(*a)
    monkeypatch.setattr(reads, "candles", held)
    w.map("ETH")
    w.run_firsts()
    assert w.map("ETH")["inputs"][pm.RATIO]["state"] == "not_read"
    t = threading.Thread(target=w.run_once, daemon=True)
    t.start()
    try:
        until = time.time() + 20
        while not w._firsts and time.time() < until:
            time.sleep(0.01)
        w.run_firsts()
        m = w.map("ETH")
        assert m["partial"] is True and m["inputs"][pm.RATIO]["state"] == "read"
    finally:
        go.set()
        t.join(30)
    assert "partial" not in w.map("ETH")


def test_the_funding_in_force_of_a_coin_nobody_showed_is_the_last_capture_s_before_the_hour(tmp_path, monkeypatch):
    """Vincent, xyz:GOOGL, 2026-12-23: « Checking… Funding » for a coin whose rate every capture holds; the same rate
    `kept_series.keep_in_force` keeps, never one read after the hour, never one older than its bound."""
    from openinterests.market import capture as cap, kept_series
    ctx = [None] * 12
    ctx[cap.FUNDING] = "0.0000188"
    after = list(ctx)
    after[cap.FUNDING] = "0.5"
    kept = {CLOSE - 60_000: ctx, CLOSE + 5_000: after}

    def nearest(root, target, *, not_after=False):
        t = max((t for t in kept if t <= target), default=None)
        assert not_after
        return None if t is None else {"t_ms": t, "ctx": {"xyz:GOOGL": kept[t]}}
    monkeypatch.setattr(wk, "nearest_capture", nearest)
    got = wk.Reads(tmp_path, clock=Clock(NOW)).funding("xyz:GOOGL", CLOSE)
    assert got["in_force"] == {CLOSE: "0.0000188"}
    rate, state = pm.funding_in_force(got, CLOSE)
    assert state["state"] == "read" and rate["hour_ms"] == CLOSE
    assert wk.Reads(tmp_path, clock=Clock(NOW)).funding("NOTLISTED", CLOSE)["in_force"] == {}
    kept.pop(CLOSE - 60_000)
    kept[CLOSE - kept_series.IN_FORCE_BEFORE_MS - 1] = ctx
    assert wk.Reads(tmp_path, clock=Clock(NOW)).funding("xyz:GOOGL", CLOSE)["in_force"] == {}
