"""THE EXECUTOR'S SCENE OF A RESTING LIMIT (Mainnet readiness plan, M3, lot P1; ratified by Vincent 2026-10-19).

The plan expects no change to `machine/execution.py`: a limit that rests is already representable (SUBMITTED or
PARTIAL, `open` at the exchange, fills accumulated by `oid` at each reconciliation). This scene proves it, on the
executor as it is: « rests · successive fills · a cancel crossed by a fill · a cancel without answer during Close ».
"""
from __future__ import annotations

import pytest

from openinterests.research.machine import execution as X
from tests.test_execution_core import BOUNDARY, FakeExchange, _in_service

COIN = "ETH"


@pytest.fixture
def core(tmp_path):
    x = FakeExchange()
    return _in_service(X.Journal(tmp_path / "orders.jsonl"), x), x


def _book(e):
    state = X._derive(e.journal.read())
    return state["exposure"].get(COIN, 0.0), state["orders"]


def _rests(e, x, qty=3.0):
    """A limit accepted RESTING: an `oid`, no fill in the answer."""
    cloid = e.open_position(coin=COIN, side=1, qty=qty, boundary=BOUNDARY)["cloid"]
    oid = x.oids[cloid]
    x.open_rows, x.positions, x.fills = [{"oid": oid, "coin": COIN, "qty": qty}], [], []
    return cloid, oid


def _filled(x, oid, *parts, rest):
    x.fills = [{"oid": oid, "coin": COIN, "qty": q} for q in parts]
    x.positions = [{"coin": COIN, "net": sum(parts)}] if parts else []
    x.open_rows = [{"oid": oid, "coin": COIN, "qty": rest}] if rest else []


def test_a_resting_limit_then_successive_fills_are_each_counted(core):
    e, x = core
    cloid, oid = _rests(e, x)
    e.reconcile()
    net, orders = _book(e)
    assert net == 0.0 and orders[cloid]["phase"] == X.SUBMITTED and orders[cloid]["closed"] is None  # it rests
    _filled(x, oid, 1.0, rest=2.0)
    e.reconcile()
    net, orders = _book(e)
    assert net == 1.0 and orders[cloid]["phase"] == X.PARTIAL                    # each quantity filled is counted
    _filled(x, oid, 1.0, 1.5, rest=0.5)
    e.reconcile()
    assert _book(e)[0] == 2.5
    e.reconcile()                                                                # idempotent: facts, never deltas
    assert _book(e)[0] == 2.5


def test_a_cancel_crossed_by_a_fill_counts_the_fill_and_its_answer_proves_nothing(core):
    e, x = core
    cloid, oid = _rests(e, x)
    _filled(x, oid, 1.0, rest=2.0)
    e.reconcile()
    assert e.cancel_order(cloid)["outcome"] == "accepted"
    order = _book(e)[1][cloid]
    assert order["phase"] == X.PARTIAL and order["closed"] is None               # the answer is not a cancellation
    _filled(x, oid, 1.0, 0.5, rest=0)                                            # a fill crossed the cancel
    x.says(cloid, "canceled")
    e.reconcile()
    net, orders = _book(e)
    assert net == 1.5 and orders[cloid]["phase"] != X.PARTIAL                    # counted, then terminal


def test_a_cancel_without_answer_during_close_blocks_new_exposure_never_the_exit(core):
    e, x = core
    cloid, oid = _rests(e, x)
    _filled(x, oid, 2.0, rest=1.0)
    e.reconcile()
    x.cancel_outcome = "unknown"
    with pytest.raises(X.ExecutionRefusal, match="INDÉTERMINÉE"):
        e.cancel_order(cloid)
    assert COIN in X._derive(e.journal.read())["undetermined_coins"]
    with pytest.raises(X.ExecutionRefusal, match="INDÉTERMINÉ"):
        e.open_position(coin=COIN, side=1, qty=1.0, boundary=BOUNDARY + 1)
    sent = len(x.placed)
    assert e.close_position(coin=COIN, boundary=BOUNDARY + 2)["outcome"] == "accepted"
    [close] = x.placed[sent:]
    assert close["reduce_only"] is True and close["side"] == -1 and close["qty"] == 2.0   # sized on the fresh read
