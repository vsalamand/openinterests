"""ISOLATED MARGIN FOR EVERY NEW POSITION (Vincent, 2026-10-08; margin.py).

Before the order: the smallest whole leverage the free margin covers, the
estimated liquidation at the safety distance under the stop, the contract set
in isolated margin on Testnet and READ BACK — no order without it. Once the
fill is protected: the position's real mode and liquidation read; a position
without the safety distance is closed.

The plan (`tests/momentum_v3_example.py`): stop 3.18; the order 361 at 3.4569,
$1 247.94; the double's free margin $1 000 by default, its max leverage 10×.
"""
from __future__ import annotations

from decimal import Decimal

import pytest

from openinterests.research.momentum_breakout import margin as mg
from tests.test_momentum_testnet_trader import TN, opened
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

D = Decimal


# -- the rules ------------------------------------------------------------------------------

@pytest.mark.parametrize("notional,free,top,want", [
    ("30", "90.60", 10, 1),                  # covered at 1×: no liquidation above zero
    ("300", "90.60", 10, 4),                 # 300 / (90.60 × 0.98) = 3.38 → 4
    ("88.79", "90.60", 10, 1),               # 90.60 × 0.98 = 88.788 → just over: 2
    ("1247.94", "1000", 10, 2),
    ("1247.94", "100", 10, None),            # 13× needed, the contract allows 10×
    ("30", "0", 10, None),                   # nothing free
])
def test_the_smallest_whole_leverage_the_free_margin_covers(notional, free, top, want):
    if notional == "88.79":
        want = 2
    assert mg.leverage(notional, free, top) == want


def test_the_liquidation_estimate_is_hyperliquid_s_published_formula():
    #: l = 1 / (2 × 10) = 0.05: 100 × (1 − 1/5) / 0.95
    assert mg.liquidation(100, 5, 10) == D(100) * D("0.8") / D("0.95")
    assert mg.liquidation(100, 1, 10) == 0
    assert mg.liquidation(100, 10, 10) == D(100) * D("0.9") / D("0.95")   # 94.7: 5.3 % under


def test_the_safety_distance_is_the_stop_s_own_distance_again_under_the_stop():
    #: entry 100, stop 95: the liquidation at 90 or under
    assert mg.too_close(100, 95, 90) is None
    assert mg.too_close(100, 95, "89.99") is None
    assert mg.too_close(100, 95, "90.01") == (
        "the liquidation 90.01 is 5.0 % under the stop 95, less than the stop's own 5.0 % "
        "under the entry 100")


# -- before the order -----------------------------------------------------------------------

def test_every_new_position_is_isolated_at_the_smallest_leverage_read_back_first(
        tmp_path, sdk_types):
    tn = opened(tmp_path)
    verbs = [c["verb"] for c in tn.book.calls]
    assert verbs.index("update_leverage") < verbs.index("order")
    assert [c for c in tn.book.calls if c["verb"] == "update_leverage"] == [
        {"verb": "update_leverage", "leverage": 2, "coin": "COINA", "cross": False}]
    [m] = tn.log("margin")
    assert (m["mode"], m["leverage"], m["free"], m["notional"]) == (
        "isolated", 2, "1000", "1247.9409")
    assert D(m["liquidation"]) == D("3.4569") * D("0.5") / D("0.95")
    assert tn.held() == 361
    #: the filled position read: isolated, Hyperliquid's liquidation far under the stop
    [c] = tn.log("margin_checked")
    assert (c["mode"], c["holds"], c["stop"]) == ("isolated", True, "3.180")
    assert tn.book.positions["COINA"] == 361 and tn.stops()


@pytest.mark.parametrize("setup,why", [
    (lambda b: setattr(b, "ignore_leverage", True),
     "isolated margin at 2× not confirmed by Testnet: it reads cross 10×"),
    (lambda b: setattr(b, "reject_leverage", "Cannot switch leverage type with open position."),
     "isolated margin at 2× not confirmed by Testnet: it reads cross 10×; "
     "Cannot switch leverage type with open position."),
    (lambda b: setattr(b, "withdrawable", D("160")),
     "the liquidation 3.18399 is at or above the stop 3.18"),
    (lambda b: setattr(b, "withdrawable", D("100")),
     "the free margin $100.00 does not cover the $1247.94 position even at the "
     "contract's 10× maximum"),
], ids=["not-read-back", "rejected", "too-close", "not-covered"])
def test_no_order_leaves_without_its_isolated_margin(tmp_path, sdk_types, setup, why):
    tn = TN(tmp_path)
    setup(tn.book)
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    assert tn.orders() == [] and tn.held() == 0
    assert tn.log("no_trade")[-1]["why"].startswith(why), tn.log("no_trade")[-1]["why"]
    assert not tn.log("margin")


def test_too_close_names_both_distances_and_the_leverage(tmp_path, sdk_types):
    tn = TN(tmp_path)
    tn.book.withdrawable = D("160")          # 1247.94 / 156.8 → 8×: liquidation 3.18399
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    why = tn.log("no_trade")[-1]["why"]
    assert why.endswith("less than the stop's own 8.0 % under the entry 3.4569, at 8× isolated")


# -- on the position really filled ------------------------------------------------------------

def test_a_filled_position_without_the_safety_distance_is_closed(tmp_path, sdk_types):
    tn = TN(tmp_path)
    tn.book.liq_px = "3.10"                  # reported by Hyperliquid: 0.08 under the stop
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    tn.cycle()
    [c] = tn.log("margin_checked")
    assert (c["holds"], c["liquidation"]) == (False, "3.10")
    assert tn.held() == 0
    assert any("the liquidation 3.1 is 2.3 % under the stop 3.18" in s
               and "the position is closed" in s for s in tn.sent)
    #: no Target sale left resting on a closed position
    assert not [o for o in tn.book.resting.values() if o["trigger"] is None]


def test_a_filled_position_in_cross_margin_is_closed(tmp_path, sdk_types):
    tn = TN(tmp_path)
    tn.notify()
    tn.confirm()
    real = tn.book.update_leverage
    #: the setting reads isolated, the position opens cross (an exchange that disagrees)
    tn.book.update_leverage = lambda lev, name, cross: (
        real(lev, name, cross), tn.book.leverage.__setitem__(name, ("isolated", lev)))[0]
    tn.book._position = (lambda f: lambda c, n: dict(f(c, n), leverage={"type": "cross",
                                                                      "value": 10}))(
        tn.book._position)
    tn.cycle(dt=2)
    tn.cycle()
    [c] = tn.log("margin_checked")
    assert (c["mode"], c["holds"]) == ("cross", False)
    assert tn.held() == 0


@pytest.mark.parametrize("reads,said", [
    (("isolated", 5), "it reads isolated 5×"),
    (("cross", 2), "it reads cross 2×"),
], ids=["other-leverage", "cross-same-leverage"])
def test_the_read_back_must_be_both_isolated_and_the_leverage_chosen(
        tmp_path, sdk_types, reads, said):
    tn = TN(tmp_path)
    real = tn.book.update_leverage

    def answers_ok_sets_other(lev, name, cross):
        out = real(lev, name, cross)
        tn.book.leverage[name] = reads
        return out
    tn.book.update_leverage = answers_ok_sets_other
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    assert tn.orders() == []
    assert tn.log("no_trade")[-1]["why"] == (
        f"isolated margin at 2× not confirmed by Testnet: {said}")
