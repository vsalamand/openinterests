"""THE TRADER MODIFIES AN ORDER ON THE BOOK (manual trade mandate §0decies, lot B2): a request from the page is checked
again — nothing filled, not being cancelled, its size the Profile's at the new prices —, then the limit and its attached
stop are modified together by Hyperliquid's modify, each keeping its cloid; the change becomes the trade's (an event of
its record: every reader of its plan reads the new stop and Target), never sent twice; refused, its reason said."""
from __future__ import annotations

from decimal import Decimal as D

from tests.test_asset_page import _confirmed, scene
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _ask(s, plan_id, request="r1", **change):
    from openinterests.research.machine.l4 import registry
    from openinterests.research.momentum_breakout import moves as mv
    f = s.desk._plan(plan_id)
    registry.Writer(s.desk._moves_path()).append({
        "event": mv.ORDER_MODIFY, "intention_id": f["approval"]["intention_id"], "plan_id": plan_id,
        "request_id": request, "at_ms": s.now_ms(), **change})


def _book(s):
    return sorted((o["trigger"] is not None, D(str(o["trigger"] or o["limit"])), D(str(o["sz"])), o["cloid"])
                  for o in s.tn.book.resting.values() if o["coin"] == "AVAX")


def _log(s, event):
    return [l for l in s.log(event)]


def test_a_stop_changed_modifies_the_limit_and_its_stop_together_at_the_profile_s_size(tmp_path, sdk_types):
    from openinterests.research import recommendations as recs
    s = scene(tmp_path)
    plan_id = _confirmed(s)
    before = _book(s)
    _ask(s, plan_id, stop="9.9", quantity="166.66")
    s.tn.cycle()
    after = _book(s)
    #: the same two orders (their cloids), the limit at its price for 166.66, its stop at $9.90 for 166.66
    assert [c for *_, c in after] == [c for *_, c in before]
    assert [(t, px, sz) for t, px, sz, _ in after] == [(False, D("10.2"), D("166.66")), (True, D("9.9"), D("166.66"))]
    [m] = _log(s, "entry_modified")
    assert (m["stop"], D(m["quantity"]), m["request_id"]) == ("9.9", D("166.66"), "r1")
    plan = recs.as_plan(*_record(s, plan_id))
    assert D(str(plan["initial_stop"])) == D("9.9")
    for _ in range(3):
        s.tn.cycle()
    assert _book(s) == after and not _log(s, "entry_cancel")       # the order kept: its size is the sealed one now
    assert len([c for c in s.tn.book.calls if c["verb"] == "modify"]) == 1   # never sent twice


def _record(s, plan_id):
    import json
    from openinterests.research import recommendations as recs
    from openinterests.research.recommendations_telegram import rec_id_of
    f = s.desk._plan(plan_id)
    rid = plan_id
    r = json.loads(recs.path_of(s.root, rid).read_text())
    return r, s.now_ms(), recs.events_of(s.root, rid)


def test_a_filled_part_refuses_the_change_and_sends_nothing(tmp_path, sdk_types):
    s = scene(tmp_path)
    plan_id = _confirmed(s)
    [entry] = [o for o in s.tn.book.resting.values() if not o["reduce_only"] and o["coin"] == "AVAX"]
    s.tn.book.fill_part(entry["cloid"], D("100"), D("10.2"))
    s.tn.cycle()
    _ask(s, plan_id, stop="9.9", quantity="166.66")
    s.tn.cycle()
    [no] = _log(s, "entry_modify_refused")
    assert "filled" in no["why"] and not [c for c in s.tn.book.calls if c["verb"] == "modify"]


def test_a_size_that_is_not_the_profile_s_is_refused(tmp_path, sdk_types):
    s = scene(tmp_path)
    plan_id = _confirmed(s)
    _ask(s, plan_id, stop="9.9", quantity="200")
    s.tn.cycle()
    [no] = _log(s, "entry_modify_refused")
    assert "size" in no["why"] and not [c for c in s.tn.book.calls if c["verb"] == "modify"]


def test_the_exchange_refusing_says_its_reason_and_changes_nothing(tmp_path, sdk_types):
    s = scene(tmp_path)
    plan_id = _confirmed(s)
    before = _book(s)
    s.tn.book.reject_modify = True
    _ask(s, plan_id, stop="9.9", quantity="166.66")
    s.tn.cycle()
    [no] = _log(s, "entry_modify_refused")
    assert "Cannot modify" in no["why"] and _book(s) == before and not _log(s, "entry_modified")


def test_a_target_alone_keeps_the_size_and_the_stop(tmp_path, sdk_types):
    s = scene(tmp_path)
    plan_id = _confirmed(s)
    _ask(s, plan_id, target="13", quantity="250")
    s.tn.cycle()
    [m] = _log(s, "entry_modified")
    assert (m["target"], D(m["quantity"]), m["stop"]) == ("13", D("250"), "10")
    assert [(t, px, sz) for t, px, sz, _ in _book(s)] == [(False, D("10.2"), D("250")), (True, D("10"), D("250"))]


def test_after_the_change_a_fill_is_counted_and_protected_at_the_new_stop(tmp_path, sdk_types):
    s = scene(tmp_path)
    plan_id = _confirmed(s)
    _ask(s, plan_id, stop="9.9", quantity="166.66")
    s.tn.cycle()
    s.fill_at("10.2")
    assert s.held() == D("166.66")
    stops = [(D(str(o["trigger"])), D(str(o["sz"]))) for o in s.tn.book.resting.values()
             if o["coin"] == "AVAX" and o["trigger"] is not None]
    assert stops and all(px == D("9.9") for px, _ in stops) and sum(sz for _, sz in stops) >= D("166.66")


import pytest  # noqa: E402


@pytest.mark.parametrize("lost", ["applied", "not applied"])
def test_a_change_whose_answer_is_lost_is_read_once_reconciled_and_never_sent_again(tmp_path, sdk_types, lost):
    s = scene(tmp_path)
    plan_id = _confirmed(s)
    s.tn.book.modify_lost = lost
    _ask(s, plan_id, stop="9.9", quantity="166.66")
    s.tn.cycle()
    assert not _log(s, "entry_modified") and not _log(s, "entry_modify_refused")   # not read yet
    for _ in range(3):
        s.tn.cycle()
    if lost == "applied":
        [m] = _log(s, "entry_modified")
        assert D(m["quantity"]) == D("166.66")
        assert [(t, px, sz) for t, px, sz, _ in _book(s)] == [(False, D("10.2"), D("166.66")), (True, D("9.9"), D("166.66"))]
    else:
        [no] = _log(s, "entry_modify_refused")
        assert "not applied" in no["why"]
        assert [(t, px, sz) for t, px, sz, _ in _book(s)] == [(False, D("10.2"), D("250")), (True, D("10"), D("250"))]
    assert len([c for c in s.tn.book.calls if c["verb"] == "modify"]) == (1 if lost == "applied" else 0)


def test_the_limit_changed_and_its_stop_refused_goes_back_as_it_was_never_an_entry_without_its_stop(tmp_path, sdk_types):
    """GPT review of 65889511 (BLOCKER), reproduced: the limit modified, its stop refused — the stop was cancelled, the
    entry left active without its attached stop, « done » said. Now the limit goes back to its price and size: the
    order as it was, its stop with it; « not updated », its reason."""
    s = scene(tmp_path)
    plan_id = _confirmed(s)
    before = _book(s)
    s.tn.book.reject_modify_child = True
    _ask(s, plan_id, stop="9.9", quantity="166.66")
    for _ in range(2):
        s.tn.cycle()
    assert not _log(s, "entry_modified")
    [no] = _log(s, "entry_modify_refused")
    assert "as it was" in no["why"], no
    assert [(t, px, sz) for t, px, sz, _ in _book(s)] == [(t, px, sz) for t, px, sz, _ in before]


def test_a_change_going_back_refused_too_cancels_the_whole_order_never_an_entry_without_its_stop(tmp_path, sdk_types):
    """The last resort: the leg accepted cannot go back — the order cancelled whole (its stop with it), alerted."""
    s = scene(tmp_path)
    plan_id = _confirmed(s)
    s.tn.book.reject_modify_child = True
    s.tn.book.reject_modify_from_call = 2
    _ask(s, plan_id, stop="9.9", quantity="166.66")
    for _ in range(3):
        s.tn.cycle()
    assert _book(s) == [] and not _log(s, "entry_modified")
    [no] = _log(s, "entry_modify_refused")
    assert "cancelled" in no["why"], no


def test_a_stop_beyond_the_liquidation_at_the_order_s_leverage_is_refused(tmp_path, sdk_types):
    """Consolidated review of lot B (BLOCKER): a stop moved to $9.00 under a 10× order (liquidation ≈ $9.66) was sent —
    the position closed at its fill. The leverage the order holds must keep the liquidation beyond the new stop."""
    s = scene(tmp_path)
    plan_id = _confirmed(s)
    _ask(s, plan_id, stop="9", quantity="41.66")
    s.tn.cycle()
    [no] = _log(s, "entry_modify_refused")
    assert "liquidation" in no["why"] and not [c for c in s.tn.book.calls if c["verb"] == "modify"], no


def test_a_limit_refused_with_its_stop_accepted_goes_back_as_it_was(tmp_path, sdk_types):
    """The limit refused, its stop accepted: the stop goes back to its price and size — the order as it was."""
    s = scene(tmp_path)
    plan_id = _confirmed(s)
    before = _book(s)
    s.tn.book.reject_modify_parent = True
    _ask(s, plan_id, stop="9.9", quantity="166.66")
    for _ in range(2):
        s.tn.cycle()
    assert _log(s, "entry_modify_refused") and not _log(s, "entry_modified")
    assert [(t, px, sz) for t, px, sz, _ in _book(s)] == [(t, px, sz) for t, px, sz, _ in before]


@pytest.mark.parametrize("filled", ["100", "200"])
def test_a_fill_during_the_change_abandons_it_the_rest_cancelled_what_filled_kept_and_protected(tmp_path, sdk_types,
                                                                                                filled):
    """GPT review of 65889511 (IMPORTANT), reproduced with 200 filled under a change to 166.66: cancelling the rest
    does not undo what filled — the change is abandoned, the rest cancelled, the quantity filled kept, protected
    (no forced reduce without a product decision)."""
    s = scene(tmp_path)
    plan_id = _confirmed(s)
    s.tn.book.fill_before_modify = D(filled)
    _ask(s, plan_id, stop="9.9", quantity="166.66")
    for _ in range(4):
        s.tn.cycle()
    assert s.held() == D(filled), s.held()
    [no] = _log(s, "entry_modify_refused")
    assert "abandoned" in no["why"] and not _log(s, "entry_modified"), no
    assert not [o for o in s.tn.book.resting.values() if o["coin"] == "AVAX" and not o["reduce_only"]]
    stops = [D(str(o["sz"])) for o in s.tn.book.resting.values() if o["coin"] == "AVAX" and o["trigger"] is not None]
    assert sum(stops) >= D(filled)


def test_the_target_alone_never_touches_the_book(tmp_path, sdk_types):
    """Consolidated review of lot B (MINOR; Hyperliquid's own behaviour): the Target is not on the book — changing it
    keeps the order's place: no modify sent, the change the record's."""
    s = scene(tmp_path)
    plan_id = _confirmed(s)
    _ask(s, plan_id, target="13", quantity="250")
    s.tn.cycle()
    assert _log(s, "entry_modified") and not [c for c in s.tn.book.calls if c["verb"] == "modify"]


def test_a_fill_on_the_new_order_before_going_back_abandons_the_change(tmp_path, sdk_types):
    """Adversarial check of the fix itself: the limit accepted, its stop refused, and a part filled on the NEW order
    before going back — going back to 250 would rest more than intended. The change abandoned, the rest cancelled,
    what filled kept and protected."""
    s = scene(tmp_path)
    plan_id = _confirmed(s)
    s.tn.book.reject_modify_child = True
    real = s.tn.book._modify

    once = []

    def modify_then_fill(requests):
        out = real(requests)
        parent = requests[0]["oid"].to_raw()
        if not once and any(o["cloid"] == parent for o in s.tn.book.resting.values()):
            once.append(1)
            s.tn.book.fill_part(parent, D("50"))
        return out
    s.tn.book._modify = modify_then_fill
    _ask(s, plan_id, stop="9.9", quantity="166.66")
    for _ in range(4):
        s.tn.cycle()
    assert s.held() == D("50") and not _log(s, "entry_modified")
    [no] = _log(s, "entry_modify_refused")
    assert "abandoned" in no["why"], no
    assert not [o for o in s.tn.book.resting.values() if o["coin"] == "AVAX" and not o["reduce_only"]]


def test_an_order_cancelled_whole_whose_cancel_did_nothing_is_cancelled_again_until_it_is_gone(tmp_path, sdk_types):
    """Adversarial check of the last resort itself: the change apart, going back refused, and the cancel answered
    while the order still rests — said cancelled, it rested on with its stop apart. The end is the resting order's
    own (`_resting_ends`): sent again until the exchange reads it terminal."""
    s = scene(tmp_path)
    plan_id = _confirmed(s)
    s.tn.book.reject_modify_child = True
    s.tn.book.reject_modify_from_call = 2
    [entry] = [o for o in s.tn.book.resting.values() if not o["reduce_only"] and o["coin"] == "AVAX"]
    s.tn.book.cancel_noop.add(entry["cloid"])
    _ask(s, plan_id, stop="9.9", quantity="166.66")
    s.tn.cycle()
    assert [o for o in s.tn.book.resting.values() if o["coin"] == "AVAX" and not o["reduce_only"]]
    s.tn.book.cancel_noop.discard(entry["cloid"])
    for _ in range(2):
        s.tn.cycle(dt=61)
    assert _book(s) == []


@pytest.mark.parametrize("case", ["both accepted", "limit accepted, stop refused", "limit filled, stop accepted"])
def test_what_filled_during_a_change_is_never_without_a_stop_at_any_cycle(tmp_path, sdk_types, case):
    """Adversarial check of the fill path itself: cancelling a partly filled parent takes its attached stop with it
    (measured) — cancelled at once, what filled rested a cycle without a stop. The established order holds (review
    2026-10-20): the stop for what filled first, then the remainder's end. At every cycle, the stops cover what is
    held; in the end, the change abandoned, no remainder, what filled kept."""
    s = scene(tmp_path)
    plan_id = _confirmed(s)
    filled = D("250") if case == "limit filled, stop accepted" else D("100")
    if case == "limit accepted, stop refused":
        s.tn.book.reject_modify_child = True
    s.tn.book.fill_before_modify = filled
    _ask(s, plan_id, stop="9.9", quantity="166.66")
    for _ in range(5):
        s.tn.cycle()
        covered = sum(D(str(o["sz"])) for o in s.tn.book.resting.values() if o["coin"] == "AVAX" and o["trigger"])
        assert covered >= s.held(), (case, s.held(), covered, _book(s))
    assert s.held() == filled and not _log(s, "entry_modified")
    assert not [o for o in s.tn.book.resting.values() if o["coin"] == "AVAX" and not o["reduce_only"]]


class _Crash(BaseException):
    """The trader stopped between its note and the executor's journal."""


def test_a_change_noted_sent_but_never_journaled_is_not_sent_again_and_is_said_not_sent(tmp_path, sdk_types):
    """Honest mutation replay (the anchor test excluded, as the campaign does): « a change sent is sent again »
    survived — the executor's own guard masked it while a modify awaited its answer. The case it alone covers: a stop
    between the trader's « sent » and the executor's journal. The executor journals BEFORE the call: no line, nothing
    left — never sent again; said « not sent », a terminal answer."""
    s = scene(tmp_path)
    plan_id = _confirmed(s)
    real = s.tn.trader.ex.modify_orders

    def crash(changes):
        raise _Crash()
    s.tn.trader.ex.modify_orders = crash
    _ask(s, plan_id, stop="9.9", quantity="166.66")
    try:
        s.tn.cycle()
    except _Crash:
        pass
    s.tn.trader.ex.modify_orders = real
    for _ in range(2):
        s.tn.cycle()
    assert not [c for c in s.tn.book.calls if c["verb"] == "modify"]
    [no] = _log(s, "entry_modify_refused")
    assert "not sent" in no["why"], no
