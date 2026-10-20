"""HOW TO ENTER, ON THE VERSION (Mainnet readiness plan, M3, lot P3): the entry's `order`. Absent, at once — today's
entry, every version before unchanged (the eleven initial configurations, Momentum, the two routes). A limit by one
rule: at B (a structure), the trigger's level frozen at Confirm (a trigger entry), N % beyond the confirmation close."""
from __future__ import annotations

import pytest

from openinterests.research.strategies import document as doc
from tests.test_strategies_configuration import route_a, route_b


def _with(d, order):
    d["result"]["composition"]["entry"]["order"] = order
    return d


def test_without_an_order_every_version_is_unchanged():
    assert doc.validate(route_a(), editable=True) == [] and doc.validate(route_b(), editable=True) == []


@pytest.mark.parametrize("route, order", [
    (route_a, {"kind": "limit", "price": "under_close", "pct": "0.01"}),        # A · a pullback limit at the confirmation
    (route_b, {"kind": "limit", "price": "at_b"}),                              # C · at B, placed at the trigger close
    (route_b, {"kind": "limit", "price": "breakout_level"}),                    # C · the trigger's level, frozen at Confirm
    (route_b, {"kind": "limit", "price": "under_close", "pct": "0.005"}),
])
def test_a_limit_by_its_rule_is_a_valid_version(route, order):
    assert doc.validate(_with(route(), order), editable=True) == []


@pytest.mark.parametrize("route, order, why", [
    (route_a, {"kind": "once"}, "at once is the order's absence"),
    (route_a, {"kind": "limit", "price": "at_b"}, "« at B » needs a structure"),
    (route_a, {"kind": "limit", "price": "breakout_level"}, "needs the trigger entry"),
    (route_b, {"kind": "limit", "price": "under_close"}, "a limit at B, at the trigger's level"),
    (route_b, {"kind": "limit", "price": "under_close", "pct": "0.5"}, "a share 0–20 %"),
    (route_b, {"kind": "limit", "price": "at_b", "rests": "12h"}, "a limit at B, at the trigger's level"),
    (route_b, {"kind": "limit", "price": "the moon"}, "a limit at B, at the trigger's level"),
    (route_b, "limit", "a limit — at once is the order's absence"),
])
def test_any_other_order_is_refused_by_name(route, order, why):
    errors = doc.validate(_with(route(), order), editable=True)
    assert any(why in e for e in errors), errors
