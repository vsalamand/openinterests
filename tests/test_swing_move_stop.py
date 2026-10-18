"""MOVE STOP, BOTH WAYS — LOT 4 (swing trader experience mandate §1, §7.5, §7.6, D2): the new stop placed and accepted
BEFORE the old one's cancellation is sent, raised as lowered — never an instant without a stop resting —; a stop moved
away from the entry is bounded by the loss it would leave FROM THE ENTRY, within the risk per trade, accepted while it
protects a gain; the R stays on the initial stop."""
from __future__ import annotations

import uuid
from decimal import Decimal as D

from openinterests.research.machine.l4 import registry
from openinterests.research.momentum_breakout import moves as mv
from tests.test_momentum_testnet_trader import opened
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def ask(tn, stop):
    rid = uuid.uuid4().hex
    intention = tn.log("sent")[0]["intention_id"]
    if not hasattr(tn, "requests"):                             # one writer of the register, as the desk is
        tn.requests = registry.Writer(tn.sc.approval / mv.REQUESTS)
    tn.requests.append({"event": mv.STOP_MOVE, "intention_id": intention, "request_id": rid, "stop": str(stop)})
    return rid


def stops(tn):
    return sorted(D(str(o["trigger"])) for o in tn.book.resting.values() if o["trigger"] is not None)


def placed_then_cancelled(tn, before):
    """The book's calls since `before`: the new stop's order, then the old one's cancel — that order."""
    calls = tn.book.calls[before:]
    verbs = [c["verb"] for c in calls if c["verb"] in ("order", "cancel")]
    return verbs


def test_a_stop_raised_then_lowered_is_each_time_placed_before_the_old_one_is_cancelled(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.cycle()
    assert stops(tn) == [D("3.18")]
    n = len(tn.book.calls)
    ask(tn, "3.40")
    tn.cycle()
    assert stops(tn) == [D("3.4")] and placed_then_cancelled(tn, n) == ["order", "cancel"]
    n = len(tn.book.calls)
    ask(tn, "3.25")                                             # lowered, still within the risk per trade
    tn.cycle()
    assert stops(tn) == [D("3.25")] and placed_then_cancelled(tn, n) == ["order", "cancel"]
    for _ in range(3):
        tn.cycle()
    assert stops(tn) == [D("3.25")]                             # fits: never replaced again


def test_a_stop_moved_beyond_the_risk_per_trade_is_refused_with_its_reason(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.cycle()
    rid = ask(tn, "3.00")
    tn.cycle()
    [refused] = [l for l in tn.log("stop_move_refused") if l["request_id"] == rid]
    assert refused["why"].startswith("over the $") and refused["why"].endswith(" risk per trade")
    assert stops(tn) == [D("3.18")]


def test_a_stop_on_the_wrong_side_of_the_price_is_refused(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.cycle()
    ask(tn, "3.60")                                             # above the price 3.45: it would sell at once
    tn.cycle()
    assert "wrong side of the price" in tn.log("stop_move_refused")[0]["why"] and stops(tn) == [D("3.18")]


def test_the_bound_is_the_loss_from_the_entry_zero_while_a_gain_is_protected():
    #: the mandate's example: long entered at 100, price 120, stop moved from 115 to 110 — still a gain: accepted
    assert mv.stop_refusal(short=False, qty=1, entry=100, new=110, mark=120, max_loss=5) is None
    assert mv.stop_refusal(short=False, qty=1, entry=100, new=94, mark=120, max_loss=5) is not None
    assert mv.stop_refusal(short=False, qty=1, entry=100, new=95, mark=120, max_loss=5) is None
    #: a short: its stop above the entry loses; under it, a gain protected
    assert mv.stop_refusal(short=True, qty=1, entry=100, new=104, mark=90, max_loss=5) is None
    assert mv.stop_refusal(short=True, qty=1, entry=100, new=106, mark=90, max_loss=5) is not None
    assert mv.stop_refusal(short=True, qty=1, entry=100, new=92, mark=90, max_loss=5) is None


def test_the_sheet_s_figures_and_the_r_on_the_initial_risk():
    got = mv.stop_after(short=False, qty=2, entry=100, new=110, mark=120, initial_risk=10)
    assert (got["at_stop_after"], got["loss"], got["to_stop_after"], got["initial_risk"]) == (
        D("20"), D("0"), D("-20"), D("10"))
