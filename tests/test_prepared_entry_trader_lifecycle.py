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


def _resting_partly_filled(tmp_path):
    tn = TN(tmp_path)
    tn.book.ioc_fraction, tn.book.rest_remainder = D("0.5"), True
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    entry = tn.trader._trades()[0]["prop"]["cloid"]
    assert tn.held() == 180 and any(o["cloid"] == entry for o in tn.book.resting.values())
    return tn, entry


def _same_cycle(tn, entry, exit_call):
    """The cycle where the exit leaves also cancels the remainder — the exit never waits for it."""
    n = len(tn.book.calls)
    tn.cycle()
    calls = tn.book.calls[n:]
    cancel = [i for i, c in enumerate(calls) if c["verb"] == "cancel" and c["cloid"] == entry]
    out = [i for i, c in enumerate(calls) if exit_call(c)]
    return cancel, out


def test_a_close_cancels_the_entry_remainder_in_the_same_cycle(tmp_path, sdk_types):
    from tests.test_momentum_close_position import ask_close
    tn, entry = _resting_partly_filled(tmp_path)
    assert ask_close(tn)["ok"]
    cancel, out = _same_cycle(tn, entry, lambda c: c["verb"] == "order" and c["reduce_only"]
                              and c["type"] == {"limit": {"tif": "Ioc"}})
    assert cancel and out                                                    # both leave in this one cycle
    assert not any(o["cloid"] == entry for o in tn.book.resting.values())


def test_a_reduce_cancels_the_entry_remainder_in_the_same_cycle(tmp_path, sdk_types):
    from openinterests.research.momentum_breakout import moves as mv
    from tests.test_swing_target_reduce import ask
    tn, entry = _resting_partly_filled(tmp_path)
    ask(tn, mv.REDUCE, fraction="0.5")
    cancel, out = _same_cycle(tn, entry, lambda c: c["verb"] == "order" and c["reduce_only"]
                              and c["type"] == {"limit": {"tif": "Ioc"}})
    assert cancel and out
    assert not any(o["cloid"] == entry for o in tn.book.resting.values())
