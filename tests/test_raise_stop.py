"""RAISE THE STOP (framing `openinterests-reviews/111-raise-stop`, validated by Vincent on 2026-12-23): one message when an
open intraday trade touches +1R with its stop still on the loss side (`spotting.stop_watch`). Hyperliquid, its WebSocket
and Telegram are doubles; the clock is the double's, moved by the waits."""
from __future__ import annotations

import ast
import itertools
import json
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.account import files as af
from openinterests.app import history_figures as hf
from openinterests.market import candles as cd, kept_candles, ws
from openinterests.orders import protections
from openinterests.spotting import limits as lm, send as sd, stop_watch as sw
from tests.test_history_insights import order
from tests.test_trade_journal_round_trips import fill as _fill

A, B = "0x" + "a1" * 20, "0x" + "b7" * 20
MIN, DAY = 60_000, 86_400_000
T0 = 1_793_000_000_000 // DAY * DAY + 10 * 3_600_000
CHAT = 4242
MOVE = "Move stop to entry $100.00"


class Conn:
    def __init__(self, w):
        self.w, self.queue, self.coins = w, [], set()

    def subscribe_to(self, s):
        self.coins.add(s["coin"])

    def unsubscribe_from(self, s):
        self.coins.discard(s["coin"])

    def ping(self):
        self.queue.append({"channel": "pong"})

    def recv(self, timeout=1.0):
        if self.w.offline:
            raise ws.Dropped("closed")
        if self.queue:
            return self.queue.pop(0)
        self.w.ms += int(timeout * 1000)
        return None

    def close(self):
        self.w.conn = None


class World:
    """Hyperliquid's answers for the accounts, the prices traded, Telegram's messages, one clock."""

    def __init__(self, root, net="mainnet", accounts=(A,)):
        self.root, self.net, self.ms, self.oids = root, net, T0, itertools.count(100)
        self.fills, self.orders, self.books, self.held = {}, {}, {}, {}
        self.bars, self.last, self.conn, self.offline, self.down = {}, {}, None, False, set()
        self.asked, self.sent, self.answer = [], [], lambda: {"message_id": 7}
        for a in accounts:
            folder = af.account_root(root, a, net)
            folder.mkdir(parents=True)
            (folder / "profile.json").write_text(json.dumps({
                "notifications": {"telegram": {"chat_id": CHAT, "linked_at_ms": 1}}, "spotting": {"on": True}}))
            self.orders[a] = order(1, T0 - DAY, otype="Market", side="B", px="0", status="filled", at=T0 - DAY)
            self.fills[a], self.books[a], self.held[a] = [], {}, {}
        lm.note_followed(root, accounts[0], every=True)
        self.daily("BTC")
        self.price("100")
        self.start()

    def start(self):
        clock = lambda: self.ms / 1000                                      # noqa: E731
        sleep = lambda s: setattr(self, "ms", self.ms + int(s * 1000))      # noqa: E731
        self.conn = None
        ask = sw.reader(self.root, self.net, clock=clock, sleep=sleep, post=self.post)
        self.watch = sw.Watch(self.root, self.net, {}, ask=ask, prices=sw.Prices(ask, connect=self.connect, clock=clock),
                              base="https://app.test", token="1:x", call=self.telegram, clock=clock, sleep=sleep)

    def connect(self):
        if self.offline:
            raise ws.Dropped("offline")
        self.conn = Conn(self)
        return self.conn

    def telegram(self, token, body):
        self.sent.append(body)
        return self.answer()

    def daily(self, coin, spread="10"):
        rows = [{"t": T0 // DAY * DAY - n * DAY, "o": D(100), "h": D(100) + D(spread) / 2, "l": D(100) - D(spread) / 2,
                 "c": D(100), "v": D(1)} for n in range(30, 0, -1)]
        kept_candles._save(self.root, coin, "1d", rows, T0)

    # -- what the trader and the market do ---------------------------------------------------------------------------

    def price(self, px, coin="BTC"):
        t = self.ms // MIN * MIN
        o, h, l, _c = self.bars.setdefault(coin, {}).get(t, (px,) * 4)
        self.bars[coin][t] = (o, max(h, px, key=D), min(l, px, key=D), px)
        self.last[coin] = D(px)
        if self.conn and coin in self.conn.coins:
            self.conn.queue.append({"channel": "candle", "data": self.bar(coin, t)})

    def bar(self, coin, t):
        return dict(zip("ohlc", self.bars[coin][t]), t=t, T=t + MIN - 1, s=coin, i="1m", v="1", n=1)

    def trade(self, side, sz, px, *, a=A, coin="BTC", d=None):
        """An order filled at once: its fill, its order, the position and its average entry as Hyperliquid keeps it."""
        oid, (size, entry) = next(self.oids), self.held[a].get(coin, (D(0), D(0)))
        delta = D(sz) if side == "B" else -D(sz)
        end = size + delta
        if size == 0 or size * end < 0:
            entry = D(px)
        elif size * delta > 0:
            entry = (entry * abs(size) + D(px) * abs(delta)) / abs(end)
        self.held[a][coin] = (end, entry)
        self.fills[a].append(dict(_fill(self.ms, side, sz, str(size), px, d=d, coin=coin, tid=oid), oid=oid))
        self.orders[a] += order(oid, self.ms, otype="Market", side=side, px="0", status="filled", at=self.ms, coin=coin)

    def trigger(self, px, *, otype="Stop Market", side="A", a=A, coin="BTC"):
        oid = next(self.oids)
        rows = order(oid, self.ms, otype=otype, side=side, px=px, coin=coin)
        self.orders[a] += rows
        self.books[a][oid] = dict(rows[0]["order"], isPositionTpsl=True)
        return oid

    def cancel(self, oid, *, a=A):
        o = self.books[a].pop(oid)
        self.orders[a].append({"order": o, "status": "canceled", "statusTimestamp": self.ms})

    def long(self, *, stop="95", target="107", a=A, coin="BTC"):
        """A long at 100 with its stop at 95: +1R at 105, its target within a day's move of 10."""
        self.trade("B", "1", "100", a=a, coin=coin)
        if target:
            self.trigger(target, otype="Take Profit Market", a=a, coin=coin)
        return self.trigger(stop, a=a, coin=coin) if stop else None

    def post(self, body):
        kind, a = body["type"], body.get("user")
        self.asked.append(kind)
        if kind in self.down or (kind, body.get("dex")) in self.down:
            raise OSError(f"{kind} down")
        if kind == "clearinghouseState":
            return {"marginSummary": {"accountValue": "1"}, "assetPositions": [
                {"position": {"coin": c, "szi": str(s), "entryPx": str(e), "positionValue": str(abs(s) * self.last[c])}}
                for c, (s, e) in self.held[a].items() if s and c.startswith("xyz:") == (body["dex"] == "xyz")]}
        if kind == "userFillsByTime":
            return [x for x in self.fills[a] if x["time"] >= body["startTime"]]
        if kind == "historicalOrders":
            return list(self.orders[a])
        if kind == "frontendOpenOrders":
            return list(self.books[a].values())
        r = body["req"]
        return [self.bar(r["coin"], t) for t in sorted(self.bars[r["coin"]]) if r["startTime"] <= t <= r["endTime"]]

    # -- time ----------------------------------------------------------------------------------------------------------

    def run(self, minutes=1.0):
        end = self.ms + int(minutes * MIN)
        while self.ms < end:
            self.watch.step()

    def texts(self):
        return [m["text"] for m in self.sent]

    def fates(self, a=A):
        p = af.account_root(self.root, a, self.net) / "spotting" / "raise-stop.json"
        return [x["fate"] for x in json.loads(p.read_text()).values()] if p.exists() else []


@pytest.fixture
def w(tmp_path, monkeypatch):
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    return World(tmp_path)


def armed(w, **k):
    """The trade open two minutes, its message not due."""
    w.long(**k)
    w.run(2.5)
    assert w.sent == []


# -- the message and its threshold ---------------------------------------------------------------------------------------

def test_a_long_just_under_1r_is_silent_then_touched_one_message_word_for_word(w):
    armed(w)
    w.price("104.99")
    w.run(3)
    assert w.sent == []
    w.price("105")
    w.run(0.1)
    assert w.sent == [{"chat_id": CHAT, "text": f"<b>BTC</b> Long +1R\n{MOVE}", "parse_mode": "HTML",
                       "link_preview_options": {"is_disabled": True}, "reply_markup": {"inline_keyboard": [[
                           {"text": "Move stop", "url": "https://app.test/asset/btc/?stop=entry"}]]}}]
    w.price("106")
    w.run(30)
    assert len(w.sent) == 1 and w.fates() == ["sent"]


def test_the_validated_mock_up_s_own_words():
    got = sw.message("AVAX", "Long", D("10.5"), "https://app.test/")
    assert got["text"] == "<b>AVAX</b> Long +1R\nMove stop to entry $10.500"
    assert got["buttons"] == [("Move stop", "https://app.test/asset/avax/?stop=entry")]


def test_a_short_just_above_1r_is_silent_then_touched_one_message(w):
    w.trade("A", "1", "100")
    w.trigger("93", otype="Take Profit Market", side="B")
    w.trigger("105", side="B")
    w.run(2.5)
    w.price("95.01")
    w.run(2)
    assert w.sent == []
    w.price("95")
    w.run(0.1)
    assert w.texts() == [f"<b>BTC</b> Short +1R\n{MOVE}"]


def test_a_touch_come_back_before_the_check_counts_by_the_candle_s_extreme(w):
    armed(w)
    w.price("105.2")
    w.price("103")
    w.run(0.1)
    assert len(w.sent) == 1


# -- the R is the entry's ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("moved", ["90", "98"], ids=["moved away", "moved closer"])
def test_a_stop_moved_later_never_changes_the_r(w, moved):
    oid = w.long()
    w.run(2.5)
    w.cancel(oid)
    w.trigger(moved)
    w.run(2)
    w.start()                                           # the service restarted: read from the history, the same R
    w.run(1)
    w.price("104.9")
    w.run(2)
    assert w.sent == []
    w.price("105")
    w.run(1)
    assert len(w.sent) == 1


def test_an_earlier_extreme_in_the_minute_of_the_opening_never_counts(w):
    w.price("106")
    w.ms += 10_000
    w.price("100")
    w.long()
    w.price("102")
    w.run(3)
    assert w.sent == [] and w.asked.count("userFillsByTime") == 1       # no touch checked


def test_an_extreme_before_the_stop_was_placed_never_counts(w):
    w.long(stop=None)
    w.run(2)
    w.price("106")
    w.ms += 5_000
    w.price("102")
    w.trigger("95")
    w.run(8)
    assert w.sent == []
    w.price("105")
    w.run(1)
    assert len(w.sent) == 1


def test_an_add_moves_the_level_and_an_earlier_extreme_of_its_minute_never_counts(w):
    armed(w)
    w.ms = w.ms // MIN * MIN + MIN
    w.price("104.8")
    w.ms += 2_000
    w.trade("B", "1", "98")                             # average entry 99, risk 4: +1R at 103
    w.price("101")
    w.run(3)
    assert w.sent == []
    w.price("103")
    w.run(1)
    assert w.texts() == ["<b>BTC</b> Long +1R\nMove stop to entry $99.000"]


def test_in_the_opening_s_minute_the_price_of_now_counts(w):
    w.long()
    w.run(0.2)
    w.price("105")
    w.run(0.1)
    assert len(w.sent) == 1


# -- the conditions at the touch -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("at, sent", [("99.92", 0), ("100.5", 0), ("99.90", 1)])
def test_a_stop_at_the_entry_within_break_even_is_final_and_silent(w, at, sent):
    oid = w.long()
    w.run(2.5)
    w.cancel(oid)
    w.trigger(at)
    w.price("105")
    w.run(3)
    assert len(w.sent) == sent and w.fates() == (["sent"] if sent else ["at entry"])


def test_the_mark_back_past_the_entry_keeps_the_trade_armed(w):
    armed(w)
    w.price("105")
    w.price("99")
    w.run(2)
    assert w.sent == [] and w.fates() == []
    w.price("105")
    w.run(1.1)
    assert len(w.sent) == 1


def test_a_trade_whose_stop_was_removed_is_silent_until_one_is_back(w):
    oid = w.long()
    w.run(2.5)
    w.cancel(oid)
    w.price("105")
    w.run(3)
    assert w.texts() == ["<b>BTC</b> Long no stop, price $105.00"] and w.fates() == []       # its own alert, once
    w.trigger("96")
    w.run(5)
    assert len(w.sent) == 2 and "+1R" in w.texts()[1]


@pytest.mark.parametrize("target, spread, style, fates", [
    ("120", "10", None, ["swing"]), (None, "10", None, ["swing"]), (None, "10", "intraday", ["sent"]),
    ("107", None, "intraday", [])], ids=["swing", "no target", "no target, intraday style", "no ATR"])
def test_only_an_intraday_trade_is_said_and_a_target_without_its_atr_is_silent(w, target, spread, style, fates):
    if spread is None:
        kept_candles._path(w.root, "BTC", "1d").unlink()
    if style:
        p = af.account_root(w.root, A, "mainnet") / "profile.json"
        p.write_text(json.dumps(dict(json.loads(p.read_text()), style=style)))
    armed(w, target=target)
    w.price("105")
    w.run(3)
    assert w.fates() == fates and len(w.sent) == fates.count("sent")


def test_the_alerts_switched_off_silence_it_and_testnet_notes_and_never_sends(w, tmp_path, monkeypatch):
    p = af.account_root(w.root, A, "mainnet") / "profile.json"
    armed(w)
    p.write_text(json.dumps(dict(json.loads(p.read_text()), spotting={"on": True, "trades": False})))
    w.price("105")
    w.run(3)
    assert w.sent == [] and w.fates() == []
    monkeypatch.setenv("OI_NETWORK", "testnet")
    t = World(tmp_path / "t", net="testnet")
    armed(t)
    t.price("105")
    t.run(3)
    assert t.sent == [] and t.fates() == ["noted"]


# -- a read that fails ---------------------------------------------------------------------------------------------------

READS = [("clearinghouseState", ""), ("clearinghouseState", "xyz"), "frontendOpenOrders", "userFillsByTime",
         "historicalOrders"]


@pytest.mark.parametrize("down", [x for x in READS if x != "historicalOrders"], ids=str)
def test_a_read_failed_at_the_touch_is_silent_then_tried_again(w, down):
    armed(w)
    w.down = {down}
    w.price("105")
    w.run(3)
    assert w.sent == [] and w.fates() == []
    w.down = set()
    w.run(2)
    assert len(w.sent) == 1


@pytest.mark.parametrize("down", [x for x in READS if x != "frontendOpenOrders"], ids=str)
def test_a_read_failed_at_the_opening_is_read_again(w, down):
    w.down = {down}
    w.long()
    w.run(2)
    w.down = set()
    w.run(5)
    w.price("105")
    w.run(1.1)
    assert len(w.sent) == 1


def test_a_position_the_fills_do_not_make_is_silent_until_they_do(w):
    w.long()
    w.trade("B", "1", "100")
    late = w.fills[A].pop()
    w.run(2)
    w.price("105")
    w.run(2)
    assert w.sent == [] and "historicalOrders" not in w.asked
    w.fills[A].append(late)
    w.run(5)
    assert len(w.sent) == 1


def test_a_state_unreadable_or_unwritten_sends_nothing(w, monkeypatch):
    armed(w)
    p = af.account_root(w.root, A, "mainnet") / "spotting" / "raise-stop.json"
    p.parent.mkdir(exist_ok=True)
    p.write_text("{")
    w.price("105")
    w.run(3)
    assert w.sent == []
    p.unlink()
    with monkeypatch.context() as m:
        m.setattr(sw.store, "_replace", lambda *a: (_ for _ in ()).throw(OSError("full")))
        w.run(2)
        assert w.sent == []
    w.run(2)
    assert len(w.sent) == 1


# -- once ----------------------------------------------------------------------------------------------------------------

def test_a_crash_between_sending_and_sent_never_sends_twice(w):
    class Killed(BaseException):
        pass

    def killed():
        assert w.fates() == ["sending"]
        raise Killed
    armed(w)
    w.answer = killed
    w.price("105")
    with pytest.raises(Killed):
        w.run(1)
    w.answer = lambda: {"message_id": 8}
    w.start()
    w.run(5)
    assert len(w.sent) == 1 and w.fates() == ["sending"]


@pytest.mark.parametrize("error, fate", [(sd.Uncertain("timeout"), "dropped"), (sd.Refused(429, "", 1), "refused")])
def test_an_uncertain_or_refused_call_is_never_sent_again(w, error, fate):
    def fails():
        raise error
    armed(w)
    w.answer = fails
    w.price("105")
    w.run(5)
    assert len(w.sent) == 1 and w.fates() == [fate]


# -- a gap ---------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("restarted", [False, True], ids=["connection lost", "service stopped"])
@pytest.mark.parametrize("ago, now_at, sent", [(5, "103", 1), (40, "103", 0), (40, "105.5", 1)])
def test_a_touch_during_a_gap_counts_15_minutes_then_only_while_still_there(w, restarted, ago, now_at, sent):
    armed(w)
    w.offline = True
    if not restarted:
        w.run(1)
    w.ms += MIN
    w.price("105.1")
    w.ms += MIN
    w.price(now_at)
    if restarted:
        w.ms += (ago - 1) * MIN
        w.start()
    else:
        w.run(ago - 1)
    assert w.sent == []
    w.offline = False
    w.price(now_at)
    w.run(1.5)
    assert len(w.sent) == sent


# -- the trade changes ---------------------------------------------------------------------------------------------------

def test_a_cut_keeps_the_level_and_the_trade_once_said_stays_said_after_an_add(w):
    armed(w)
    w.trade("A", "0.5", "102")
    w.run(1.1)
    w.price("105")
    w.run(1)
    assert w.texts() == [f"<b>BTC</b> Long +1R\n{MOVE}"]
    w.trade("B", "1", "101")
    w.run(1.1)
    w.price("112")
    w.run(5)
    assert len(w.sent) == 1


def test_a_flip_is_a_new_trade_with_its_own_message(w):
    oid = w.long()
    w.run(2.5)
    w.price("105")
    w.run(1)
    w.cancel(oid)
    w.trade("A", "2", "105", d="Long > Short")
    w.trigger("110", side="B")
    w.trigger("98", otype="Take Profit Market", side="B")
    w.run(2)
    assert len(w.sent) == 1
    w.price("100")
    w.run(1)
    assert w.texts()[1:] == ["<b>BTC</b> Short +1R\nMove stop to entry $105.00"]


def test_closed_and_opened_again_within_a_minute_is_a_new_trade_the_old_touch_never_its_own(w):
    armed(w)
    w.price("105")
    w.trade("A", "1", "105")                            # closed at +1R, before any check, its orders gone with it
    for oid in list(w.books[A]):
        w.cancel(oid)
    w.ms += 5_000
    w.price("104")
    w.trade("B", "1", "104")
    w.trigger("112", otype="Take Profit Market")
    w.trigger("100")                                    # +1R at 108
    w.run(3)
    assert w.sent == []
    w.price("108")
    w.run(1)
    assert w.texts() == ["<b>BTC</b> Long +1R\nMove stop to entry $104.00"]


def test_two_accounts_on_one_market_and_one_chat_each_its_own_message(tmp_path, monkeypatch):
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    w = World(tmp_path, accounts=(A, B))
    w.long(a=A)
    w.long(a=B, stop="94")
    w.run(2.5)
    w.price("105")
    w.run(3)
    assert len(w.sent) == 1 and (w.fates(A), w.fates(B)) == (["sent"], [])
    w.price("106")
    w.run(1.1)
    assert len(w.sent) == 2 and w.fates(B) == ["sent"]


def test_a_market_of_xyz_is_followed_on_its_own_dex(w):
    w.daily("xyz:GOLD")
    w.price("100", "xyz:GOLD")
    w.long(coin="xyz:GOLD")
    w.run(2.5)
    w.price("105", "xyz:GOLD")
    w.run(1)
    [m] = w.sent
    assert m["reply_markup"]["inline_keyboard"][0][0]["url"] == "https://app.test/asset/xyz-gold/?stop=entry"


# -- its bounds ----------------------------------------------------------------------------------------------------------

def test_at_rest_it_reads_the_positions_and_the_open_orders_once_a_minute_as_a_background_reader(w):
    armed(w)
    w.asked.clear()
    w.run(10)
    assert set(w.asked) == {"clearinghouseState", "frontendOpenOrders"} and 27 <= len(w.asked) <= 33
    assert sw.READER in cd.BACKGROUND and sw.READER in cd.NIGHT_BESIDE


def test_the_check_is_never_held_by_the_background_s_ceiling(w):
    armed(w)
    other = cd.SharedPacer(w.root / "reads", "markets-facts", clock=lambda: w.ms / 1000)
    other.count(400)
    w.price("105")
    w.run(0.1)
    assert len(w.sent) == 1


def test_at_the_touch_the_order_history_is_read_only_without_a_target_known(w):
    """Adversarial review of aac23565, finding 1: the heaviest read (120) left out when the trade's stop and target are
    known; a target set after the opening is found by it."""
    armed(w)
    w.asked.clear()
    w.price("105")
    w.run(0.1)
    assert len(w.sent) == 1 and "historicalOrders" not in w.asked and "userFillsByTime" in w.asked


def test_a_target_set_after_the_opening_is_found_at_the_touch(w):
    armed(w, target=None)
    w.trigger("107", otype="Take Profit Market")
    w.price("105")
    w.run(1.1)
    assert len(w.sent) == 1


def test_a_trade_without_room_to_be_read_is_read_the_next_minute_each_time(w, monkeypatch):
    """Finding 2: deferred five times in a row by a busy minute, still read a minute after the room is back."""
    learn, tries = sw.Watch.learn, []

    def busy(self, *a, **k):
        tries.append(1)
        if len(tries) <= 5:
            raise cd.Deferred(37)
        return learn(self, *a, **k)
    monkeypatch.setattr(sw.Watch, "learn", busy)
    w.long()
    w.run(7)
    assert len(tries) == 6
    w.price("105")
    w.run(1.1)
    assert len(w.sent) == 1


def test_the_background_full_for_long_a_position_opened_is_watched_within_four_minutes(w):
    """Mainnet, 2026-12-24: the other readers keeping the minute full, the positions were unread 26 minutes of 54, up to 7
    in a row: a trade touching +1R just after its opening said late. One wait refused, the next read is counted."""
    other = cd.SharedPacer(w.root / "reads", "markets-facts", clock=lambda: w.ms / 1000)
    ask = w.watch.ask

    def full(*a, **k):
        if other.spent_in_last_minute() < 400:
            other.count(400)
        return ask(*a, **k)
    w.watch.ask = full
    w.run(2)
    w.long()
    w.run(3.5)
    assert [t["trade"]["level"] for t in w.watch.trades.values() if t["trade"]] == [D(105)]
    w.asked.clear()
    w.run(10)
    assert 8 <= w.asked.count("clearinghouseState") <= 12 and w.asked.count("frontendOpenOrders") == 5 \
        and set(w.asked) == {"clearinghouseState", "frontendOpenOrders"}


def test_with_the_budget_full_one_trade_a_minute_is_read_past_it(w, monkeypatch):
    """Four trades found at once (a restart), the minute kept full: one forced a minute, never the four together, which
    would eat the orders' room; each read in its turn."""
    learn, forced = sw.Watch.learn, []

    def full(self, address, coin, size, wait=True, was=None):
        if wait:
            raise cd.Deferred(37)
        forced.append((w.ms // MIN, coin))
        return learn(self, address, coin, size, wait, was)
    monkeypatch.setattr(sw.Watch, "learn", full)
    coins = ("BTC", "ETH", "SOL", "AVAX")
    for c in coins:
        w.price("100", c)
        w.long(coin=c)
    w.run(7)
    minutes = [m for m, _c in forced]
    assert sorted(c for _m, c in forced) == sorted(coins) and len(set(minutes)) == 4


def test_a_counted_read_that_fails_is_followed_by_one_that_waits(w, monkeypatch):
    """Review of 23951ede, finding 2: Hyperliquid refusing, the watcher never goes on reading past the room."""
    waits = []

    def positions(self, address, wait=True):
        waits.append(wait)
        raise cd.Deferred(37) if wait else OSError("429")
    monkeypatch.setattr(sw.Watch, "positions", positions)
    w.run(5.5)
    assert waits[:4] == [True, False, True, False]


def test_nothing_of_the_signed_trading_is_imported_and_the_stop_s_rule_is_its_own():
    root = Path(__file__).resolve().parents[1]
    for f in ("src/openinterests/spotting/stop_watch.py", "scripts/machine/stop_watch.py"):
        text = (root / f).read_text(encoding="utf-8")
        names = [ast.unparse(n) for n in ast.walk(ast.parse(text)) if isinstance(n, (ast.Import, ast.ImportFrom))]
        assert not [n for n in names if "orders" in n] and "trading.json" not in text
    book = [dict(coin=c, isTrigger=t, reduceOnly=r, isPositionTpsl=p, orderType=k) for c, t, r, p, k in itertools.product(
        ("BTC", "ETH"), (True, False), (True, False), (True, False), ("Stop Market", "Stop Limit", "Take Profit Market"))]
    resting = [o for o in book if o["reduceOnly"]]
    for held, orders in itertools.product((D(1), D(-1), D(0)), (book, resting)):
        assert sw.stops("BTC", held, orders) == protections.stops("BTC", held, orders)


def test_an_open_trade_is_the_journal_s_once_closed():
    fills = [_fill(T0, "B", "1", "0", "100"), _fill(T0 + 1, "B", "3", "1", "104"), _fill(T0 + 2, "A", "2", "4", "110")]
    got = hf.open_trades(fills)["BTC"]
    assert (got["held"], got["entry"], got["opened_ms"], got["added_ms"]) == (D(2), D(103), T0, T0 + 1)
    [closed] = hf.rebuild(fills + [_fill(T0 + 9, "A", "2", "2", "112")])
    assert (closed["entry"], closed["in_qty"], closed["opened_ms"]) == (got["entry"], got["in_qty"], got["opened_ms"])
    assert hf.open_trades([_fill(T0, "B", "1", "3", "100")]) == {}


def test_the_service_refuses_a_key_beside_it_and_mainnet_without_its_bot(tmp_path):
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "machine"))
    import spotting
    import stop_watch as script
    assert script.ORIGINS == spotting.ORIGINS
    env = {"OI_NETWORK": "mainnet", "OI_MOMENTUM_DIR": str(tmp_path)}
    assert script.main(dict(env, SOME_KEY="x")) == 2 and script.main({"OI_NETWORK": "mainnet"}) == 2
    assert script.main(dict(env, OI_NETWORK="")) == 2 and script.main(env) == 1
    seen = {}

    class Fake:
        def __init__(self, root, net, environ, **k):
            seen.update(k, net=net)

        def run(self, stop):
            seen["ran"] = not stop()
    assert script.main(dict(env, OI_TG_TOKEN_AGENT="1:x"), watch=Fake) == 0
    assert seen["ran"] and seen["net"] == "mainnet" and seen["base"] == "https://app.openinterests.trade"
