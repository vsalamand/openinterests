"""AN EXIT ACTS ONLY ON WHAT ITS PRESS CONFIRMED (Vincent's objection to #1445, O2: within the 5 s an exit's step went
unread, a position closed and opened again elsewhere, a stop moved or cancelled elsewhere, was acted on as if it were the
one confirmed). Every checkpoint — the press, the signer's fetch, the relay — reads what its decision uses, never fewer:
« Close » its position (side and size), « Move stop » its position and its stop by its id (trigger and size). Changed
between two of them: nothing sent, the gesture ended, said in the ticket's shape (« New price - confirm again »).

Over Hyperliquid's double (`tests/test_orders_relay.Hyperliquid`); the page's loop played step by step."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.orders import relay as RL
from openinterests.orders import sequences as SQ
from tests.test_orders_manage import held, play, resting, s  # noqa: F401 — the fixture
from tests.test_orders_relay import call, fetch, sign, t, unsettled  # noqa: F401 — the fixture

GID = "f" * 32
CLOSE = {"coin": "AVAX", "gesture": "close", "gid": GID}
MOVE = {"coin": "AVAX", "gesture": "move_stop", "gid": GID, "price": "10.2"}
WHEN = ("between its press and its signer's fetch", "between the fetch and the relay")


def _changed_elsewhere(s, case):
    if case == "closed, then opened again with another size":
        s.hl_.position = D("3")
    elif case == "closed, then opened again on the other side":
        s.hl_.position = D("-2")
    elif case == "its stop moved elsewhere":
        (oid,) = [k for k, v in s.hl_.resting.items() if v.get("tpsl") == "sl"]
        s.hl_.resting[oid] = dict(s.hl_.resting[oid], px="9.9")
    else:                                                   # its stop cancelled elsewhere
        s.hl_.resting = {k: v for k, v in s.hl_.resting.items() if v.get("tpsl") != "sl"}


def _played(s, body, case, when) -> tuple:
    """The gesture pressed, then changed elsewhere `when`: what the page is told at the end, and what was sent."""
    x = call(s, RL.PREPARE_PATH, body)[1]
    assert x.get("id"), x
    if when == WHEN[0]:
        _changed_elsewhere(s, case)
        assert fetch(s, x["id"])[0] == 404                  # never given to sign
    else:
        assert fetch(s, x["id"])[0] == 200
        _changed_elsewhere(s, case)
        r = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1]
        assert unsettled(r)                                  # not posted by us: in flight until its expiry
        s.clock_.t += 27
    return call(s, RL.PREPARE_PATH, body)[:2], [p["action"]["type"] for p in s.hl_.sent]


@pytest.mark.parametrize("when", WHEN)
@pytest.mark.parametrize("case", ("closed, then opened again with another size",
                                  "closed, then opened again on the other side"))
def test_a_close_never_sells_a_position_its_press_did_not_confirm(s, case, when):
    held(s)
    end, sent = _played(s, CLOSE, case, when)
    assert end == (200, {"done": True, "say": SQ.POSITION_CHANGED}) and sent == []
    assert s.hl_.position in (D("3"), D("-2"))


@pytest.mark.parametrize("when", WHEN)
@pytest.mark.parametrize("case", ("its stop moved elsewhere", "its stop cancelled elsewhere"))
def test_a_stop_moved_only_from_the_stop_its_press_confirmed(s, case, when):
    held(s)
    end, sent = _played(s, MOVE, case, when)
    assert end == (200, {"done": True, "say": SQ.STOP_CHANGED}) and sent == []
    assert [v["px"] for v in resting(s, "sl")] == ([] if "cancelled" in case else ["9.9"])


def test_a_stop_moved_with_its_position_changed_elsewhere_is_not_sent(s):
    held(s)
    x = call(s, RL.PREPARE_PATH, MOVE)[1]
    s.hl_.position = D("3")                                 # added to elsewhere: its loss bound no longer the one judged
    assert fetch(s, x["id"])[0] == 404
    assert call(s, RL.PREPARE_PATH, MOVE)[:2] == (200, {"done": True, "say": SQ.POSITION_CHANGED})
    assert s.hl_.sent == []


def test_each_checkpoint_of_a_stop_moved_reads_its_position_and_its_stop_by_its_id_never_every_order(s):
    """Its press finds the stop among the orders (`frontendOpenOrders`); its fetch and its relay read the position and
    that stop by its id (`orderStatus`, 2 each); its read-back the position, the book and that stop by its cloid."""
    held(s)
    reads, info = [], s.hl_.info
    s.hl_.info = lambda body: (reads.append(body["type"]), info(body))[1]
    assert play(s, "move_stop", price="10.2") == (200, {"done": True, "say": "Stop updated"})
    assert sorted(reads) == sorted(["clearinghouseState", "l2Book", "frontendOpenOrders"]
                                   + ["clearinghouseState", "orderStatus"] * 2
                                   + ["clearinghouseState", "l2Book", "orderStatus"])
    assert [v["px"] for v in resting(s, "sl")] == ["10.2"]


@pytest.mark.parametrize("when", WHEN)
def test_a_position_closed_and_opened_again_at_another_entry_price_is_told_apart(s, when):
    """The architecture review of 2026-11-20 (§6): its entry price, in the same read, tells it apart from the one
    confirmed when it differs — a better detection, never a proof of identity (next test)."""
    held(s)
    x = call(s, RL.PREPARE_PATH, CLOSE)[1]
    if when == WHEN[0]:
        s.hl_.entry = D("10.7")                             # closed, opened again elsewhere: the same side and size
        assert fetch(s, x["id"])[0] == 404
    else:
        assert fetch(s, x["id"])[0] == 200
        s.hl_.entry = D("10.7")
        assert unsettled(call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1])
        s.clock_.t += 27
    assert call(s, RL.PREPARE_PATH, CLOSE)[:2] == (200, {"done": True, "say": SQ.POSITION_CHANGED})
    assert s.hl_.sent == []


def test_limit_a_position_opened_again_at_the_very_same_price_side_and_size_is_not_seen(s):
    """WHAT STAYS UNDETECTABLE (Vincent, 2026-11-20: never said detected): no read tells a position closed and opened
    again elsewhere at the same side, size and entry price from the one confirmed — it is closed, reduce-only: never more
    sold than what is held."""
    held(s)
    x = call(s, RL.PREPARE_PATH, CLOSE)[1]
    assert fetch(s, x["id"])[0] == 200                      # closed and opened again: nothing a read tells apart
    assert call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1] == {"done": True, "say": "Closed"}


ENTER = {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": "c" * 32, "price": None}


@pytest.mark.parametrize("at", ("leverage", "protect"))
@pytest.mark.parametrize("when", WHEN)
def test_an_entry_s_leverage_and_protections_are_never_sent_once_a_position_is_held(t, at, when):  # noqa: F811
    """The architecture review of 2026-11-20, G-h: they engage nothing while no position is held — the position alone
    read before each is given and again at its relay (2 each): one opened meanwhile, nothing sent, what was placed
    removed, said (one per market, §6.2)."""
    from tests.test_orders_relay import enable
    from tests.test_orders_sequences import Desk, step
    t.desk = Desk()
    enable(t)
    t.hl_.leverage = {"type": "cross", "value": 5}          # its leverage to set first
    if at == "protect":
        step(t, "enter")                                    # the leverage set
    x = call(t, RL.PREPARE_PATH, ENTER)[1]
    assert x["step"] == at
    sent = len(t.hl_.sent)
    if when == WHEN[0]:
        t.hl_.position, t.hl_.entry = D("1"), D("10.5")      # opened elsewhere
        assert fetch(t, x["id"])[0] == 404
    else:
        assert fetch(t, x["id"])[0] == 200
        t.hl_.position, t.hl_.entry = D("1"), D("10.5")
        assert unsettled(call(t, RL.RELAY_PATH, {"id": x["id"], "signature": sign(t, x["id"])})[1])
        t.clock_.t += 27
    from openinterests.execution.testnet import ONE_PER_MARKET
    status, out = call(t, RL.PREPARE_PATH, ENTER)[:2]
    assert (status, out) == (200, {"done": True, "say": f"{ONE_PER_MARKET} · a position is open on AVAX"})
    assert len(t.hl_.sent) == sent                          # nothing sent: no protection without a position of its own


def test_an_entry_s_protections_are_read_back_by_their_cloids(t):  # noqa: F811
    from tests.test_orders_relay import enable
    from tests.test_orders_sequences import Desk, step
    t.desk = Desk()
    enable(t)
    t.hl_.leverage = {"type": "isolated", "value": 3}       # its leverage already set: the protections first
    reads, info = [], t.hl_.info
    t.hl_.info = lambda body: (reads.append(body["type"]), info(body))[1]
    x = call(t, RL.PREPARE_PATH, ENTER)[1]
    assert x["step"] == "protect" and fetch(t, x["id"])[0] == 200
    reads.clear()
    r = call(t, RL.RELAY_PATH, {"id": x["id"], "signature": sign(t, x["id"])})[1]
    assert r.get("id") and r["step"] == "entry"             # read back resting as the position's: the entry next
    assert sorted(reads) == ["clearinghouseState", "clearinghouseState", "l2Book", "orderStatus", "orderStatus"]


#: EVERY GESTURE ON A POSITION, NOT CLOSE AND MOVE STOP ALONE (Codex adversarial review of 8e90c1ee: a long of 2 at 10.5
#: become 3 at 10.8 elsewhere — the reduce, the stop set and the Target moved still passed `still`, prepared for the
#: position confirmed): « Reduce » sells a part of what its page showed, « Set stop » and « Move target » protect the
#: position judged — another one, nothing sent, said in the same words
REDUCE = {"coin": "AVAX", "gesture": "reduce", "gid": GID, "part": "0.5", "shown": "2"}
TARGET = {"coin": "AVAX", "gesture": "move_target", "gid": GID, "price": "13"}
STOP = {"coin": "AVAX", "gesture": "stop", "gid": GID, "price": "10"}


@pytest.mark.parametrize("when", WHEN)
@pytest.mark.parametrize("case", ("closed, then opened again with another size",
                                  "closed, then opened again on the other side", "at another entry price"))
@pytest.mark.parametrize("body", (REDUCE, TARGET, STOP), ids=("reduce", "move_target", "set_stop"))
def test_every_gesture_on_a_position_acts_only_on_the_one_its_press_confirmed(s, body, case, when):
    held(s)
    if body is STOP:
        s.hl_.resting = {k: v for k, v in s.hl_.resting.items() if v.get("tpsl") != "sl"}
    if case == "at another entry price":
        x = call(s, RL.PREPARE_PATH, body)[1]
        assert x.get("id"), x
        if when == WHEN[0]:
            s.hl_.entry = D("10.8")
            assert fetch(s, x["id"])[0] == 404
        else:
            assert fetch(s, x["id"])[0] == 200
            s.hl_.entry = D("10.8")
            assert unsettled(call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1])
            s.clock_.t += 27
        end, sent = call(s, RL.PREPARE_PATH, body)[:2], [p["action"]["type"] for p in s.hl_.sent]
    else:
        end, sent = _played(s, body, case, when)
    assert end == (200, {"done": True, "say": SQ.POSITION_CHANGED}) and sent == []


@pytest.mark.parametrize("body", (REDUCE, TARGET, STOP), ids=("reduce", "move_target", "set_stop"))
def test_every_gesture_on_a_position_unchanged_is_done(s, body):
    held(s)
    if body is STOP:
        s.hl_.resting = {k: v for k, v in s.hl_.resting.items() if v.get("tpsl") != "sl"}
    say = {"reduce": "Reduced", "move_target": "Target updated", "stop": "Stop set"}[body["gesture"]]
    assert play(s, body["gesture"], **{k: v for k, v in body.items() if k not in ("gesture", "gid")}) == \
        (200, {"done": True, "say": say})


def test_a_set_stop_refused_at_its_relay_but_posted_by_the_page_leaves_no_stop_on_a_flat_account(s):
    """Codex adversarial review of 08039892: « Set stop » fetched by its signer, the position closed elsewhere before its
    relay — refused there, « Position changed - confirm again » —, its signature posted to Hyperliquid by the page itself.
    Its end decided on what Hyperliquid holds, never on the refusal alone: the stop it placed on a flat account removed."""
    held(s)
    s.hl_.resting = {k: v for k, v in s.hl_.resting.items() if v.get("tpsl") != "sl"}
    x = call(s, RL.PREPARE_PATH, STOP)[1]
    status, got, _h = fetch(s, x["id"])
    assert status == 200
    s.hl_.position = D("0")                                 # closed elsewhere
    assert unsettled(call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1])
    s.hl_.exchange({"action": got["action"], "nonce": got["nonce"], "signature": sign(s, x["id"]),
                    "vaultAddress": None, "expiresAfter": got["expiresAfter"]})
    assert resting(s, "sl")                                 # placed by the page, beside the relay
    s.clock_.t += 27
    end = play(s, "stop", price="10", gid=GID)
    assert end[1]["say"] == SQ.POSITION_CHANGED, end
    assert resting(s, "sl") == []


@pytest.mark.parametrize("when", ("before its removal is prepared", "between its removal's fetch and its relay"))
def test_a_stop_placed_by_set_stop_is_never_removed_once_it_protects_a_position_held_again(s, when):
    """Codex adversarial review of a332e5bb: the stop of a « Set stop » found on a flat account is removed — unless a
    position is held again before that removal is sent: it then protects it, kept and said « Stop set »."""
    held(s)
    s.hl_.resting = {k: v for k, v in s.hl_.resting.items() if v.get("tpsl") != "sl"}
    x = call(s, RL.PREPARE_PATH, STOP)[1]
    status, got, _h = fetch(s, x["id"])
    assert status == 200
    s.hl_.position = D("0")
    assert unsettled(call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1])
    s.hl_.exchange({"action": got["action"], "nonce": got["nonce"], "signature": sign(s, x["id"]),
                    "vaultAddress": None, "expiresAfter": got["expiresAfter"]})
    s.clock_.t += 27
    if when == "before its removal is prepared":
        s.hl_.position = D("2")
    else:
        y = call(s, RL.PREPARE_PATH, STOP)[1]
        assert y.get("id"), y                               # its removal prepared, the account flat
        assert fetch(s, y["id"])[0] == 200
        s.hl_.position = D("2")
        call(s, RL.RELAY_PATH, {"id": y["id"], "signature": sign(s, y["id"])})
        s.clock_.t += 27
    s.hl_.sent.clear()
    end = play(s, "stop", price="10", gid=GID)
    assert end == (200, {"done": True, "say": SQ.STOP_SET}), end
    assert len(resting(s, "sl")) == 1 and s.hl_.sent == []


SHORT_OWN = {"c": None, "tpsl": "sl", "px": "11.5", "b": True, "pos": True, "sz": "2"}   # the short's own stop, not ours


@pytest.mark.parametrize("when", ("before its recovery", "between its removal's fetch and its relay"))
def test_a_set_stop_never_says_stop_set_for_a_position_reopened_on_the_other_side(s, when):
    """Review of 05a3311b (Vincent, 2026-11-20): « Stop set » was said once a position existed and our stop rested —
    never proved to protect it. A long's « Set stop », refused at its relay (the position closed), its signature posted
    by the page, a SHORT opened meanwhile: our sell stop protects nothing — removed, « Position changed - confirm
    again »; the short's own stop kept."""
    held(s)
    s.hl_.resting = {k: v for k, v in s.hl_.resting.items() if v.get("tpsl") != "sl"}
    x = call(s, RL.PREPARE_PATH, STOP)[1]
    status, got, _h = fetch(s, x["id"])
    assert status == 200
    s.hl_.position = D("0")
    assert unsettled(call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1])
    s.hl_.exchange({"action": got["action"], "nonce": got["nonce"], "signature": sign(s, x["id"]),
                    "vaultAddress": None, "expiresAfter": got["expiresAfter"]})
    (ours,) = resting(s, "sl")
    s.clock_.t += 27
    if when == "before its recovery":
        s.hl_.position = D("-2")
        s.hl_.resting[99] = dict(SHORT_OWN)
    else:
        y = call(s, RL.PREPARE_PATH, STOP)[1]
        assert y.get("id"), y                               # its removal prepared, the account flat
        assert fetch(s, y["id"])[0] == 200
        s.hl_.position = D("-2")
        s.hl_.resting[99] = dict(SHORT_OWN)
        call(s, RL.RELAY_PATH, {"id": y["id"], "signature": sign(s, y["id"])})
        s.clock_.t += 27
    end = play(s, "stop", price="10", gid=GID)
    assert end == (200, {"done": True, "say": SQ.POSITION_CHANGED}), end
    assert resting(s, "sl") == [SHORT_OWN] and ours not in resting(s, "sl")


def test_a_set_stop_sent_as_the_position_turns_to_the_other_side_is_not_said_set_and_is_removed(s):
    """The same on the ordinary path: relayed by us, the long closed and a short opened as it was sent — never « Stop
    set »; our sell stop removed, the short's own kept."""
    held(s)
    s.hl_.resting = {k: v for k, v in s.hl_.resting.items() if v.get("tpsl") != "sl"}
    exchange = s.hl_.exchange

    def turned(payload):
        out = exchange(payload)
        if payload["action"]["type"] == "order" and s.hl_.position > 0:
            s.hl_.position = D("-2")
            s.hl_.resting[99] = dict(SHORT_OWN)
        return out
    s.hl_.exchange = turned
    end = play(s, "stop", price="10", gid=GID)
    assert end == (200, {"done": True, "say": SQ.POSITION_CHANGED}), end
    assert resting(s, "sl") == [SHORT_OWN]


def test_a_stop_moved_is_said_updated_when_its_cloid_answers_the_order_it_replaced(s):
    """Testnet, 2026-11-23 09:01 (D2, AVAX): « Move stop » 6.62 → 6.65 applied — Hyperliquid held the new stop, its cloid
    kept — yet the page was told « Stop not updated ». A modify cancels the order and rests its replacement under the same
    cloid, both at one `statusTimestamp`; `orderStatus` by that cloid may answer the cancelled one. The read-back then
    finds the moved stop among the open orders, never says a stop held not updated."""
    held(s)
    (oid,) = [k for k, v in s.hl_.resting.items() if v.get("tpsl") == "sl"]
    was, info = dict(s.hl_.resting[oid]), s.hl_.info

    def replaced_first(body):
        if body["type"] == "orderStatus" and body["oid"] == was["c"] and oid not in s.hl_.resting:
            return {"status": "order", "order": {"order": s.hl_._row(oid, was), "status": "canceled",
                                                 "statusTimestamp": 0}}
        return info(body)

    s.hl_.info = replaced_first
    assert play(s, "move_stop", price="10.2") == (200, {"done": True, "say": "Stop updated"})
    assert [v["px"] for v in resting(s, "sl")] == ["10.2"]


def test_a_stop_moved_twice_is_found_by_its_cloid_even_when_it_answers_the_order_it_replaced(s):
    """The same answer at the second move's checks (its press confirmed the stop moved once): the stop it confirmed is
    the one open under that cloid — never « Stop changed » for a stop nobody touched."""
    held(s)
    (oid,) = [k for k, v in s.hl_.resting.items() if v.get("tpsl") == "sl"]
    was, info = dict(s.hl_.resting[oid]), s.hl_.info

    def replaced_first(body):
        if body["type"] == "orderStatus" and body["oid"] == was["c"] and oid not in s.hl_.resting:
            return {"status": "order", "order": {"order": s.hl_._row(oid, was), "status": "canceled",
                                                 "statusTimestamp": 0}}
        return info(body)

    s.hl_.info = replaced_first
    assert play(s, "move_stop", price="10.2") == (200, {"done": True, "say": "Stop updated"})
    s.clock_.t += 2
    assert play(s, "move_stop", price="10.3") == (200, {"done": True, "say": "Stop updated"})
    assert [v["px"] for v in resting(s, "sl")] == ["10.3"]
