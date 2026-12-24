"""S7 OF THE PRE-ORDER REVIEW AND CATALOGUE v0005 (epic-pre-order-review, technical design 2.8.0, AD-117 to AD-121;
AT-57 to AT-61): Hyperliquid's own taker flow collected per hour (gaps, never zeros), D10 and D1 on it where Binance
lists no contract; G13 on Binance's accounts ratio; I8 on Deribit's DVOL; G8 on the macro releases' calendar, earnings
not read; v0005 built from the validated table, v0004's rows as served."""
from __future__ import annotations

import copy
import json
from decimal import Decimal as D

import pytest

from openinterests.market import candle_feed as cf
from openinterests.market import hl_flow as hf
from openinterests.market import horizon as hz
from openinterests.market import macro
from openinterests.preorder import catalogue as cm
from openinterests.preorder import facts as fx
from openinterests.preorder import map as pmap
from openinterests.preorder import outside
from scripts import catalogue_build as cb
from tests.test_preorder_facts import CLOSE, READ, account, evaluate, oi, ticket, world

H = 3_600_000
M = 60_000
V4, V5 = cm.load("v0004"), cm.load("v0005")
SWING = (hz.SWING, hz.DEFAULT)
INTRADAY = (hz.INTRADAY, hz.TARGET_NEAR)


def fact(fid, order, m, h=SWING, cat=V5) -> dict:
    return next(f for f in evaluate(order, m, account(), h, cat) if f["id"] == fid)


def trade(coin, side, px, sz, t) -> dict:
    return {"coin": coin, "side": side, "px": str(px), "sz": str(sz), "time": t, "tid": 1}


def trades(*ts) -> dict:
    return {"channel": "trades", "data": list(ts)}


def ack(coin) -> dict:
    return {"channel": "subscriptionResponse",
            "data": {"method": "subscribe", "subscription": {"type": "trades", "coin": coin}}}


# -- AT-57: Hyperliquid's flow, collected ------------------------------------------------------------------------------

def test_at57_an_hour_s_buy_and_sell_per_coin_the_start_s_and_a_disconnection_s_hours_in_gaps():
    t0 = CLOSE                                                        # 10:00 UTC
    h = hf.Hours(["BTC", "xyz:MSTR"], None, now_ms=t0 + 20 * M)       # started at 10:20
    h.opened()
    h.message(ack("BTC"), t0 + 20 * M)
    h.message(ack("xyz:MSTR"), t0 + 20 * M)
    h.message(trades(trade("BTC", "B", 100, 2, t0 + 30 * M)), t0 + 30 * M)
    #: 11:00 WHOLE: « B » the buyer took, « A » the seller took, px × sz
    h.message(trades(trade("BTC", "B", 100, 3, t0 + H + 1), trade("BTC", "A", 50, 2, t0 + H + 5),
                     trade("xyz:MSTR", "A", 10, 1, t0 + H + 9)), t0 + H + 9)
    assert h.closed(t0 + 2 * H + hf.GRACE_MS) == [t0, t0 + H]
    #: A DISCONNECTION AT 12:30, BTC ANSWERED AGAIN AT 12:33 (past `RESUME_MS`), xyz:MSTR NOT
    h.dropped(t0 + 2 * H + 30 * M)
    h.opened()
    h.message(ack("BTC"), t0 + 2 * H + 33 * M)
    assert h.closed(t0 + 4 * H + hf.GRACE_MS) == [t0 + 2 * H, t0 + 3 * H]
    doc = h.doc()
    btc, mstr = doc["hours"]["BTC"], doc["hours"]["xyz:MSTR"]
    assert doc["t_ms"] == btc["t_ms"] == t0 + 3 * H and len(btc["buy"]) == len(btc["sell"]) == hf.KEEP == 360
    assert (btc["buy"][-3], btc["sell"][-3]) == (300.0, 100.0) and (mstr["buy"][-3], mstr["sell"][-3]) == (0.0, 10.0)
    #: 13:00 WHOLE AND QUIET for BTC: a true zero; the start's hour, the drop's, and the hours before the start: gaps
    assert (btc["buy"][-1], btc["sell"][-1]) == (0, 0) and t0 + 3 * H not in btc["gaps"]
    assert {t0, t0 + 2 * H} <= set(btc["gaps"]) and t0 + H not in btc["gaps"] and len(btc["gaps"]) == hf.KEEP - 2
    assert t0 + 3 * H in mstr["gaps"]
    #: THE FILE THE MAP READS: 1h whole, 4h with two gaps not read
    got = hf.window(doc, "BTC", t0 + 4 * H)
    assert got["1h"] == {"buy": 0, "sell": 0, "gaps": 0} and got["4h"] is None and got["24h"] is None
    assert hf.window(doc, "SOL", t0 + 4 * H) is None                          # not collected: D10 not applicable
    assert isinstance(hf.window(doc, "BTC", t0 + 6 * H), str)                # two hours behind: not read
    #: NO FILE (a machine without the collector, or before its first hour): every coin not applicable, never « not read »
    assert hf.window(None, "BTC", t0 + 4 * H) is None and hf.window(doc, "SOL", t0 + 6 * H) is None


def _doc(gap_hours=(), last=CLOSE - H) -> dict:
    hours = [last - (hf.KEEP - 1 - i) * H for i in range(hf.KEEP)]
    return {"t_ms": last, "start_ms": 0, "hours": {"xyz:MSTR": {
        "t_ms": last, "buy": [0 if t in gap_hours else 400_000.0 for t in hours],
        "sell": [0 if t in gap_hours else 700_000.0 for t in hours], "gaps": [t for t in hours if t in gap_hours]}}}


def test_the_hours_of_a_file_kept_100_stay_when_the_collector_keeps_360():
    #: THE FILE WRITTEN BEFORE THE CHANGE, 100 hours a coin: read again, its oldest hour outlives the next closes
    last = CLOSE - H
    old = {"t_ms": last, "start_ms": 0, "hours": {"BTC": {"t_ms": last, "buy": [float(i) for i in range(1, 101)], "sell": [1.0] * 100, "gaps": []}}}
    h = hf.Hours(["BTC"], old, now_ms=CLOSE + 1)
    h.closed(CLOSE + 24 * H + hf.GRACE_MS)
    btc = h.doc()["hours"]["BTC"]
    at = lambda t: hf.KEEP - 1 - (btc["t_ms"] - t) // H                       # noqa: E731
    assert btc["t_ms"] == last + 24 * H and btc["buy"][at(last - 99 * H)] == 1.0 and btc["buy"][at(last)] == 100.0
    assert last - 99 * H not in btc["gaps"] and last - 100 * H in btc["gaps"]


def test_at57_one_gap_in_4h_two_in_24h_are_read_more_are_not_and_the_1h_needs_its_hour():
    last = CLOSE - H
    one = hf.window(_doc({last - 2 * H}), "xyz:MSTR", CLOSE)
    assert one["24h"]["gaps"] == one["4h"]["gaps"] == 1 and one["1h"]["gaps"] == 0
    assert one["4h"] == {"buy": 1_200_000.0, "sell": 2_100_000.0, "gaps": 1}
    two = hf.window(_doc({last - 2 * H, last - 3 * H}), "xyz:MSTR", CLOSE)
    #: 24h HOLDS THE DAILY RESTART'S HOUR AND ONE MORE (a drop, a deploy): review of 3f0fea0a, one only would leave the
    #: 24 hours after any drop not read
    assert two["4h"] is None and two["24h"]["gaps"] == 2 and two["1h"] is not None
    three = hf.window(_doc({last - 2 * H, last - 3 * H, last - 10 * H}), "xyz:MSTR", CLOSE)
    assert three["24h"] is None
    assert hf.window(_doc({last}), "xyz:MSTR", CLOSE)["1h"] is None
    #: ONE HOUR LATE TOLERATED (a map built before the file's hour): the hour before read
    assert hf.window(_doc(), "xyz:MSTR", CLOSE + H)["1h"] is not None


def test_at57_the_150_markets_of_the_largest_volume_and_the_plan_s_1000():
    #: THE CAPTURE'S OWN SHAPE (`capture.FIELDS`: five values per market, the day's notional last; review of 3f0fea0a)
    from openinterests.market import capture
    assert capture.FIELDS[capture.DAY_NOTIONAL] == "dayNtlVlm"
    ctx = {f"C{i:03d}": ["1", "2", "2", "0.00001", str(1000 + i)] for i in range(300)}
    ctx["bad name"] = ["1", "2", "2", "0", "1e12"]
    got = hf.choose({"ctx": ctx})
    assert len(got) == hf.MARKETS == 150 and got[0] == "C299" and got[-1] == "C150"
    assert cf.CEILING + cf.FOLLOW_RESERVED + cf.TICKETS_RESERVED + cf.TRADES_RESERVED + cf.MARGIN == 1000
    assert cf.TRADES_RESERVED == hf.MARKETS and cf.MARGIN == 200
    #: ITS SENDS: 150 subscriptions at ten a second and a ping every five seconds, far under the 2 000 a minute
    assert hf.SENDS_PER_S * 60 + 60 // hf.PING_S + cf.SENDS_PER_MIN + 60 // cf.PING_S < cf.PER_IP_SENDS_PER_MIN


class Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


class Conn:
    def __init__(self, clock):
        self.clock, self.sent, self.closed = clock, [], False

    def subscribe_to(self, sub):
        self.sent.append(sub)

    def ping(self):
        pass

    def recv(self, timeout=1.0):
        self.clock.t += 1.0
        if self.sent and not getattr(self, "acked", False):
            self.acked = True
            return ack(self.sent[0]["coin"])
        return {"channel": "pong"}

    def close(self):
        self.closed = True


def test_at57_the_collector_ends_at_00_00_utc_after_writing_23_00(tmp_path):
    day = CLOSE // 86_400_000 * 86_400_000
    clock = Clock((day + 21 * H + 59 * M + 30_000) / 1000)            # started at 21:59:30
    conns = []

    def connect():
        conns.append(Conn(clock))
        return conns[-1]
    c = hf.Collector(tmp_path, connect=connect, clock=clock, sleep=clock.sleep, coins=["BTC"])
    c.run(stop=lambda: clock.t > (day + 25 * H) / 1000)
    assert c.done and conns[0].closed and len(conns) == 1
    assert day + 24 * H <= clock.t * 1000 < day + 24 * H + 10_000
    doc = json.loads((tmp_path / hf.FILE).read_text())
    btc = doc["hours"]["BTC"]
    assert doc["t_ms"] == day + 23 * H
    #: 22:00 AND 23:00 WHOLE (answered at 21:59:31), 21:00 THE START'S: a gap
    assert day + 22 * H not in btc["gaps"] and day + 23 * H not in btc["gaps"] and day + 21 * H in btc["gaps"]
    assert json.loads((tmp_path / hf.STATUS).read_text())["connected"] is False


def test_a_stop_mid_hour_resumes_the_hour_from_what_the_collector_wrote_within_two_minutes_never_later():
    """On Mainnet a delivery stops the collector and starts it again on the release served (the switch, AD-117 on
    Mainnet): the hour open at its stop kept whole when the next start answers the coin's subscription within
    `RESUME_MS` of the stop — its sums carried, a trade already counted (at or before the stop) never counted twice, one
    of the restart's seconds counted; a coin not whole at the stop, or a start too late, leaves the hour a gap."""
    t0 = CLOSE                                                        # 10:00 UTC
    a = hf.Hours(["BTC", "xyz:MSTR"], None, now_ms=t0 + 50 * M)
    a.opened()
    a.message(ack("BTC"), t0 + 50 * M)
    a.message(trades(trade("BTC", "B", 100, 3, t0 + H + 1)), t0 + H + 1)
    assert a.closed(t0 + H + hf.GRACE_MS) == [t0]
    #: xyz:MSTR's subscription answered at 11:10 only: its 11:00 not whole at the stop
    a.message(ack("xyz:MSTR"), t0 + H + 10 * M)
    stop = t0 + H + 30 * M
    a.message(trades(trade("BTC", "A", 50, 2, stop - 1)), stop - 1)
    kept, stopped = a.doc(), a.open_doc(stop)

    def restarted(after_ms, answered_ms):
        b = hf.Hours(["BTC", "xyz:MSTR"], kept, now_ms=stop + after_ms, open_doc=stopped)
        b.opened()
        b.message(ack("BTC"), stop + answered_ms)
        b.message(ack("xyz:MSTR"), stop + answered_ms)
        #: THE SUBSCRIPTION'S FIRST TRADES: one already counted before the stop, one of the restart's seconds
        b.message(trades(trade("BTC", "A", 50, 2, stop - 1), trade("BTC", "B", 10, 1, stop + 5_000)), stop + answered_ms)
        assert b.closed(t0 + 2 * H + hf.GRACE_MS) == [t0 + H]
        return b.doc()["hours"]

    hours = restarted(10_000, 25_000)
    btc, mstr = hours["BTC"], hours["xyz:MSTR"]
    assert t0 + H not in btc["gaps"] and (btc["buy"][-1], btc["sell"][-1]) == (310.0, 100.0)
    assert t0 in btc["gaps"] and t0 + H in mstr["gaps"]                 # the first start's hour, MSTR's late answer
    #: ANSWERED PAST `RESUME_MS` AFTER THE STOP, OR STARTED PAST IT: the hour a gap, as before
    assert t0 + H in restarted(10_000, hf.RESUME_MS + 1)["BTC"]["gaps"]
    assert t0 + H in restarted(hf.RESUME_MS + 1, hf.RESUME_MS + 2)["BTC"]["gaps"]
    assert hf.RESUME_MS == 120_000


def _resumed(t0, stop, answered):
    """BTC whole from 10:50, stopped at `stop` in 11:00, started again 10 s later and answered at `answered`."""
    a = hf.Hours(["BTC"], None, now_ms=t0 + 50 * M)
    a.opened()
    a.message(ack("BTC"), t0 + 50 * M)
    a.message(trades(trade("BTC", "B", 100, 3, t0 + H + 1)), t0 + H + 1)
    a.closed(t0 + H + hf.GRACE_MS)
    b = hf.Hours(["BTC"], a.doc(), now_ms=stop + 10_000, open_doc=a.open_doc(stop))
    b.opened()
    b.message(ack("BTC"), answered)
    return b


def test_an_hour_cut_by_drops_and_stops_stays_whole_no_trade_counted_twice_the_span_said():
    """Mainnet, 2026-12-24: 14 of the last 26 hours were gaps, each for a connection back in seconds or a second delivery
    in the hour, and « HL flow » was never read over a day. The hour stays whole while its cuts add up to `RESUME_MS`;
    the subscription's replayed trades count once (adversarial review of b4bb2335), the span missing is said."""
    t0, stop = CLOSE, CLOSE + H + 30 * M
    b = _resumed(t0, stop, stop + 15_000)
    seen = trade("BTC", "B", 10, 1, stop + 60_000)
    b.message(trades(seen), stop + 60_000)
    b.dropped(stop + 60_000)
    b.opened()
    b.message(trades(seen, trade("BTC", "A", 20, 1, stop + 70_000)), stop + 80_000)   # replayed, and one of the cut
    #: A SECOND STOP, AND A DROP BEFORE THE NEXT START'S FIRST ANSWER: the first cut's time runs on
    kept, again = b.doc(), b.open_doc(stop + 5 * M)
    c = hf.Hours(["BTC"], kept, now_ms=stop + 5 * M + 10_000, open_doc=again)
    c.opened()
    c.dropped(stop + 5 * M + 11_000)
    c.opened()
    c.message(ack("BTC"), stop + 5 * M + 30_000)
    c.message(trades(seen), stop + 5 * M + 30_000)
    assert c.closed(t0 + 2 * H + hf.GRACE_MS) == [t0 + H]
    btc = c.doc()["hours"]["BTC"]
    assert t0 + H not in btc["gaps"] and (btc["buy"][-1], btc["sell"][-1]) == (310.0, 20.0)
    assert btc["resumed"] == [[t0 + H, 15_000 + 20_000 + 30_000]]
    #: THE NEXT HOUR STARTS WITH NOTHING LOST
    assert c.closed(t0 + 3 * H + hf.GRACE_MS) == [t0 + 2 * H]
    btc = c.doc()["hours"]["BTC"]
    assert t0 + 2 * H not in btc["gaps"] and len(btc["resumed"]) == 1


def test_an_hour_whose_cuts_add_up_past_two_minutes_is_a_gap_never_whole():
    """Adversarial review of b4bb2335: chained stops each gave two more minutes, an hour written whole with several
    missing. The cuts of an hour are added, a stop's or a drop's."""
    t0, stop = CLOSE, CLOSE + H + 30 * M
    b = _resumed(t0, stop, stop + 70_000)
    c = hf.Hours(["BTC"], b.doc(), now_ms=stop + 5 * M + 10_000, open_doc=b.open_doc(stop + 5 * M))
    c.opened()
    c.message(ack("BTC"), stop + 5 * M + 51_000)
    assert c.open_doc(stop + 6 * M)["whole"] == []
    c.dropped(stop + 6 * M)
    c.opened()
    c.message(ack("BTC"), stop + 6 * M + 1_000)
    assert c.closed(t0 + 2 * H + hf.GRACE_MS) == [t0 + H]
    assert t0 + H in c.doc()["hours"]["BTC"]["gaps"] and c.doc()["hours"]["BTC"]["resumed"] == []


def test_a_connection_silent_is_cut_at_its_last_message_not_when_it_is_found_silent(tmp_path):
    """The seconds waited before a silent connection is dropped had no trades either: counted in the span missing."""
    clock = Clock((CLOSE - 5 * M) / 1000)
    conns = []

    class Quiet(Conn):
        def recv(self, timeout=1.0):
            got = super().recv(timeout)
            return None if len(conns) == 1 and clock.t * 1000 >= CLOSE + 10 * M else got

    def connect():
        conns.append(Quiet(clock))
        return conns[-1]
    c = hf.Collector(tmp_path, connect=connect, clock=clock, sleep=clock.sleep, coins=["BTC"])
    c.run(stop=lambda: clock.t * 1000 > CLOSE + H + 5_000)
    btc = json.loads((tmp_path / hf.FILE).read_text())["hours"]["BTC"]
    assert len(conns) == 2 and CLOSE not in btc["gaps"]
    [[hour, missing]] = btc["resumed"]
    assert hour == CLOSE and (hf.SILENT_S + 5) * 1000 <= missing <= 30_000


def test_the_daily_end_and_the_next_start_keep_the_00_00_hour(tmp_path):
    """The daily restart's hour, a gap until 2026-12-21 (one a day, in every 24h window): the collector that ends at
    00:00 UTC once 23:00 is written leaves its open hour, and the start systemd makes 10 s later resumes it."""
    day = CLOSE // 86_400_000 * 86_400_000
    clock = Clock((day + 22 * H + 59 * M) / 1000)                      # started at 22:59
    c = hf.Collector(tmp_path, connect=lambda: Conn(clock), clock=clock, sleep=clock.sleep, coins=["BTC"])
    c.run(stop=lambda: False)
    assert c.done and (tmp_path / hf.OPEN).exists()
    clock.t += 10
    d = hf.Collector(tmp_path, connect=lambda: Conn(clock), clock=clock, sleep=clock.sleep, coins=["BTC"])
    d.run(stop=lambda: clock.t > (day + 25 * H + 5_000) / 1000)
    btc = json.loads((tmp_path / hf.FILE).read_text())["hours"]["BTC"]
    assert btc["t_ms"] == day + 24 * H and day + 24 * H not in btc["gaps"] and day + 23 * H not in btc["gaps"]


def test_the_collector_script_refuses_a_key_beside_it(tmp_path):
    from scripts.machine import hl_flow as script
    assert script.main(["collect"], {"OI_MOMENTUM_DIR": str(tmp_path), "HL_PRIVATE_KEY": "0x" + "1" * 64}) == 2


def test_the_collector_loads_no_order_nor_execution_module(tmp_path):
    """Adversarial review of 3f0fea0a: its key refusal its own, never `simulation.pilot` (Machine's approval chain); in a
    fresh process the script runs with a collector that stops at once, its market choice made on a real capture's
    shape, and nothing of `orders` or `execution` is loaded, nor `simulation.pilot` (the candles' pure model of
    `simulation.model`, read by `market.candles`, is not an order path)."""
    import subprocess
    import sys
    from pathlib import Path
    code = ("import runpy, sys; sys.path[:0] = ['src']\n"
            "main = runpy.run_path('scripts/machine/hl_flow.py', run_name='loaded')['main']\n"
            "from openinterests.market import hl_flow\n"
            "class C:\n"
            "    coins = hl_flow.choose({'ctx': {'BTC': ['1', '2', '2', '0', '9']}})\n"
            "    def run(self, stop): assert self.coins == ['BTC']\n"
            f"assert main(['collect'], {{'OI_MOMENTUM_DIR': {str(tmp_path)!r}}}, collector=lambda root: C()) == 0\n"
            "print(sorted(m for m in sys.modules if m.startswith(('openinterests.orders', 'openinterests.execution',"
            " 'openinterests.simulation.pilot'))))\n")
    root = Path(__file__).resolve().parents[1]
    got = subprocess.run([sys.executable, "-c", code], cwd=root, capture_output=True, text=True, timeout=120)
    assert got.returncode == 0, got.stderr
    assert got.stdout.strip().splitlines()[-1] == "[]", got.stdout


def stock(**over) -> dict:
    """A stock perp Binance does not list, Hyperliquid's own flow collected and read: its takers selling."""
    flow = {"t_ms": CLOSE - H, "1h": {"buy": "400000", "sell": "700000", "gaps": 0},
            "4h": {"buy": "1000000", "sell": "1500000", "gaps": 0},
            "24h": {"buy": "5000000", "sell": "6500000", "gaps": 1}}
    m = world(coin="xyz:MSTR", perps_market=False, spot_market=False, market_class="Stocks", hl_flow=flow,
              oi=oi(**{"4h": ("3", "2100000"), "24h": ("3", "2100000")}))
    m["inputs"]["HL flow"] = dict(READ)
    m.update(over)
    return m


def test_at57_a_stock_perp_binance_does_not_list_d1_and_d10_on_hyperliquid_s_own_flow():
    order = ticket(coin="xyz:MSTR")
    for h in (INTRADAY, SWING):
        d1 = fact("D1", order, stock(), h)
        assert d1["fired"] and d1["values"]["source"] == "hyperliquid" and d1["values"]["hl_side"] == -1, d1
        assert V5.words(V5.row("D1", h[0]), "long", d1["figures"])[0] == "Shorts piling in"
        for fid in ("D4", "D11"):
            assert fact(fid, order, stock(), h)["applicable"] is False
    d10 = fact("D10", order, stock(), INTRADAY)
    assert d10["fired"] and d10["figures"] == {"share": "−27.3%"}
    assert V5.words(V5.row("D10", "intraday"), "long", d10["figures"]) == ("Hyperliquid selling", "Net −27.3% this hour")
    #: THE SHORT IN MIRROR: silent
    assert not fact("D10", ticket(coin="xyz:MSTR", side="short", stop="680"), stock(), INTRADAY)["fired"]
    #: 24h WITH ONE GAP: read
    assert fact("D10", order, stock(), SWING)["fired"]


def test_at57_btc_s_d1_stays_on_binance_and_a_window_not_whole_is_hl_flow_not_read():
    order = ticket()
    m = world(hl_flow=stock()["hl_flow"])
    m["inputs"]["HL flow"] = dict(READ)
    d1 = fact("D1", order, m, INTRADAY)
    assert "source" not in d1["values"] and not d1["fired"]
    gap = stock(hl_flow=dict(stock()["hl_flow"], **{"1h": None}))
    f = fact("D10", ticket(coin="xyz:MSTR"), gap, INTRADAY)
    assert f["read"] is False and f["unread"] == ["HL flow"]
    assert fact("D1", ticket(coin="xyz:MSTR"), gap, INTRADAY)["unread"] == ["HL flow"]
    #: NOT COLLECTED: D10 not applicable, D1 as served (not applicable where Binance lists none)
    bare = world(perps_market=False)
    assert fact("D10", order, bare, INTRADAY)["applicable"] is False
    assert fact("D1", order, bare, INTRADAY)["applicable"] is False


def test_at57_the_map_reads_the_flow_as_given_and_says_hl_flow_only_for_a_coin_collected():
    flow, state = pmap.hl_flow_of(hf.window(_doc(), "xyz:MSTR", CLOSE))
    assert flow["1h"] == {"buy": 400_000.0, "sell": 700_000.0, "gaps": 0} and state["state"] == "read"
    assert pmap.hl_flow_of(None) == (None, None)
    assert pmap.hl_flow_of("no Hyperliquid flow written")[1]["state"] == "not_read"


# -- AT-58: G13 ---------------------------------------------------------------------------------------------------------

def ratio_doc(last_value, *, end=CLOSE) -> dict:
    hours = [[end - (720 - i) * H, str(D("1.5") + D(i % 100) / 100)] for i in range(719)]
    return {"hours": hours + [[end - H, str(last_value)]], "read_ms": end}


def with_ratio(doc) -> dict:
    m = world()
    m["ratio"], m["inputs"]["Accounts ratio"] = pmap.ratio_of(doc, CLOSE)
    return m


def test_at58_g13_at_the_90th_percentile_fires_for_a_long_not_a_short():
    m = with_ratio(ratio_doc("2.40"))                                  # at or above 91 % of the 30 days' hours
    assert D(m["ratio"]["at_or_under"]) >= D("0.9") and m["ratio"]["hours"] == 720
    g = fact("G13", ticket(), m)
    assert g["fired"] and V5.words(V5.row("G13", "swing"), "long", g["figures"]) == (
        "Most accounts long", "Top 10% of 30 days")
    assert not fact("G13", ticket(side="short", stop="680"), m)["fired"]
    low = with_ratio(ratio_doc("1.50"))
    assert fact("G13", ticket(side="short", stop="680"), low, INTRADAY)["fired"]
    assert not fact("G13", ticket(), low, INTRADAY)["fired"]
    #: THE 89th PERCENTILE: silent
    assert not fact("G13", ticket(), with_ratio(ratio_doc("2.38")))["fired"]


def test_at58_g13_not_applicable_where_binance_lists_none_and_not_read_two_hours_behind():
    assert fact("G13", ticket(), world())["applicable"] is False
    behind = with_ratio(ratio_doc("2.40", end=CLOSE - 2 * H))
    f = fact("G13", ticket(), behind)
    assert f["read"] is False and f["unread"] == ["Accounts ratio"]
    #: ONE HOUR BEHIND: read
    assert fact("G13", ticket(), with_ratio(ratio_doc("2.40", end=CLOSE - H)))["read"]


def test_at58_the_ratio_is_read_backwards_by_end_time_and_kept_once_an_hour(tmp_path):
    asked = []

    def get(url):
        asked.append(url)
        #: BINANCE'S 30 DAYS AND 500 A PAGE, the page ending at `endTime`
        end = int(url.split("endTime=")[1].split("&")[0])
        ts = [t for t in range(end // H * H - 500 * H, end, H) if t >= CLOSE - 750 * H][-500:]
        return [{"timestamp": t, "longShortRatio": "1.7"} for t in ts]
    doc = outside.ratio(tmp_path, "BTC", CLOSE, get=get)
    assert "symbol=BTCUSDT" in asked[0] and len(asked) == 2 and len(doc["hours"]) == outside.RATIO_HOURS
    assert doc["hours"][-1][0] == CLOSE - H
    assert outside.ratio(tmp_path, "BTC", CLOSE, get=get) == doc and len(asked) == 2      # kept: no read
    assert outside.ratio(tmp_path, "xyz:NOPE", CLOSE, get=get) is None

    tried = []

    def down(url):
        tried.append(url)
        raise OSError("down")
    #: A READ THAT FAILS LEAVES THE KEPT HOURS: the map judges their age; not tried again for the same close
    assert outside.ratio(tmp_path, "BTC", CLOSE + 3 * H, get=down)["hours"] == doc["hours"]
    assert outside.ratio(tmp_path, "BTC", CLOSE + 3 * H, get=down)["hours"] == doc["hours"] and len(tried) == 1
    outside.ratio(tmp_path, "BTC", CLOSE + 4 * H, get=down)
    assert len(tried) == 2


# -- AT-59: I8 ----------------------------------------------------------------------------------------------------------

def dvol_doc(last="56.2") -> dict:
    hours = [[CLOSE - (721 - i) * H, str(D(50) + D(i) / 100)] for i in range(720)]
    return {"hours": hours + [[CLOSE - H, last]], "read_ms": CLOSE}


def with_dvol(doc, coin="BTC") -> dict:
    m = world(coin=coin)
    m["dvol"], m["inputs"]["DVOL"] = pmap.dvol_of(doc, CLOSE)
    return m


def test_at59_i8_dvol_at_its_85th_percentile_against_the_stop_s_distance():
    m = with_dvol(dvol_doc())
    assert D("0.85") <= D(m["dvol"]["rank"]) < D("0.87") and m["dvol"]["hours"] == 720
    near = ticket(stop=str(D("662") * D("0.996")))                    # 0.4 % away; 0.6 % an hour implied
    f = fact("I8", near, m, INTRADAY)
    assert f["fired"] and f["figures"] == {"pct": "0.6", "per": "an hour"}
    assert V5.words(V5.row("I8", "intraday"), "long", f["figures"]) == ("Options see big moves", "0.6% an hour")
    assert not fact("I8", ticket(stop=str(D("662") * D("0.993"))), m, INTRADAY)["fired"]          # 0.7 % away
    #: ETH AS BTC; SWING BY THE DAY
    assert fact("I8", near, with_dvol(dvol_doc(), "ETH"), INTRADAY)["fired"]
    swing = fact("I8", ticket(stop=str(D("662") * D("0.98"))), m, SWING)
    assert swing["fired"] and swing["figures"] == {"pct": "2.9", "per": "a day"}
    #: UNDER ITS TOP 20 %: silent
    assert not fact("I8", near, with_dvol(dvol_doc("55.0")), INTRADAY)["fired"]


def test_at59_i8_not_applicable_for_sol_or_without_a_stop_not_read_behind():
    assert fact("I8", ticket(), world(coin="SOL"), INTRADAY)["applicable"] is False
    assert fact("I8", ticket(stop=None), with_dvol(dvol_doc()), INTRADAY)["applicable"] is False
    doc = dvol_doc()
    doc["hours"] = [[t - 2 * H, v] for t, v in doc["hours"]]
    f = fact("I8", ticket(), with_dvol(doc), INTRADAY)
    assert f["read"] is False and f["unread"] == ["DVOL"]


# -- AT-60: G8 ----------------------------------------------------------------------------------------------------------

CPI = 1_799_847_000_000                                               # 2027-01-13 08:30 New York, 13:30 UTC
FOMC = 1_801_076_400_000                                              # 2027-01-27 14:00 New York


def test_at60_g8_the_nearest_release_within_the_horizon_s_window_long_and_short_alike():
    for side, stop in (("long", "650"), ("short", "680")):
        f = fact("G8", ticket(side=side, stop=stop, at_ms=CPI - 5 * H), world(), INTRADAY)
        assert f["fired"] and V5.words(V5.row("G8", "intraday"), side, f["figures"]) == (
            "Event inside your hold", "CPI in 5h")
    assert not fact("G8", ticket(at_ms=CPI - 25 * H), world(), INTRADAY)["fired"]
    f = fact("G8", ticket(at_ms=CPI - 25 * H), world(), SWING)
    assert f["fired"] and V5.words(V5.row("G8", "swing"), "long", f["figures"])[1] == "CPI in 25h"
    f = fact("G8", ticket(at_ms=FOMC - 3 * 86_400_000 - H), world(), SWING)
    assert V5.words(V5.row("G8", "swing"), "long", f["figures"])[1] == "FOMC in 3 days"


def test_at60_g8_outside_the_calendar_not_read_and_a_stock_with_no_release_not_applicable():
    y2028 = 1_830_297_600_000                                         # 2028-01-01
    f = fact("G8", ticket(at_ms=y2028 + 30 * 86_400_000), world(), SWING)
    assert f["read"] is False and f["unread"] == ["Events calendar"]
    assert not macro.covered(y2028 + 30 * 86_400_000)
    quiet = CPI + 3 * 86_400_000                                      # no release within 24 h
    stocks = world(market_class="Stocks")
    assert macro.next_within(quiet, 24 * H) is None
    assert fact("G8", ticket(at_ms=quiet), stocks, INTRADAY)["applicable"] is False
    crypto = fact("G8", ticket(at_ms=quiet), world(), INTRADAY)
    assert crypto["applicable"] and crypto["read"] and not crypto["fired"]
    assert fact("G8", ticket(at_ms=CPI - 5 * H), stocks, INTRADAY)["fired"]


# -- AT-61: v0005 -------------------------------------------------------------------------------------------------------

def test_at61_v0005_is_v0004_s_rows_with_s6_and_s7_s_and_i4_absent():
    #: PACKAGED UNTIL v0006 (S8, `tests/test_preorder_catalogue.py`)
    assert V5.version == "v0005" and cb.VERSIONS["v0005"] == cb.S1 + cb.S2 + cb.S3 + cb.S5 + cb.S6 + cb.S7
    rows4 = {(r["id"], tuple(r["horizons"])): r for r in V4.rows}
    rows5 = {(r["id"], tuple(r["horizons"])): r for r in V5.rows}
    #: v0004'S ROWS AS SERVED, BYTE FOR BYTE, but I5 now on both horizons and T1's left words by obstacle
    for k, r in rows4.items():
        if k[0] in ("I5", "T1"):
            continue
        assert json.dumps(rows5[k], sort_keys=True) == json.dumps(r, sort_keys=True), k
    i5 = rows5[("I5", ("intraday", "swing"))]
    assert {k: v for k, v in i5.items() if k != "horizons"} == {k: v for k, v in rows4[("I5", ("intraday",))].items()
                                                                  if k != "horizons"}
    t1 = rows5[("T1", ("intraday",))]
    assert {k: v for k, v in t1.items() if k != "left_by"} == rows4[("T1", ("intraday",))]
    assert t1["left_by"] == {"level": t1["left"], "node": {"long": "Busy prices before target",
                                                          "short": "Busy prices before target"}}
    #: T1 SWING AS SERVED, BYTE FOR BYTE, NO NODE WORDS (AD-122, 2026-12-21: the week's POC and VAH off Mary's target)
    assert json.dumps(rows5[("T1", ("swing",))], sort_keys=True) == json.dumps(rows4[("T1", ("swing",))],
                                                                              sort_keys=True)
    new = {k[0] for k in rows5} - {k[0] for k in rows4}
    assert new == set(cb.S6) | set(cb.S7) == {"I6", "T6", "D10", "G13", "I8", "G8"}
    assert "I4" not in {k[0] for k in rows5}
    #: THE TABLE'S TRACE ROWS AND v0005'S TRACE LIST (Mary's measure, `FIRE-RATES-S6-S7.md`): I6 and G8 off target; T6
    #: swing at 34 % of the reclaims once T1 swing's nodes are dropped (AD-122)
    assert cb.TRACE_V0005 == ("G7", "T3", "G8", "I6", "T6")
    assert {r["id"] for r in V5.rows if r["trace_only"]} >= {"D10", "G13"} | set(cb.TRACE_V0005)
    assert {r["id"] for r in V5.rows if r["colour"] == "trace" and r["id"] in new} == {"D10", "G13"} | (
        set(cb.TRACE_V0005) & new)
    assert V5.doc["reads"] == {"predicted_funding": True, "profiles": True, "hl_flow": True, "ratio": True,
                               "dvol": True}
    assert V5.doc["thresholds_packaged"] == V4.doc["thresholds_packaged"]


def test_at61_a_person_s_v0004_version_is_not_served_once_v0005_is_packaged(tmp_path):
    own = copy.deepcopy(V4.doc)
    own["version"] = "v0004.0002"
    folder = tmp_path / "catalogue"
    folder.mkdir()
    (folder / "current.json").write_text(json.dumps(own))
    #: THE PACKAGED VERSION IN FORCE (v0006 from S8)
    assert cm.load(person_dir=tmp_path).version == cm.PACKAGED


def test_ad122_v0005_s_t1_swing_reads_no_node_as_served_its_intraday_does():
    """AD-122 (2026-12-21): on the packaged v0005, the week's VAH ahead never fires T1 swing, and an unread profile never
    makes it « not read »; T1 intraday still stops on today's POC."""
    from tests.test_preorder_profiles import DAY0, INTRADAY, SWING, WEEK0, mapped, run, session
    v5 = cm.load("v0005")
    m = mapped(week=session(WEEK0, val=600.0, vah=668.0, poc=600.0))
    swing = run("T1", m, h=SWING, target="682", cat=v5)
    assert swing["read"] and not swing["fired"]
    assert run("T1", mapped(state="not_read"), h=SWING, target="682", cat=v5)["read"]
    assert run("T1", mapped(day=session(DAY0, poc=665.0)), h=INTRADAY, target="672", cat=v5)["fired"]


@pytest.mark.parametrize("fid", ["D10", "G13", "I8", "G8", "I6", "T6"])
def test_at61_each_new_row_reads_its_example_back(fid):
    for r in V5.rows:
        if r["id"] != fid:
            continue
        for side in ("long", "short"):
            assert V5.words(r, side, r["example"][side]) == (r["text"][side]["left"], r["text"][side]["right"])
