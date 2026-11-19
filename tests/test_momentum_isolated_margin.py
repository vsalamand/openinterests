"""ISOLATED MARGIN FOR EVERY NEW POSITION, END TO END (Vincent, 2026-10-08, re-confirmed
2026-10-12; margin.py).

Before the order (the leverage rule of 2026-10-13): the highest whole leverage, at most 10× and the
contract's maximum, whose estimated liquidation lies beyond the stop — under a long's, above a short's —,
its margin covered by the free margin (2 % kept); the contract set in isolated margin on Testnet and READ
BACK; without it, no order. Once the fill is protected: the position's real mode and liquidation read; a
position whose liquidation is not beyond its stop is closed, with an alert. The quote Confirm submitted is unchanged: margin never changes its limit or its size.

The long (`tests/momentum_v3_example.py`): stop 3.18, the order 361 at 3.4569 = $1 247.94. The
short (`tests/test_recommendations_trader.py`): stop 3.70, the order 389 at 3.4431 = $1 339.37.
The double's free margin is $1 000, its max leverage 10×, its markets cross 10× until set.
"""
from __future__ import annotations

from decimal import Decimal

import pytest

from openinterests.research.momentum_breakout import campaign
from openinterests.research.momentum_breakout import margin as mg
from openinterests.research.momentum_breakout import quotes
from tests.momentum_testnet_double import NO_MATCH, _error
from tests.test_momentum_testnet_trader import TN, opened
from tests.test_recommendations_trader import ShortTN
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

D = Decimal


def levers(book):
    return [c for c in book.calls if c["verb"] == "update_leverage"]


def sent_orders(book):
    return [c for c in book.calls if c["verb"] == "order"]


# -- before the order -----------------------------------------------------------------------------

def test_every_new_position_is_isolated_at_the_highest_leverage_beyond_the_stop_read_back_first(
        tmp_path, sdk_types):
    tn = opened(tmp_path)
    verbs = [c["verb"] for c in tn.book.calls]
    assert verbs.index("update_leverage") < verbs.index("order")
    #: 8× would put the liquidation at 3.18399, inside the stop 3.18; 7× puts it at 3.11901
    assert levers(tn.book) == [
        {"verb": "update_leverage", "leverage": 7, "coin": "COINA", "cross": False}]
    [m] = tn.log("margin")
    assert (m["mode"], m["leverage"], m["free"], m["notional"]) == (
        "isolated", 7, "1000", "1247.9409")
    assert D(m["liquidation"]) == mg.liquidation(D("3.4569"), 7, 10) < D("3.18")
    assert tn.held() == 361
    #: the filled position read once protected: isolated, Hyperliquid's liquidation far under the stop
    [c] = tn.log("margin_checked")
    assert (c["mode"], c["holds"], c["stop"]) == ("isolated", True, "3.180")
    assert tn.book.positions["COINA"] == 361 and tn.stops()


def test_the_order_is_exactly_the_confirmed_quote(tmp_path, sdk_types):
    tn = opened(tmp_path)
    q = quotes.last(tn.sc.approval, tn.log("sent")[0]["intention_id"], quotes.CONFIRMED)
    [order] = [o for o in sent_orders(tn.book) if not o["reduce_only"]]
    assert (D(str(order["sz"])), D(str(order["px"]))) == (D(q["qty"]), D(q["limit_px"]))


def test_an_existing_cross_setting_is_never_reused(tmp_path, sdk_types):
    """BRENTOIL reads cross 20× today: a market's setting, whatever it is, is set again before
    the order — never sent on as it is."""
    tn = TN(tmp_path)
    tn.book.max_leverage["COINA"] = 20
    tn.book.leverage["COINA"] = ("cross", 20)
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    #: a 20× contract: 10× puts the liquidation at 3.19098, inside the stop; 9× at 3.15159
    assert levers(tn.book) == [
        {"verb": "update_leverage", "leverage": 9, "coin": "COINA", "cross": False}]
    assert tn.book.leverage["COINA"] == ("isolated", 9) and tn.held() == 361


def test_a_market_already_isolated_at_the_leverage_is_set_again(tmp_path, sdk_types):
    tn = TN(tmp_path)
    tn.book.leverage["COINA"] = ("isolated", 7)
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    assert len(levers(tn.book)) == 1 and tn.held() == 361


@pytest.mark.parametrize("setup,why", [
    (lambda b: setattr(b, "ignore_leverage", True),
     "isolated margin at 7× not confirmed by Testnet: it reads cross 10×"),
    (lambda b: setattr(b, "reject_leverage", "Cannot switch leverage type with open position."),
     "isolated margin at 7× not confirmed by Testnet: it reads cross 10×; "
     "Cannot switch leverage type with open position."),
    (lambda b: b.max_leverage.__setitem__("COINA", 5),
     "the leverage is now 5× isolated, not 7× — confirm again"),
    (lambda b: setattr(b, "withdrawable", D("100")),
     "the $100.00 available to trade does not cover the $1247.94 position even at 7× isolated, 2% kept "
     "— confirm again"),
], ids=["not-read-back", "rejected", "other-leverage", "not-covered"])
def test_no_order_leaves_without_its_isolated_margin(tmp_path, sdk_types, setup, why):
    tn = TN(tmp_path)
    after = "confirm again" in why                      # the free margin or the contract changes after Confirm
    if not after:
        setup(tn.book)
    tn.notify()
    tn.confirm()
    if after:
        setup(tn.book)
    tn.cycle(dt=2)
    assert tn.orders() == [] and tn.held() == 0 and not tn.book.fills
    assert tn.log("no_trade")[-1]["why"] == why
    assert not tn.log("margin")
    #: a refusal before the setting sends nothing at all
    if after:
        assert levers(tn.book) == []


def test_without_a_read_back_no_order(tmp_path, sdk_types):
    tn = TN(tmp_path)
    real = tn.book.http

    def no_active_asset_data(body):
        if body["type"] == "activeAssetData":
            raise TimeoutError("read timed out")
        return real(body)
    tn.book.http = no_active_asset_data
    tn.trader.tx._http = no_active_asset_data
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    assert len(levers(tn.book)) == 1 and tn.orders() == []
    assert tn.log("no_trade")[-1]["why"] == (
        "isolated margin at 7× not confirmed: the setting could not be read back (TimeoutError)")


@pytest.mark.parametrize("reads,said", [
    (("isolated", 5), "it reads isolated 5×"),
    (("cross", 7), "it reads cross 7×"),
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
        f"isolated margin at 7× not confirmed by Testnet: {said}")


# -- a short ------------------------------------------------------------------------------------

def test_a_short_is_isolated_its_liquidation_estimated_above_its_stop(tmp_path, sdk_types):
    s = ShortTN(tmp_path)
    s.confirm()
    s.tn.cycle(dt=2)
    #: 8× would put the liquidation at 3.68904, under the stop 3.70; 7× puts it at 3.74759
    assert levers(s.tn.book) == [
        {"verb": "update_leverage", "leverage": 7, "coin": "COINA", "cross": False}]
    [m] = s.tn.log("margin")
    assert D(m["liquidation"]) == mg.liquidation(D("3.4431"), 7, 10, short=True) > D("3.70")
    s.tn.cycle(dt=11)
    assert s.tn.held() == -389
    [c] = s.tn.log("margin_checked")
    assert (c["mode"], c["holds"]) == ("isolated", True) and D(c["liquidation"]) > D("3.70")


def test_a_short_whose_margin_at_its_leverage_is_not_covered_is_no_trade(tmp_path, sdk_types):
    s = ShortTN(tmp_path)
    s.confirm()
    s.tn.book.withdrawable = D("150")                       # 1339.37 / 7 = $191.34 of margin, $147 usable
    s.tn.cycle(dt=2)
    assert s.tn.orders() == [] and levers(s.tn.book) == []
    assert s.tn.log("no_trade")[-1]["why"] == (
        "the $150.00 available to trade does not cover the $1339.37 position even at 7× isolated, 2% kept "
        "— confirm again")


def test_a_filled_short_whose_reported_liquidation_is_at_its_stop_is_closed(tmp_path, sdk_types):
    s = ShortTN(tmp_path)
    s.tn.book.liq_px = "3.70"                               # reported: AT the stop, not beyond
    s.confirm()
    s.tn.cycle(dt=2)
    s.tn.cycle(dt=11)
    [c] = s.tn.log("margin_checked")
    assert (c["holds"], c["liquidation"]) == (False, "3.70")
    assert s.tn.held() == 0
    assert any("the liquidation 3.7 is at or under the stop 3.7" in m
               and "the position is closed" in m for m in s.tn.sent)


# -- on the position really filled ----------------------------------------------------------------

def test_a_filled_short_whose_reported_liquidation_is_beyond_its_stop_holds(tmp_path, sdk_types):
    s = ShortTN(tmp_path)
    s.tn.book.liq_px = "3.71"                               # reported: just above the stop — beyond it
    s.confirm()
    s.tn.cycle(dt=2)
    s.tn.cycle(dt=11)
    [c] = s.tn.log("margin_checked")
    assert (c["holds"], c["liquidation"]) == (True, "3.71") and s.tn.held() == -389


def test_a_filled_long_whose_reported_liquidation_is_beyond_its_stop_holds(tmp_path, sdk_types):
    tn = TN(tmp_path)
    tn.book.liq_px = "3.17"                  # reported: just under the stop 3.18 — beyond it
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    tn.cycle()
    [c] = tn.log("margin_checked")
    assert (c["holds"], c["liquidation"]) == (True, "3.17") and tn.held() == 361


def test_a_filled_position_liquidated_at_or_inside_its_stop_is_closed(tmp_path, sdk_types):
    tn = TN(tmp_path)
    tn.book.liq_px = "3.20"                  # reported by Hyperliquid: above the stop 3.18
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    tn.cycle()
    [c] = tn.log("margin_checked")
    assert (c["holds"], c["liquidation"]) == (False, "3.20")
    assert tn.held() == 0
    assert any("the liquidation 3.2 is at or above the stop 3.18" in m
               and "the position is closed" in m for m in tn.sent)
    #: no Target sale left resting on a closed position
    assert not [o for o in tn.book.resting.values() if o["trigger"] is None]
    tn.cycle()
    tn.cycle()
    [closed] = tn.log("closed")              # the exit follows, as for any other —
    #: — said as a close for its margin, never « stop crossed before protection » (review of #894)
    assert any("Closed · Liquidation too close" in m for m in tn.sent) and not any("Stop crossed before" in m for m in tn.sent)


def test_a_filled_position_in_cross_margin_is_closed_with_an_alert(tmp_path, sdk_types):
    tn = TN(tmp_path)
    tn.notify()
    tn.confirm()
    #: the setting reads isolated, the position opens cross (an exchange that disagrees)
    tn.book._position = (lambda f: lambda c, n: dict(f(c, n), leverage={"type": "cross",
                                                                      "value": 10}))(
        tn.book._position)
    tn.cycle(dt=2)
    tn.cycle()
    [c] = tn.log("margin_checked")
    assert (c["mode"], c["holds"]) == ("cross", False)
    assert tn.held() == 0
    assert any("the position is in cross margin, not isolated — the position is closed" in m
               for m in tn.sent)
    tn.cycle()
    tn.cycle()
    assert any("Closed · Cross margin" in m for m in tn.sent)


def test_a_margin_close_that_does_not_fill_is_tried_again(tmp_path, sdk_types):
    tn = TN(tmp_path)
    tn.book.liq_px = "3.20"
    real, refused = tn.book.order, []

    def first_close_unmatched(name, is_buy, sz, px, order_type, reduce_only, cloid):
        if reduce_only and "limit" in order_type and not refused:
            refused.append(cloid)
            tn.book.calls.append({"verb": "order", "coin": name, "reduce_only": True})
            return _error(NO_MATCH)
        return real(name, is_buy, sz, px, order_type, reduce_only, cloid)
    tn.book.order = first_close_unmatched
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    assert refused and tn.held() == 361      # the first close unmatched: still held, still protected
    assert tn.stops()
    tn.cycle()
    tn.cycle()
    assert tn.held() == 0
    assert len([l for l in tn.log("close") if l["why"].startswith("margin: ")]) == 2
    #: the alert is said once
    assert sum("the position is closed" in m for m in tn.sent) == 1


def test_an_unreadable_position_is_read_again_next_cycle(tmp_path, sdk_types):
    tn = TN(tmp_path)
    tn.notify()
    tn.confirm()
    real = tn.book._position
    tn.book._position = lambda c, n: {k: v for k, v in real(c, n).items() if k != "leverage"}
    tn.cycle(dt=2)
    tn.cycle()
    #: « not read », written once, never « holds » (swing trader experience mandate, lot 1a)
    assert [c["holds"] for c in tn.log("margin_checked")] == [None] and tn.held() == 361 and tn.stops()
    tn.book._position = real
    tn.cycle()
    assert [c["holds"] for c in tn.log("margin_checked")] == [None, True]


# -- the GO's digest --------------------------------------------------------------------------------

def test_the_margin_module_is_in_the_go_s_digest():
    assert "research/momentum_breakout/margin.py" in campaign.order_path_closure()


def test_a_long_above_1x_without_a_reported_liquidation_is_read_again():
    """Review of #894: only a long at 1× has no liquidation above zero — at 5×, an unreported one is not safe."""
    import pytest as _pytest
    from openinterests.research.momentum_breakout import margin as mg
    pos = {"leverage": {"type": "isolated", "value": 5}, "entryPx": "3.45", "liquidationPx": None}
    with _pytest.raises(ValueError):
        mg.position_fault(pos, stop="3.18")
    assert mg.position_fault(dict(pos, leverage={"type": "isolated", "value": 1}), stop="3.18") is None


def test_a_close_refused_before_any_send_is_not_an_attempt(tmp_path, sdk_types):
    """Review of #894: a close refused before the network (the registry busy) used one of the five tries."""
    from openinterests.research.machine.execution import ExecutionRefusal
    tn = TN(tmp_path)
    tn.book.liq_px = "3.20"
    tn.notify()
    tn.confirm()
    real, n = tn.trader.ex.close_position, []

    def busy(**kw):
        if len(n) < 6:
            n.append(1)
            raise ExecutionRefusal("the registry is busy")
        return real(**kw)
    tn.trader.ex.close_position = busy
    tn.cycle(dt=2)
    for _ in range(7):
        tn.cycle()
    assert not any("not complete after" in m for m in tn.sent)      # never « stalled » for refusals alone
    assert tn.held() == 0
