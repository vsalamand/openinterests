"""ISOLATED MARGIN FOR EVERY NEW POSITION, END TO END (Vincent, 2026-10-08, re-confirmed
2026-10-12; margin.py).

Before the order: the smallest whole leverage the free margin covers (2 % kept), the estimated
liquidation at the safety distance from the stop — a long's and a short's — the contract set in
isolated margin on Testnet and READ BACK; without it, no order. Once the fill is protected: the
position's real mode and liquidation read; a position without the safety distance is closed, with
an alert. The quote Confirm submitted is unchanged: margin never changes its limit or its size.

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

def test_every_new_position_is_isolated_at_the_smallest_leverage_read_back_first(
        tmp_path, sdk_types):
    tn = opened(tmp_path)
    verbs = [c["verb"] for c in tn.book.calls]
    assert verbs.index("update_leverage") < verbs.index("order")
    assert levers(tn.book) == [
        {"verb": "update_leverage", "leverage": 2, "coin": "COINA", "cross": False}]
    [m] = tn.log("margin")
    assert (m["mode"], m["leverage"], m["free"], m["notional"]) == (
        "isolated", 2, "1000", "1247.9409")
    assert D(m["liquidation"]) == mg.liquidation(D("3.4569"), 2, 10)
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
    assert levers(tn.book) == [
        {"verb": "update_leverage", "leverage": 2, "coin": "COINA", "cross": False}]
    assert tn.book.leverage["COINA"] == ("isolated", 2) and tn.held() == 361


def test_a_market_already_isolated_at_the_leverage_is_set_again(tmp_path, sdk_types):
    tn = TN(tmp_path)
    tn.book.leverage["COINA"] = ("isolated", 2)
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    assert len(levers(tn.book)) == 1 and tn.held() == 361


@pytest.mark.parametrize("setup,why", [
    (lambda b: setattr(b, "ignore_leverage", True),
     "isolated margin at 2× not confirmed by Testnet: it reads cross 10×"),
    (lambda b: setattr(b, "reject_leverage", "Cannot switch leverage type with open position."),
     "isolated margin at 2× not confirmed by Testnet: it reads cross 10×; "
     "Cannot switch leverage type with open position."),
    (lambda b: setattr(b, "withdrawable", D("160")),
     "the liquidation 3.18399 is at or above the stop 3.18, less than the stop's own 8.0 % from "
     "the entry 3.4569, at 8× isolated"),
    (lambda b: setattr(b, "withdrawable", D("100")),
     "the free margin $100.00 does not cover the $1247.94 position even at the contract's 10× "
     "maximum, 2 % kept — confirm again"),
], ids=["not-read-back", "rejected", "too-close", "not-covered"])
def test_no_order_leaves_without_its_isolated_margin(tmp_path, sdk_types, setup, why):
    tn = TN(tmp_path)
    if "free margin" not in why:
        setup(tn.book)
    tn.notify()
    tn.confirm()
    if "free margin" in why:                            # the free margin falls after Confirm (2026-10-13)
        setup(tn.book)
    tn.cycle(dt=2)
    assert tn.orders() == [] and tn.held() == 0 and not tn.book.fills
    assert tn.log("no_trade")[-1]["why"] == why
    assert not tn.log("margin")
    #: a refusal before the setting sends nothing at all
    if "liquidation" in why or "free margin" in why:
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
        "isolated margin at 2× not confirmed: the setting could not be read back (TimeoutError)")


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


# -- a short ------------------------------------------------------------------------------------

def test_a_short_is_isolated_its_liquidation_estimated_above_its_stop(tmp_path, sdk_types):
    s = ShortTN(tmp_path)
    s.confirm()
    s.tn.cycle(dt=2)
    assert levers(s.tn.book) == [
        {"verb": "update_leverage", "leverage": 2, "coin": "COINA", "cross": False}]
    [m] = s.tn.log("margin")
    assert D(m["liquidation"]) == mg.liquidation(D("3.4431"), 2, 10, short=True) > D("3.70")
    s.tn.cycle(dt=11)
    assert s.tn.held() == -389
    [c] = s.tn.log("margin_checked")
    assert (c["mode"], c["holds"]) == ("isolated", True) and D(c["liquidation"]) > D("3.70")


def test_a_short_whose_liquidation_would_sit_under_its_stop_is_no_trade(tmp_path, sdk_types):
    s = ShortTN(tmp_path)
    s.tn.book.withdrawable = D("150")                       # 1339.37 / 147 → 10×: 3.60706
    s.confirm()
    s.tn.cycle(dt=2)
    assert s.tn.orders() == [] and levers(s.tn.book) == []
    assert s.tn.log("no_trade")[-1]["why"] == (
        "the liquidation 3.60706 is at or under the stop 3.7, less than the stop's own 7.5 % from "
        "the entry 3.4431, at 10× isolated")


def test_a_filled_short_too_close_to_its_reported_liquidation_is_closed(tmp_path, sdk_types):
    s = ShortTN(tmp_path)
    s.tn.book.liq_px = "3.75"                               # reported: 0.05 above the stop
    s.confirm()
    s.tn.cycle(dt=2)
    s.tn.cycle(dt=11)
    [c] = s.tn.log("margin_checked")
    assert (c["holds"], c["liquidation"]) == (False, "3.75")
    assert s.tn.held() == 0
    assert any("the liquidation 3.75 is 1.4 % above the stop 3.7" in m
               and "the position is closed" in m for m in s.tn.sent)


# -- on the position really filled ----------------------------------------------------------------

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
    assert any("the liquidation 3.1 is 2.3 % under the stop 3.18" in m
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
    tn.book.liq_px = "3.10"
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
    assert not tn.log("margin_checked") and tn.held() == 361 and tn.stops()
    tn.book._position = real
    tn.cycle()
    assert [c["holds"] for c in tn.log("margin_checked")] == [True]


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
    tn.book.liq_px = "3.10"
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
