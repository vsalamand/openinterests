"""THE LIFE OF A PREPARED ENTRY IN THE TRADER (Mainnet readiness plan, M3, lot P2; ratified by Vincent 2026-10-19).

An entry that rests can be filled in parts and outlive the position it opened. AT ANY EXIT, THE REMAINDER IS CANCELLED
IN THE SAME CYCLE: today `_exit` cancels only the reduce-only orders (`trader.py`, « cancel what is left »), so a
remainder of the entry would survive the exit and could fill after it — re-opening a position nobody protects.
"""
from __future__ import annotations

from decimal import Decimal as D

from tests.test_momentum_testnet_trader import TN
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture


def test_at_the_exit_the_entry_remainder_still_resting_is_cancelled(tmp_path, sdk_types):
    tn = TN(tmp_path)
    tn.book.ioc_fraction, tn.book.rest_remainder = D("0.5"), True
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    entry = tn.trader._trades()[0]["prop"]["cloid"]
    assert tn.held() == 180 and any(o["cloid"] == entry for o in tn.book.resting.values())     # the remainder rests
    tn.tick("3.10")                                                                         # through the stop
    tn.cycle()
    assert tn.held() == 0
    tn.cycle()
    assert [c for c in tn.book.calls if c["verb"] == "cancel" and c["cloid"] == entry]
    assert not any(o["cloid"] == entry for o in tn.book.resting.values())                   # nothing re-opens
