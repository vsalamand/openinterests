"""THE PERPS' BUY/SELL FLOW FROM HYPERLIQUID'S OWN TRADES (Vincent, 2026-11-27: « oui […] c'est la base du système de
data »): the collector's hourly buckets of taker buys and sells in dollars; an hour served only when its trade count and
volume match that hour's 1h candle — a hole otherwise, never a guess —; a window only when all its hours are verified;
two subscriptions a market under Hyperliquid's per-IP ceiling; the collector on Mainnet, bounded."""
from __future__ import annotations

import importlib.util
import json
import re
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.market import candle_feed as cf
from openinterests.market import candle_tails as ct
from openinterests.market import candles as cd
from openinterests.ideas.strategies import evaluate as ev
from openinterests.market import markets_facts as mf
from openinterests.market import perp_flow as pf

ROOT = Path(__file__).resolve().parents[1]
H = 3_600_000
M = 60_000
H0 = 1_795_467_600_000                                    # an hour's opening, UTC (2026-11-23 18:00)


def trade(coin, t, side, px, sz, tid):
    """One trade as Hyperliquid's `trades` channel sends it (read live on 2026-11-27)."""
    return {"coin": coin, "side": side, "px": px, "sz": sz, "time": t, "tid": tid, "hash": "0x0",
            "users": ["0xa", "0xb"]}


def trades(*ts):
    return {"channel": "trades", "data": list(ts)}


def answered(coin):
    return {"channel": "subscriptionResponse",
            "data": {"method": "subscribe", "subscription": {"type": "trades", "coin": coin}}}


def flow_lines(root):
    folder = Path(root) / ct.FOLDER
    return [json.loads(x) for p in sorted(folder.glob("flow-*.jsonl")) for x in p.read_text().splitlines()]


def play(root, events):
    """Feed the flow's judgment (`Buckets`) with timed events and write its lines where the collector writes them."""
    b = pf.Buckets()
    for at, e in events:
        if e == "open":
            b.opened(f"s{at}", at)
        elif e == "drop":
            b.dropped(at)
        elif e == "tick":
            pf.write(root, b.tick(at))
        else:
            pf.write(root, b.message(e, at))
            pf.write(root, b.tick(at))
    return b


# -- the buckets: arithmetic, eligibility, a drop, a late trade ----------------------------------------------------

def test_an_hour_s_taker_buys_and_sells_are_summed_in_dollars_with_its_count_and_volume(tmp_path):
    play(tmp_path, [(H0 - 2 * M, "open"), (H0 - M, answered("BTC")),
                    (H0 + 10 * M, trades(trade("BTC", H0 + 10 * M, "B", "100.5", "2", 1),
                                         trade("BTC", H0 + 10 * M, "A", "100", "0.5", 2))),
                    #: THE SAME TRADE DELIVERED TWICE (a snapshot overlapping the live feed): counted once
                    (H0 + 11 * M, trades(trade("BTC", H0 + 10 * M, "A", "100", "0.5", 2),
                                         trade("BTC", H0 + 20 * M, "B", "101", "1", 3))),
                    #: THE NEXT HOUR'S FIRST TRADE CLOSES IT
                    (H0 + H + M, trades(trade("BTC", H0 + H + M, "A", "102", "1", 4)))])
    [x] = flow_lines(tmp_path)
    assert x["k"] == "flow" and x["coin"] == "BTC" and x["t"] == H0 and x["by"] == "next"
    assert D(x["buy"]) == D("100.5") * 2 + D("101") and D(x["sell"]) == D("50")
    assert x["n"] == 3 and D(x["v"]) == D("3.5")


def test_an_hour_whose_subscription_was_answered_after_it_opened_is_never_written(tmp_path):
    play(tmp_path, [(H0 - 2 * M, "open"), (H0 + M, answered("BTC")),
                    (H0 + 2 * M, trades(trade("BTC", H0 + 2 * M, "B", "100", "1", 1))),
                    (H0 + H + M, trades(trade("BTC", H0 + H + M, "B", "100", "1", 2))),
                    (H0 + 2 * H + M, trades(trade("BTC", H0 + 2 * H + M, "B", "100", "1", 3)))])
    #: H0 PARTIAL (answered a minute in): absent; H0 + H, answered before it opened: written
    assert [x["t"] for x in flow_lines(tmp_path)] == [H0 + H]


def test_a_drop_loses_the_open_hours_and_a_late_trade_marks_its_hour(tmp_path):
    play(tmp_path, [(H0 - 2 * M, "open"), (H0 - M, answered("BTC")),
                    (H0 + M, trades(trade("BTC", H0 + M, "B", "100", "1", 1))),
                    (H0 + 2 * M, "drop")])
    assert flow_lines(tmp_path) == []
    play(tmp_path, [(H0 + H - 2 * M, "open"), (H0 + H - M, answered("ETH")),
                    (H0 + H + M, trades(trade("ETH", H0 + H + M, "B", "10", "1", 1))),
                    (H0 + 2 * H + 2 * M, {"channel": "pong"}),         # closed by the clock, the connection alive
                    (H0 + 2 * H + 3 * M, trades(trade("ETH", H0 + H + 59 * M, "A", "10", "1", 2)))])
    got = [(x["k"], x["t"]) for x in flow_lines(tmp_path)]
    assert got == [("flow", H0 + H), ("late", H0 + H)]


def test_a_quiet_hour_answered_before_it_opened_is_written_zero_by_the_clock_on_a_live_connection(tmp_path):
    play(tmp_path, [(H0 - 2 * M, "open"), (H0 - M, answered("XYZ")),
                    (H0 + H + cf.GRACE_MS + 1_000, {"channel": "pong"})])
    [x] = flow_lines(tmp_path)
    assert (x["k"], x["t"], x["n"], D(x["buy"]), D(x["sell"]), D(x["v"])) == ("flow", H0, 0, 0, 0, 0)


# -- the reader: an hour verified against its 1h candle, a hole otherwise ---------------------------------------

def candle_line(root, coin, t, n, v, kind="c", by="next"):
    line = {"k": kind, "coin": coin, "t": t} if kind == "none" else \
        {"k": kind, "coin": coin, "t": t, "T": t + H - 1, "o": "1", "h": "1", "l": "1", "c": "1", "v": v, "n": n,
         "at": t + H - 1, "s": "s", "g": 1, "by": by}
    ct.Store(root).hours([line])


def flow_line(root, coin, t, n, v, buy, sell, kind="flow"):
    pf.write(root, [{"k": kind, "coin": coin, "t": t, "buy": buy, "sell": sell, "n": n, "v": v, "s": "s"}
                    if kind == "flow" else {"k": kind, "coin": coin, "t": t, "s": "s"}])


def test_an_hour_is_served_only_when_its_count_and_volume_match_its_candle(tmp_path):
    flow_line(tmp_path, "BTC", H0, 3, "3.5", "302", "50")
    candle_line(tmp_path, "BTC", H0, 3, "3.50")
    flow_line(tmp_path, "BTC", H0 + H, 3, "3.5", "302", "50")
    candle_line(tmp_path, "BTC", H0 + H, 4, "3.5")                     # one trade more on the candle
    flow_line(tmp_path, "BTC", H0 + 2 * H, 3, "3.5", "302", "50")
    candle_line(tmp_path, "BTC", H0 + 2 * H, 3, "3.6")                 # a volume apart
    flow_line(tmp_path, "BTC", H0 + 3 * H, 3, "3.5", "302", "50")      # no candle held
    flow_line(tmp_path, "BTC", H0 + 4 * H, 1, "1", "10", "0")
    candle_line(tmp_path, "BTC", H0 + 4 * H, 1, "1")
    flow_line(tmp_path, "BTC", H0 + 4 * H, 0, "0", "0", "0", kind="late")  # a trade after its close
    flow_line(tmp_path, "BTC", H0 + 5 * H, 0, "0", "0", "0")
    candle_line(tmp_path, "BTC", H0 + 5 * H, 0, "0", kind="none")      # no trade on both sides
    rows = pf.Flow(tmp_path).rows("BTC", "1h", H0 - 2 * H, H0 + 7 * H)
    assert rows == {H0: (D("252"), D("352"), D("3.5")), H0 + 5 * H: (D(0), D(0), D(0))}


def test_a_market_never_collected_is_unavailable_with_its_reason(tmp_path):
    with pytest.raises(cd.Unavailable):
        pf.Flow(tmp_path).rows("BTC", "1h", H0, H0 + 2 * H)


# -- the facts: a window only when every hour is verified, against the pass's own candle too ---------------------

def _reading(end, hours, v="3.5"):
    c1 = [{"t": t, "o": D(1), "h": D(1), "l": D(1), "c": D(1), "v": D(v)} for t in hours]
    return ev.Reading(coin="BTC", signal_candle_ms=end, at_ms=end + 20 * M, daily="no", four_hours="no",
                      candles={"1h": c1}, spot={}, closed_at_ms=end)


def test_a_window_is_served_only_once_all_its_hours_are_verified(tmp_path):
    end = H0 + 4 * H
    hours = [end - 4 * H + i * H for i in range(4)]
    three = {t: (D("10"), D("100"), D("3.5")) for t in hours[1:]}
    got, why = mf.facts_of(_reading(end, hours), {"1h": three})
    #: 1H HELD: served; 4H MISSING ONE HOUR: absent, never three hours presented as four
    assert got["cvd_perps"]["1h"] == "10" and D(got["cvd_perps_pct"]["1h"]) == 10
    assert "4h" not in got["cvd_perps"] and "4h" not in got.get("cvd_perps_pct", {})
    assert why["cvd_perps|4h"] and why["cvd_perps_pct|4h"]
    four = {**three, hours[0]: (D("-30"), D("100"), D("3.5"))}
    got, _why = mf.facts_of(_reading(end, hours), {"1h": four})
    assert got["cvd_perps"]["4h"] == "0" and D(got["cvd_perps_pct"]["4h"]) == 0


def test_an_hour_whose_volume_differs_from_the_pass_s_own_candle_is_a_hole(tmp_path):
    end = H0 + H
    got, why = mf.facts_of(_reading(end, [H0], v="3.6"), {"1h": {H0: (D("10"), D("100"), D("3.5"))}})
    assert "cvd_perps" not in got and why["cvd_perps|1h"]


def test_the_pass_reads_the_perps_flow_from_the_collector_never_binance(tmp_path, monkeypatch):
    monkeypatch.setattr(mf, "usdm_rows", lambda *a, **k: pytest.fail("Binance USDⓈ-M read"))
    flow_line(tmp_path, "BTC", H0, 3, "3.5", "302", "50")
    candle_line(tmp_path, "BTC", H0, 3, "3.5")
    read = lambda *a, **k: []                                           # noqa: E731
    _r, perps = mf.reading(tmp_path, "BTC", now_ms=H0 + H + 20 * M, read=read, daily_read=read,
                           spot_rows=lambda *a, **k: {}, renew=False)
    assert perps["1h"] == {H0: (D("252"), D("352"), D("3.5"))}


# -- the subscriptions: two a market, under Hyperliquid's per-IP ceiling ------------------------------------------

def test_the_ceiling_holds_two_subscriptions_for_every_market_shown_under_hyperliquid_s_thousand_per_ip():
    #: HYPERLIQUID'S « Rate limits and user limits » (read 2026-11-27): 1 000 subscriptions PER IP ADDRESS — a second
    #: connection from the same machine adds none
    assert cf.PER_IP_SUBSCRIPTIONS == 1000 and cf.PER_MARKET == 2
    assert cf.CEILING + cf.FOLLOW_RESERVED + cf.TICKETS_RESERVED + cf.MARGIN == cf.PER_IP_SUBSCRIPTIONS
    assert cf.ceiling(0) == cf.CEILING == 750
    #: THE 357 MARKETS MARKETS SHOWS (2026-11-27), candles and trades: 714, held
    assert cf.markets(0) == 375 >= 357 and cf.markets(0) * cf.PER_MARKET <= cf.CEILING
    assert cf.markets(250) == 300


class Conn:
    def __init__(self):
        self.sent, self.inbox = [], []

    def subscribe_to(self, sub):
        self.sent.append((sub["type"], sub["coin"]))
        self.inbox.append(answered(sub["coin"]) if sub["type"] == "trades" else
                          {"channel": "subscriptionResponse", "data": {"method": "subscribe", "subscription": sub}})

    def unsubscribe_from(self, sub):
        self.sent.append(("unsub-" + sub["type"], sub["coin"]))

    def ping(self):
        pass

    def recv(self, timeout=1.0):
        return self.inbox.pop(0) if self.inbox else {"channel": "pong"}

    def close(self):
        pass


def test_the_collector_subscribes_each_market_s_candle_and_trades_and_writes_its_flow(tmp_path):
    clock = {"t": (H0 - 5 * M) / 1000}
    conn = Conn()
    c = cf.Collector(tmp_path, connect=lambda: conn, clock=lambda: clock["t"],
                     sleep=lambda s: clock.__setitem__("t", clock["t"] + s), universe=lambda _n: ["BTC", "xyz:TSLA"],
                     follow=lambda: 0)
    for _ in range(20):
        c.step()
        clock["t"] += 0.2
    assert conn.sent == [("candle", "BTC"), ("trades", "BTC"), ("candle", "xyz:TSLA"), ("trades", "xyz:TSLA")]
    conn.inbox.append(trades(trade("xyz:TSLA", H0 + M, "A", "400", "2", 7)))
    clock["t"] = (H0 + M) / 1000
    c.last_message = clock["t"] - 1                                     # the time between lived, pongs flowing
    c.step()
    clock["t"] = (H0 + H + cf.GRACE_MS + 1_000) / 1000
    c.last_message = clock["t"] - 1
    c.last_status = -1e18
    c.step()
    got = {(x["coin"], x["t"]): x for x in flow_lines(tmp_path)}
    assert D(got[("xyz:TSLA", H0)]["sell"]) == 800 and got[("BTC", H0)]["n"] == 0
    status = json.loads((tmp_path / ct.FOLDER / "status.json").read_text())
    assert status["subscribed"] == 4 and status["markets"] == 2 and status["ceiling"] == cf.ceiling(0)


# -- Mainnet runs it, bounded on its 1-vCPU, 961 MB machine ----------------------------------------------------

def _units():
    spec = importlib.util.spec_from_file_location("mainnet_units_flow", ROOT / "deploy" / "mainnet" / "units.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_mainnet_runs_the_collector_bounded_and_starts_it():
    U = _units()
    assert "openinterests-markets-ws.service" in U.RENDERED and "openinterests-markets-ws.service" not in U.LEFT_OUT
    unit = U.units(ROOT / "deploy")["openinterests-mainnet-markets-ws.service"]
    service = unit.split("[Service]\n", 1)[1]
    memory = int(re.search(r"^MemoryMax=(\d+)M$", service, re.M).group(1))
    cpu = int(re.search(r"^CPUQuota=(\d+)%$", service, re.M).group(1))
    assert memory <= 150 and cpu <= 30 and re.search(r"^Nice=(1\d)$", service, re.M)
    assert "Environment=OI_NETWORK=mainnet" in service and "User=oi-mainnet" in service
    script = (ROOT / "deploy" / "mainnet-env.sh").read_text()
    assert "markets-ws.service" in script.split("STARTED=(", 1)[1].split(")", 1)[0]
    #: A RELEASE SERVED BEFORE IT, WITHOUT THE UNIT, STILL READS AS SERVED (`carried`): `replace` can leave it
    assert re.search(r"case \"\$1\" in [^)]*markets-ws\.\*", script)


# -- the relecteur's review of f0accce0 --------------------------------------------------------------------------

def test_the_snapshot_after_a_reconnection_never_marks_an_hour_already_verified(tmp_path):
    """Relecteur, finding 3: a reconnection in the same process, the snapshot of the last trades sent on subscribing
    reached back into hours the previous session had written — each marked `late`, a hole for good. A trade older than
    its subscription's answer is never judged: it can neither fill nor mark an hour."""
    b = play(tmp_path, [(H0 - 2 * M, "open"), (H0 - M, answered("BTC")),
                        (H0 + 10 * M, trades(trade("BTC", H0 + 10 * M, "B", "100", "1", 1))),
                        (H0 + H + M, trades(trade("BTC", H0 + H + M, "B", "100", "1", 2)))])
    assert [(x["k"], x["t"]) for x in flow_lines(tmp_path)] == [("flow", H0)]
    b.dropped(H0 + H + 2 * M)
    b.opened("s2", H0 + H + 3 * M)
    pf.write(tmp_path, b.message(answered("BTC"), H0 + H + 3 * M))
    #: ITS SNAPSHOT: trades of H0, written by the previous session, and of the hour open at the drop
    pf.write(tmp_path, b.message(trades(trade("BTC", H0 + 10 * M, "B", "100", "1", 1),
                                        trade("BTC", H0 + H + M, "B", "100", "1", 2)), H0 + H + 3 * M))
    pf.write(tmp_path, b.message(trades(trade("BTC", H0 + 2 * H + M, "B", "100", "1", 3)), H0 + 2 * H + M))
    assert [(x["k"], x["t"]) for x in flow_lines(tmp_path)] == [("flow", H0)]


def test_the_pass_s_reader_holds_eight_days_of_four_hundred_markets_in_little_memory(tmp_path):
    """Relecteur, finding 1: the reader held 9 days of every market's candle and flow lines as Decimals — 80 MB
    measured for 400 markets, under the facts pass's MemoryMax of 300 MB. The hours the pass asks (8 days) only, kept
    as text, parsed when an hour is verified."""
    import tracemalloc
    end = H0 + 9 * 24 * H
    coins = [f"C{i:03d}" for i in range(400)]
    candles, flows = [], []
    for h in range(9 * 24):
        t = end - (h + 1) * H
        for c in coins:
            candles.append({"k": "c", "coin": c, "t": t, "T": t + H - 1, "o": "1.2345", "h": "1.2399", "l": "1.2301",
                            "c": "1.2377", "v": "123456.78", "n": 1234, "at": t + H - 1, "s": "123-456", "g": 1,
                            "by": "next"})
            flows.append({"k": "flow", "coin": c, "t": t, "buy": "76543.123456", "sell": "65432.987654", "n": 1234,
                          "v": "123456.78", "s": "123-456", "by": "next"})
    ct.Store(tmp_path).hours(candles)
    pf.write(tmp_path, flows)
    del candles, flows
    tracemalloc.start()
    try:
        f = pf.Flow(tmp_path)
        rows = f.rows("C000", "1h", end - 8 * 24 * H, end)
        _cur, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert len(rows) == 8 * 24 and rows[end - H] == (D("76543.123456") - D("65432.987654"),
                                                    D("76543.123456") + D("65432.987654"), D("123456.78"))
    assert peak < 40e6, peak
