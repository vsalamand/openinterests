"""ONE HOURLY SCAN BEHIND THE HOME'S « TRENDING », WHOLE (framing 109-spotting, build/DESIGN-SCAN.md): its record written
once, at the end; never replaced by a poorer one, whatever cuts the run or fails under it; missed closes caught up; its
reads behind spotting's hourly run and a capture, within the background's one ceiling."""
from __future__ import annotations

import gzip
import importlib.util
import io
import json
import os
import signal
import threading
import urllib.request
from datetime import datetime, timezone
from decimal import Decimal as D
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from openinterests.market import (binance, candles as cd, hl_flow, kept_candles as kc, kept_series as series,
                                  markets_facts as mf)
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
    """Stopped by a swap or by systemd, or its time over, after a first market read: the record as it was, that market's
    hours kept with the close it was judged to, the close not said judged."""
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
    (done,), kept = w.read, w.hours()
    assert scan.record(tmp_path) == before and kept["close_ms"] == CLOSE
    assert {c: m["last_ms"] - CLOSE for c, m in kept["markets"].items()} == {c: H * (c == done) for c in COINS}
    for c in COINS:                                     # the hour 24 hours old left it
        was, now = ([h["t"] for h in x["markets"][c]["hours"]] for x in (hours, kept))
        assert now == was[1:] + [CLOSE + H] * (c == done)
    assert lines(tmp_path)[-1]["stays"] and len(lines(tmp_path)[-1]["tried"]) == 2
    #: ITS TIME ALREADY OVER: no market read at all
    w.on_read = lambda coin: None
    assert w.run(until_ms=w.now)["stays"] == "out of time" and w.read == [] and w.hours() == kept
    #: THE NEXT RUN GOES ON FROM THERE
    assert w.run()["rows"] and scan.record(tmp_path)["close_ms"] == w.hours()["close_ms"] == CLOSE + H


def test_a_first_fill_longer_than_a_run_ends_in_the_runs_its_markets_need_hours_closing_meanwhile(tmp_path):
    """150 markets, time for 60 a run, ten of them with a new hour of $1M at each close: 60, then 60 of the 90 left and
    the ten, then the 40 left and the ten (as many rows at most by an older hour): three runs, not one more."""
    many = [f"M{i:03}" for i in range(150)]
    w = World(tmp_path)

    def on_read(coin):
        w.now += 20_000
    w.on_read = on_read

    def run():
        close = w.close
        flow = {c: {t: 2e6 if t < CLOSE or i < 10 else 1.0 for t in range(CLOSE - DAY, close, H)}
                for i, c in enumerate(many)}
        return w.run(until_ms=w.now + 60 * 20_000, flow_hours=lambda: flow, stored=lambda c: [],
                     capture=lambda: {"t_ms": w.now, "ctx": {c: ["1000", "100", "100", "0", "48000000"] for c in many},
                                      "categories": dict.fromkeys(many, "crypto")},
                     hourly=lambda first, last: {},
                     candles=lambda c: (on_read(c), w.read.append(c), candles(c, close, 2))[2])
    read = []
    for n in range(3):
        assert scan.record(tmp_path) == {}
        w.now = CLOSE + n * H + 5 * MIN
        line = run()
        read.append(len(w.read))
    assert read[:2] == [60, 60] and 50 <= read[2] <= 60 and line["rows"] == {"Crypto": 10, "TradFi": 0}
    assert scan.record(tmp_path)["close_ms"] == w.hours()["close_ms"] == CLOSE + 2 * H
    assert set(w.hours()["markets"]) == set(many)


@pytest.mark.parametrize("since,said", [(0, 0), (H, 0), (2 * H, 1)])
def test_a_record_is_missed_two_closes_after_its_own_or_after_the_first_run(tmp_path, since, said):
    """What the unit's alert follows: never the installation itself, whose first fill may take more than a run."""
    w = World(tmp_path, CLOSE - since)
    w.down = {"captures"}
    w.run()
    assert (scan.missing_ms(tmp_path, CLOSE) >= 2 * H) == bool(said) and scan.record(tmp_path) == {}
    w.down = set()
    w.run()
    assert scan.missing_ms(tmp_path, CLOSE) == since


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


def test_a_market_unread_then_cut_while_read_again_is_still_read_at_the_run_after(tmp_path):
    """Its hour of $1M unread, the run after stopped while it waits for it, its new hour quiet: named still, or that hour is
    never looked at again (review of da0e2472)."""
    w = World(tmp_path)
    w.down = {"BTC"}
    w.run()
    quiet = lambda: {c: {t: 2e6 if c == "SOL" else 1.0 for t in (CLOSE, CLOSE + H)} for c in COINS}   # noqa: E731
    w.now, w.down = w.now + H, set()

    def on_read(coin):
        if coin == "BTC":
            raise scan.Late()
    w.on_read = on_read
    assert w.run(flow_hours=quiet)["stays"] == "out of time" and w.read and w.hours()["unread"] == ["BTC"]
    w.now, w.on_read = w.now + H, lambda coin: None
    w.run(flow_hours=quiet)
    assert "BTC" in w.read and CLOSE in [h["t"] for h in w.hours()["markets"]["BTC"]["hours"]]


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

    def chosen(flow, at=at, judged=()):
        return scan.choose([CLOSE], newest=ctx, hourly=at, flow_hours=flow, stored=lambda coin: left, judged=dict(judged))
    assert chosen({}) == ["A"]                                              # 0.5 + 0.5; 0.1 + 0.5; its day under the floor
    assert chosen({"A": {CLOSE - H: 7e5}, "B": {CLOSE - H: 9e5}}) == ["B"]  # the collector's figure first
    #: A GAP IN BOTH: the market whose hour is known first, however small; one judged to this close already, not again
    assert chosen({"B": {CLOSE - H: 9e5}}, {}) == ["B", "A"]
    assert chosen({"B": {CLOSE - H: 9e5}}, {}, {"B": CLOSE, "A": CLOSE - H}) == ["A"]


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
    names = {binance.facts_symbol(c): c for c in COINS}

    def urlopen(url, timeout=None):
        """Binance's klines, its own columns: $1M an hour, the takers' buys (10) the half of it and of the net; the spot's
        net half the perps'."""
        q = {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}
        side = "spot" if url.startswith(binance.SPOT_HOST) else "perps"
        rows = [[t, "100.1", "101.2", "99.3", "100.4", "9999.5", t + H - 1, "1000000.0", 4321, "5000.25",
                 str((1e6 + net / (1 + (side == "spot"))) / 2), "0"]
                for t, net in w.flow(names[q["symbol"]], side).items() if int(q["startTime"]) <= t <= int(q["endTime"])]
        return io.BytesIO(json.dumps(rows[:int(q["limit"])]).encode())
    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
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


def test_the_open_interest_the_funding_and_the_flows_kept_give_their_z_in_their_own_units(script, machine):
    """The captures stand for two days only: past them, the open interest of `series/oi` (hour's open, then its dollars'
    open, high, low and close) and the funding paid of `series/funding` (its hour, the rate an hour), as the captures' pass
    writes them; Binance's hourly klines by their columns."""
    m, first = machine, CLOSE - 45 * DAY
    for c in COINS:
        #: ONLY THE LAST COLUMN IS THE HOUR'S END: its contracts at its close, in whole dollars
        series._append(m.root, series.OI_DIR, c, [[k["t"], 7, 9, 5, int(10 * k["c"] * m.oi(c, k["t"] + H))]
                                                  for k in candles(c, CLOSE)])
        series._append(m.root, series.FUNDING_DIR, c, [[t, "0.00005" if (c, t) in MOVES else f"0.0000{10 + t // H % 3}"]
                                                       for t in range(first, CLOSE + H, H)])
    assert script.main(m.environ, clock=lambda: m.clock["t"], sleep=_sleep(m.clock)) == 0
    hour = m.hours()["markets"]["BTC"]["hours"][-1]
    net = m.flow("BTC", "perps")[CLOSE - H]
    assert hour["now"][tr.PERPS] == pytest.approx(net) and hour["now"][tr.SPOT] == pytest.approx(net / 2)
    assert hour["now"][tr.FUNDING] == pytest.approx(0.005)                                  # %/h
    oi, *before = [(m.oi("BTC", CLOSE - d * DAY) / m.oi("BTC", CLOSE - d * DAY - H) - 1) * 100 for d in range(20)]
    assert hour["now"][tr.OI] == pytest.approx(oi) and hour["z"][tr.OI] == pytest.approx(tr.z(tr.OI, oi, before))
    five = strip(m.rows()["BTC"])
    assert five["Funding"][0] == "43.8%" and all(five[x][1] >= 3 for x in ("OI", "Funding", "CVD"))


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
        #: NO RECORD YET: said by the exit, which alerts, two closes after the first run, not at once
        for n, code in enumerate((0, 0, 1)):
            m.clock["t"] = (CLOSE + n * H) / 1000 + 300
            assert script.main(m.environ, clock=lambda: m.clock["t"], sleep=_sleep(m.clock)) == code
    assert m.asked == [] and scan.record(m.root) == {}
    assert lines(m.root)[0]["stays"] == "out of time"


def test_a_stop_by_systemd_exits_143_its_line_and_the_hours_judged_written_and_no_record(script, machine):
    """A swap stops the runs in flight (SIGTERM): no alert (`SuccessExitStatus=143`), nothing half written, the first
    market judged not read again by the next run."""
    m, flow, start = machine, machine.flow, machine.clock["t"]

    def stopped_at_the_second(coin, side):
        if m.flows and m.flows[0][0] != coin:
            os.kill(os.getpid(), signal.SIGTERM)
        return flow(coin, side)
    m.flow = stopped_at_the_second
    with pytest.raises(SystemExit) as stopped:
        script.main(m.environ, clock=lambda: m.clock["t"], sleep=_sleep(m.clock))
    assert stopped.value.code == 143 and scan.record(m.root) == {} and lines(m.root)[-1]["stays"] == "SystemExit: 143"
    assert list(m.hours()["markets"]) == [m.flows[0][0]] and m.hours()["close_ms"] is None
    m.flow, m.clock["t"] = flow, start + 600
    first = m.flows[0][0]
    m.flows.clear()
    assert script.main(m.environ, clock=lambda: m.clock["t"], sleep=_sleep(m.clock)) == 0
    assert {c for c, _ in m.flows} == set(COINS) - {first} and m.rows() and m.hours()["close_ms"] == CLOSE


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
