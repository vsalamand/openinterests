"""ONE HOURLY SCAN BEHIND THE HOME'S « TRENDING », WHOLE (framing 109-spotting, build/DESIGN-SCAN.md): its record written
once, at the end; never replaced by a poorer one, whatever cuts the run or fails under it; missed closes caught up; its
reads behind spotting's hourly run and a capture, within the background's one ceiling."""
from __future__ import annotations

import gzip
import importlib.util
import json
import os
import signal
import threading
from datetime import datetime, timezone
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.market import binance, candles as cd, hl_flow, kept_candles as kc, markets_facts as mf
from openinterests.spotting import scan, store
from openinterests.spotting import trending as tr

H, DAY, MIN = tr.H, tr.DAY, 60_000
CLOSE = int(datetime(2026, 12, 16, 15, tzinfo=timezone.utc).timestamp() * 1000)          # a Wednesday
COINS = ("BTC", "SOL", "xyz:NVDA")
CATEGORIES = {"BTC": "crypto", "SOL": "crypto", "xyz:NVDA": "stocks"}
#: EACH MARKET'S LAST MOVE: the hour it closed, and by how much
MOVES = {("BTC", CLOSE): 103, ("SOL", CLOSE - 2 * H): 97, ("xyz:NVDA", CLOSE - H): 105}


def candles(coin, close, days=45):
    """Every hour about $2M at 100, breathing; a move at its hour, with three times the dollars, undone the next."""
    out = []
    for t in range(close - days * DAY, close, H):
        k = t // H
        to = MOVES.get((coin, t + H))
        c = D(to) if to else D(100) + D(k % 3) / 10
        v = D(60_000 if to else 20_000 + 500 * (k // 24 % 5))
        out.append({"t": t, "o": D(100), "h": max(c, D(100)) + D("0.3"), "l": min(c, D(100)) - D("0.3"), "c": c, "v": v})
    return out


def daily(_coin, close):
    return [{"t": close // DAY * DAY - i * DAY, "o": D(100), "h": D(150), "l": D(50), "c": D(100), "v": D(480_000)}
            for i in range(70, 0, -1)]


class World:
    """The sources at one instant, each one breakable by name; the reads counted."""

    def __init__(self, root, close=CLOSE):
        self.root, self.now, self.down, self.read, self.flows, self.price = root, close + 5 * MIN, set(), [], [], {}
        self.on_read = lambda coin: None

    @property
    def close(self):
        return self.now // H * H

    def capture(self):
        if "captures" in self.down:
            return None
        ctx = {c: [str(self.oi(c, self.now // H * H)), str(self.price.get(c, MOVES.get((c, self.close), 100))), "100",
                   "0.0000125", "48000000"] for c in COINS}
        return {"t_ms": self.now - 2 * MIN, "ctx": ctx, "categories": CATEGORIES}

    @staticmethod
    def oi(coin, t):
        return 1000 + (t // H) % 3 + (60 if (coin, t) in MOVES else 0)

    def candles(self, coin):
        self.on_read(coin)
        if "hyperliquid" in self.down or coin in self.down:
            raise scan.Unread("candleSnapshot: HTTPError")
        self.read.append(coin)
        return candles(coin, self.close)

    def flow(self, coin, side):
        if "binance" in self.down:
            raise scan.Unread("klines not served")
        self.flows.append((coin, side))
        return {t: float((t // H % 7 - 3) * 10_000 + (400_000 if (coin, t + H) in MOVES else 0))
                for t in range(self.close - 41 * DAY, self.close, H)}

    def inputs(self, **over):
        hours = {} if "flow collector" in self.down else {
            c: {k["t"]: float(k["v"] * k["c"]) for k in candles(c, self.close, 2)} for c in COINS}
        levels = {} if "positions" in self.down else {
            CLOSE - 2 * H: {"BTC": {"wall_above": {"price": 101.0, "low": 100.9, "high": 101.1, "usd": 5e6}}}}
        x = dict(capture=self.capture,
                 hourly=lambda first, last: {t: {c: (float(self.oi(c, t)), 0.00125, 48e6) for c in COINS}
                                             for t in range(first, last + 1, H)},
                 flow_hours=lambda: hours, stored=lambda c: candles(c, self.close - H, 3), candles=self.candles,
                 daily=lambda c: daily(c, self.close),
                 oi_usd=lambda c, first, last: {t: 100 * self.oi(c, t + H) for t in range(first, last, H)},
                 paid=lambda c, first, last: {t: 0.00125 for t in range(first, last - 3 * DAY, H)},
                 flow=self.flow, position_levels=lambda first, last: levels, now=lambda: self.now)
        return scan.Inputs(**{**x, **over})

    def run(self, **over):
        self.read.clear()
        return scan.run(self.root, self.inputs(**over))

    def rows(self, cls="Crypto"):
        return {r["coin"]: r for r in scan.record(self.root)["lists"][cls]}

    def hours(self):
        return json.loads((self.root / "spotting" / scan.HOURS).read_text())


def strip(row) -> dict:
    return {x["label"].split()[0]: (x["value"], x["z"]) for x in row["strip"]}


def lines(root) -> list:
    return [json.loads(x) for p in sorted((root / "spotting").glob("scan-runs-*.jsonl")) for x in p.read_text().splitlines()]


def test_a_first_run_fills_the_record_and_every_hour_of_the_last_24(tmp_path):
    w = World(tmp_path)
    line = w.run()
    got = scan.record(tmp_path)
    assert (got["v"], got["close_ms"], line["rows"]) == (1, CLOSE, {"Crypto": 2, "TradFi": 1})
    row = w.rows()["BTC"]
    assert (row["hour_from_ms"], row["hour_to_ms"]) == (CLOSE - H, CLOSE)
    assert row["level"] == {"words": "Broke OI wall", "price": "101.00"} and row["level_strong"] is True
    assert [x["label"] for x in row["strip"]] == ["OI", "Price", "CVD perps", "Volume", "Funding APR"]
    assert all(x["z"] is not None for x in row["strip"]) and row["strip"][1]["value"] == "+3.0%"
    #: ITS MOVE TWO HOURS OLD, UNDONE SINCE: shown for the volume and the flow it read all the same
    assert w.rows()["SOL"]["hour_to_ms"] == CLOSE - 2 * H
    #: TRADFI'S SPOT IS NOT BINANCE'S
    assert ("xyz:NVDA", "spot") not in w.flows and ("xyz:NVDA", "perps") in w.flows
    kept = w.hours()["markets"]
    assert all(len(kept[c]["hours"]) == 24 for c in COINS)
    assert {"strength", "strip", "level"} <= set(kept["BTC"]["hours"][-1])
    assert lines(tmp_path)[-1]["tried"] and lines(tmp_path)[-1]["unread"] == []


def test_a_close_is_judged_once_and_a_second_run_reads_nothing(tmp_path):
    w = World(tmp_path)
    w.run()
    before = scan.record(tmp_path)
    w.now += 10 * MIN
    assert w.run()["stays"] and w.read == [] and scan.record(tmp_path) == before


@pytest.mark.parametrize("cut", ["killed", "late"])
def test_a_run_cut_before_its_end_leaves_the_record_in_place(tmp_path, cut):
    """Killed by a swap or by systemd, or its time over, after a first market read: nothing written but its line."""
    w = World(tmp_path)
    w.run()
    before, hours = scan.record(tmp_path), w.hours()
    w.now += H

    def on_read(coin):
        if len(w.read) == 1:
            if cut == "killed":
                raise SystemExit(143)
            raise scan.Late()
    w.on_read = on_read
    if cut == "killed":
        with pytest.raises(SystemExit):
            w.run()
    else:
        assert w.run()["stays"] == "out of time"
    assert scan.record(tmp_path) == before and w.hours() == hours
    assert lines(tmp_path)[-1]["stays"] and len(lines(tmp_path)[-1]["tried"]) == 2
    #: ITS TIME ALREADY OVER: no market read at all
    w.on_read = lambda coin: None
    assert w.run(until_ms=w.now)["stays"] == "out of time" and w.read == []
    #: THE NEXT RUN GOES ON FROM THERE
    assert w.run()["rows"] and scan.record(tmp_path)["close_ms"] == CLOSE + H


def test_two_closes_missed_are_judged_at_the_next_run_as_a_first_fill_would(tmp_path):
    w = World(tmp_path, CLOSE - 3 * H)
    w.run()
    w.now = CLOSE + 5 * MIN
    w.run()
    fresh = World(tmp_path / "fresh")
    fresh.run()
    assert scan.record(tmp_path)["lists"] == scan.record(fresh.root)["lists"]
    assert w.hours()["markets"] == fresh.hours()["markets"]


def test_a_market_unread_keeps_its_hours_and_the_next_run_judges_both(tmp_path):
    w = World(tmp_path, CLOSE - H)
    w.run()
    w.now = CLOSE + 5 * MIN
    w.down = {"BTC"}
    assert w.run()["unread"] == ["BTC"]
    assert [h["t"] for h in w.hours()["markets"]["BTC"]["hours"]][-1] == CLOSE - H
    assert w.hours()["unread"] == ["BTC"] and set(w.rows()) == {"BTC", "SOL"}
    w.now, w.down = CLOSE + H + 5 * MIN, set()
    w.run()
    assert [h["t"] for h in w.hours()["markets"]["BTC"]["hours"]][-2:] == [CLOSE, CLOSE + H]


def test_a_market_unread_is_read_at_the_next_run_even_when_its_new_hour_is_quiet(tmp_path):
    """Its first hour of $1M unread, nothing kept of it: the next close, under the floor, would never choose it."""
    w = World(tmp_path)
    w.down = {"BTC"}
    w.run()
    assert "BTC" not in w.hours()["markets"]
    w.now, w.down = w.now + H, set()
    w.run(flow_hours=lambda: {c: {CLOSE: 1.0} for c in COINS})
    assert "BTC" in w.read and w.rows()["BTC"]["hour_to_ms"] == CLOSE


@pytest.mark.parametrize("down", ["hyperliquid", "captures"])
def test_hyperliquid_or_the_captures_down_leave_the_record_and_its_age(tmp_path, down):
    w = World(tmp_path)
    w.run()
    before = scan.record(tmp_path)
    w.now += H
    w.down = {down}
    assert w.run()["stays"] and scan.record(tmp_path) == before


def test_hyperliquid_down_from_the_second_market_on_leaves_the_record_too(tmp_path, monkeypatch):
    """Five in a row unread are Hyperliquid's (two here, of three markets), whatever was read before them."""
    monkeypatch.setattr(scan, "DOWN", 2)
    w = World(tmp_path)
    w.run()
    before = scan.record(tmp_path)
    w.now += H
    w.on_read = lambda coin: w.down.update({"hyperliquid"} if w.read else ())
    assert w.run()["stays"] == "2 markets unread in a row" and len(w.read) == 1 and scan.record(tmp_path) == before


def test_binance_down_says_no_flow_and_is_asked_again_within_four_hours(tmp_path):
    w = World(tmp_path)
    w.down = {"binance"}
    w.run()
    row = w.rows()["BTC"]
    assert strip(row)["CVD"] == (None, None) and strip(row)["Price"][1] is not None
    w.now, w.down = w.now + H, set()
    w.run()
    assert strip(w.rows()["BTC"])["CVD"][1] is not None and w.rows()["BTC"]["hour_to_ms"] == CLOSE
    hours = {h["t"]: h for h in w.hours()["markets"]["BTC"]["hours"]}
    assert hours[CLOSE - 2 * H]["z"][tr.PERPS] is not None and hours[CLOSE - 6 * H]["z"][tr.PERPS] is None


@pytest.mark.parametrize("down", ["flow collector", "positions"])
def test_without_the_flow_collector_the_captures_choose_and_without_the_positions_no_wall_is_said(tmp_path, down):
    w = World(tmp_path)
    w.down = {down}
    assert w.run()["rows"] == {"Crypto": 2, "TradFi": 1}
    assert (w.rows()["BTC"]["level"] is None) == (down == "positions")


def test_the_markets_read_are_those_with_the_hour_s_dollars_by_the_collector_or_by_the_captures():
    ctx = {c: ["1", "100", "100", "0", day] for c, day in (("A", "30000000"), ("B", "30000000"), ("C", "500000"))}
    at = {CLOSE: {c: (1.0, 0.0, float(v[4])) for c, v in ctx.items()},
          CLOSE - H: {"A": (1.0, 0.0, 29.5e6), "B": (1.0, 0.0, 29.9e6), "C": (1.0, 0.0, 1.0)}}
    left = [{"t": CLOSE - H - DAY, "v": D(5000), "c": D(100)}]             # the same hour a day before: $0.5M left the 24h

    def chosen(flow):
        return scan.choose([CLOSE], newest=ctx, hourly=at, flow_hours=flow, stored=lambda coin: left)
    assert chosen({}) == ["A"]                                              # 0.5 + 0.5; 0.1 + 0.5; its day under the floor
    assert chosen({"A": {CLOSE - H: 7e5}, "B": {CLOSE - H: 9e5}}) == ["B"]  # the collector's figure first


# -- the script: its real readers ----------------------------------------------------------------------------------------------

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "machine" / "spotting_scan.py"


@pytest.fixture
def script():
    spec = importlib.util.spec_from_file_location("spotting_scan_script", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def machine(tmp_path, monkeypatch):
    """A data folder as Mainnet's, its hours kept up to the close before; Hyperliquid and Binance answered from `World`."""
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    root, asked, clock = tmp_path / "momentum-breakout", [], {"t": CLOSE / 1000 + 300}
    root.mkdir()
    w = World(root)
    for t in range(CLOSE - 2 * DAY - 3 * MIN, CLOSE + 5 * MIN, 5 * MIN):
        day = datetime.fromtimestamp(t / 1000, timezone.utc).strftime("%Y-%m-%d")
        close = (t // H + 1) * H if (t // H + 1) * H <= CLOSE else CLOSE
        doc = {"t_ms": t, "ctx": {c: [str(w.oi(c, close)), str(MOVES.get((c, CLOSE), 100)), "100", "0.0000125", "48000000"]
                                  for c in COINS}, "categories": CATEGORIES}
        with gzip.open(root / f"asset-ctx-{day}.jsonl.gz", "at") as f:
            f.write(json.dumps(doc) + "\n")
    for c in COINS:
        kc._save(root, c, "1h", candles(c, CLOSE - H), CLOSE)
    (root / "oi-levels" / "hours").mkdir(parents=True)
    wall = {"price": 101.0, "low": 100.9, "high": 101.1, "usd": 5e6}
    with gzip.open(root / "oi-levels" / "hours" / "2026-12-16.jsonl.gz", "wt") as f:
        f.write(json.dumps({"t_ms": CLOSE - 2 * H, "markets": {"BTC": {"as_of_ms": CLOSE - H - 5 * MIN, "share": .9,
                                                                       "levels": {"wall_above": wall}}}}) + "\n")

    def post(body):
        q = body["req"]
        asked.append((q["coin"], q["interval"], clock["t"]))
        rows = candles(q["coin"], CLOSE) if q["interval"] == "1h" else daily(q["coin"], CLOSE)
        step = cd.INTERVAL_MS[q["interval"]]
        return [{"s": q["coin"], "i": q["interval"], "t": k["t"], "T": k["t"] + step - 1, **{x: str(k[x]) for x in "ohlcv"}}
                for k in rows if q["startTime"] <= k["t"] <= q["endTime"]]
    read = cd.read
    monkeypatch.setattr(cd, "read", lambda *a, pacer=None: read(*a, post=post, pacer=pacer))
    monkeypatch.setattr(mf, "usdm_rows", lambda c, iv, a, b: {t: (D(str(v)), D(1)) for t, v in w.flow(c, "perps").items()})
    monkeypatch.setattr(binance, "facts_spot_rows",
                        lambda c, iv, a, b: {t: (D(0), D(1), D(str(v))) for t, v in w.flow(c, "spot").items()})
    w.asked, w.clock = asked, clock
    w.environ = {"OI_NETWORK": "mainnet", "OI_MOMENTUM_DIR": str(root)}
    return w


def _sleep(clock, on=lambda: None):
    def sleep(s):
        clock["t"] += s
        on()
    return sleep


def test_the_script_writes_the_record_from_the_files_mainnet_keeps(script, machine):
    m = machine
    assert script.main(m.environ, clock=lambda: m.clock["t"], sleep=_sleep(m.clock)) == 0
    row = m.rows()["BTC"]
    assert row["level"] == {"words": "Broke OI wall", "price": "101.00"} and strip(row)["Price"][0] == "+3.0%"
    assert strip(row)["OI"][0].startswith("+") and strip(row)["CVD"][1] is not None and set(m.rows("TradFi")) == {"xyz:NVDA"}
    #: ITS READS IN THE SHARED LEDGER, UNDER ITS OWN NAME, within the background's one ceiling
    reads = [json.loads(x) for p in (m.root / "reads").glob("reads-*.jsonl") for x in p.read_text().splitlines()]
    assert {r["who"] for r in reads} == {"spotting-scan"} and "spotting-scan" in cd.BACKGROUND & cd.NIGHT_BESIDE
    assert mf.engine_reading(m.root, now_s=m.clock["t"]) is True


def test_the_collector_s_dollars_are_read_at_their_own_hours_as_it_writes_them(script, tmp_path):
    flow = hl_flow.Hours(["BTC"], now_ms=CLOSE - 3 * H - MIN)
    flow.opened()
    flow.message({"channel": "subscriptionResponse", "data": {"method": "subscribe", "subscription":
                                                              hl_flow.subscription("BTC")}}, CLOSE - 3 * H - MIN)
    for i, side in enumerate("BAB"):
        t = CLOSE - (3 - i) * H + MIN
        flow.closed(t)
        flow.add({"coin": "BTC", "side": side, "px": "100", "sz": str(10 * (i + 1)), "time": t, "tid": i}, t)
    flow.closed(CLOSE + MIN)
    hl_flow._replace(tmp_path / hl_flow.FILE, flow.doc())
    got = script._inputs(tmp_path, clock=lambda: CLOSE / 1000 + 300, sleep=lambda s: None).flow_hours()
    assert got == {"BTC": {CLOSE - 3 * H: 1000, CLOSE - 2 * H: 2000, CLOSE - H: 3000}}


def test_it_reads_nothing_while_spotting_s_hourly_run_holds_its_lock(script, machine):
    """The alert leaves first: the lock held for 40 seconds, no request before it is given back."""
    m, start = machine, machine.clock["t"]
    held = store.run_lock(m.root)
    assert held.__enter__() is True

    def on():
        if m.clock["t"] >= start + 40 and m.asked == [] and not held_back:
            held_back.append(held.__exit__(None, None, None))
    held_back = []
    assert script.main(m.environ, clock=lambda: m.clock["t"], sleep=_sleep(m.clock, on)) == 0
    assert held_back and min(t for *_, t in m.asked) >= start + 40


def test_a_lock_never_given_back_ends_the_run_at_its_time_the_record_in_place(script, machine):
    m = machine
    with store.run_lock(m.root) as mine:
        assert mine
        #: NO RECORD YET: said by the exit, which alerts
        assert script.main(m.environ, clock=lambda: m.clock["t"], sleep=_sleep(m.clock)) == 1
    assert m.asked == [] and scan.record(m.root) == {} and lines(m.root)[-1]["stays"] == "out of time"


def test_a_stop_by_systemd_exits_143_its_line_written_and_no_record(script, machine):
    """A swap stops the runs in flight (SIGTERM): no alert (`SuccessExitStatus=143`), nothing half written."""
    m = machine
    with store.run_lock(m.root), pytest.raises(SystemExit) as stopped:
        script.main(m.environ, clock=lambda: m.clock["t"],
                    sleep=_sleep(m.clock, lambda: os.kill(os.getpid(), signal.SIGTERM)))
    assert stopped.value.code == 143 and scan.record(m.root) == {} and lines(m.root)[-1]["stays"] == "SystemExit: 143"


def test_it_waits_behind_a_capture_and_the_alert_run_takes_its_lock_beside_the_scan_s_look(script, machine):
    m, start = machine, machine.clock["t"]
    (m.root / "reads").mkdir()

    def on():
        if m.clock["t"] < start + 30:
            cd.touch_capturing(m.root / "reads", m.clock["t"])
    cd.touch_capturing(m.root / "reads", start)
    assert script.main(m.environ, clock=lambda: m.clock["t"], sleep=_sleep(m.clock, on)) == 0
    assert min(t for *_, t in m.asked) >= start + 30
    #: THE SCAN LOOKS AT SPOTTING'S LOCK FOR AN INSTANT: the run that starts then tries again and has it
    look =store.run_lock(m.root, retry_s=0)
    assert look.__enter__() is True
    threading.Timer(0.2, lambda: look.__exit__(None, None, None)).start()
    with store.run_lock(m.root) as mine:
        assert mine is True


def test_it_refuses_to_run_beside_a_key_or_without_its_network(script, tmp_path):
    env = {"OI_NETWORK": "mainnet", "OI_MOMENTUM_DIR": str(tmp_path)}
    assert script.main({k: v for k, v in env.items() if k != "OI_NETWORK"}) == 2
    assert script.main({**env, "OI_MOMENTUM_TESTNET_KEY": "x"}) == 2 and not (tmp_path / "spotting").exists()
