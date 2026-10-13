"""THE ISOLATED MARGIN'S RULES, ON VALUES (Vincent, 2026-10-08, re-confirmed 2026-10-12; margin.py).

Pure: no book, no clock, no SDK — carried by the mutation harness (`scripts/mutate_execution.py`),
which kills its margin mutations here. The trader's end-to-end scenes are in
`tests/test_momentum_isolated_margin.py`.
"""
from __future__ import annotations

from decimal import Decimal

import pytest

from openinterests.research.momentum_breakout import margin as mg

D = Decimal


def published(price, lev, max_lev, side):
    """Hyperliquid's published isolated liquidation (docs, « Liquidations »), written out apart:
    `price − side × margin_available / size / (1 − l × side)`, `margin_available` the isolated
    margin less the maintenance margin, `l = 1 / maintenance leverage`, the maintenance margin half
    the initial margin at the contract's max leverage. Per unit of size."""
    price = D(str(price))
    l = D(1) / (2 * D(max_lev))
    available = price / D(lev) - price * l
    return price - side * available / (1 - l * side)


# -- the leverage ---------------------------------------------------------------------------------

@pytest.mark.parametrize("notional,free,top,want", [
    ("30", "90.60", 10, 1),                  # covered at 1×
    ("300", "90.60", 10, 4),                 # 300 / (90.60 × 0.98 = 88.788) = 3.38 → 4
    ("88.788", "90.60", 10, 1),              # exactly the 98 %: 1×
    ("88.79", "90.60", 10, 2),               # just over: 2×
    ("1247.94", "1000", 10, 2),
    ("1247.94", "100", 10, None),            # 12.7× needed, the contract allows 10×
    ("1247.94", "100", 20, 13),
    ("30", "0", 10, None),                   # nothing free
    ("30", "-5", 10, None),
    ("30", "100", 0, None),                  # the contract's maximum unread
])
def test_the_smallest_whole_leverage_the_free_margin_covers(notional, free, top, want):
    assert mg.leverage(notional, free, top) == want


def test_two_percent_of_the_free_margin_is_kept():
    #: $100 free: $98 may be margin, $2 are kept for the fee and the move before the fill
    assert mg.HEADROOM == D("0.98")
    assert mg.leverage("98", "100", 10) == 1
    assert mg.leverage("98.01", "100", 10) == 2
    assert mg.leverage("980", "100", 10) == 10
    assert mg.leverage("980.01", "100", 10) is None


# -- the liquidation estimate -------------------------------------------------------------------

@pytest.mark.parametrize("lev", [1, 2, 3, 5, 8, 10])
@pytest.mark.parametrize("max_lev", [10, 20, 50])
def test_the_estimate_is_hyperliquid_s_published_formula_for_a_long_and_a_short(lev, max_lev):
    if lev > max_lev:
        return
    #: equal to the 20th decimal (the two are written apart, so their roundings differ)
    assert abs(mg.liquidation("3.4569", lev, max_lev) - max(D(0), published("3.4569", lev, max_lev, 1))) < D("1e-20")
    assert abs(mg.liquidation("3.4431", lev, max_lev, short=True)
               - published("3.4431", lev, max_lev, -1)) < D("1e-20")


def test_the_estimate_by_hand():
    #: l = 1 / (2 × 10) = 0.05. A long: 100 × (1 − 1/5) / 0.95 = 84.21; a short: 100 × (1 + 1/5) / 1.05
    assert mg.liquidation(100, 5, 10) == D(100) * D("0.8") / D("0.95")
    assert mg.liquidation(100, 5, 10, short=True) == D(100) * D("1.2") / D("1.05")
    #: at 1× a long has no liquidation above zero; a short is liquidated near twice its entry
    assert mg.liquidation(100, 1, 10) == 0
    assert mg.liquidation(100, 1, 10, short=True) == D(200) / D("1.05")
    #: a short's liquidation is ABOVE its entry, a long's UNDER
    assert mg.liquidation(100, 10, 10, short=True) > 100 > mg.liquidation(100, 10, 10)


# -- the safety distance --------------------------------------------------------------------------

def test_the_safety_distance_for_a_long():
    #: entry 100, stop 95: the liquidation at 90 or under
    assert mg.too_close(100, 95, 90) is None
    assert mg.too_close(100, 95, "89.99") is None
    assert mg.too_close(100, 95, "90.01") == (
        "the liquidation 90.01 is 5.0 % under the stop 95, less than the stop's own 5.0 % "
        "from the entry 100")
    assert mg.too_close(100, 95, 96).startswith("the liquidation 96 is at or above the stop 95")


def test_the_safety_distance_for_a_short():
    #: entry 100, stop 105: the liquidation at 110 or above
    assert mg.too_close(100, 105, 110, short=True) is None
    assert mg.too_close(100, 105, "110.01", short=True) is None
    assert mg.too_close(100, 105, "109.99", short=True) == (
        "the liquidation 109.99 is 5.0 % above the stop 105, less than the stop's own 5.0 % "
        "from the entry 100")
    #: a liquidation on the wrong side of a short's stop is never far enough, however far
    assert mg.too_close(100, 105, 50, short=True).startswith(
        "the liquidation 50 is at or under the stop 105")
    #: and a long's liquidation above its stop neither
    assert mg.too_close(100, 95, 150) is not None


# -- before the order: set, then read back --------------------------------------------------------

class Exchange:
    """A market whose setting reads cross 20× until set — an existing setting never reused."""

    def __init__(self, reads=None, answer=None, raises=None):
        self.state = ("cross", 20)
        self.calls = []
        self.reads, self.answer, self.raises = reads, answer, raises

    def set(self, coin, lev):
        self.calls.append(("set", coin, lev))
        if self.raises:
            raise self.raises
        self.state = ("isolated", lev)
        return self.answer or {"outcome": "accepted"}

    def read(self, coin):
        self.calls.append(("read", coin))
        if self.reads == "raise":
            raise KeyError("leverage")
        return self.reads or self.state


def isolate(ex, **over):
    #: the Momentum example: 361 at 3.4569 = $1 247.94, stop 3.18, $1 000 free, the contract's 10×
    kw = dict(coin="COINA", notional=D("1247.9409"), limit=D("3.4569"), stop=D("3.18"),
              short=False, free=D("1000"), max_leverage=10, set_leverage=ex.set,
              read_leverage=ex.read)
    kw.update(over)
    return mg.isolate(**kw)


def test_isolated_at_the_smallest_leverage_set_then_read_back():
    ex = Exchange()
    got, why = isolate(ex)
    assert why == "" and ex.calls == [("set", "COINA", 2), ("read", "COINA")]
    assert (got["mode"], got["leverage"]) == ("isolated", 2)
    assert got["liquidation"] == mg.liquidation(D("3.4569"), 2, 10)


def test_an_existing_setting_is_never_reused():
    #: the market already reads isolated at the very leverage chosen: it is set again all the same
    ex = Exchange()
    ex.state = ("isolated", 2)
    assert isolate(ex)[1] == "" and ex.calls[0] == ("set", "COINA", 2)
    #: a market that stays cross 20× (BRENTOIL's reading) is no order
    ex = Exchange(reads=("cross", 20))
    got, why = isolate(ex)
    assert got is None and why == "isolated margin at 2× not confirmed by Testnet: it reads cross 20×"


@pytest.mark.parametrize("reads,said", [
    (("isolated", 5), "it reads isolated 5×"),
    (("cross", 2), "it reads cross 2×"),
], ids=["other-leverage", "cross-same-leverage"])
def test_the_read_back_must_be_both_isolated_and_the_leverage_chosen(reads, said):
    got, why = isolate(Exchange(reads=reads))
    assert got is None and why == f"isolated margin at 2× not confirmed by Testnet: {said}"


def test_without_a_read_back_no_order():
    got, why = isolate(Exchange(reads="raise"))
    assert got is None and why == (
        "isolated margin at 2× not confirmed: the setting could not be read back (KeyError)")


def test_a_refused_or_failed_setting_is_judged_by_its_read_back_and_said():
    ex = Exchange(reads=("cross", 20), answer={"outcome": "rejected", "why": "Insufficient margin"})
    assert isolate(ex)[1] == ("isolated margin at 2× not confirmed by Testnet: it reads cross 20×; "
                              "Insufficient margin")
    ex = Exchange(raises=RuntimeError("no key"))
    got, why = isolate(ex)
    assert got is None and why == ("isolated margin at 2× not confirmed by Testnet: it reads cross "
                                   "20×; RuntimeError")


def test_no_fit_is_no_trade_and_nothing_is_set():
    ex = Exchange()
    got, why = isolate(ex, free=D("100"))
    assert got is None and ex.calls == []
    assert why == ("the free margin $100.00 does not cover the $1247.94 position even at the "
                   "contract's 10× maximum, 2 % kept")


def test_a_liquidation_too_close_is_no_trade_before_anything_is_set():
    ex = Exchange()
    got, why = isolate(ex, free=D("160"))           # 1247.94 / 156.8 → 8×: liquidation 3.18399
    assert got is None and ex.calls == []
    assert why == ("the liquidation 3.18399 is at or above the stop 3.18, less than the stop's own "
                   "8.0 % from the entry 3.4569, at 8× isolated")


def test_a_short_s_safety_distance_is_checked_before_the_order():
    #: a short of 389 at 3.4431 = $1 339.37, stop 3.70: 2× → liquidation 4.9187, far above
    ex = Exchange()
    got, why = isolate(ex, notional=D("1339.3659"), limit=D("3.4431"), stop=D("3.70"), short=True)
    assert why == "" and got["liquidation"] == mg.liquidation(D("3.4431"), 2, 10, short=True)
    #: $150 free → 10×: the liquidation 3.4431 × 1.1 / 1.05 = 3.607 is UNDER the stop 3.70
    ex = Exchange()
    got, why = isolate(ex, notional=D("1339.3659"), limit=D("3.4431"), stop=D("3.70"), short=True,
                       free=D("150"))
    assert got is None and ex.calls == []
    assert why.startswith("the liquidation 3.60706 is at or under the stop 3.7") and \
        why.endswith("at 10× isolated")


# -- after the fill -------------------------------------------------------------------------------

def position(mode="isolated", liq="1.8", entry="3.45", szi="361"):
    return {"coin": "COINA", "szi": szi, "entryPx": entry, "liquidationPx": liq,
            "leverage": {"type": mode, "value": 2}}


def test_a_filled_position_holds_isolated_at_the_safety_distance():
    assert mg.position_fault(position(), stop=D("3.18")) is None
    at_1x = dict(position(liq=None), leverage={"type": "isolated", "value": 1})
    assert mg.position_fault(at_1x, stop=D("3.18")) is None                 # a long at 1× has none above zero
    assert mg.position_fault(position(liq="4.9", szi="-389"), stop=D("3.70"), short=True) is None


def test_a_filled_position_in_cross_margin_is_a_fault():
    assert mg.position_fault(position(mode="cross"), stop=D("3.18")) == (
        "the position is in cross margin, not isolated")


def test_a_filled_position_too_close_to_its_liquidation_is_a_fault():
    assert mg.position_fault(position(liq="3.10"), stop=D("3.18")) == (
        "the liquidation 3.1 is 2.3 % under the stop 3.18, less than the stop's own 7.8 % "
        "from the entry 3.45")
    assert mg.position_fault(position(liq="3.80", szi="-389"), stop=D("3.70"), short=True) == (
        "the liquidation 3.8 is 2.9 % above the stop 3.7, less than the stop's own 7.2 % "
        "from the entry 3.45")


def test_a_short_without_a_reported_liquidation_is_unread_not_safe():
    with pytest.raises(ValueError):
        mg.position_fault(position(liq=None, szi="-389"), stop=D("3.70"), short=True)
