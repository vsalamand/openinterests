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
    if lim is None:
        return D(0)
    stops = resting(s, "sl")
    return D("Infinity") if not stops else D(lim["sz"]) * abs(D(lim["px"]) - D(stops[0]["px"]))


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
@pytest.mark.usefixtures("r7")                 # R7's rule, pinned (tests/conftest.py)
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

#: « MODIFY ORDER » ON A RESTING LIMIT IS « CANCEL » THEN « PLACE ORDER » AT THE NEW FIGURES (Codex adversarial reviews of
#: 8c38d1d7 and 8204fb1b: a change of `batchModify` steps stopped half-way left its Target sized for another order; the
#: decision of 2026-11-23: the existing Cancel sequence, then the existing limit's — its stop, then the limit and its
#: attached Target in one `order`, as « Place order » sends them; Hyperliquid's own rule, signed trials of 2026-11-16:
#: cancelling an unfilled parent limit cancels its attached Target). Stopped anywhere: the old order whole, or no order
#: of the change — never a protection sized for another order. The new size: the risk confirmed at the new prices
CASES = {"stop moved away": ("stop", "9.9", ("10.2", "1", "9.9")), "stop moved closer": ("stop", "10.1", ("10.2", "3", "10.1")),
         "entry moved up": ("entry", "10.3", ("10.3", "1", "10"))}
REPLACED = ["cancel", "cancel", "order/positionTpsl", "order/normalTpsl"]
NOT_AGAIN = "Cancelled — not placed again · "


def _order(s):
    """`(limit price, its size, the stop's trigger, the attached Target's size)` as Hyperliquid holds them, or None."""
    lim = next((v for v in s.hl_.resting.values() if "orig" in v), None)
    if lim is None:
        return None
    stops, tps = resting(s, "sl"), [v for v in resting(s, "tp") if not v.get("pos")]
    return lim["px"], lim["sz"], stops[0]["px"] if stops else None, tps[0]["sz"] if tps else None


@pytest.mark.parametrize("case", CASES)
def test_modify_order_cancels_then_places_the_limit_at_the_new_figures_its_target_attached(s, case):
    key, px, (limit, qty, stop) = CASES[case]
    placed(s)
    states = []
    for _ in range(12):
        status, r = go(s, "modify", key=key, price=px)
        states.append(exposure(s))
        if r.get("done"):
            break
    assert (status, r) == (200, {"done": True, "say": "Order updated"}) and max(states) <= RISK
    assert kinds(s) == REPLACED
    assert _order(s) == (limit, qty, stop, qty)                 # the Target attached, the limit's own size
    rec = own(s).opened("AVAX")
    lim = next(v for v in s.hl_.resting.values() if "orig" in v)
    assert (rec["limit"], rec["qty"], rec["stop"]) == (lim["px"], lim["sz"], resting(s, "sl")[0]["px"])
    assert rec["cloids"]["entry"] == lim["c"] and resting(s, "tp")[0]["parent"] is not None


@pytest.mark.parametrize("case", CASES)
@pytest.mark.parametrize("after", (1, 2, 3))
def test_modify_order_interrupted_after_any_step_leaves_the_old_order_or_none_never_a_mismatch(s, case, after):
    """After each step, and once the next gesture finished what an interrupted change left: the old order WHOLE — its
    limit, its stop and its attached Target of the limit's size, as placed — or no order of the change at all (no
    limit, no attached Target); never a part of one beside a part of the other (review of 1e44dbb6, pass 7: the check
    was vacuous)."""
    key, px, _figures = CASES[case]
    placed(s)
    old = _order(s)

    def whole_or_none():
        got = _order(s)
        return got == old or got is None and not [v for v in resting(s, "tp") if not v.get("pos")]
    for _ in range(after):
        go(s, "modify", key=key, price=px)
        assert whole_or_none(), (_order(s), s.hl_.resting)
    s.clock_.t += 60                                        # the browser gone: the change is over where it stands
    #: THE NEXT GESTURE FINISHES WHAT THE CHANGE LEFT: its cancel, or the removal of a placement begun — nothing of it left
    assert play(s, "cancel") in ((200, {"done": True, "say": "Cancelled"}), (409, {"say": "Nothing to cancel"}),
                                 (200, {"done": True, "say": NOT_AGAIN + "Not placed"}))
    assert whole_or_none() and _order(s) is None and own(s).sequence() is None and s.hl_.resting == {}


@pytest.mark.parametrize("by", ("hyperliquid", "the pause"))
def test_a_placement_refused_after_its_cancel_landed_leaves_no_order_and_says_it(s, by):
    """The cancel landed, then the new limit refused — by Hyperliquid, or the account's entries paused meanwhile (a
    position elsewhere lost its stop): no order of the change left, its stop removed; « Cancelled — not placed again »
    and why."""
    placed(s)
    gid = "e" * 32
    for _ in range(2):                                      # the rest, then the stop, cancelled
        go(s, "modify", key="stop", price="9.9", gid=gid)
    assert _order(s) is None
    if by == "hyperliquid":
        s.hl_.refuse_types = {"order"}
        why = "Not placed"
    else:
        s.paused = lambda account: RL.PAUSED
        why = RL.PAUSED
    status, r = play(s, "modify", key="stop", price="9.9", gid=gid)
    assert (status, r["say"]) == (200, NOT_AGAIN + why), r
    assert s.hl_.resting == {} and own(s).sequence() is None and own(s).opened("AVAX") is None


def test_a_limit_filled_in_part_before_its_cancel_is_never_placed_again(s):
    """Filled in part before the change's cancel: its rest cancelled as « Cancel » does — the stop kept, the position's
    Target placed, the attached one removed —, nothing placed again: « Cancelled — not placed again · Filled in part »."""
    placed(s)
    status, x, _ = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "modify", "key": "stop", "price": "9.9",
                                              "gid": "d" * 32})
    assert status == 200 and x.get("id"), x                 # its cancel's first step prepared
    s.hl_.fill_rest(D("0.4"))
    s.pending_ = {"d" * 32: x}
    status, r = play(s, "modify", key="stop", price="9.9", gid="d" * 32)
    assert (status, r["say"]) == (200, NOT_AGAIN + "Filled in part"), r
    assert "orig" not in str(s.hl_.resting) and s.hl_.position == D("0.4")
    assert sorted((v["tpsl"], v["pos"]) for v in s.hl_.resting.values()) == [("sl", True), ("tp", True)]


def test_a_limit_cancelled_elsewhere_before_the_press_places_nothing(s):
    placed(s)
    s.hl_.resting = {}
    assert play(s, "modify", key="stop", price="9.9") == (409, {"say": "Nothing to modify"}) and s.hl_.sent == []


@pytest.mark.parametrize("price,why", (("10.6", "A buy limit sits below the price."),
                                       ("9.9", "The stop and the Target must be either side of the entry.")))
def test_modify_order_refuses_an_entry_past_the_price_or_past_its_stop(s, price, why):
    placed(s)
    assert play(s, "modify", key="entry", price=price) == (409, {"say": why}) and s.hl_.sent == []


def test_modify_order_refuses_a_size_under_10_dollars_and_a_liquidation_short_of_the_stop(s):
    placed(s)
    assert play(s, "modify", key="stop", price="9.5")[1]["say"] == SQ.MIN_TEN          # 0.42 × 10.2
    #: THE RISK CONFIRMED $3, THE ORDER'S OWN LEVERAGE 10× (its record's: what its placement sets)
    own(s).set_opened("AVAX", dict(own(s).opened("AVAX"), risk="3", leverage=10))
    s.hl_.leverage = {"type": "isolated", "value": 10}
    assert play(s, "modify", key="stop", price="9.1")[1]["say"].startswith("Beyond the liquidation at the order's 10×")


def test_one_gesture_at_a_time_and_none_on_a_market_without_its_order(s):
    placed(s)
    assert go(s, "modify", key="stop", price="9.9", gid="1" * 32)[1]["next"]
    assert play(s, "move_target", price="13") == (409, {"say": RL.ONE_AT_A_TIME})
    s.clock_.t += 60                                        # its page gone in its cancel: finished, nothing placed again
    assert play(s, "cancel") == (200, {"done": True, "say": "Cancelled"}) and s.hl_.resting == {}
    assert play(s, "modify", key="entry", price="10.1", coin="BTC") == (409, {"say": "Nothing to modify"})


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
    own(s).set_opened("AVAX", dict(own(s).opened("AVAX"), risk="0.04"))
    assert play(s, "modify", key="stop", price="10.1") == (409, {"say": SQ.MIN_TEN})     # 0.4 at the risk kept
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
        assert play(s, "modify", key="entry", price="10.6") == (409, {"say": "A buy limit sits below the price."})
        assert play(s, "modify", key="target", price="12.5")[1]["say"] == "Order updated"
    lines = [r.getMessage() for r in caplog.records]
    assert any("prepare modify: 409 A buy limit sits below the price." in x for x in lines), lines
    assert any("modify: 200 Order updated" in x for x in lines) and not any("0x" + "c3" * 4 in x for x in lines)


MODIFY = {"coin": "AVAX", "gesture": "modify", "key": "entry", "price": "10.1", "gid": "1" * 32}


def test_cancel_during_a_live_change_is_one_order_at_a_time(s):
    """THE DECISION OF 2026-11-23 (Codex adversarial reviews of 14fc8481 and 3e294f1f: a Cancel taking over « Modify
    order » could lead to an order placed): while a change is under way — its cancel's step prepared, given to sign, or
    its placement begun —, « Cancel » of another press is « One order at a time », or waits for a step in flight; the
    change goes on as it was."""
    placed(s)
    status, x, _ = call(s, RL.PREPARE_PATH, MODIFY)
    assert status == 200 and x.get("id"), x
    cancel = {"coin": "AVAX", "gesture": "cancel", "gid": "2" * 32}
    assert call(s, RL.PREPARE_PATH, cancel)[:2] == (409, {"say": RL.ONE_AT_A_TIME})
    assert fetch(s, x["id"])[0] == 200
    status, out = call(s, RL.PREPARE_PATH, cancel)[:2]
    assert (status, out) == (409, {"say": RL.ONE_AT_A_TIME}) or status == 200 and "wait" in out, out
    r = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1]
    s.pending_ = {"1" * 32: r}
    go(s, "modify", key="entry", price="10.1", gid="1" * 32)            # its stop cancelled: its placement begun
    assert own(s).sequence().get("replaces")
    assert call(s, RL.PREPARE_PATH, cancel)[:2] == (409, {"say": RL.ONE_AT_A_TIME})
    assert play(s, "modify", key="entry", price="10.1", gid="1" * 32) == (200, {"done": True, "say": "Order updated"})


def test_cancel_right_after_a_change_refused_answers_at_once(s):
    """THE SESSION'S 25 s BLOCK (08:05:42, 08:05:52: « Cancel » refused « One order at a time » while a change the budget
    refused held the account): a change refused at its press frees the account at once — « Cancel » then cancels."""
    placed(s)
    s.budget.reservation = lambda *a, **k: (_ for _ in ()).throw(RL.B.Busy(12))
    assert call(s, RL.PREPARE_PATH, MODIFY)[:2] == (409, {"say": "Busy — try again in 12 s"})
    del s.budget.reservation
    assert own(s).sequence() is None
    assert play(s, "cancel", gid="2" * 32) == (200, {"done": True, "say": "Cancelled"})


def test_a_change_of_a_resting_limit_without_room_waits_in_the_queue_never_busy(s):
    """VINCENT'S TESTNET JOURNEY OF 2026-11-24 12:47:30 (38d64a11): « Modify order » on a resting limit refused at its
    press in 2 ms, « Busy — try again in 48 s » — its placement's reservation outside the entries' queue. A change that
    needs the entries' room takes its place in the queue as an entry does (framing 67, « Décision consolidée »): its
    page told to wait, nothing written but its ticket, nothing read; then « Order updated »."""
    from openinterests.orders import budget as B
    placed(s)
    s.budget.minute, s.budget.reserve = B.MINUTE, B.RESERVE  # Hyperliquid's real minute (this scene's is unbounded)
    s.budget.sleep = lambda dt: setattr(s.clock_, "t", s.clock_.t + dt)  # its waits on the scene's clock
    s.budget.count(B.MINUTE - B.RESERVE - 200)              # the journey's own reads in the minute: 600 of 800
    status, out = call(s, RL.PREPARE_PATH, MODIFY)[:2]
    assert status == 200 and 1000 <= out["wait"] <= B.WAIT_ASK_S * 1000, out
    assert own(s).sequence() is None and list(s.budget.pacer._queue(s.clock_())) == [A]
    assert play(s, "modify", key="entry", price="10.1", gid="1" * 32) == (200, {"done": True, "say": "Order updated"})


def test_a_cancel_during_a_change_s_wait_for_room_goes_at_once_the_change_never_placed(s):
    """Codex adversarial review of b1863bd8 [high]: a change waiting for its room within its request held the account
    (`_pressing`) — « Cancel » and « Close » of the account told to wait a second for as long as 12 s. An exit never
    waits behind a press: « Cancel » goes at once; the change, admitted after, finds the account's gesture under way —
    never placed."""
    from openinterests.orders import budget as B
    placed(s)
    s.budget.minute, s.budget.reserve = B.MINUTE, B.RESERVE
    s.budget.count(B.MINUTE - B.RESERVE - 400)              # room for the change within a few seconds
    s.clock_.t += 55
    during = []

    def sleep(dt):
        if not during:
            during.append(None)
            during[0] = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "cancel", "gid": "2" * 32})[:2]
        s.clock_.t += dt
    s.budget.sleep = sleep
    status, out = call(s, RL.PREPARE_PATH, MODIFY)[:2]
    assert during and during[0][0] == 200 and during[0][1].get("id"), during
    assert (status, out) == (409, {"say": RL.ONE_AT_A_TIME}) or "wait" in out, out
    assert own(s).sequence()["kind"] == "cancel"


def test_a_change_short_at_its_top_up_waits_never_busy_its_limit_untouched(s):
    """The same review [medium]: a change whose checks price more than its press reserved (positions on builders' dexes)
    and no room for the rest at once — « Busy » before its cancel. Told to wait, nothing begun, its limit resting; asked
    again, « Order updated »."""
    placed(s)
    top_up, short = RL.B.Budget.top_up, []

    def once(self, rid, w):
        if not short:
            short.append(w)
            self.release(rid)
            raise RL.B.Busy(30)
        return top_up(self, rid, w)
    s.budget.top_up = once.__get__(s.budget)
    status, out = call(s, RL.PREPARE_PATH, MODIFY)[:2]
    assert short and status == 200 and out.get("wait"), out
    assert own(s).sequence() is None and kinds(s) == []
    assert play(s, "modify", key="entry", price="10.1", gid="1" * 32) == (200, {"done": True, "say": "Order updated"})


@pytest.mark.parametrize("when", ("seen by a read-back", "before any read-back"))
def test_a_limit_filled_then_stopped_out_during_its_cancel_is_never_placed_again(s, when):
    """CODEX ADVERSARIAL REVIEW OF 498e828a (high): the limit filled in part during the change's cancel, then its stop
    executed — the account flat again when the cancel ends: never placed again (a stopped-out trade reopened at full
    size). Filled once, at any step — seen by a read-back, or only by the original order's own fill read by its cloid
    before any placement — « Cancelled — not placed again · Filled in part », nothing of the change resting."""
    placed(s)
    gid = "d" * 32
    status, x, _ = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "modify", "key": "stop", "price": "9.9",
                                              "gid": gid})
    assert status == 200 and x.get("id"), x
    s.hl_.fill_rest(D("0.4"))

    def stopped_out():
        s.hl_._fill(-s.hl_.position, reduce=True)             # its stop executed: flat, the position's TP/SL gone
    if when == "before any read-back":
        stopped_out()
    s.pending_ = {gid: x}
    status, r = go(s, "modify", key="stop", price="9.9", gid=gid)
    if when == "seen by a read-back":
        assert s.hl_.position and own(s).sequence().get("then")
        stopped_out()
    status, r = play(s, "modify", key="stop", price="9.9", gid=gid)
    assert (status, r["say"]) == (200, NOT_AGAIN + "Filled in part"), r
    assert s.hl_.position == 0 and "orig" not in str(s.hl_.resting) and own(s).sequence() is None
    assert not [p for p in s.hl_.sent if p["action"]["type"] == "order" and p["action"].get("grouping") == "normalTpsl"]


def _handed_over(s, gid):
    """« Modify order » pressed, its cancel's two steps relayed: its placement begun, its first step prepared, unsent."""
    for _ in range(2):
        status, r = go(s, "modify", key="stop", price="9.9", gid=gid)
        assert status == 200 and r.get("id"), r
    seq = own(s).sequence()
    assert seq["kind"] == "entry" and seq.get("replaces") and not seq.get("sent")
    return s.pending_.pop(gid)


def _stop_moved_elsewhere(s, px="9.5"):
    """Another client modifies the stop just placed, under the same cloid: its trigger moved to `px`."""
    (stop,) = [v for v in s.hl_.resting.values() if v.get("tpsl") == "sl"]
    stop["px"] = px


@pytest.mark.parametrize("kind", ("limit", "market"))
def test_an_entry_whose_stop_was_modified_elsewhere_after_its_protect_step_is_never_placed(s, kind):
    """CODEX ADVERSARIAL REVIEW OF c726a7ce (high): between the protections' step and the entry's, another client moved
    the stop under the same cloid — only its cloid and its kind were checked: bought at 10.2 with a risk confirmed of 0.3
    against a stop now at 9.5 (0.7). The live stop must be the planned one — its trigger, its closing side, the
    position's, its size the position's own —, else nothing placed, the protections removed, « Stop changed - confirm
    again »."""
    if kind == "market":
        s.desk = Desk()
    gid = "e" * 32
    for _ in range(6):
        status, r = go(s, "enter", quote="q1", gid=gid)
        if resting(s, "sl"):
            break
    assert resting(s, "sl") and not s.hl_.position and not [v for v in s.hl_.resting.values() if "orig" in v]
    _stop_moved_elsewhere(s)
    status, r = play(s, "enter", quote="q1", gid=gid)
    assert (status, r) == (200, {"done": True, "say": SQ.STOP_CHANGED}), r
    assert s.hl_.resting == {} and s.hl_.position == 0 and own(s).opened("AVAX") is None


def test_modify_order_s_placement_whose_stop_was_modified_elsewhere_is_never_placed(s):
    placed(s)
    gid = "d" * 32
    s.pending_ = {gid: _handed_over(s, gid)}
    status, r = go(s, "modify", key="stop", price="9.9", gid=gid)      # the placement's stop
    assert status == 200 and r.get("id") and resting(s, "sl"), r
    _stop_moved_elsewhere(s, "9.5")
    status, r = play(s, "modify", key="stop", price="9.9", gid=gid)
    assert (status, r["say"]) == (200, NOT_AGAIN + SQ.STOP_CHANGED), r
    assert s.hl_.resting == {} and own(s).opened("AVAX") is None


@pytest.mark.parametrize("kind", ("limit", "market", "modify"))
def test_a_stop_changed_between_the_entry_s_fetch_and_its_relay_is_undone_and_said(s, kind):
    """CODEX ADVERSARIAL REVIEW OF 3e294f1f (high): the stop moved elsewhere after the entry step was given to sign,
    before its relay — refused there (`STOP_CHANGED`), then decided past its expiry through the exits' « confirm
    again » shortcut: ended said, its protections left resting. An entry's refusal goes through the entry's undo: no
    protection of it left, « Stop changed - confirm again » (« Modify order »'s placement: « Cancelled — not placed
    again · Stop changed - confirm again »)."""
    gid, body = "e" * 32, {"quote": "q1"}
    if kind == "market":
        s.desk = Desk()
    if kind == "modify":
        placed(s)
        gid, body = "d" * 32, {"key": "stop", "price": "9.9"}
        s.pending_ = {gid: _handed_over(s, gid)}
    gesture = "modify" if kind == "modify" else "enter"
    for _ in range(6):
        x = getattr(s, "pending_", {}).get(gid)
        if x and x["step"] == "entry":
            break
        go(s, gesture, gid=gid, **body)
    x = s.pending_.pop(gid)
    assert x["step"] == "entry" and fetch(s, x["id"])[0] == 200
    _stop_moved_elsewhere(s)
    status, r = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[:2]
    assert status == 200 and not r.get("done"), r
    status, r = play(s, gesture, gid=gid, **body)
    say = (NOT_AGAIN if kind == "modify" else "") + SQ.STOP_CHANGED
    assert (status, r) == (200, {"done": True, "say": say}), r
    assert s.hl_.resting == {} and s.hl_.position == 0 and own(s).opened("AVAX") is None


def _landed_after_its_stop_changed(s, kind, fill=None, how="moved"):
    """The entry step given to sign, the stop then moved to 9.5 elsewhere (`how` « removed »: cancelled elsewhere), the
    page posting the entry itself — refused at our relay, landed at Hyperliquid; `fill` of the limit filled at once.
    The gesture played to its end."""
    gid, body = "e" * 32, {"quote": "q1"}
    if kind == "market":
        s.desk = Desk()
    if kind == "modify":
        placed(s)
        gid, body = "d" * 32, {"key": "stop", "price": "9.9"}
        s.pending_ = {gid: _handed_over(s, gid)}
    gesture = "modify" if kind == "modify" else "enter"
    for _ in range(6):
        x = getattr(s, "pending_", {}).get(gid)
        if x and x["step"] == "entry":
            break
        go(s, gesture, gid=gid, **body)
    x = s.pending_.pop(gid)
    status, given, _h = fetch(s, x["id"])
    assert x["step"] == "entry" and status == 200
    if how == "removed":
        (oid,) = [k for k, v in s.hl_.resting.items() if v.get("tpsl") == "sl"]
        del s.hl_.resting[oid]
    else:
        _stop_moved_elsewhere(s)
    s.hl_._apply(given["action"])                           # the page posts its signature itself
    if fill:
        lim = next(v for v in s.hl_.resting.values() if "orig" in v)
        s.hl_.fill_rest(D(fill))
        s.hl_.fills[-1]["cloid"] = lim["c"]                  # its fill named by its order, as Hyperliquid names it
    call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})
    return play(s, gesture, gid=gid, **body)


@pytest.mark.parametrize("kind", ("limit", "modify"))
def test_an_entry_resting_after_its_page_posted_it_on_a_changed_stop_is_cancelled_and_said(s, kind):
    """CODEX ADVERSARIAL REVIEW OF 556c77f6 AGAINST THE FRAMING (high; contract R7): the stop moved 10 → 9.5 after the
    limit was given to sign, the relay refusing it, the page posting it all the same — a limit of 1.5 at 10.2 resting
    at a risk of 1.05 for 0.3 confirmed. Its part on the book no longer has the confirmed risk: cancelled, by the
    existing « Cancel » — its stop removed with it, nothing left —, the reason said (« Stop changed - confirm again »,
    « Cancelled — not placed again · Stop changed - confirm again » for « Modify order »'s placement)."""
    status, r = _landed_after_its_stop_changed(s, kind)
    say = (NOT_AGAIN if kind == "modify" else "") + SQ.STOP_CHANGED
    assert (status, r) == (200, {"done": True, "say": say}), r
    assert s.hl_.resting == {} and s.hl_.position == 0 and own(s).opened("AVAX") is None and own(s).sequence() is None


@pytest.mark.parametrize("kind,fill", (("market", None), ("limit", "0.5")))
def test_an_entry_filled_after_its_page_posted_it_on_a_changed_stop_is_recorded_with_the_stop_resting(s, kind, fill):
    """The same, filled — a market entry, or a part of the limit: what filled is the user's position, never closed on our
    own (a close no one confirmed); recorded with the stop actually resting (9.5), the limit's rest cancelled as
    « Cancel » does (its stop kept, the position's Target placed); the reason said."""
    status, r = _landed_after_its_stop_changed(s, kind, fill)
    assert (status, r) == (200, {"done": True, "say": SQ.STOP_CHANGED}), r
    held = D("1.5") if kind == "market" else D(fill)
    assert s.hl_.position == held and not [v for v in s.hl_.resting.values() if "orig" in v]
    assert own(s).opened("AVAX")["stop"] == "9.5" and resting(s, "sl")[0]["px"] == "9.5"
    assert play(s, "close", gid="7" * 32) == (200, {"done": True, "say": "Closed"}) and s.hl_.position == 0


def test_modify_order_without_margin_for_its_new_size_is_refused_at_its_press_the_old_order_whole(s):
    """REVIEW OF 1e44dbb6 (pass 7): « Modify order » cancelled the old limit before anything judged the new one's margin.
    The press judges it as « Place order » does — the new size, at the leverage the placement sets, against the free
    margin and what the old order holds —: the stop moved closer tripling the size without margin, refused at the press,
    nothing sent, the old order whole. THE MARGIN A RESTING ORDER HOLDS, CONFIRMED BY THE SESSION'S OWN READS (Testnet,
    2026-11-23 08:05:43 UTC, account D2 with only the limit resting, no position): accountValue 2.024, withdrawable
    0.020 — Hyperliquid holds margin for a resting order; its cancel gives it back."""
    placed(s)
    before = dict(s.hl_.resting)
    s.hl_.withdrawable = "4.0"
    status, out = play(s, "modify", key="stop", price="10.1")
    assert (status, out) == (409, {"say": "Insufficient margin"}) and s.hl_.sent == [] and s.hl_.resting == before


def test_modify_order_s_liquidation_is_judged_at_the_leverage_its_placement_sets(s):
    """REVIEW OF 1e44dbb6 (pass 7): the account's leverage changed elsewhere to 10× — the placement sets the order's own
    (3×, its record's): judged there, accepted, placed at 3× isolated."""
    placed(s)
    own(s).set_opened("AVAX", dict(own(s).opened("AVAX"), risk="3"))
    s.hl_.leverage = {"type": "isolated", "value": 10}
    assert play(s, "modify", key="stop", price="9.1") == (200, {"done": True, "say": "Order updated"})
    assert s.hl_.leverage == {"type": "isolated", "value": 3}


def test_an_interrupted_placement_says_its_old_order_is_gone(s):
    """REVIEW OF 1e44dbb6 (pass 7): « Modify order »'s placement interrupted (its page gone) and undone by the next
    gesture ended without a word — its page, back, told nothing while the old order is gone: « Cancelled — not placed
    again »."""
    placed(s)
    gid = "d" * 32
    _handed_over(s, gid)
    s.clock_.t += 60
    play(s, "cancel", gid="7" * 32)
    done, say = own(s).ended(gid)
    assert done and say and say.startswith(NOT_AGAIN), say


def test_modify_order_credits_the_old_order_s_margin_at_the_most_prudent_leverage(s):
    """CODEX ADVERSARIAL REVIEW OF 556c77f6 (high; the framing's H6 open — the margin of an order on the book after the
    account's leverage changed): the margin the old order's cancel gives back was estimated at the order's own leverage
    (3×, its record's) while the account's is now 10× — 5.10 credited where 1.53 may be all it frees. Estimated at the
    most prudent of the two, its notional / max(recorded, current): the new limit (3 at 10.2, 3×: 10.20) refused at the
    press with 6.00 free, nothing sent, the old order whole."""
    placed(s)
    before = dict(s.hl_.resting)
    s.hl_.withdrawable = "6.0"
    s.hl_.leverage = {"type": "isolated", "value": 10}
    status, out = play(s, "modify", key="stop", price="10.1")
    assert (status, out) == (409, {"say": "Insufficient margin"}) and s.hl_.sent == [] and s.hl_.resting == before
