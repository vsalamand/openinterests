"""THE ONE HORIZON RULE (epic-pre-order-review, technical design 2.0.0, AD-63, AT-4; coach spine AD-52; PRD 4.3
PO-REQ-77 to PO-REQ-80, PO-REQ-106): a target at least one ATR 14 1D from the entry reads swing, a closer one intraday;
with no target, the Profile's style, Swing by default; never the stop nor the chart's unit. Each horizon's windows in
one table, the contract's keys on both."""
from __future__ import annotations

import inspect
from decimal import Decimal as D

import pytest

from openinterests.market import horizon

ENTRY, ATR_1D = D("100"), D("4")


@pytest.mark.parametrize("target", [D("104"), D("96")])
def test_a_target_one_atr_1d_away_reads_swing_long_and_short(target):
    assert horizon.read(target, ENTRY, ATR_1D, None) == (horizon.SWING, horizon.TARGET_FAR)


@pytest.mark.parametrize("target", [D("103.96"), D("96.04")])
def test_a_target_at_0_99_atr_1d_reads_intraday_long_and_short(target):
    assert horizon.read(target, ENTRY, ATR_1D, None) == (horizon.INTRADAY, horizon.TARGET_NEAR)


def test_the_target_decides_whatever_the_profile_s_style():
    assert horizon.read(D("110"), ENTRY, ATR_1D, horizon.INTRADAY) == (horizon.SWING, horizon.TARGET_FAR)
    assert horizon.read(D("101"), ENTRY, ATR_1D, horizon.SWING) == (horizon.INTRADAY, horizon.TARGET_NEAR)


def test_no_target_reads_the_profile_s_style_swing_by_default():
    assert horizon.read(None, ENTRY, ATR_1D, None) == (horizon.SWING, horizon.DEFAULT)
    assert horizon.read(None, ENTRY, ATR_1D, horizon.INTRADAY) == (horizon.INTRADAY, horizon.PROFILE)
    assert horizon.read(None, ENTRY, ATR_1D, horizon.SWING) == (horizon.SWING, horizon.PROFILE)


def test_a_day_s_move_not_read_never_judges_the_target_the_style_reads_instead():
    """UNKNOWN is never FLAT: without the ATR 14 1D the target's distance is not judged."""
    assert horizon.read(D("101"), ENTRY, None, None) == (horizon.SWING, horizon.DEFAULT)
    assert horizon.read(D("101"), ENTRY, None, horizon.INTRADAY) == (horizon.INTRADAY, horizon.PROFILE)


def test_figures_given_as_text_read_as_the_same_decimals():
    assert horizon.read("104", "100", "4", None) == (horizon.SWING, horizon.TARGET_FAR)


def test_an_unknown_style_is_refused():
    with pytest.raises(ValueError):
        horizon.read(None, ENTRY, ATR_1D, "scalp")


def test_never_from_the_stop_nor_the_chart_s_unit_the_rule_reads_four_inputs_only():
    """PO-REQ-79: neither a stop nor a chart unit can reach the rule; changing the chart's unit changes nothing."""
    assert list(inspect.signature(horizon.read).parameters) == ["target", "entry", "atr_1d", "style"]


def test_each_horizon_s_windows_are_the_contract_s():
    """Contract `horizon.windows` (version 3): the same keys on both horizons, and the values that differ."""
    intraday, swing = horizon.WINDOWS[horizon.INTRADAY], horizon.WINDOWS[horizon.SWING]
    assert set(horizon.WINDOWS) == {horizon.INTRADAY, horizon.SWING}
    assert set(intraday) == set(swing) == {"stop_room", "pools", "ahead", "flow", "oi", "flow_alone", "move",
                                           "funding_to_liq_h", "trend_unit", "no_trend_unit", "volatility",
                                           "target_room", "profile", "events_h", "momentum"}
    #: THE RSI DIVERGENCE'S TWO UNITS (contract version 6, design 2.9.0, AD-123): the trade's, then the one above
    assert (intraday["momentum"], swing["momentum"]) == (("1h", "4h"), ("4h", "1d"))
    #: THE MOVE'S WINDOW (design 2.1.0, S2): D9's price move and its volume, G2's move and its open interest
    assert (intraday["move"], swing["move"]) == ("1h", "24h")
    assert intraday["stop_room"] == swing["stop_room"] == "1h"
    assert intraday["pools"] == ("PDH", "PDL", "pivots_1h", "equal_1h")
    assert swing["pools"] == ("PDH", "PDL", "PWH", "PWL", "PMH", "PML", "pivots_4h", "equal_4h")
    assert (intraday["ahead"], swing["ahead"]) == ("1h", "4h")
    assert (intraday["flow"], intraday["oi"], intraday["flow_alone"]) == ("1h", "4h", "1h")
    assert (swing["flow"], swing["oi"], swing["flow_alone"]) == ("4h", "24h", "24h")
    assert (intraday["funding_to_liq_h"], swing["funding_to_liq_h"]) == (24, 72)
    assert (intraday["trend_unit"], intraday["no_trend_unit"]) == ("4h", "4h")
    assert (swing["trend_unit"], swing["no_trend_unit"]) == ("1d", "1d")
    assert (intraday["volatility"], swing["volatility"]) == ("atr1h_median_30d", "volatility_x_90d")
    assert (intraday["target_room"], swing["target_room"]) == ("atr_1d_less_day_range", "atr_1w")
    assert (intraday["profile"], swing["profile"]) == ("day", "week")
    assert (intraday["events_h"], swing["events_h"]) == (24, 7 * 24)
