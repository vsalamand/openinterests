"""THE SIX MANAGEMENT GESTURES, SIGNED (trading plan, lot L4; beta Mainnet mandate rev. 3 §6.3, §6.4) — over
Hyperliquid's double (`tests/test_orders_relay.Hyperliquid`: a `batchModify` replaces an order under a new oid, its cloid
kept), the page's loop played. « Move stop », « Move target »: one modification read back. « Reduce »: one reduce-only
`Ioc` of the quarter. « Modify order »: the limit, its stop and its attached Target, ordered so that WHAT CAN FILL NEVER
RISKS MORE THAN THE RISK CONFIRMED — at every step, interrupted after any; refused half-way, said « Order not finished »;
filled meanwhile, its rest cancelled. « Cancel » and « Close » with a rest: `tests/test_orders_limit.py`."""
from __future__ import annotations

import secrets
from decimal import Decimal as D

import pytest

from openinterests.orders import relay as RL
from openinterests.orders import sequences as SQ
from tests.test_orders_limit import LimitDesk, placed
from tests.test_orders_relay import A, call, enable, fetch, sign, t  # noqa: F401 — the fixture
from tests.test_orders_sequences import Desk, kinds, own

RISK = D("0.3")                                             # the limit's: 1.5 at 10.2, its stop at 10


@pytest.fixture
def s(t):  # noqa: F811
    t.desk = LimitDesk()
    enable(t)
    t.hl_.sent.clear()
    return t


def go(t, gesture, **body):
    """One turn of the page's loop, as `oiWallet.run` plays it — or its answer when nothing is to sign."""
    body = {"coin": "AVAX", "gesture": gesture, "gid": "d" * 32, **body}
    pending = getattr(t, "pending_", {})
    x = pending.pop(body["gid"], None)                      # the step the gesture's last relay prepared
    x = x and dict(x, pending=True)
    if x is None:
        status, x, _ = call(t, RL.PREPARE_PATH, body)
        if status != 200 or x.get("done") or x.get("wait"):
            return status, x
    status, got, _h = fetch(t, x["id"])
    if status != 200:                                       # not given to sign (I1): the page asks its next step again
        return 200, {}
    assert x["shown"] == SQ.shown(got["action"])
    status, r = call(t, RL.RELAY_PATH, {"id": x["id"], "signature": sign(t, x["id"])})[:2]
    if status == 200 and r.get("id"):
        t.pending_ = dict(pending, **{body["gid"]: r})
    if status != 200 and x is not None and "pending" in x:     # refused: the page asks its next step anew
        return go(t, gesture, **{k: v for k, v in body.items() if k not in ("coin", "gesture")})
    return status, r


def play(t, gesture, **body):
    body.setdefault("gid", secrets.token_hex(16))
    for _ in range(24):
        status, r = go(t, gesture, **body)
        if status != 200 or r.get("done"):
            return status, r
        t.clock_.t += r.get("wait", 0) / 1000
    raise AssertionError("no end")


def held(s, size="2", entry="10.5"):
    """A position opened by « Place order » (its stop 10, its Target 12, the position's), then `size` held."""
    s.desk = Desk()
    assert play(s, "enter", quote="q1") == (200, {"done": True, "say": None})
    s.hl_.position, s.hl_.entry = D(size), D(entry)
    s.hl_.sent.clear()


def resting(s, tpsl):
    return [v for v in s.hl_.resting.values() if v.get("tpsl") == tpsl]


def exposure(s) -> D:
    """WHAT CAN FILL, AT ITS STOP: the limit's rest × its distance to the stop resting (none: unbounded)."""
    lim = next((v for v in s.hl_.resting.values() if "orig" in v), None)
    (stop,) = resting(s, "sl")
    return D(0) if lim is None else D(lim["sz"]) * abs(D(lim["px"]) - D(stop["px"]))


# -- « Move stop », « Move target », « Reduce » on a position --------------------------------------------------------

def test_move_stop_is_one_modification_of_the_position_s_stop_its_cloid_kept_and_twice_in_a_row(s):
    held(s)
    (before,) = resting(s, "sl")
    assert play(s, "move_stop", price="10,2") == (200, {"done": True, "say": "Stop updated"})
    assert play(s, "move_stop", price="10.3") == (200, {"done": True, "say": "Stop updated"})
    first, second = (p["action"] for p in s.hl_.sent)
    assert kinds(s) == ["batchModify", "batchModify"] and first["modifies"][0]["oid"] != second["modifies"][0]["oid"]
    w = second["modifies"][0]["order"]
    assert (w["b"], w["s"], w["r"], w["c"], w["t"]["trigger"]) == (
        False, "0", True, before["c"], {"isMarket": True, "triggerPx": "10.3", "tpsl": "sl"})
    (after,) = resting(s, "sl")
    assert (after["px"], after["pos"], after["c"]) == ("10.3", True, before["c"])
    assert own(s).opened("AVAX")["stop"] == "10"            # the trade's initial stop: its R never moved


@pytest.mark.parametrize("price,why", (("10.6", "Wrong side of the price $10.500"),
                                       ("9.8", "Over the $0.90 risk per trade"), ("x", "Give a price.")))
def test_move_stop_is_refused_past_the_price_or_over_the_risk_per_trade(s, price, why):
    held(s)                                                 # 2 held from 10.5; the risk confirmed 1.5 × 0.6
    assert play(s, "move_stop", price=price) == (409, {"say": why}) and s.hl_.sent == []


def test_move_target_modifies_the_position_s_target_on_its_side_of_the_price(s):
    held(s)
    assert play(s, "move_target", price="10.4")[1]["say"] == "Wrong side of the price $10.500"
    assert play(s, "move_target", price="13") == (200, {"done": True, "say": "Target updated"})
    (tp,) = resting(s, "tp")
    assert (tp["px"], tp["pos"]) == ("13", True) and own(s).opened("AVAX")["target"] == "13"


def test_reduce_is_one_reduce_only_ioc_of_the_quarter_the_position_s_stop_following(s):
    held(s, size="4")
    assert play(s, "reduce", part="0.25", shown="4") == (200, {"done": True, "say": "Reduced"})
    (o,) = s.hl_.sent[0]["action"]["orders"]
    assert (o["b"], o["s"], o["r"], o["t"]) == (False, "1", True, {"limit": {"tif": "Ioc"}})
    assert s.hl_.position == 3 and [v["sz"] for v in resting(s, "sl")] == ["0.0"]


@pytest.mark.parametrize("body,why", ((dict(part="0.25", shown="2"), SQ.MIN_TEN),       # 0.5 × 10.5: $5.25
                                      (dict(part="0.5", shown="3"), "New figures — confirm again."),
                                      (dict(part="0.3", shown="2"), "A reduce is by quarters")))
def test_reduce_under_the_10_dollar_minimum_or_on_other_figures_is_refused_with_its_reason(s, body, why):
    held(s)
    assert play(s, "reduce", **body) == (409, {"say": why}) and s.hl_.sent == []


def test_while_a_limit_fills_in_part_move_stop_and_reduce_are_refused_move_target_is_offered(s):
    placed(s)
    s.hl_.fill_rest(D("0.5"))
    after = "After the entry · cancel the rest first"
    assert play(s, "move_stop", price="10.1") == (409, {"say": after})
    assert play(s, "reduce", part="0.5", shown="0.5") == (409, {"say": after})
    assert play(s, "move_target", price="13") == (200, {"done": True, "say": "Target updated"})
    (tp,) = resting(s, "tp")                                 # the attached one, still waiting, of the order's size
    assert (tp["px"], tp["pos"], tp["sz"]) == ("13", False, "1.5") and own(s).opened("AVAX")["target"] == "13"
    assert play(s, "cancel") == (200, {"done": True, "say": "Cancelled"})
    assert [(v["px"], v["pos"]) for v in resting(s, "tp")] == [("13", True)]          # the moved Target kept


# -- « Modify order », the order on the book --------------------------------------------------------------------------

CASES = {"stop moved away": ("stop", "9.9", [("entry", "10.2", "1"), ("stop", "9.9", None), ("target", "12", "1")]),
         "stop moved closer": ("stop", "10.1", [("stop", "10.1", None), ("entry", "10.2", "3"), ("target", "12", "3")]),
         "entry moved up": ("entry", "10.3", [("entry", "10.3", "1"), ("target", "12", "1")]),
         "target": ("target", "12.5", [("target", "12.5", None)])}


def _mods(s):
    return [(m["role"], m["px"], m["sz"]) for m in (own(s).sequence() or {}).get("mods", [])]


@pytest.mark.parametrize("case", CASES)
def test_modify_order_orders_its_steps_so_what_can_fill_stays_within_the_risk_confirmed(s, case):
    key, px, mods = CASES[case]
    placed(s)
    states = []
    for _ in range(12):
        status, r = go(s, "modify", key=key, price=px)
        states.append(exposure(s))
        if r.get("done"):
            break
    assert (status, r) == (200, {"done": True, "say": "Order updated"}) and max(states) <= RISK
    assert [(m["modifies"][0]["order"]["p"], m["modifies"][0]["order"]["s"]) for m in
            (p["action"] for p in s.hl_.sent)] == [(m[1], m[2] or "0" if m[0] == "stop" else m[2] or "1.5")
                                                   for m in mods]
    rec = own(s).opened("AVAX")
    lim = next(v for v in s.hl_.resting.values() if "orig" in v)
    assert (rec["limit"], rec["qty"], rec["stop"]) == (lim["px"], lim["sz"], resting(s, "sl")[0]["px"])
    assert rec["cloids"]["entry"] == lim["c"] and resting(s, "tp")[0]["parent"] is not None


@pytest.mark.parametrize("case", ("stop moved away", "stop moved closer", "entry moved up"))
@pytest.mark.parametrize("after", (1, 2))
def test_modify_order_interrupted_after_any_step_leaves_what_can_fill_within_the_risk(s, case, after):
    key, px, _mods_ = CASES[case]
    placed(s)
    for _ in range(after):
        go(s, "modify", key=key, price=px)
    assert exposure(s) <= RISK
    s.clock_.t += 60                                        # the browser gone: the change is over where it stands
    assert exposure(s) <= RISK and play(s, "cancel") == (200, {"done": True, "say": "Cancelled"})
    assert s.hl_.resting == {} and own(s).sequence() is None


def test_modify_order_refused_half_way_stops_where_it_stands_and_says_so(s):
    placed(s)
    exchange = s.hl_.exchange
    s.hl_.exchange = lambda p: exchange(p) if not (p["action"]["type"] == "batchModify" and "trigger" in p[
        "action"]["modifies"][0]["order"]["t"]) else (s.hl_.sent.append(p), {"status": "ok", "response": {
            "type": "order", "data": {"statuses": [{"error": "Busy."}]}}})[1]
    assert play(s, "modify", key="stop", price="9.9") == (200, {"done": True, "say": "Order not finished"})
    assert exposure(s) <= RISK and resting(s, "sl")[0]["px"] == "10"
    s.hl_.exchange = exchange                               # « take it up again »: the same change, the same rule
    assert play(s, "modify", key="stop", price="9.9") == (200, {"done": True, "say": "Order updated"})
    assert exposure(s) == RISK


def test_a_fill_during_modify_order_stops_it_and_cancels_the_rest(s):
    placed(s)
    go(s, "modify", key="stop", price="9.9")                # the limit shrunk to 1
    s.hl_.fill_rest(D("0.4"))
    assert play(s, "modify", key="stop", price="9.9", gid="d" * 32) == (200, {"done": True, "say": "Order not updated"})
    assert "orig" not in str(s.hl_.resting) and s.hl_.position == D("0.4")
    assert sorted((v["tpsl"], v["pos"]) for v in s.hl_.resting.values()) == [("sl", True), ("tp", True)]


@pytest.mark.parametrize("price,why", (("10.6", "The entry is past the price"),
                                       ("9.9", "The stop and the Target must be either side of the entry.")))
def test_modify_order_refuses_an_entry_past_the_price_or_past_its_stop(s, price, why):
    placed(s)
    assert play(s, "modify", key="entry", price=price) == (409, {"say": why}) and s.hl_.sent == []


def test_modify_order_refuses_a_size_under_10_dollars_and_a_liquidation_short_of_the_stop(s):
    placed(s)
    assert play(s, "modify", key="stop", price="9.5")[1]["say"] == SQ.MIN_TEN          # 0.42 × 10.2
    own(s).set_opened("AVAX", dict(own(s).opened("AVAX"), risk="3"))                   # the risk confirmed: $3
    s.hl_.leverage = {"type": "isolated", "value": 10}
    assert play(s, "modify", key="stop", price="9.1")[1]["say"].startswith("Beyond the liquidation at the order's 10×")


def test_modify_order_is_an_entry_s_change_never_relayed_once_entries_are_paused(s):
    placed(s)
    go(s, "modify", key="stop", price="10.1", gid="3" * 32)  # its stop moved closer; the limit's growth next
    s.paused = lambda account: RL.PAUSED                     # a position elsewhere lost its stop meanwhile
    assert play(s, "modify", key="stop", price="10.1", gid="3" * 32) == (200, {"done": True, "say": RL.PAUSED})
    assert kinds(s) == ["batchModify"] and exposure(s) <= RISK and own(s).opened("AVAX")["stop"] == "10.1"


def test_one_gesture_at_a_time_and_none_on_a_market_without_its_order(s):
    placed(s)
    assert go(s, "modify", key="stop", price="9.9", gid="1" * 32)[1]["next"]
    assert play(s, "move_target", price="13") == (409, {"say": RL.ONE_AT_A_TIME})
    s.clock_.t += 60
    assert play(s, "modify", key="entry", price="10.1", coin="BTC") == (409, {"say": "Nothing to modify"})


def test_modify_plan_keeps_every_intermediate_state_within_the_risk_for_any_change():
    """§6.4, the rule itself: the largest size under both stops, then the stop, then the size aimed — every state."""
    for long, key, px in ((True, "stop", "95"), (True, "stop", "99.5"), (True, "entry", "99.5"), (True, "entry", "101"),
                          (True, "stop", "90"), (False, "stop", "103"), (False, "entry", "100.5")):
        stop = D(99 if long else 101)
        state = {"entry": (D(100), D(10)), "stop": stop}
        mods, _ = SQ.modify_plan(long=long, limit=D(100), qty=D(10), stop=stop, target=D(110 if long else 90), key=key,
                                 px=D(px), risk=D(10), szd=2, tsz=D(10))
        for m in mods:
            if m["role"] == "entry":
                state["entry"] = (D(m["px"]), D(m["sz"]))
            elif m["role"] == "stop":
                state["stop"] = D(m["px"])
            e, q = state["entry"]
            assert q * abs(e - state["stop"]) <= 10, (key, px, mods)
        assert state["entry"][1] * abs(state["entry"][0] - state["stop"]) > D("9.9")     # the size aimed reached


@pytest.mark.parametrize("when", ("during its first step", "between two steps"))
def test_modify_order_filled_whole_stops_and_keeps_the_position_protected(s, when):
    """Filled whole while it changes — Hyperliquid then refuses to modify a filled order: never « not finished » with
    its Target left attached; the position's Target placed, the attached one removed, « Order not updated »."""
    placed(s)
    price = "9.9" if when == "during its first step" else "10.1"   # away: the limit's shrink first, refused once filled
    if when == "during its first step":
        exchange = s.hl_.exchange
        s.hl_.exchange = lambda p: (s.hl_.fill_rest(D("1.5")) if p["action"]["type"] == "batchModify" and not
                                    s.hl_.position else None, exchange(p))[1]
    else:
        go(s, "modify", key="stop", price="10.1")          # its stop moved closer; the limit grows next
        s.hl_.fill_rest(D("1.5"))
    assert play(s, "modify", key="stop", price=price, gid="d" * 32) == (200, {"done": True, "say": "Order not updated"})
    assert sorted((v["tpsl"], v["pos"]) for v in s.hl_.resting.values()) == [("sl", True), ("tp", True)]


def test_a_part_filled_before_the_limit_grows_is_never_relayed_its_rest_cancelled(s):
    """Codex adversarial review of 6e8b1a89: the limit's growth prepared, 0.5 filled before its relay — replaced at 3, the
    0.5 held and the 3 that can fill would risk 0.35. Read again before it is given to sign (security review 2026-11-18,
    I1: at its relay, the signature was already the page's): never given, never sent, its rest cancelled."""
    placed(s)
    go(s, "modify", key="stop", price="10.1", gid="d" * 32)  # the stop moved closer
    status, x, _ = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "modify", "key": "stop", "price": "10.1",
                                              "gid": "d" * 32})
    assert x["shown"][0] == "batchModify" and x["shown"][1][0][4] == "3"     # the growth to 3, prepared
    s.hl_.fill_rest(D("0.5"))
    assert fetch(s, x["id"])[0] == 404
    assert all(m["action"]["modifies"][0]["order"]["s"] != "3" for m in s.hl_.sent if m["action"]["type"] == "batchModify")
    assert play(s, "modify", key="stop", price="10.1", gid="d" * 32) == (200, {"done": True, "say": "Order not updated"})
    assert "orig" not in str(s.hl_.resting) and s.hl_.position == D("0.5")


@pytest.mark.parametrize("elsewhere", ("its stop removed", "its stop put back"))
def test_a_limit_s_growth_is_checked_against_the_stop_resting_at_its_relay(s, elsewhere):
    """Codex adversarial review of 509f0bde: the stop moved closer, the growth to 3 prepared — then in Hyperliquid's app
    the stop removed, or put back at 10: never given to sign (3 unprotected, or $0.60 at risk; security review
    2026-11-18, I1: checked before the signer is given the action); the change stops there."""
    placed(s)
    go(s, "modify", key="stop", price="10.1", gid="d" * 32)
    status, x, _ = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "modify", "key": "stop", "price": "10.1",
                                              "gid": "d" * 32})
    (oid,) = [k for k, v in s.hl_.resting.items() if v.get("tpsl") == "sl"]
    if elsewhere == "its stop removed":
        del s.hl_.resting[oid]
    else:
        s.hl_.resting[oid]["px"] = "10"
    s.hl_.sent.clear()
    status, got, _h = fetch(s, x["id"])
    assert status == 404 and "action" not in got
    assert call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "modify", "key": "stop", "price": "10.1",
                                     "gid": "d" * 32})[:2] == (200, {"done": True, "say": "Order not finished"})
    assert s.hl_.sent == [] and next(v for v in s.hl_.resting.values() if "orig" in v)["sz"] == "1.5"


def test_two_reduces_from_two_tabs_never_share_one_sequence(s):
    """Codex adversarial review of 6e8b1a89: a second « Reduce » of its own press is « One order at a time »."""
    held(s, size="4")
    assert call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "reduce", "part": "0.25", "shown": "4",
                                     "gid": "1" * 32})[0] == 200
    assert play(s, "reduce", part="0.75", shown="4", gid="2" * 32) == (409, {"say": RL.ONE_AT_A_TIME})


def test_modify_order_is_refused_at_the_press_while_entries_are_paused_and_bounded_by_the_risk_kept(s):
    s.desk.entry_plan = lambda coin, quote: (dict(LimitDesk().entry_plan(coin, quote)[0], risk="0.45"), "")
    placed(s)
    assert own(s).opened("AVAX")["risk"] == "0.45"            # the ticket's risk, kept with the order
    own(s).set_opened("AVAX", dict(own(s).opened("AVAX"), risk="0.1"))
    assert play(s, "modify", key="stop", price="10.1") == (409, {"say": SQ.MIN_TEN})     # 0.5 at its first step
    s.paused = lambda account: RL.PAUSED
    assert play(s, "modify", key="target", price="12.5") == (409, {"say": RL.PAUSED}) and s.hl_.sent == []


def test_l4_5_modify_order_on_the_target_after_the_entry_changed_moves_the_attached_target(s):
    """L3 + L4 scene, L4-5 (2026-11-18): after the entry changed (L4-4), « Modify order » on the Target — Hyperliquid's
    history shows no Target modified, and the gesture left no end in the account's state: refused at its press, never
    begun. The path itself, on the double: one `batchModify` of the attached Target, its cloid and the limit's size kept,
    read back at its new price — « Order updated »."""
    placed(s)
    assert play(s, "modify", key="entry", price="10.1") == (200, {"done": True, "say": "Order updated"})
    (tp,) = resting(s, "tp")
    s.hl_.sent.clear()
    assert play(s, "modify", key="target", price="12,5") == (200, {"done": True, "say": "Order updated"})
    (sent,) = [p["action"] for p in s.hl_.sent]
    w = sent["modifies"][0]["order"]
    lim = next(v for v in s.hl_.resting.values() if "orig" in v)
    assert (w["t"]["trigger"]["triggerPx"], w["t"]["trigger"]["tpsl"], w["c"], w["s"], w["r"]) == (
        "12.5", "tp", tp["c"], lim["sz"], True)
    (after,) = resting(s, "tp")
    assert (after["px"], after["pos"], after["c"]) == ("12.5", False, tp["c"]) and own(s).opened("AVAX")["target"] == "12.5"


def test_a_gesture_refused_at_its_press_says_why_in_the_service_s_log(s, caplog):
    """The scene's L4-5 left no trace of its refusal but its toast: each refusal and each end now logged, its reason
    named — never a key, a signature or an action."""
    import logging
    placed(s)
    with caplog.at_level(logging.INFO, logger="openinterests.orders.relay"):
        assert play(s, "modify", key="entry", price="10.6") == (409, {"say": "The entry is past the price"})
        assert play(s, "modify", key="target", price="12.5")[1]["say"] == "Order updated"
    lines = [r.getMessage() for r in caplog.records]
    assert any("prepare modify: 409 The entry is past the price" in x for x in lines), lines
    assert any("modify: 200 Order updated" in x for x in lines) and not any("0x" + "c3" * 4 in x for x in lines)


MODIFY = {"coin": "AVAX", "gesture": "modify", "key": "entry", "price": "10.1", "gid": "1" * 32}


def test_cancel_takes_over_a_change_with_nothing_in_flight(s):
    """« CANCEL » OVER A CHANGE WAITING TO BE SIGNED (Testnet session of 2026-11-23, 08:05:42 and 08:05:52: « Cancel »
    refused « One order at a time » while the change, refused by the budget, held the account): its step prepared, not
    given to sign — the change ended where it stands, said; the cancel's own sequence prepared and run; the change's step
    never given after."""
    placed(s)
    status, x, _ = call(s, RL.PREPARE_PATH, MODIFY)
    assert status == 200 and x.get("id"), x
    assert play(s, "cancel", gid="2" * 32) == (200, {"done": True, "say": "Cancelled"})
    assert fetch(s, x["id"])[0] == 404
    assert call(s, RL.PREPARE_PATH, MODIFY)[:2] == (200, {"done": True, "say": "Order not updated"})
    assert kinds(s) == ["cancel", "cancel"] and s.hl_.resting == {} and own(s).opened("AVAX") is None


def test_cancel_never_takes_over_a_step_in_flight(s):
    """A guard for the rule above: the change's step given to sign (`sent`) is in flight — « Cancel » waits for it or is
    refused, never takes it over; the step relays as it was given."""
    placed(s)
    status, x, _ = call(s, RL.PREPARE_PATH, MODIFY)
    assert fetch(s, x["id"])[0] == 200
    status, out = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "cancel", "gid": "2" * 32})[:2]
    assert (status, out) == (409, {"say": RL.ONE_AT_A_TIME}) or status == 200 and "wait" in out, out
    assert own(s).sequence()["kind"] == "modify"
    status, r = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[:2]
    assert status == 200 and kinds(s) == ["batchModify"], r
