"""MARKETS' 1H CANDLE TAILS BY WEBSOCKET, IN SHADOW (framing 68, step A, first slice; Codex's review of the framing,
« Première tranche de A »): the collector's hours compared with REST's candles — equal, a correction after the close, a
gap, a reconnection in the middle of a candle, a quiet market —; its subscriptions under an explicit ceiling, paced, a
reconnection bounded; and the pass, shadowed, writes byte for byte what it wrote before."""
from __future__ import annotations

import gzip
import json
import os
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.market import candle_feed as cf
from openinterests.market import candle_tails as ct
from openinterests.market import candles as cd
from openinterests.market import markets_facts as mf
from openinterests.market import ws

H = 3_600_000
M = 60_000
H0 = 1_795_467_600_000                                    # an hour's opening, UTC (2026-11-23 18:00)
WALL = {"ms": 0}


@pytest.fixture(autouse=True)
def wall(monkeypatch):
    """The wall clock the collector's life is judged on: what the test's helpers set (`compared`)."""
    monkeypatch.setattr(ct, "_wall_ms", lambda: WALL["ms"])


def candle(coin, t, o, h, l, c, v, n=1):
    """A `candle` message as Hyperliquid sends it (recorded 2026-11-23: one candle per message, numbers as text)."""
    return {"channel": "candle", "data": {"t": t, "T": t + H - 1, "s": coin, "i": "1h", "o": o, "c": c, "h": h,
                                          "l": l, "v": v, "n": n}}


def ack(coin):
    return {"channel": "subscriptionResponse",
            "data": {"method": "subscribe", "subscription": {"type": "candle", "interval": "1h", "coin": coin}}}


def rest(t, o, h, l, c, v):
    return {"t": t, "o": D(o), "h": D(h), "l": D(l), "c": D(c), "v": D(v)}


def play(root, events):
    """Feed the collector's judgment (`Tails`) with timed events — `open`, `drop`, a message, `tick` — and write its
    lines where the collector writes them."""
    store, tails = ct.Store(root), cf.Tails()
    for at, e in events:
        if e == "open":
            store.session(tails.opened(f"s{at}", at))
        elif e == "drop":
            store.session(tails.dropped(at, "test"))
        elif e == "tick":
            store.hours(tails.tick(at))
        else:
            store.hours(tails.message(e, at))
            store.hours(tails.tick(at))
    return tails


def compared(root, coin, start, now, rows):
    """One 1h read of the pass, shadowed: what REST answered goes back unchanged, the comparison is written."""
    alive(root, now)
    got = ct.shadowed(root, lambda *a, **k: rows)(coin, "1h", start, now)
    assert got is rows
    lines = [json.loads(x) for x in
             (Path(root) / ct.FOLDER / f"compare-{ct._day(now)}.jsonl").read_text().splitlines()]
    return lines[-1]


def alive(root, now):
    """THE COLLECTOR ALIVE AT THE PASS'S INSTANT (`live_session`), as its status says it: its last session, each
    market's subscription generation its latest line's."""
    folder = Path(root) / ct.FOLDER
    opens = [json.loads(x) for p in sorted(folder.glob("sessions-*.jsonl")) for x in p.read_text().splitlines()]
    sessions = [x["s"] for x in opens if x["k"] == "open"]
    gens = {}
    for p in sorted(folder.glob("1h-*.jsonl")):
        for x in p.read_text().splitlines():
            y = json.loads(x)
            gens[y["coin"]] = y.get("g")
    if sessions:
        ct.Store(root).status({"session": sessions[-1], "alive": True, "at": now, "generations": gens,
                               "pid": os.getpid(), "message_at": now})
    WALL["ms"] = now


def hours_of(line):
    return {t: (v, f, corr) for t, v, f, corr, *_ in line["h"]}


# -- the comparison, on recorded messages ---------------------------------------------------------------------------

def test_an_hour_held_whole_equals_rest_and_its_tail_would_have_been_served(tmp_path):
    play(tmp_path, [(H0 - 2 * H, "open"), (H0 - 2 * H + 100, ack("BTC")),
                    (H0 - M, candle("BTC", H0 - H, "60000.0", "60100.0", "59900.0", "60050.0", "10.5")),
                    (H0 + 2_000, candle("BTC", H0, "60050.0", "60060.0", "60040.0", "60055.0", "1.0")),
                    (H0 + H - M, candle("BTC", H0, "60050.0", "61436.0", "59990.0", "61414.0", "738.10648", 7177)),
                    (H0 + H + 1_000, candle("BTC", H0 + H, "61414.0", "61414.0", "61414.0", "61414.0", "0.1"))])
    #: (Hyperliquid's REST writes its numbers as its stream does: compared as written)
    rows = [rest(H0 - H, "60000.0", "60100.0", "59900.0", "60050.0", "10.5"),
            rest(H0, "60050.0", "61436.0", "59990.0", "61414.0", "738.10648")]
    line = compared(tmp_path, "BTC", H0 - H, H0 + H + 20 * M, rows)
    assert hours_of(line)[H0 - H][0] == "equal" and hours_of(line)[H0] == ("equal", [], 0)
    #: THE WEIGHT THAT READ COST REST, and the collector held its whole tail, the same candles
    assert line["serve"] is True and line["same"] is True and line["w"] == cd.weight(3)


def test_a_candle_corrected_after_its_close_is_said_and_compared_on_its_correction(tmp_path):
    play(tmp_path, [(H0 - H, "open"), (H0 - H + 1, ack("ETH")),
                    (H0 + 59 * M, candle("ETH", H0, "3000", "3010", "2990", "3005", "100")),
                    (H0 + H + 1_000, candle("ETH", H0 + H, "3005", "3005", "3005", "3005", "1")),
                    #: AN UPDATE OF THE HOUR CLOSED, after the next one opened
                    (H0 + H + 3_000, candle("ETH", H0, "3000", "3010", "2990", "3006", "101"))])
    now = H0 + H + 20 * M
    same = compared(tmp_path, "ETH", H0, now, [rest(H0, "3000", "3010", "2990", "3006", "101")])
    assert hours_of(same)[H0] == ("equal", [], 1)
    before = compared(tmp_path, "ETH", H0, now, [rest(H0, "3000", "3010", "2990", "3005", "100")])
    assert hours_of(before)[H0] == ("differs", ["c"], 1) and before["same"] is False


def test_an_hour_not_held_is_a_gap_unknown_never_served(tmp_path):
    play(tmp_path, [(H0 - H, "open"), (H0 - H + 1, ack("SOL")),
                    (H0 + 10 * M, candle("SOL", H0, "150", "151", "149", "150.5", "20")),
                    #: THE CONNECTION LOST BEFORE THE CLOSE, nothing for that hour after it
                    (H0 + 50 * M, "drop"), (H0 + H + 5 * M, "open"), (H0 + H + 5 * M + 1, ack("SOL")),
                    (H0 + H + 6 * M, candle("SOL", H0 + H, "150.5", "151", "150", "150.7", "2"))])
    line = compared(tmp_path, "SOL", H0, H0 + H + 20 * M, [rest(H0, "150", "152", "149", "151", "31")])
    assert hours_of(line)[H0] == ("unknown", [], 0) and line["serve"] is False
    sessions = (tmp_path / ct.FOLDER / f"sessions-{ct._day(H0)}.jsonl").read_text().splitlines()
    assert [json.loads(x)["k"] for x in sessions] == ["open", "drop", "open"]
    assert json.loads(sessions[1])["lost"] == 1                            # the open hour lost, said


def test_a_reconnection_in_the_middle_of_a_candle_closes_it_on_the_new_connection_s_messages(tmp_path):
    play(tmp_path, [(H0 - H, "open"), (H0 - H + 1, ack("AVAX")),
                    (H0 + 5 * M, candle("AVAX", H0, "20.0", "20.2", "19.9", "20.1", "500")),
                    (H0 + 20 * M, "drop"), (H0 + 22 * M, "open"), (H0 + 22 * M + 200, ack("AVAX")),
                    #: THE CANDLE AS IT STANDS, its opening's whole hour (Hyperliquid's candle is cumulative)
                    (H0 + 30 * M, candle("AVAX", H0, "20.0", "20.4", "19.8", "20.3", "900")),
                    (H0 + 59 * M, candle("AVAX", H0, "20.0", "20.5", "19.8", "20.45", "1200")),
                    (H0 + H + 500, candle("AVAX", H0 + H, "20.45", "20.45", "20.45", "20.45", "3"))])
    line = compared(tmp_path, "AVAX", H0, H0 + H + 20 * M, [rest(H0, "20.0", "20.5", "19.8", "20.45", "1200")])
    assert hours_of(line)[H0] == ("equal", [], 0) and line["serve"] is True
    held = [json.loads(x) for x in (tmp_path / ct.FOLDER / f"1h-{ct._day(H0)}.jsonl").read_text().splitlines()]
    assert [(x["k"], x["by"], x["s"]) for x in held if x["t"] == H0] == [("c", "next", f"s{H0 + 22 * M}")]


def test_a_quiet_market_is_none_compared_never_served_and_a_last_quiet_candle_closes_by_the_clock(tmp_path):
    play(tmp_path, [(H0 - 2 * H, "open"), (H0 - 2 * H + 1, ack("DOGE")), (H0 - 2 * H + 2, ack("ARB")),
                    (H0 - H + 40 * M, candle("ARB", H0 - H, "0.5", "0.5", "0.5", "0.5", "10")),
                    *[(H0 - H + i * 5 * M, {"channel": "pong"}) for i in range(1, 50)],
                    (H0 + H + cf.GRACE_MS, "tick")])
    now = H0 + H + 20 * M
    #: NOTHING TRADED: REST has no candle either — the same, but never served (a feed silent while the pongs flow
    #: looks the same)
    quiet = compared(tmp_path, "DOGE", H0, now, [])
    assert hours_of(quiet)[H0] == ("both_absent", [], 0) and quiet["serve"] is False
    stalled = compared(tmp_path, "DOGE", H0, now, [rest(H0, "0.1", "0.1", "0.1", "0.1", "5")])
    assert hours_of(stalled)[H0] == ("ws_absent", [], 0)
    #: ITS LAST CANDLE AT 40 MINUTES, NOTHING AFTER: closed by the clock, a minute past the close, the connection alive
    arb = compared(tmp_path, "ARB", H0 - H, now, [rest(H0 - H, "0.5", "0.5", "0.5", "0.5", "10")])
    assert hours_of(arb)[H0 - H] == ("equal", [], 0)
    held = [json.loads(x) for x in (tmp_path / ct.FOLDER / f"1h-{ct._day(H0)}.jsonl").read_text().splitlines()]
    assert any(x["coin"] == "ARB" and x.get("by") == "clock" for x in held)


def test_a_market_subscribed_again_on_the_same_connection_starts_a_new_generation():
    """Codex's review of e60817d7: unsubscribed (left the capture) and subscribed again on the same connection, a market
    may have missed a correction meanwhile; its hours of before carry their generation, the status the new one — never
    served again (`candle_tails.servable`)."""
    tails = cf.Tails()
    tails.opened("s", H0 - H)
    tails.message(ack("BTC"), H0 - H + 1)
    tails.message(candle("BTC", H0, "1", "1", "1", "1", "1"), H0 + H - M)
    first = tails.message(candle("BTC", H0 + H, "1", "1", "1", "1", "1"), H0 + H + 1_000)
    unsub = {"channel": "subscriptionResponse",
             "data": {"method": "unsubscribe", "subscription": {"type": "candle", "interval": "1h", "coin": "BTC"}}}
    tails.message(unsub, H0 + H + 5 * M)
    tails.message(ack("BTC"), H0 + H + 9 * M)
    tails.message(candle("BTC", H0 + H, "1", "2", "1", "2", "2"), H0 + 2 * H - M)
    second = tails.message(candle("BTC", H0 + 2 * H, "2", "2", "2", "2", "1"), H0 + 2 * H + 1_000)
    assert [x["g"] for x in first] == [H0 - H + 1] and [x["g"] for x in second] == [H0 + H + 9 * M]
    assert tails.initialised["BTC"] == H0 + H + 9 * M


def test_no_hour_is_closed_on_a_silent_connection():
    tails = cf.Tails()
    tails.opened("s", H0 - H)
    tails.message(ack("BTC"), H0 - H + 1)
    tails.message(candle("BTC", H0, "1", "1", "1", "1", "1"), H0 + 10 * M)
    #: THE LAST MESSAGE OR PONG LONGER AGO THAN `SILENT_S`: not alive — nothing closed, nothing quiet
    assert tails.tick(H0 + H + cf.GRACE_MS) == []
    tails.message({"channel": "pong"}, H0 + H + cf.GRACE_MS)
    assert [x["by"] for x in tails.tick(H0 + H + cf.GRACE_MS) if x["k"] == "c"] == ["clock"]


# -- the subscriptions: an explicit ceiling, paced, bounded ---------------------------------------------------------

def test_the_ceiling_counts_the_follow_the_tickets_and_a_margin_under_hyperliquid_s_thousand():
    assert cf.PER_IP_SUBSCRIPTIONS == 1000 and cf.PER_IP_CONNECTIONS == 10
    assert cf.CEILING + cf.FOLLOW_RESERVED + cf.TICKETS_RESERVED + cf.MARGIN == cf.PER_IP_SUBSCRIPTIONS
    #: TWO SUBSCRIPTIONS A MARKET SINCE 2026-11-27 (its candle and its trades, `perp_flow`): 750, 375 markets
    assert cf.ceiling(0) == cf.CEILING == 750
    assert cf.ceiling(250) == 600 and cf.ceiling(10_000) == 0
    #: ITS SENDS: subscriptions and pings under the 2 000 messages a minute
    assert cf.SENDS_PER_MIN + 60 // cf.PING_S < cf.PER_IP_SENDS_PER_MIN
    #: ITS RECONNECTIONS: never more than the 30 new connections a minute, the follow's beside it
    assert 60 // cf.BACKOFF_S[0] <= cf.PER_IP_NEW_CONNECTIONS_PER_MIN // 2


class Conn:
    """A connection as Hyperliquid's: each subscription answered (unless `acks` is off), a coin of `bad` closing it at
    once — the answers not yet read lost with it (measured 2026-11-23) —, pongs when it has nothing else to say, unless
    `silent`."""

    def __init__(self, inbox=(), *, silent=False, acks=True, bad=()):
        self.sent, self.inbox, self.closed, self.silent = [], list(inbox), False, silent
        self.acks, self.bad, self.dead = acks, set(bad), False

    def subscribe_to(self, sub):
        #: ITS TRADES, SENT WITH ITS CANDLE (`perp_flow`): recorded apart, answered with the candle's
        if sub["type"] == "trades":
            self.sent.append(("trades", sub["coin"]))
            return
        self.sent.append(("sub", sub["coin"]))
        if sub["coin"] in self.bad:
            self.dead = True
        elif self.acks:
            self.inbox.append(ack(sub["coin"]))

    def unsubscribe_from(self, sub):
        if sub["type"] != "trades":
            self.sent.append(("unsub", sub["coin"]))

    def ping(self):
        self.sent.append(("ping", None))

    def recv(self, timeout=1.0):
        if self.dead:
            raise ws.Dropped("closed")
        if self.inbox:
            m = self.inbox.pop(0)
            if isinstance(m, Exception):
                raise m
            return m
        return None if self.silent else {"channel": "pong"}

    def close(self):
        self.closed = True


class Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


def collector(tmp_path, coins, *, follow=0, conns=None, make=Conn):
    clock = Clock(H0 / 1000)
    conns = conns if conns is not None else []
    made = []

    def connect():
        c = conns.pop(0) if conns else make()
        made.append(c)
        return c
    c = cf.Collector(tmp_path, connect=connect, clock=clock, sleep=clock.sleep, universe=lambda _now: coins,
                     follow=lambda: follow)
    return c, clock, made


def test_the_collector_holds_at_most_its_ceiling_paced_and_leaves_the_rest_to_rest(tmp_path):
    coins = [f"C{i:03d}" for i in range(700)]
    c, clock, made = collector(tmp_path, coins, follow=150)
    c.step()                                                          # connects
    for _ in range(200):
        c.step()
        clock.t += 0.05
    subs = [x for x in made[0].sent if x[0] == "sub"]
    #: TEN A SECOND AT MOST, TWO A MARKET: 10 s of loop, 50 markets
    assert len(subs) == 50 and len([x for x in made[0].sent if x[0] == "trades"]) == 50
    for _ in range(4000):
        c.step()
        clock.t += 0.1
    subs = [x for x in made[0].sent if x[0] == "sub"]
    assert cf.ceiling(150) == 700 and len(subs) == cf.markets(150) == 350 and len(c.subscribed) == 350
    assert c.left_out == coins[350:]
    status = json.loads((tmp_path / ct.FOLDER / "status.json").read_text())
    assert status["ceiling"] == 700 and status["follow"] == 150 and status["subscribed"] == 700
    assert status["markets"] == 350 and status["universe"] == 700 and len(status["left_out"]) == 350


def test_a_reconnection_waits_its_backoff_then_resubscribes_at_the_same_pace(tmp_path):
    first = Conn([ack("A"), ack("B"), ws.Dropped("closed")], acks=False)
    c, clock, made = collector(tmp_path, ["A", "B", "C"], conns=[first])
    for _ in range(4):
        c.step()
    #: C's subscription pending at the drop, with others sent with it: suspect, not struck
    assert first.closed and c.conn is None and c.suspects == {"C"} and not +c.strikes
    t_drop = clock.t
    c.step()
    assert len(made) == 1                                             # not before its backoff
    while len(made) < 2:
        c.step()
    assert clock.t - t_drop >= cf.BACKOFF_S[0]
    for _ in range(5):
        c.step()
        clock.t += 1
    #: THE SUSPECT ALONE FIRST, the others once it is answered
    assert [x for x in made[1].sent if x[0] == "sub"] == [("sub", "C"), ("sub", "A"), ("sub", "B")]
    assert c.suspects == set()
    c.last_status = -1e18
    c.step()
    status = json.loads((tmp_path / ct.FOLDER / "status.json").read_text())
    assert status["drops"] == 1 and status["connects"] == 2


def test_only_the_market_whose_subscription_closes_the_connection_is_left_out(tmp_path):
    """Measured 2026-11-23: a subscription to a coin Hyperliquid does not know closes the connection, the answers to
    the subscriptions sent with it lost. Codex's review of 03ede470: every subscription pending at the drop was struck,
    and BAD, VALID1 and VALID2 all left out after three reconnections. The suspects now go one at a time: only the one
    alone in flight at the close is struck."""
    c, clock, made = collector(tmp_path, ["V1", "BAD", "V2"], make=lambda: Conn(bad={"BAD"}))
    for _ in range(2000):
        c.step()
        clock.t += 0.5
        if "BAD" in c.left_out and c.conn is not None and len(c.tails.initialised) == 2:
            break
    assert c.left_out == ["BAD"] and c.wanted == ["V1", "V2"]
    assert c.strikes["BAD"] == cf.STRIKES and c.strikes["V1"] == c.strikes["V2"] == 0
    assert set(c.tails.initialised) == {"V1", "V2"} and c.suspects == set()
    #: THE FIRST BURST, then one connection per strike
    assert c.drops == 1 + cf.STRIKES


def test_a_market_answered_is_never_left_out_and_its_strikes_forgotten(tmp_path):
    #: X AND Y SENT TOGETHER, THE CONNECTION LOST: both suspect; then X alone at the next loss: one strike
    conns = [Conn([ws.Dropped("closed")], acks=False), Conn([ws.Dropped("closed")], acks=False)]
    c, clock, made = collector(tmp_path, ["X", "Y"], conns=conns)
    while len(made) < 3:
        c.step()
        clock.t += 0.5
    assert c.strikes["X"] == 1 and c.strikes["Y"] == 0 and c.suspects == {"X", "Y"}
    for _ in range(10):
        c.step()
        clock.t += 0.5
    #: ANSWERED: no longer suspect, its strike forgotten
    assert set(c.tails.initialised) == {"X", "Y"} and c.suspects == set() and not +c.strikes and c.left_out == []
    #: AND ANSWERED MARKETS LOST WITH THE CONNECTION, again and again, are never struck
    for _ in range(cf.STRIKES + 1):
        c.conn.inbox.append(ws.Dropped("closed"))
        n = len(made)
        while len(made) == n or len(c.tails.initialised) < 2:
            c.step()
            clock.t += 0.5
    assert not +c.strikes and c.left_out == []


def test_a_suspect_never_answered_holds_the_others_back_only_for_a_while(tmp_path):
    conns = [Conn([ws.Dropped("closed")], acks=False), Conn(acks=False)]
    c, clock, made = collector(tmp_path, ["X", "Y"], conns=conns)
    while len(made) < 2 or not made[1].sent or c.conn is not made[1]:
        c.step()
        clock.t += 0.5
    t_sent = clock.t
    for _ in range(1000):
        if c.conn is not made[1]:
            break
        c.step()
        clock.t += 0.5
    #: NEITHER ANSWERED NOR CLOSED: dropped after `SUSPECT_S`, struck as alone in flight
    assert clock.t - t_sent >= cf.SUSPECT_S and c.strikes["X"] == 1
    assert [x for x in made[1].sent if x[0] == "sub"] == [("sub", "X")]


def test_the_universe_is_the_capture_s_markets_well_named():
    """The capture keeps only the markets Hyperliquid lists, its delisted ones dropped (`capture._market`); a name
    that could not be one is never subscribed."""
    doc = {"ctx": {"BTC": [], "xyz:TSLA": [], "flx:GOLD": [], "kPEPE": [], "": [], "a b": [], ":X": [], "x:": [],
                   "a:b:c": []}}
    assert cf.universe_of(doc) == ["BTC", "flx:GOLD", "kPEPE", "xyz:TSLA"]
    assert cf.universe_of(None) == [] and cf.universe_of({}) == []


def test_the_status_tells_alive_initialised_and_the_last_close_received_apart(tmp_path):
    conn = Conn([ack("A"), ack("B")], silent=True, acks=False)
    c, clock, made = collector(tmp_path, ["A", "B"], conns=[conn])
    clock.t = (H0 - H) / 1000
    for _ in range(3):
        c.step()

    def at(t_ms, message=None, flowing=True):
        #: THE TIME BETWEEN TWO STEPS LIVED: a pong a second before (unless the connection fell silent)
        if flowing:
            c.last_message = t_ms / 1000 - 1
        clock.t = t_ms / 1000
        if message is not None:
            conn.inbox.append(message)
        c.last_status = -1e18
        c.step()
        return json.loads((tmp_path / ct.FOLDER / "status.json").read_text())
    at(H0 + 10 * M, candle("A", H0, "1", "2", "1", "2", "5"))
    s = at(H0 + H + 1_000, candle("A", H0 + H, "2", "2", "2", "2", "1"))
    #: ALIVE (a message within `SILENT_S`), BOTH INITIALISED, ONE CLOSE RECEIVED: A's hour, by its next one
    assert s["connected"] and s["alive"] and s["initialised"] == 2 and s["closed_last_hour"] == 1
    #: B, QUIET THE WHOLE HOUR, INITIALISED BEFORE IT: its close taken a minute after, the connection alive
    s = at(H0 + H + cf.GRACE_MS + 1_000, {"channel": "pong"})
    assert s["alive"] and s["closed_last_hour"] == 2
    s = at(H0 + H + cf.GRACE_MS + (cf.SILENT_S + 2) * 1000, flowing=False)    # nothing more: silent, dropped
    assert not s["connected"] and not s["alive"] and s["initialised"] == 0


# -- the pass, shadowed: nothing it writes changes ------------------------------------------------------------------

NOW = 1_793_000_000_000 // (12 * H) * (12 * H) + 30 * M


def _series(interval, end, n=400):
    step = cd.INTERVAL_MS[interval]
    last = end // step * step - step
    out = []
    for i in range(n):
        t = last - (n - 1 - i) * step
        k = t // step
        c = D(str(round(100 + (k % 17) * 0.7 - (k % 5) * 0.3, 4)))
        out.append({"t": t, "o": c, "h": c + 1, "l": c - 1, "c": c, "v": D(10 + k % 7)})
    return out


class Reader:
    def __init__(self):
        self.calls = []

    def __call__(self, coin, interval, start, now, **_k):
        self.calls.append((coin, interval, start, now))
        return [k for k in _series(interval, now) if k["t"] >= start]


def spot_rows(coin, interval, start, end):
    return {t: (D(1), D(1000 + (t // H) % 9), D(50 - (t // H) % 7)) for t in range(start // H * H, end // H * H, H)}


def perps_rows(coin, interval, start, end):
    step = cd.INTERVAL_MS[interval]
    return {t: D(20) for t in range(start // step * step, end // step * step, step)}


def _tree(root: Path) -> dict:
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_file() and ct.FOLDER not in p.parts:
            data = p.read_bytes()
            out[str(p.relative_to(root))] = gzip.decompress(data) if p.suffix == ".gz" else data
    return out


def test_the_pass_shadowed_writes_byte_for_byte_what_it_wrote_and_reads_the_same(tmp_path):
    plain, shadow = tmp_path / "plain", tmp_path / "shadow"
    plain.mkdir()
    #: THE COLLECTOR'S HOURS AROUND THE PASS — some equal, some deliberately not, one quiet: none may leak into the pass
    events = [(NOW - 26 * H, "open"), (NOW - 26 * H + 1, ack("AVAX")), (NOW - 26 * H + 2, ack("SOL"))]
    for k in _series("1h", NOW + 3 * H, n=28):
        t = k["t"]
        c = str(k["c"] + (D("0.5") if t // H % 3 == 0 else 0))
        events.append((t + 30 * M, candle("AVAX", t, str(k["o"]), str(k["h"]), str(k["l"]), c, str(k["v"]))))
        events.append((t + 31 * M, candle("SOL", t, str(k["o"]), str(k["h"]), str(k["l"]), str(k["c"]),
                                          str(k["v"]))))
    play(shadow, sorted(events, key=lambda e: e[0]))
    readers = {}
    for root in (plain, shadow):
        readers[root] = r = Reader()
        read = ct.shadowed(root, r)
        assert (read is r) == (root is plain)
        for now in (NOW, NOW + 2 * H):
            mf.run(root, ["AVAX", "SOL"], now_ms=now, read=read, daily_read=read, spot_rows=spot_rows,
                   perps_rows=perps_rows)
    assert readers[plain].calls == readers[shadow].calls
    a, b = _tree(plain), _tree(shadow)
    assert a.keys() == b.keys() and "markets-facts.json" in a
    assert all(a[k] == b[k] for k in a), [k for k in a if a[k] != b[k]]
    #: AND THE COMPARISON WAS WRITTEN, the differences found
    lines = [json.loads(x) for p in sorted((shadow / ct.FOLDER).glob("compare-*.jsonl"))
             for x in p.read_text().splitlines()]
    #: (its 1h reads: this fixture's 4h and 12h candles are not the composition of its hours)
    seen = {(x["coin"], t): v for x in lines if x["iv"] == "1h" for t, v, *_ in x["h"]}
    #: (the hours before the collector's first are unknown: not held)
    assert {v for (c, _t), v in seen.items() if c == "SOL"} == {"equal", "unknown"}
    assert {v for (c, _t), v in seen.items() if c == "AVAX"} == {"equal", "differs", "unknown"}


def test_without_the_collector_the_pass_s_read_is_its_own_and_the_switch_is_off(tmp_path, monkeypatch):
    r = Reader()
    assert ct.shadowed(tmp_path, r) is r
    for name in ct.SERVE_ENV.values():
        monkeypatch.delenv(name, raising=False)
    assert ct.serving() == frozenset() and ct.serving({ct.SERVE_ENV["1h"]: "1"}) == frozenset()
    assert ct.serving({ct.SERVE_ENV["1h"]: "on"}) == {"1h"}
    (tmp_path / ct.FOLDER).mkdir()
    assert ct.shadowed(tmp_path, r).serve == frozenset()

    #: A REST READ THAT FAILS FAILS THE SAME, shadowed: its reason, nothing compared
    def down(*a, **k):
        raise cd.Unavailable("candleSnapshot: down")
    with pytest.raises(cd.Unavailable, match="down"):
        ct.shadowed(tmp_path, down)("BTC", "1h", H0, H0 + H)
    assert not list((tmp_path / ct.FOLDER).glob("compare-*"))


def test_the_switch_on_answers_a_whole_tail_from_the_collector_and_rest_otherwise(tmp_path):
    play(tmp_path, [(H0 - 2 * H, "open"), (H0 - 2 * H + 1, ack("BTC")),
                    (H0 - M, candle("BTC", H0 - H, "1", "2", "1", "2", "3")),
                    (H0 + H - M, candle("BTC", H0, "2", "3", "2", "3", "4")),
                    (H0 + H + M, candle("BTC", H0 + H, "3", "3", "3", "3", "1"))])
    calls = []
    tail = [rest(H0 - H, "1", "2", "1", "2", "3"), rest(H0, "2", "3", "2", "3", "4")]

    def rest_read(*a, **k):
        calls.append(a)
        return tail if a[:3] == ("BTC", "1h", H0 - H) else []
    alive(tmp_path, H0 + H + 20 * M)
    read = ct.shadowed(tmp_path, rest_read, serve=True)
    assert read("BTC", "1h", H0 - H, H0 + H + 20 * M) == tail and len(calls) == 1    # the first: sampled, equal
    got = read("BTC", "1h", H0 - H, H0 + H + 20 * M)
    assert len(calls) == 1 and got == tail
    #: A HISTORY, ANOTHER INTERVAL, AN HOUR NOT HELD: REST
    read("BTC", "1h", H0 - 300 * H, H0 + H + 20 * M)
    read("BTC", "4h", H0 - H, H0 + H + 20 * M)
    read("ETH", "1h", H0 - H, H0 + H + 20 * M)
    assert len(calls) == 4


# -- the report ----------------------------------------------------------------------------------------------------

def test_the_report_says_the_comparison_and_the_weight_that_would_have_been_saved(tmp_path):
    play(tmp_path, [(H0 - 2 * H, "open"), (H0 - 2 * H + 1, ack("BTC")),
                    (H0 - M, candle("BTC", H0 - H, "1", "2", "1", "2", "3")),
                    (H0 + H - M, candle("BTC", H0, "2", "3", "2", "3", "4")),
                    (H0 + H + M, candle("BTC", H0 + H, "3", "3", "3", "3", "1"))])
    now = H0 + H + 20 * M
    compared(tmp_path, "BTC", H0 - H, now, [rest(H0 - H, "1", "2", "1", "2", "3"), rest(H0, "2", "3", "2", "3", "4")])
    compared(tmp_path, "ETH", H0, now, [rest(H0, "1", "1", "1", "1", "1")])
    (tmp_path / "reads").mkdir()
    (tmp_path / "reads" / f"reads-{ct._day(now)}.jsonl").write_text(
        "\n".join(json.dumps({"t": now / 1000, "w": w, "who": who}) for w, who in
                  ((21, "markets-facts"), (21, "markets-facts"), (80, "capture"))) + "\n")
    r = ct.report(tmp_path, days=1, now_ms=now)
    one = r["intervals"]["1h"]
    assert one["markets"] == 2 and one["verdicts"] == {"equal": 2, "unknown": 1} and one["closes"] == 2
    assert r["reads"]["would_serve"] == 1 and r["reads"]["would_save"] == cd.weight(3)
    assert r["reads"].get("wrong", 0) == 0 and r["pass_weight"] == 42
    text = "\n".join(ct.lines(r))
    assert "weight saved or that would have been: 21 of the pass's 42 (50.0 %)" in text
    assert "served different from REST: 0" in text and "collector at " in text


def test_the_report_command_reads_only(tmp_path, capsys):
    import importlib.util
    path = Path(__file__).resolve().parents[1] / "scripts" / "machine" / "markets_ws_shadow.py"
    spec = importlib.util.spec_from_file_location("markets_ws_shadow", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.main(["report", "--days", "2"], {"OI_MOMENTUM_DIR": str(tmp_path)}) == 0
    assert "markets ws shadow" in capsys.readouterr().out
    assert not (tmp_path / ct.FOLDER).exists()                         # nothing written
    assert mod.main(["collect"], {"OI_MOMENTUM_DIR": str(tmp_path), "HL_PRIVATE_KEY": "x"}) == 2


def test_a_drop_or_an_unsubscription_is_published_at_once(tmp_path):
    """Codex's review of bf4026f0: the status, written every five seconds, said the session alive a moment after its
    drop, and an unsubscribed market's generation current — its candles servable meanwhile. Both published at once."""
    first = Conn([ack("A"), ack("B")], acks=False)
    c, clock, made = collector(tmp_path, ["A", "B"], conns=[first])
    for _ in range(3):
        c.step()
    c.last_status = -1e18
    c.step()
    WALL["ms"] = int(clock.t * 1000)
    live = ct.live_session(tmp_path / ct.FOLDER)
    assert live is not None and set(live[1]) == {"A", "B"}
    #: B LEAVES THE UNIVERSE: unsubscribed — its generation gone from the status before the next step's status
    c.universe = lambda _now: ["A"]
    c.last_plan = -1e18
    c.last_status = clock.t                                         # no periodic status in this step
    c.step()
    assert set(ct.live_session(tmp_path / ct.FOLDER)[1]) == {"A"}
    #: THE CONNECTION DROPS: not alive at once
    first.inbox.append(ws.Dropped("closed"))
    c.last_status = clock.t
    c.step()
    assert ct.live_session(tmp_path / ct.FOLDER) is None


def test_a_gap_in_the_collector_s_own_life_ends_its_session_before_any_queued_message(tmp_path):
    """Codex's review of 3adc73be: a collector suspended a minute, its socket holding an old pong and a correction,
    consumed the pong first — its session alive again, its old hours servable, the correction still queued. A gap
    longer than `SILENT_S` since its last message ends the session before anything is received: a new one, its hours
    of before REST's."""
    conn = Conn([ack("A")], acks=False)
    c, clock, made = collector(tmp_path, ["A"], conns=[conn])
    for _ in range(3):
        c.step()
    session = c.tails.session
    conn.inbox += [{"channel": "pong"}, candle("A", H0, "1", "2", "1", "2", "5")]
    clock.t += 60                                                   # suspended
    c.step()
    assert c.drops == 1 and c.tails.session is None and conn.inbox[0] == {"channel": "pong"}
    while c.conn is None:
        c.step()
        clock.t += 1
    assert c.tails.session not in (None, session)


def test_a_gap_inside_a_receive_ends_the_session_before_its_message_counts(tmp_path):
    """Codex's review of f68e3297: suspended inside its receive, the collector came back with a queued pong — counted,
    its session alive again, the correction behind it still queued. The silence is measured again once the receive
    returns, before the message counts."""
    class Slow(Conn):
        def recv(self, timeout=1.0):
            if self.inbox and self.inbox[0] == "suspend":
                self.inbox.pop(0)
                clock.t += 60                                       # suspended inside the receive
                return {"channel": "pong"}
            return super().recv(timeout)
    conn = Slow([ack("A")], acks=False)
    c, clock, made = collector(tmp_path, ["A"], conns=[conn])
    for _ in range(3):
        c.step()
    session = c.tails.session
    conn.inbox += ["suspend", candle("A", H0, "1", "2", "1", "2", "5")]
    c.step()
    assert c.drops == 1 and c.tails.session is None
    while c.conn is None:
        c.step()
        clock.t += 1
    assert c.tails.session not in (None, session)
