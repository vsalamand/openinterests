"""« PLACE ORDER » AND « CLOSE », SIGNED (trading plan, lot L2; beta Mainnet mandate rev. 3 §6.2, §6.3, §6.4, §6.6):
the account's one sequence, each step prepared by the server, signed by the account's agent, relayed and read back —
over Hyperliquid's double (`tests/test_orders_relay.Hyperliquid`), the page's loop played here (`oiWallet.run`).
An immediate entry: the leverage, isolated, read back; the position's stop and Target together (size 0, the Target at
market), read back listed; the `Ioc` entry. Refused, unfilled or unread: what was placed is removed, read back."""
from __future__ import annotations

import re
from decimal import Decimal as D

import pytest

from openinterests.orders import relay as RL
from openinterests.orders import sequences as SQ
from openinterests.orders import state as ST
from tests.test_orders_relay import A, KEY_A, call, enable, fetch, sign, t  # noqa: F401 — the fixture

PLAN = {"long": True, "qty": "1.5", "limit": "10.6", "stop": "10", "target": "12", "leverage": 3, "quote": "q1"}


class Desk:
    """The desk's two answers to the relay: the ticket's figures (`entry_plan`), its checks replayed (`entry_still`)."""

    def __init__(self):
        self.why, self.asked = "", []

    def entry_plan(self, coin, quote):
        return (dict(PLAN), "") if quote == "q1" else (None, "New figures — confirm again.")

    def entry_press(self, coin, quote):
        """At the press, before any step (`Desk.entry_press`): the figures shown judged — here, as they are."""
        self.pressed = getattr(self, "pressed", []) + [(coin, quote)]
        return quote, ""

    def entry_still(self, coin, quote):
        self.asked.append((coin, quote))
        return self.why


@pytest.fixture
def s(t):  # noqa: F811
    t.desk = Desk()
    enable(t)
    t.hl_.sent.clear()
    return t


def step(t, gesture, *, who="A", coin="AVAX", quote="q1", gid="c" * 32, price=None):
    """One turn of the page's loop (`oiWallet.run`): the next step — the one the gesture's last relay answered prepared,
    else prepared now —, its action checked as the signer checks it, relayed."""
    pending = getattr(t, "pending_", {})
    x = pending.pop(gid, None)
    if x is None:
        status, x, _ = call(t, RL.PREPARE_PATH, {"coin": coin, "gesture": gesture, "quote": quote, "gid": gid,
                                                 "price": price}, who=who)
        if status != 200 or x.get("done") or "wait" in x:
            return status, x
    status, got, _h = fetch(t, x["id"])
    if status != 200:
        #: NOT GIVEN TO SIGN (security review 2026-11-18, I1: its checks refused it, or another step is due): the page's
        #: loop asks its next step again (`oiWallet.run`)
        return 200, {}
    assert x["shown"] == SQ.shown(got["action"]) and 0 < got["expiresAfter"] - got["nonce"] <= 30_000
    status, r, _ = call(t, RL.RELAY_PATH, {"id": x["id"], "signature": sign(t, x["id"])}, who=who)
    if status == 200 and r.get("id"):
        t.pending_ = dict(pending, **{gid: r})
    return status, r


def run(t, gesture, **k):
    k.setdefault("gid", __import__("secrets").token_hex(16))
    for _ in range(24):
        status, r = step(t, gesture, **k)
        if status != 200 or r.get("done"):
            return status, r
        if "wait" in r:
            t.clock_.t += max(r["wait"], 1) / 1000
    raise AssertionError("no end")


def kinds(t):
    return [p["action"]["type"] + ("/" + p["action"].get("grouping", "") if "grouping" in p["action"] else "")
            for p in t.hl_.sent]


def own(t):
    return ST.State(t.root, A, "testnet")


def test_place_order_is_the_leverage_then_the_position_s_stop_and_target_then_the_ioc_entry(s):
    assert run(s, "enter") == (200, {"done": True, "say": None})
    lev, prot, entry = [p["action"] for p in s.hl_.sent]
    assert lev == {"type": "updateLeverage", "asset": 1, "isCross": False, "leverage": 3}
    assert prot["grouping"] == "positionTpsl" and [
        (w["b"], w["p"], w["s"], w["r"], w["t"]) for w in prot["orders"]] == [
        (False, "10", "0", True, {"trigger": {"isMarket": True, "triggerPx": "10", "tpsl": "sl"}}),
        (False, "12", "0", True, {"trigger": {"isMarket": True, "triggerPx": "12", "tpsl": "tp"}})]
    (o,) = entry["orders"]
    assert {k: o[k] for k in "abpsrt"} == {"a": 1, "b": True, "p": "10.6", "s": "1.5", "r": False,
                                          "t": {"limit": {"tif": "Ioc"}}} and re.fullmatch(r"0x[0-9a-f]{32}", o["c"])
    nonces = [p["nonce"] for p in s.hl_.sent]
    assert nonces == sorted(set(nonces)) and all(p["expiresAfter"] - p["nonce"] <= 30_000 for p in s.hl_.sent)
    assert s.hl_.position == D("1.5") and len(s.hl_.resting) == 2 and s.hl_.leverage["type"] == "isolated"
    assert own(s).sequence() is None and own(s).opened("AVAX")["stop"] == "10"
    assert s.desk.asked == [("AVAX", "q1")]                     # replayed at its relay (lever A: never at its fetch)
    #: ITS RECORD NAMES ITS ENTRY'S CLOID, what names its first fill (scene S-A, 2026-11-19: a Market's record kept none —
    #: only its journal line did —, and an open position's « Fees · Funding » stayed « unknown », its fills unmatched)
    assert own(s).opened("AVAX")["cloid"] == o["c"]


def test_a_partial_fill_is_a_position_its_protections_whole(s):
    s.hl_.fill = D("0.4")
    assert run(s, "enter") == (200, {"done": True, "say": None})
    assert s.hl_.position == D("0.4") and len(s.hl_.resting) == 2


@pytest.mark.parametrize("case", ("target refused", "entry not filled", "entry refused at the relay", "leverage refused"))
def test_what_an_entry_refused_placed_is_removed_and_read_back(s, case):
    if case == "target refused":
        s.hl_.refuse_tpsl = {"tp"}
    elif case == "entry not filled":
        s.hl_.fill = D(0)
    elif case == "leverage refused":
        s.hl_.refuse_types = {"updateLeverage"}
    else:
        s.desk.why = "The ask $11 is above the confirmed limit $10.6"
    status, out = run(s, "enter")
    #: ITS STOP AND TARGET REMOVED IN ONE CANCEL (framing 66, revision 3), read back gone
    expected = {"target refused": (["updateLeverage", "order/positionTpsl", "cancel"], "Stop not placed"),
                "entry not filled": (["updateLeverage", "order/positionTpsl", "order/na", "cancel"], "Not filled"),
                "entry refused at the relay": (["updateLeverage", "order/positionTpsl", "cancel"], s.desk.why),
                "leverage refused": (["updateLeverage"], "Not placed")}[case]
    assert (kinds(s), out["say"], status) == (*expected, 200)
    assert s.hl_.resting == {} and s.hl_.position == 0 and own(s).sequence() is None and own(s).opened("AVAX") is None


@pytest.mark.parametrize("case", ("the stop gone", "the leverage changed"))
def test_an_entry_never_leaves_once_its_protections_or_its_leverage_changed_since_their_read_back(s, case):
    """Codex adversarial review of 4a3b40a6: a protection removed elsewhere after its read-back, or the leverage changed."""
    step(s, "enter"), step(s, "enter")
    if case == "the stop gone":
        s.hl_.resting = {k: v for k, v in s.hl_.resting.items() if v["tpsl"] != "sl"}
    else:
        s.hl_.leverage = {"type": "cross", "value": 3}
    assert run(s, "enter") == (200, {"done": True, "say": "Not placed"})
    assert "order/na" not in kinds(s) and s.hl_.position == 0 and s.hl_.resting == {}


@pytest.mark.parametrize("gesture", ("enter", "close"))
def test_a_gesture_asked_again_after_its_end_was_lost_is_told_its_end_never_begun_again(s, gesture):
    """Codex adversarial review of ff427170: the page's loop asks again after an answer lost — « Not filled » or « Not
    closed » was its end: said again, nothing sent."""
    if gesture == "close":
        run(s, "enter")
        s.hl_.fill = D(0)
    else:
        s.hl_.fill = D(0)
    assert run(s, gesture, gid="d" * 32)[1]["say"] == ("Not closed" if gesture == "close" else "Not filled")
    sent = len(s.hl_.sent)
    assert step(s, gesture, gid="d" * 32) == (200, {"done": True, "say": "Not closed" if gesture == "close" else "Not filled"})
    assert len(s.hl_.sent) == sent and own(s).sequence() is None
    assert call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": gesture, "quote": "q1"})[0] == 400   # no gesture id


def test_a_sequence_is_written_only_over_exactly_what_was_read():
    """Codex adversarial review of 4a3b40a6: a prepare read before a relay marked its step sent never writes over it."""
    import tempfile
    own_ = ST.State(tempfile.mkdtemp(), A, "testnet")
    first = SQ.entry(dict(PLAN, coin="AVAX"), 0)
    assert own_.begin(first) and not own_.begin(SQ.entry(dict(PLAN, coin="BTC"), 0))
    read_by_prepare = own_.sequence()
    assert own_.put(dict(read_by_prepare, sent=True), was=read_by_prepare)              # the relay's claim
    assert not own_.put(dict(read_by_prepare, prep="x"), was=read_by_prepare)           # the stale prepare's
    assert own_.sequence()["sent"] is True


def test_an_unread_answer_holds_the_account_until_hyperliquid_is_read_past_its_expiry_even_after_a_restart(s):
    step(s, "enter")                                        # the leverage
    s.hl_.lose = {"order"}                                  # the protections placed, their answer lost
    status, r = step(s, "enter")
    assert status == 200 and r["next"] and 0 < r["wait"] <= 26_000
    assert step(s, "enter", coin="BTC")[1]["wait"] > 0      # nothing else, on any market, meanwhile
    restarted = RL.Trading(s.root, net="testnet", signer=s.signer, hl=s.hl_, clock=s.clock_, desk=s.desk)
    restarted._recover_l1 = s._recover_l1
    restarted.store, restarted.cookies, restarted.clock_, restarted.hl_ = s.store, s.cookies, s.clock_, s.hl_
    restarted.l1_signed = s.l1_signed
    assert step(restarted, "enter")[1]["wait"] > 0
    s.hl_.lose = set()
    restarted.clock_.t += 27
    assert run(restarted, "enter") == (200, {"done": True, "say": "Not placed"})   # listed: removed, never sent on
    assert kinds(s) == ["updateLeverage", "order/positionTpsl", "cancel"] and s.hl_.resting == {}
    assert [len(p["action"]["cancels"]) for p in s.hl_.sent[2:]] == [2]       # its stop and Target together


def test_an_entry_whose_answer_is_lost_but_filled_is_a_position(s):
    step(s, "enter"), step(s, "enter")
    s.hl_.lose = {"order"}
    assert step(s, "enter")[1]["wait"] > 0
    s.hl_.lose = set()
    s.clock_.t += 27
    assert run(s, "enter") == (200, {"done": True, "say": None}) and s.hl_.position == D("1.5")


@pytest.mark.parametrize("case", ("a position", "an order", "above the scene's bound", "new figures"))
def test_an_entry_is_refused_before_anything_is_sent(s, case):
    s.hl_.position, s.hl_.entry = (D(1), D("10.5")) if case == "a position" else (D(0), D(0))
    if case == "an order":
        s.hl_.resting = {7: {"c": None, "tpsl": "sl", "px": "9", "b": False}}
    s.cap_usd = 15 if case == "above the scene's bound" else None
    status, out = run(s, "enter", quote="q2" if case == "new figures" else "q1")
    assert status == 409 and s.hl_.sent == [] and own(s).sequence() is None
    assert out["say"].startswith({"a position": "one trade per market", "an order": "one trade per market",
                                  "above the scene's bound": "Above $15", "new figures": "New figures"}[case])


def test_two_tabs_never_make_two_sequences_and_a_step_is_relayed_once(s):
    _s, first = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": "a" * 32})[:2]
    assert call(s, RL.PREPARE_PATH, {"coin": "BTC", "gesture": "enter", "quote": "q1", "gid": "a" * 32}, who="A2")[:2] == (
        409, {"say": "One order at a time"})
    _s, second = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": "a" * 32}, who="A2")[:2]
    assert fetch(s, first["id"])[0] == 404                   # superseded: never given to sign (I1)
    sig = sign(s, second["id"])
    assert call(s, RL.RELAY_PATH, {"id": second["id"], "signature": sig}, who="A2")[0] == 200
    assert call(s, RL.RELAY_PATH, {"id": second["id"], "signature": sig}, who="A2")[0] == 409         # once
    assert kinds(s) == ["updateLeverage"]


def test_close_sells_what_is_held_reduce_only_on_a_fresh_read_until_flat(s):
    run(s, "enter")
    s.hl_.sent.clear()
    s.hl_.fill = D("1")                                     # one unit at a time
    assert run(s, "close") == (200, {"done": True, "say": "Closed"})
    sizes = [(p["action"]["orders"][0]["s"], p["action"]["orders"][0]["r"], p["action"]["orders"][0]["b"],
              p["action"]["orders"][0]["p"], p["action"]["orders"][0]["t"]) for p in s.hl_.sent]
    assert sizes == [("1.5", True, False, "10.395", {"limit": {"tif": "Ioc"}}),          # the mid less 1 %, rounded inside
                     ("0.5", True, False, "10.395", {"limit": {"tif": "Ioc"}})]
    assert s.hl_.position == 0 and s.hl_.resting == {} and own(s).opened("AVAX") is None and own(s).sequence() is None


def test_a_close_stops_after_three_tries_and_never_says_closed(s):
    run(s, "enter")
    s.hl_.fill = D(0)
    assert run(s, "close") == (200, {"done": True, "say": "Not closed"}) and len(s.hl_.sent) == 3 + 3


def test_close_is_offered_over_an_entry_under_way_and_removes_what_it_placed(s):
    step(s, "enter"), step(s, "enter")                      # the leverage, the protections: no position yet
    assert run(s, "close") == (200, {"done": True, "say": "Closed"})
    assert kinds(s)[2:] == ["cancel", "cancel"] and s.hl_.resting == {} and s.hl_.position == 0


def test_an_entry_interrupted_after_its_protections_has_them_removed_before_any_other_gesture(s):
    step(s, "enter"), step(s, "enter")
    assert s.sending(A, "AVAX")["resume"] is False                # under way: its button carries the wait
    s.clock_.t += 60                                        # the browser gone: no step asked within its life
    assert s.sending(A, "AVAX")["resume"] is True             # said, « Continue » removes them (UX-B1, 11)
    assert run(s, "enter", coin="BTC") == (200, {"done": True, "say": "Not placed"})
    assert kinds(s)[2:] == ["cancel"] and s.hl_.resting == {} and own(s).sequence() is None
    assert len(s.hl_.sent[2]["action"]["cancels"]) == 2                       # its stop and Target together


def test_an_account_s_sequence_is_its_own(s):
    step(s, "enter")
    assert own(s).sequence() is not None and ST.State(s.root, "0x" + "b7" * 20, "testnet").sequence() is None
    enable(s, who="B", by="0x" + "b7" * 20, agent="0x" + "e5" * 20, n=21)
    assert call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": "a" * 32}, who="B")[0] == 200


def test_another_gesture_ending_meanwhile_never_lets_a_gesture_begin_again(s):
    """Codex adversarial review of 112eec14: A ends (« Not filled »), its answer lost; B ends; A asked again — told."""
    s.hl_.fill = D(0)
    run(s, "enter", gid="a1" * 16)
    run(s, "enter", gid="b2" * 16)
    sent = len(s.hl_.sent)
    assert step(s, "enter", gid="a1" * 16) == (200, {"done": True, "say": "Not filled"}) and len(s.hl_.sent) == sent


def test_the_gestures_ended_kept_are_the_latest_through_the_file_whatever_their_ids_order(tmp_path):
    """Security review of a25ba258: the file is written with sorted keys — the latest gestures' ends are kept by their
    order of ending, never by their ids' alphabetical order."""
    own_ = ST.State(tmp_path, A, "testnet")
    gids = [f"{n:02x}" * 16 for n in range(ST.ENDED + 4, 0, -1)]            # ended in reverse alphabetical order
    for g in gids:
        seq = dict(SQ.entry(dict(PLAN, coin="AVAX"), 0), gid=g)
        assert own_.begin(seq) and own_.put(None, was=seq, say="Not filled")
    fresh = ST.State(tmp_path, A, "testnet")
    assert all(fresh.ended(g) == (True, "Not filled") for g in gids[-ST.ENDED:])
    assert not any(fresh.ended(g)[0] for g in gids[:-ST.ENDED])


def test_a_foreign_order_appearing_during_an_entry_refuses_it_and_is_never_touched(s):
    step(s, "enter"), step(s, "enter")
    s.hl_.resting[7] = {"c": None, "tpsl": "sl", "px": "9", "b": False}       # placed elsewhere meanwhile
    assert run(s, "enter")[1]["say"].startswith("one trade per market")
    assert list(s.hl_.resting) == [7] and "order/na" not in kinds(s)


def test_an_answer_with_one_order_unread_is_waited_for_never_taken_as_known(s):
    step(s, "enter")
    exchange = s.hl_.exchange
    s.hl_.exchange = lambda p: (exchange(p), {"status": "ok", "response": {"type": "order", "data": {
        "statuses": ["waitingForTrigger", {"what": 1}]}}})[1]
    assert step(s, "enter")[1]["wait"] > 0 and own(s).sequence()["sent"] is True


def test_each_order_of_a_send_is_read_alone_and_an_envelope_unread_is_nothing_known():
    from openinterests.execution.hl_transport import CANCEL, read_order_answers
    ok = lambda *st: {"status": "ok", "response": {"type": "order", "data": {"statuses": list(st)}}}     # noqa: E731
    got = read_order_answers(ok("waitingForTrigger", {"error": "Invalid TP/SL price. asset=1"}), 2)
    assert [o["outcome"] for o in got] == ["accepted", "rejected"]
    assert read_order_answers(ok({"filled": {"totalSz": "0.4", "avgPx": "10", "oid": 7}}), 1)[0]["filled_qty"] == 0.4
    assert read_order_answers(ok({"error": "x", "oid": 9}), 1)[0]["outcome"] == "unknown"   # a refusal naming an order
    assert read_order_answers(ok("waitingForTrigger"), 1, verb=CANCEL)[0]["outcome"] == "unknown"
    for unread in (ok("waitingForTrigger"), {"status": "err", "response": "Action already expired"}, None, ok()):
        assert read_order_answers(unread, 2) is None


@pytest.mark.parametrize("unified", (True, False))
def test_the_free_margin_is_read_as_the_account_s_mode_states_it(s, unified):
    s.hl_.mode, s.hl_.withdrawable, s.hl_.spot = ("unifiedAccount", "0.0", "29.501094") if unified else ("default", "12.5", "0")
    assert s.free(A) == D("29.501094" if unified else "12.5")
    s.clock_.t += RL.MODE_MS / 1000 + 1                    # its mode kept a minute (`MODE_MS`), then read again
    s.hl_.mode = "portfolioMargin"
    with pytest.raises(ValueError):
        s.free(A)


@pytest.mark.parametrize("mode", ["dexAbstraction", "unknownMode", None, "", 0])
def test_a_mode_not_served_is_refused_never_read_as_standard(s, mode):
    """Beta Mainnet mandate §8: « DEX abstraction », discontinued, and any answer that is no mode served, refused as
    portfolio margin is (the switch preflight's `check_mode`, PR #1426) — its perps `withdrawable` never taken."""
    s.hl_.mode, s.hl_.withdrawable = mode, "12.5"
    with pytest.raises(ValueError):
        s.free(A)
