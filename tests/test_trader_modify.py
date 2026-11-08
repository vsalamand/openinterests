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


def test_a_stop_not_modified_with_its_limit_is_cancelled_never_left_at_its_old_price(tmp_path, sdk_types):
    s = scene(tmp_path)
    plan_id = _confirmed(s)
    s.tn.book.reject_modify_child = True
    _ask(s, plan_id, stop="9.9", quantity="166.66")
    for _ in range(2):
        s.tn.cycle()
    assert _log(s, "entry_modified")
    assert [(t, px, sz) for t, px, sz, _ in _book(s)] == [(False, D("10.2"), D("166.66"))]
