"""EVENT OR CONDITION, ONE TABLE (Vincent, 2026-10-13): every element the engine, the Builder and Momentum's plans
know is classified — an event (the trigger, never read again) or a condition (read again in the Checklist)."""
from __future__ import annotations

import pytest

from openinterests.research.momentum_breakout import market
from openinterests.research.strategies import roles, words


def test_every_element_and_every_momentum_filter_is_classified():
    assert set(words.LABELS) <= set(roles.ELEMENTS) | {"universe"}
    assert set(market.CRITERIA) == set(roles.MOMENTUM_FILTERS)
    assert set(roles.ELEMENTS.values()) | set(roles.MOMENTUM_FILTERS.values()) <= {roles.EVENT, roles.CONDITION, roles.RETIRED}


@pytest.mark.parametrize("element, comparison, want", [
    ("divergence", "bearish", "event"), ("4h.structure_abc", "confirmed", "event"),
    ("level.condition", "swept_above", "event"), ("level.key", "crossed_up", "event"),
    ("level.key", "closes_above", "condition"), ("daily.rsi", "between", "condition"),
    ("ctx.oi_vs_72h", "rising", "condition"), ("universe", "above", "condition"), ("m.breakout_high", "closes_above", "event")])
def test_events_and_conditions(element, comparison, want):
    assert roles.role({"element": element, "comparison": comparison}) == want


def test_an_element_not_in_the_table_is_an_error_never_a_guess():
    with pytest.raises(KeyError):
        roles.role({"element": "m.new_thing", "comparison": "above"})
