"""MOVE TARGET AND REDUCE — LOT 4 (swing trader experience mandate §2, D2): the Target moved either way — the sale
resting cancelled, the new one placed only once none is read resting: never two —; a reduce by quarters, reduce-only,
then the stop resized (the new first) and the Target placed again for the rest; no « not resting » alert for a sale a
gesture cancelled."""
from __future__ import annotations

import uuid
from decimal import Decimal as D

from openinterests.research.machine.l4 import registry
from openinterests.research.momentum_breakout import moves as mv
from tests.test_momentum_testnet_trader import opened
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def ask(tn, event, **body):
    if not hasattr(tn, "requests"):
        tn.requests = registry.Writer(tn.sc.approval / mv.REQUESTS)
    tn.requests.append({"event": event, "intention_id": tn.log("sent")[0]["intention_id"],
                        "request_id": uuid.uuid4().hex, **body})


def targets(tn):
    return sorted((D(str(o["limit"])), o["sz"]) for o in tn.book.resting.values()
                  if o["trigger"] is None and o["reduce_only"])


def stops(tn):
    return sorted((D(str(o["trigger"])), o["sz"]) for o in tn.book.resting.values() if o["trigger"] is not None)


def test_the_target_moved_is_cancelled_then_placed_again_never_two(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.cycle()
    [(before, size)] = targets(tn)
    ask(tn, mv.TARGET_MOVE, target="3.80")
    seen = []
    for _ in range(4):
        tn.cycle()
        seen.append(len(targets(tn)))
    assert max(seen) <= 1 and targets(tn) == [(D("3.8"), size)] and before != D("3.8")
    assert not [m for m in tn.sent if "Target sale not resting" in m]


def test_a_target_on_the_wrong_side_of_the_price_is_refused(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.cycle()
    kept = targets(tn)
    ask(tn, mv.TARGET_MOVE, target="3.40")
    tn.cycle()
    assert "wrong side of the price" in tn.log("target_move_refused")[0]["why"] and targets(tn) == kept


def test_a_reduce_by_half_sells_reduce_only_resizes_the_stop_and_the_target(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.cycle()
    assert tn.held() == 361
    n = len(tn.book.calls)
    ask(tn, mv.REDUCE, fraction="0.5")
    for _ in range(4):
        tn.cycle()
    sale = [c for c in tn.book.calls[n:] if c["verb"] == "order" and c["reduce_only"] and c["type"] == {
        "limit": {"tif": "Ioc"}}]
    assert [c["sz"] for c in sale] == [180.0] and tn.held() == 181
    assert stops(tn) == [(D("3.18"), D("181"))]
    assert [sz for _, sz in targets(tn)] == [D("181")]
    assert not [m for m in tn.sent if "Target sale not resting" in m]


def test_a_reduce_is_by_quarters(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.cycle()
    ask(tn, mv.REDUCE, fraction="0.3")
    tn.cycle()
    assert tn.log("reduce_refused")[0]["why"] == "a reduce is by quarters" and tn.held() == 361
