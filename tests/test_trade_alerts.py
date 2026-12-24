"""THE TRADE ALERTS (framing `openinterests-reviews/114-trade-alerts`, validated by Vincent on 2026-12-24): a trade without
a stop, a risk above the loss planned, on the scene of `tests/test_raise_stop`; their switch, on until switched off."""
from __future__ import annotations

import itertools
import json
from decimal import Decimal as D

import pytest

from openinterests.account import files as af
from openinterests.app import notifications_page as npage
from openinterests.market import candles as cd
from openinterests.spotting import link, stop_watch as sw, store
from tests.test_raise_stop import A, B, CHAT, MIN, T0, World, w  # noqa: F401 — the fixture

BARE = "<b>BTC</b> Long no stop, price $100.00"


def state(w, a=A):
    return store.trade_alerts(af.account_root(w.root, a, w.net))


def entry(w, sz, px, *, orig=None, a=A, coin="BTC", side="B"):
    oid = next(w.oids)
    w.books[a][oid] = {"coin": coin, "side": side, "limitPx": px, "sz": sz, "origSz": orig or sz, "oid": oid,
                       "isTrigger": False, "reduceOnly": False, "orderType": "Limit", "triggerPx": "0.0"}
    return oid


def planned(w, **k):
    """A long of 1 at 100, its stop at 95: $5 planned, noted after five minutes."""
    oid = w.long(**{"target": None, **k})
    w.run(8)
    assert w.sent == []
    return oid


# -- the messages, word for word -----------------------------------------------------------------------------------------

def test_the_validated_mock_ups_own_words():
    say = lambda kind, **k: sw.alert_message("AVAX", "Long", kind, "https://app.test/", mark=D("10.452"), **k)  # noqa: E731
    got = say(sw.RISK, loss=D("125.4"), planned=D("50"), to=D("10.4"))
    assert got == {"text": "<b>AVAX</b> Long risk $125, planned $50\nMove stop to $10.400, price $10.452",
                   "buttons": [("Move stop", "https://app.test/asset/avax/?stop=plan")]}
    assert say(sw.NO_STOP) == {"text": "<b>AVAX</b> Long no stop, price $10.452",
                               "buttons": [("Set stop", "https://app.test/asset/avax/#stop")]}
    assert say(sw.PART, part=D("0.7")) == {"text": "<b>AVAX</b> Long no stop on 70%",
                                           "buttons": [("View position", "https://app.test/asset/avax/")]}


# -- no stop -------------------------------------------------------------------------------------------------------------

def test_a_trade_without_a_stop_is_said_once_after_two_minutes(w):
    w.trade("B", "1", "100")
    w.run(1.9)
    assert w.sent == []
    w.run(3)
    assert w.texts() == [BARE] and w.sent[0]["chat_id"] == CHAT
    w.trade("B", "1", "100")
    w.start()                                               # the service started again: its state is on the disk
    w.run(20)
    assert w.texts() == [BARE]


def test_a_stop_set_in_the_first_two_minutes_or_a_book_unread_is_silent(w):
    w.trade("B", "1", "100")
    w.run(1.5)
    w.trigger("95")
    w.run(10)
    w.books[A].clear()
    w.down.add("frontendOpenOrders")
    w.run(10)
    assert w.sent == []
    w.down.clear()
    w.run(3)
    assert w.texts() == [BARE]


def test_one_read_without_it_is_a_stop_being_moved(w):
    stop = w.long(target=None)
    w.run(10)
    was = w.books[A].pop(stop)
    w.run(1)
    w.books[A][stop] = was
    w.run(10)
    assert w.sent == []


def test_a_stop_set_between_the_second_read_and_the_send_is_silent(w, monkeypatch):
    w.trade("B", "1", "100")
    alert = sw.Watch.alert

    def late(self, *a):
        w.trigger("95")
        return alert(self, *a)
    monkeypatch.setattr(sw.Watch, "alert", late)
    w.run(6)
    assert w.sent == [] and w.books[A]


def test_an_entry_half_filled_waits_for_its_stop_and_a_resting_add_does_not(w):
    w.trade("B", "1", "100")
    rest = entry(w, "2", "99", orig="3")
    w.run(10)
    assert w.sent == []
    del w.books[A][rest]
    entry(w, "2", "99")
    w.run(3)
    assert w.texts() == [BARE]


def test_a_stop_that_may_be_the_resting_entry_s_or_the_position_s_says_nothing(w):
    w.trade("B", "1", "100")
    entry(w, "2", "99")
    w.books[A][w.trigger("95")].update(isPositionTpsl=False, sz="1")
    w.run(10)
    assert w.sent == []


def test_a_position_being_closed_is_silent_for_two_minutes(w):
    stop = w.long(target=None)
    w.run(10)
    w.cancel(stop)
    w.trade("A", "0.5", "100")
    w.run(1.9)
    assert w.sent == []
    w.run(3)
    assert w.texts() == [BARE]


def test_a_part_without_a_stop_is_said_then_the_whole(w):
    w.trade("B", "10", "100")
    stop = w.trigger("95")
    w.books[A][stop].update(isPositionTpsl=False, sz="3")
    w.run(10)
    assert w.texts() == ["<b>BTC</b> Long no stop on 70%"]
    w.cancel(stop)
    w.run(10)
    assert w.texts() == ["<b>BTC</b> Long no stop on 70%", BARE]


def test_an_order_history_too_short_for_the_plan_never_hides_a_missing_stop(w):
    """`learn` fails there (« the entry's order is not in the order history »): the fills alone say the trade."""
    w.trade("B", "1", "100")
    w.orders[A] = []
    w.run(6)
    assert w.texts() == [BARE]


# -- risk above plan -----------------------------------------------------------------------------------------------------

def test_an_add_that_takes_the_risk_over_the_plan_is_said_with_the_stop_that_gives_it_back(w):
    planned(w)
    assert state(w)["BTC"]["planned"] == "5"
    w.trade("B", "1", "102")                                # 2 at 101, stop 95: $12 against $5
    w.price("102")
    w.run(3)
    assert w.texts() == ["<b>BTC</b> Long risk $12, planned $5.00\nMove stop to $98.500, price $102.00"]
    w.run(20)
    assert len(w.sent) == 1


def test_a_short_s_stop_moved_away_is_said(w):
    w.trade("A", "1", "100")
    stop = w.trigger("105", side="B")
    w.run(8)
    w.cancel(stop)
    w.trigger("108", side="B")
    w.run(3)
    assert w.texts() == ["<b>BTC</b> Short risk $8.00, planned $5.00\nMove stop to $105.00, price $100.00"]


@pytest.mark.parametrize("stop, sent", [("92.51", 0), ("92.5", 1)])
def test_it_is_said_from_one_and_a_half_times_the_plan(w, stop, sent):
    w.cancel(planned(w))
    w.trigger(stop)
    w.run(5)
    assert len(w.sent) == sent


def test_it_is_said_again_after_a_return_under_the_plan_or_one_more_planned_loss(w):
    def to(px):
        for oid in list(w.books[A]):
            w.cancel(oid)
        w.trigger(px)
        w.run(4)
        return len(w.sent)
    planned(w)
    assert [to(x) for x in ("92", "88", "87", "95", "92")] == [1, 1, 2, 2, 3]


def test_the_entry_s_rest_is_part_of_the_plan_and_holds_the_message(w):
    w.trade("B", "1", "100")
    w.trigger("95")
    rest = entry(w, "1", "99", orig="2")
    w.run(8)
    assert state(w)["BTC"]["planned"] == "9"                # 5, and 4 for the rest at 99
    for oid in [x for x in w.books[A] if x != rest]:
        w.cancel(oid)
    w.trigger("80")
    w.run(5)
    assert w.sent == []
    del w.books[A][rest]
    w.run(3)
    assert len(w.sent) == 1


def test_no_plan_no_message(w):
    """A stop at the entry when the plan is noted; a trade already open, its stop resting, when the service starts."""
    stop = w.long(target=None)
    w.run(2)
    w.cancel(stop)
    stop = w.trigger("99.95")
    w.run(8)
    assert state(w)["BTC"]["planned"] is None
    w.cancel(stop)
    w.trigger("80")
    w.run(5)
    assert w.sent == []


def test_a_trade_found_open_at_the_start_has_no_plan(w):
    w.long(target=None)
    w.ms += 60 * MIN
    w.start()
    w.run(10)
    assert "planned" not in state(w)["BTC"]


def test_the_price_past_the_planned_stop_is_silent(w):
    w.cancel(planned(w))
    w.trigger("90")
    w.price("94")
    w.run(5)
    assert w.sent == []


def test_1r_touched_the_risk_waits(w):
    planned(w, target="107")
    w.trade("B", "3", "100")
    w.run(0.5)
    w.price("105.5")
    w.run(5)
    assert w.texts() == ["<b>BTC</b> Long +1R\nMove stop to entry $100.00"]


def test_a_trade_closed_takes_its_plan_away_and_the_next_has_its_own(w):
    planned(w)
    root = af.account_root(w.root, A, "mainnet")
    plan = lambda: store.planned_loss(root, "BTC", *w.held[A]["BTC"])        # noqa: E731
    assert plan() == "5"
    w.trade("A", "1", "100")
    w.books[A].clear()
    w.trade("B", "2", "101")                                # open again before the next read: not its plan
    assert plan() is None
    w.run(1.1)
    assert plan() is None and "planned" not in state(w)["BTC"]
    w.trade("A", "2", "101")
    w.run(2.1)
    assert state(w) == {}


def test_a_trade_opened_while_the_alerts_were_off_never_keeps_the_one_before_s_plan(w):
    planned(w)
    _profile(w, on=True, trades=False)
    w.run(1.1)
    w.trade("A", "1", "100")
    w.trade("B", "1", "110")
    w.run(20)
    _profile(w, on=True)
    w.run(1.1)
    assert "planned" not in state(w)["BTC"] and w.sent == []


def test_one_empty_answer_never_has_a_message_sent_again(w):
    w.trade("B", "1", "100")
    w.run(5)
    held = w.held[A].pop("BTC")
    w.run(1)
    w.held[A]["BTC"] = held
    w.run(10)
    assert w.texts() == [BARE]


# -- the send ------------------------------------------------------------------------------------------------------------

def test_a_crash_between_sending_and_sent_never_sends_twice(w):
    def killed():
        raise SystemExit
    w.answer = killed
    w.trade("B", "1", "100")
    with pytest.raises(SystemExit):
        w.run(6)
    assert state(w)["BTC"]["no_stop"]["fate"] == "sending"
    w.answer = lambda: {"message_id": 7}
    w.start()
    w.run(10)
    assert len(w.sent) == 1


def test_a_state_unread_sends_nothing(w):
    p = af.account_root(w.root, A, "mainnet") / "spotting" / store.TRADE_ALERTS
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("[")
    w.trade("B", "1", "100")
    w.run(10)
    assert w.sent == []


def test_two_trades_without_a_stop_are_said_a_minute_apart_each_account_its_own(tmp_path, monkeypatch):
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    w = World(tmp_path, accounts=(A, B))
    w.trade("B", "1", "100")
    w.trade("A", "1", "100", a=B)
    at = []
    w.answer = lambda: at.append(w.ms) or {"message_id": 7}
    w.run(10)
    assert sorted(w.texts()) == [BARE, BARE.replace("Long", "Short")] and at[1] - at[0] >= MIN


def test_the_background_full_for_long_a_missing_stop_is_said_within_ten_minutes(w):
    other = cd.SharedPacer(w.root / "reads", "markets-facts", clock=lambda: w.ms / 1000)
    ask = w.watch.ask

    def full(*a, **k):
        if other.spent_in_last_minute() < 400:
            other.count(400)
        return ask(*a, **k)
    w.watch.ask = full
    w.trade("B", "1", "100")
    w.run(10)
    assert w.texts() == [BARE]


def test_the_background_full_the_orders_of_many_accounts_go_past_it_one_a_minute(tmp_path, monkeypatch):
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    many = ["0x" + f"{n:02x}" * 20 for n in range(1, 6)]
    w = World(tmp_path, accounts=many)
    other = cd.SharedPacer(w.root / "reads", "markets-facts", clock=lambda: w.ms / 1000)
    ask, forced = w.watch.ask, []

    def full(body, wait=True):
        if other.spent_in_last_minute() < 400:
            other.count(400)
        if body["type"] == "frontendOpenOrders" and not wait:
            forced.append((w.ms // MIN, body["user"]))
        return ask(body, wait)
    for a in many:
        w.trade("B", "1", "100", a=a)
        w.trigger("95", a=a)
    w.watch.ask = full
    w.run(20)
    assert {a for _m, a in forced} == set(many) and len({m for m, _a in forced}) == len(forced)


def test_the_background_full_an_account_unread_never_holds_the_others_turn(tmp_path, monkeypatch):
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    w = World(tmp_path, accounts=(A, B))
    w.trade("B", "1", "100")
    w.trade("A", "1", "100", a=B)
    other = cd.SharedPacer(w.root / "reads", "markets-facts", clock=lambda: w.ms / 1000)
    ask = w.watch.ask

    def full(body, wait=True):
        if other.spent_in_last_minute() < 400:
            other.count(400)
        if body.get("user") == A and w.watch.late:
            raise OSError("down")                           # from the moment it is in the queue
        return ask(body, wait)
    w.watch.poll(w.ms)
    w.watch.late = {(A, ""): 0}
    w.watch.ask = full
    w.run(12)
    assert "<b>BTC</b> Short no stop, price $100.00" in w.texts()


def test_a_1r_checked_again_and_again_never_holds_another_account_s_alert(tmp_path, monkeypatch):
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    w = World(tmp_path, accounts=(A, B))
    w.long()
    w.run(2.5)
    w.price("105")
    w.price("99")                                           # back under the entry: checked again each minute
    w.trade("A", "1", "99", a=B)
    w.run(6)
    assert w.texts() == ["<b>BTC</b> Short no stop, price $99.000"]


# -- the switch ----------------------------------------------------------------------------------------------------------

def _profile(w, **spotting):
    p = af.account_root(w.root, A, "mainnet") / "profile.json"
    p.write_text(json.dumps(dict(json.loads(p.read_text()), spotting=spotting)))


@pytest.mark.parametrize("spotting, sent", [({"on": False}, 1), ({"on": True, "trades": False}, 0), ({}, 1)])
def test_trade_alerts_are_on_until_switched_off_whatever_the_watchlist_s(w, spotting, sent):
    _profile(w, **spotting)
    w.trade("B", "1", "100")
    w.run(6)
    assert len(w.sent) == sent


def test_the_switch_is_written_alone_in_the_account_asked(tmp_path, monkeypatch):
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    from tests.test_momentum_profile import _desk
    from tests.test_spotting_every_user import _linked, _profile as profile
    desk = _desk(tmp_path)
    root = desk.service._momentum
    with af.serving(B):
        assert desk.set_alerts({"trades": False})[0] == 409
        profile(root, B, _linked(22, at=T0))
        was = profile(root, B)["spotting"]
        assert desk.set_alerts({"trades": "no"})[0] == desk.set_alerts({"trades": False, "on": False})[0] == 400
        assert desk.set_alerts({"trades": False}) == (200, {"ok": True, "on": False})
    doc = profile(root, B)
    assert doc["spotting"] == {**was, "trades": False} and link.trades(doc) is False and link.trades({}) is True


def test_the_page_has_its_switch_on_by_default_off_and_held_without_a_chat():
    page = lambda **k: npage.card(**{"linked": {}, "on": False, "last": None, "href": None, "now_ms": T0, **k})  # noqa: E731
    row = 'data-k="trades" role="switch" aria-label="Trade alerts" aria-checked="{}"{}>'
    assert row.format("true", "") in page() and row.format("false", "") in page(trades=False)
    assert row.format("false", " disabled") in page(linked=None, href="x")


def test_the_loss_at_several_stops_takes_the_nearest_first():
    base = {"coin": "BTC", "isTrigger": True, "reduceOnly": True, "orderType": "Stop Market", "isPositionTpsl": False}
    book = [dict(base, side="A", triggerPx=px, sz=sz) for px, sz in (("90", "2"), ("95", "1"))]
    for book in itertools.permutations(book):
        got = sw.protection("BTC", D(2), D(100), list(book))
        assert (got["open"], got["loss"], got["one"], got["losing"]) == (0, D(15), False, True)
