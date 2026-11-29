"""THE LIMIT, « CANCEL », « SET STOP » AND THE PAUSE OF NEW ENTRIES, SIGNED (trading plan, lot L3; beta Mainnet mandate
rev. 3 §6.2, §6.3, §6.4, §6.6) — over Hyperliquid's double (`tests/test_orders_relay.Hyperliquid`: a `Gtc` limit rests,
its attached Target beside it), the page's loop played (`tests/test_orders_sequences.run`). A limit: the leverage; the
position's stop ALONE; the `Gtc` limit with its only Target attached. « Cancel »: its rest, then flat its stop, or in part
the position's Target, then the attached one. « Close » over a rest cancels it first. No entry while a position has no
stop, at the press and at the relay; « Close » and « Set stop » pass."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.orders import relay as RL
from tests.test_orders_relay import A, call, t  # noqa: F401 — the fixture
from tests.test_orders_sequences import PLAN, Desk, kinds, own, run, step

LIMIT = dict(PLAN, limit="10.2", gtc=True)


class LimitDesk(Desk):
    def entry_plan(self, coin, quote):
        return (dict(LIMIT), "") if quote == "q1" else (None, "New figures — confirm again.")


@pytest.fixture
def s(t):  # noqa: F811
    from tests.test_orders_relay import enable
    t.desk = LimitDesk()
    enable(t)
    t.hl_.sent.clear()
    return t


def placed(s):
    assert run(s, "enter") == (200, {"done": True, "say": None})
    s.hl_.sent.clear()


def _kinds_cancelled(s):
    return [(p["action"]["cancels"][0]["o"]) for p in s.hl_.sent if p["action"]["type"] == "cancel"]


def test_a_limit_is_the_leverage_then_the_position_s_stop_alone_then_the_gtc_limit_with_its_target_attached(s):
    from openinterests.execution.hl_transport import read_order_answers
    assert run(s, "enter") == (200, {"done": True, "say": None})
    assert kinds(s) == ["updateLeverage", "order/positionTpsl", "order/normalTpsl"]
    (stop,), (limit, target) = [p["action"]["orders"] for p in s.hl_.sent[1:]]
    assert (stop["s"], stop["r"], stop["t"]) == ("0", True, {"trigger": {"isMarket": True, "triggerPx": "10", "tpsl": "sl"}})
    assert {k: limit[k] for k in "bpsrt"} == {"b": True, "p": "10.2", "s": "1.5", "r": False, "t": {"limit": {"tif": "Gtc"}}}
    assert {k: target[k] for k in "bpsrt"} == {"b": False, "p": "12", "s": "1.5", "r": True,
                                               "t": {"trigger": {"isMarket": True, "triggerPx": "12", "tpsl": "tp"}}}
    assert s.hl_.position == 0 and len(s.hl_.resting) == 3 and own(s).sequence() is None
    rec = own(s).opened("AVAX")
    assert rec["gtc"] and rec["cloids"]["entry"] == limit["c"] and (rec["qty"], rec["limit"]) == ("1.5", "10.2")
    ok = {"status": "ok", "response": {"type": "order", "data": {"statuses": ["waitingForFill"]}}}
    assert read_order_answers(ok, 1)[0]["outcome"] == "accepted"          # the attached Target's answer (gate, S2)


def test_cancel_with_nothing_filled_removes_the_limit_then_its_stop_read_back(s):
    placed(s)
    assert run(s, "cancel") == (200, {"done": True, "say": "Cancelled"})
    assert kinds(s) == ["cancel", "cancel"] and s.hl_.resting == {} and s.hl_.position == 0
    assert own(s).opened("AVAX") is None and own(s).sequence() is None
    assert run(s, "cancel") == (409, {"say": "Nothing to cancel"})


def test_cancel_filled_in_part_keeps_the_stop_places_the_position_s_target_then_removes_the_attached_one(s):
    placed(s)
    s.hl_.fill_rest(D("0.5"))
    attached = next(k for k, v in s.hl_.resting.items() if v.get("tpsl") == "tp")
    assert run(s, "cancel") == (200, {"done": True, "say": "Cancelled"})
    #: THE ATTACHED TARGET GONE WITH ITS PARENT (H1, signed trials of 2026-11-16: a parent filled in part too) — nothing
    #: left to remove after the position's Target
    assert kinds(s) == ["cancel", "order/positionTpsl"] and attached not in s.hl_.resting
    (tp,) = s.hl_.sent[1]["action"]["orders"]
    assert (tp["s"], tp["t"]["trigger"]["tpsl"], tp["t"]["trigger"]["triggerPx"]) == ("0", "tp", "12")
    assert sorted((v["tpsl"], v["pos"]) for v in s.hl_.resting.values()) == [("sl", True), ("tp", True)]
    assert s.hl_.position == D("0.5") and own(s).opened("AVAX")["stop"] == "10"


def test_close_over_a_limit_filled_in_part_cancels_its_rest_first_then_closes_flat(s):
    placed(s)
    s.hl_.fill_rest(D("0.5"))
    rest = next(k for k, v in s.hl_.resting.items() if "orig" in v)
    assert run(s, "close") == (200, {"done": True, "say": "Closed"})
    assert kinds(s)[:2] == ["cancel", "order/na"] and _kinds_cancelled(s)[0] == rest
    assert s.hl_.resting == {} and s.hl_.position == 0 and own(s).opened("AVAX") is None


@pytest.mark.parametrize("after", ("leverage", "stop", "limit"))
def test_a_limit_interrupted_after_each_step_leaves_the_right_state(s, after):
    for _ in range(("leverage", "stop", "limit").index(after) + 1):
        step(s, "enter")
    s.clock_.t += 60                                        # the browser gone
    if after == "limit":                                    # placed: the order on the book, nothing to resume
        assert s.sending(A, "AVAX") is None and own(s).opened("AVAX")["gtc"] and len(s.hl_.resting) == 3
        return
    assert (s.sending(A, "AVAX") or {}).get("resume", False) is (after == "stop")   # « Cancel not finished » (11)
    out = run(s, "enter", coin="BTC", quote="q2")           # the next gesture removes the stop first, whatever it is
    assert s.hl_.resting == {} and "order/normalTpsl" not in kinds(s) and own(s).sequence() is None
    assert out[1]["say"] == ("Not placed" if after == "stop" else "New figures — confirm again.")


def test_a_limit_refused_by_hyperliquid_has_its_stop_removed(s):
    exchange = s.hl_.exchange
    s.hl_.exchange = lambda p: exchange(p) if p["action"].get("grouping") != "normalTpsl" else (
        s.hl_.sent.append(p), {"status": "ok", "response": {"type": "order", "data": {"statuses": [
            {"error": "Order has invalid price."}, {"error": "Order has invalid price."}]}}})[1]
    assert run(s, "enter") == (200, {"done": True, "say": "Not placed"})
    assert kinds(s)[-1] == "cancel" and s.hl_.resting == {} and own(s).opened("AVAX") is None


def test_a_limit_whose_answer_is_lost_is_placed_once_listed_past_its_expiry(s):
    step(s, "enter"), step(s, "enter")
    s.hl_.lose, s.hl_.statuses = {"order"}, False         # lost before Hyperliquid states it (`relay._landed`)
    assert step(s, "enter")[1]["wait"] > 0
    assert s.sending(A, "AVAX")["resume"] is False          # its button waits, within the step's life
    s.hl_.lose, s.clock_.t = set(), s.clock_.t + 27
    assert s.sending(A, "AVAX")["resume"] is True           # past it, « Continue » — never a wait for ever
    assert run(s, "enter") == (200, {"done": True, "say": None}) and len(s.hl_.resting) == 3


def _unprotected(s):
    """A position held on AVAX with no stop resting (its stop removed elsewhere)."""
    s.hl_.position, s.hl_.entry = D("2"), D("10.5")


@pytest.mark.usefixtures("r7")                 # R7's pause, pinned (tests/conftest.py)
@pytest.mark.parametrize("who", ("A", "A2", "restarted"))
def test_no_entry_while_a_position_has_no_stop_from_any_browser_after_a_restart(s, who):
    _unprotected(s)
    t2 = s
    if who == "restarted":
        t2 = RL.Trading(s.root, net="testnet", signer=s.signer, hl=s.hl_, clock=s.clock_, desk=s.desk)
        t2._recover_l1, t2.store, t2.cookies, t2.clock_, t2.hl_, t2.l1_signed = (
            s._recover_l1, s.store, s.cookies, s.clock_, s.hl_, s.l1_signed)
    assert run(t2, "enter", coin="BTC", who="A2" if who == "A2" else "A") == (409, {"say": RL.PAUSED})
    assert s.hl_.sent == [] and s.paused(A) == RL.PAUSED


def test_the_pause_is_checked_again_at_the_relay_of_the_entry(s):
    step(s, "enter"), step(s, "enter")                      # the leverage, the stop
    s.paused = lambda account: RL.PAUSED                    # a position elsewhere lost its stop meanwhile
    assert run(s, "enter") == (200, {"done": True, "say": RL.PAUSED})
    assert "order/normalTpsl" not in kinds(s) and s.hl_.resting == {}


@pytest.mark.usefixtures("r7")                 # R7's pause, pinned (tests/conftest.py)
def test_set_stop_and_close_pass_while_new_entries_are_paused(s):
    _unprotected(s)
    assert run(s, "stop", price="11")[1]["say"] == "The stop is past the price"          # above the mid of a long
    assert run(s, "stop", price="9,5") == (200, {"done": True, "say": "Stop set"})       # a comma read (typed.py)
    (sl,) = s.hl_.sent[-1]["action"]["orders"]
    assert (s.hl_.sent[-1]["action"]["grouping"], sl["s"], sl["t"]["trigger"]["triggerPx"]) == ("positionTpsl", "0", "9.5")
    assert s.paused(A) == "" and run(s, "stop", price="9")[1]["say"] == "A stop is resting"
    s.hl_.resting = {}
    assert s.paused(A) == RL.PAUSED and run(s, "close") == (200, {"done": True, "say": "Closed"})
    assert call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "withdraw", "gid": "a" * 32})[0] == 400


def test_a_limit_filled_whole_at_once_its_answer_lost_keeps_its_stop(s):
    """Unread, past its expiry, flat of its listing but filled: a position — its stop never removed."""
    step(s, "enter"), step(s, "enter")
    s.hl_.fill_gtc, s.hl_.lose = D("1.5"), {"order"}
    assert step(s, "enter")[1]["wait"] > 0
    s.hl_.lose, s.clock_.t = set(), s.clock_.t + 27
    assert run(s, "enter") == (200, {"done": True, "say": None})
    assert s.hl_.position == D("1.5") and [v["tpsl"] for v in s.hl_.resting.values() if v.get("pos")] == ["sl"]


def test_a_limit_accepted_but_not_listed_yet_keeps_its_stop(s):
    """Hyperliquid's answer « resting » trusted over a listing behind it: a limit is never left without its stop."""
    step(s, "enter"), step(s, "enter")
    info = s.hl_.info
    s.hl_.info = lambda b: [o for o in info(b) if o.get("orderType") != "Limit"] if b["type"] == "frontendOpenOrders" \
        else info(b)
    assert run(s, "enter") == (200, {"done": True, "say": None}) and "cancel" not in kinds(s)


def test_a_cancel_refused_three_times_says_so_and_leaves_the_stop(s):
    placed(s)
    exchange = s.hl_.exchange
    s.hl_.exchange = lambda p: exchange(p) if p["action"]["type"] != "cancel" else (s.hl_.sent.append(p), {
        "status": "ok", "response": {"type": "cancel", "data": {"statuses": [{"error": "Busy."}]}}})[1]
    assert run(s, "cancel") == (200, {"done": True, "say": "Not cancelled"})
    assert kinds(s) == ["cancel"] * 3 and len(s.hl_.resting) == 3


def test_nothing_to_cancel_once_the_limit_filled_whole(s):
    placed(s)
    s.hl_.fill_rest(D("1.5"))
    assert run(s, "cancel") == (409, {"say": "Nothing to cancel"}) and s.hl_.sent == []


def test_a_cancel_in_part_interrupted_is_over_never_undone(s):
    """The browser gone after the rest's cancel: the next gesture never removes the stop (its attached Target went with
    its parent, H1)."""
    placed(s)
    s.hl_.fill_rest(D("0.5"))
    step(s, "cancel")                                       # the rest cancelled; the position's Target not placed yet
    s.clock_.t += 60
    assert run(s, "enter", quote="q2")[0] == 409
    assert sorted(v["tpsl"] for v in s.hl_.resting.values()) == ["sl"] and kinds(s) == ["cancel"]


def test_close_pressed_during_a_cancel_cancels_the_rest_first(s):
    placed(s)
    s.hl_.fill_rest(D("0.5"))
    assert call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "cancel", "gid": "e" * 32})[0] == 200
    assert run(s, "close") == (200, {"done": True, "say": "Closed"})
    assert kinds(s)[:2] == ["cancel", "order/na"] and s.hl_.resting == {} and s.hl_.position == 0


def test_an_immediate_entry_never_leaves_once_its_target_is_gone(s):
    s.desk = Desk()
    step(s, "enter"), step(s, "enter")
    s.hl_.resting = {k: v for k, v in s.hl_.resting.items() if v["tpsl"] != "tp"}
    assert run(s, "enter") == (200, {"done": True, "say": "Not placed"}) and "order/na" not in kinds(s)


@pytest.mark.usefixtures("r7")                 # R7's pause, pinned (tests/conftest.py)
def test_a_target_alone_is_no_stop_and_a_stop_refused_is_said(s):
    _unprotected(s)
    s.hl_.resting = {9: {"c": None, "tpsl": "tp", "px": "12", "b": False, "pos": True}}
    assert s.paused(A) == RL.PAUSED
    s.hl_.refuse_tpsl = {"sl"}
    assert run(s, "stop", price="9") == (200, {"done": True, "say": "Stop not placed"})


def test_close_never_says_closed_while_a_rest_refilled_after_its_cancel_was_refused(s):
    """Codex adversarial review of 29dc247d: the rest's cancel refused, the close sells what is held, then the rest fills
    — the removal finds a position again: closed again, « Closed » flat only."""
    placed(s)
    s.hl_.fill_rest(D("0.5"))
    exchange, refused = s.hl_.exchange, []

    def ex(p):
        """The rest's cancel refused twice: before the close, then once flat — when the rest fills whole."""
        rest = next((k for k, v in s.hl_.resting.items() if "orig" in v), None)
        if p["action"]["type"] == "cancel" and p["action"]["cancels"][0]["o"] == rest and len(refused) < 2:
            refused.append(p)
            s.hl_.sent.append(p)
            if len(refused) == 2:
                s.hl_.fill_rest(D("1"))
            return {"status": "ok", "response": {"type": "cancel", "data": {"statuses": [{"error": "Busy."}]}}}
        return exchange(p)
    s.hl_.exchange = ex
    assert run(s, "close") == (200, {"done": True, "say": "Closed"})
    assert s.hl_.position == 0 and s.hl_.resting == {} and kinds(s).count("order/na") == 2


def test_a_sequence_written_before_this_lot_is_recovered(s):
    """Codex adversarial review of 29dc247d: an entry kept across the upgrade names no guard — read as the immediate
    entry's two protections, never a blocked account."""
    s.desk = Desk()
    step(s, "enter"), step(s, "enter")
    seq = own(s).sequence()
    old = {k: v for k, v in seq.items() if k != "guard"}
    assert own(s).put(old, was=seq)
    assert run(s, "enter") == (200, {"done": True, "say": None}) and s.hl_.position == D("1.5")


@pytest.mark.parametrize("when", ("before its Target", "while its Target is placed"))
def test_a_cancel_in_part_whose_stop_executes_meanwhile_leaves_nothing_resting(s, when):
    """Codex adversarial review of 49148025: flat between the rest's cancel and the position's Target — never a Target
    placed then left resting flat; every order of the limit removed, « Cancelled »."""
    placed(s)
    s.hl_.fill_rest(D("0.5"))
    step(s, "cancel", gid="f" * 32)                         # the rest cancelled
    if when == "before its Target":
        s.hl_._fill(-s.hl_.position)                        # the stop sold what was held
    else:
        exchange = s.hl_.exchange
        s.hl_.exchange = lambda p: (s.hl_._fill(-s.hl_.position) if p["action"].get("grouping") == "positionTpsl"
                                    else None, exchange(p))[1]
    assert run(s, "cancel", gid="f" * 32) == (200, {"done": True, "say": "Cancelled"})
    assert s.hl_.resting == {} and own(s).opened("AVAX") is None
    assert ("order/positionTpsl" in kinds(s)) is (when != "before its Target")     # flat first: no Target sent at all


def test_set_stop_on_a_position_closed_meanwhile_leaves_no_stop_resting(s):
    _unprotected(s)
    exchange = s.hl_.exchange
    s.hl_.exchange = lambda p: (s.hl_._fill(-s.hl_.position), exchange(p))[1]   # closed elsewhere as it is sent
    assert run(s, "stop", price="9") == (200, {"done": True, "say": "Nothing to protect"})
    assert s.hl_.resting == {}


def test_a_limit_s_record_is_written_with_the_end_of_its_sequence_in_one_write(s, monkeypatch):
    """Codex adversarial review of 49148025: never a sequence released before its limit's record exists — one write."""
    from openinterests.orders import state as ST
    monkeypatch.setattr(ST.State, "set_opened", lambda *a: (_ for _ in ()).throw(AssertionError("a second write")))
    assert run(s, "enter") == (200, {"done": True, "say": None}) and own(s).opened("AVAX")["gtc"]
    assert run(s, "cancel") == (200, {"done": True, "say": "Cancelled"}) and own(s).opened("AVAX") is None


@pytest.mark.usefixtures("r7")                 # R7's pause, pinned (tests/conftest.py)
def test_a_stop_attached_to_a_limit_filled_in_part_elsewhere_protects_nothing(s):
    """Codex adversarial review of 97d7a6fd: placed outside our pages, a limit filled in part and its attached stop —
    waiting for the full fill (mandate §6.2) — pause new entries, and « Set stop » places the position's own."""
    s.hl_.position, s.hl_.entry = D("0.5"), D("10.2")
    s.hl_.resting = {7: {"c": None, "px": "10.2", "b": True, "sz": "1.5", "orig": "2"},
                     8: {"c": None, "tpsl": "sl", "px": "9", "b": False, "pos": False, "sz": "2", "parent": 7}}
    assert s.paused(A) == RL.PAUSED
    assert run(s, "stop", price="9") == (200, {"done": True, "say": "Stop set"}) and s.paused(A) == ""
    s.hl_.resting = {8: s.hl_.resting[8]}                   # no entry resting: an ordinary stop protects
    assert s.paused(A) == ""


def test_a_limit_undone_when_its_position_is_not_proven_its_own_never_leaves_its_rest_without_a_stop(s):
    """THE FRAMING'S ROW (« Entrée limite défaite quand la position ne se prouve pas la sienne », contract R7): a limit
    accepted and filled in part at once — that fill not named by its order, the position not proven the limit's own
    (`relay._continuous`) —: undone, never left with its rest on the book; the rest cancelled with its attached
    Target, what filled keeping the stop that covers it (`sequences.covers`); « Not placed »."""
    exchange = s.hl_.exchange

    def filling(payload):
        got = exchange(payload)
        if payload["action"].get("grouping") == "normalTpsl":
            s.hl_.fill_rest(D("0.5"))                           # recorded without its order's cloid
        return got
    s.hl_.exchange = filling
    assert run(s, "enter") == (200, {"done": True, "say": "Not placed"})
    assert not [v for v in s.hl_.resting.values() if "orig" in v]           # no rest on the book
    assert s.hl_.position == D("0.5") and [(v["tpsl"], v["pos"]) for v in s.hl_.resting.values()] == [("sl", True)]
    assert own(s).opened("AVAX") is None and own(s).sequence() is None
