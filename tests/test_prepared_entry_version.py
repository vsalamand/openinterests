"""HOW TO ENTER, ON THE VERSION (Mainnet readiness plan, M3, lot P3): the entry's `order`. Absent, at once — today's
entry, every version before unchanged (the eleven initial configurations, Momentum, the two routes). A limit by one
rule: at B (a structure), the trigger's level frozen at Confirm (a trigger entry), N % beyond the confirmation close."""
from __future__ import annotations

from decimal import Decimal as D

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


# -- the engine gives a limit its price, for A (an entry at the confirmation) -------------------------------------------

def _a_version(order):
    from tests.test_strategies_arming import b_doc
    d = b_doc()
    d["result"]["composition"]["entry"] = {"kind": "confirmation", "max_over": "0.01", "order": order}
    d["selection"]["criteria"] = [c for c in d["selection"]["criteria"] if c.get("role") != "entry"]
    return d


@pytest.mark.parametrize("order, price", [
    ({"kind": "limit", "price": "under_close", "pct": "0.02"}, lambda r: D(r["entry"]["reference_price"]) * D("0.98")),
    ({"kind": "limit", "price": "at_b"}, lambda r: D(r["configuration"]["structure"]["entry"])),
])
def test_a_confirmation_entry_with_a_limit_is_issued_with_its_price(tmp_path, monkeypatch, order, price):
    from openinterests.research.strategies import engine, store
    from tests.test_strategies_arming import CONF
    from tests.test_strategies_hourly_engine import pass_at, put_in_service
    from tests.profile_scene import allocated_at
    store.seed(tmp_path)
    allocated_at(tmp_path, "500", "2026-09-01T00:00:00.000Z")
    monkeypatch.setattr(store, "cadence", lambda v: None)
    put_in_service(tmp_path, d=_a_version(order))
    pass_at(tmp_path, CONF)
    [r] = engine.recommendations(tmp_path)
    assert r["order"] == {"kind": "limit", "price": format(price(r).normalize(), "f")}


def test_a_trigger_entry_with_a_limit_issues_no_order_yet(tmp_path, monkeypatch):
    """C — a limit placed AT the trigger close — needs its authorisation before the trigger (lot P3, next): until then
    the recommendation born at the trigger carries no order, today's path."""
    from openinterests.research.strategies import engine, store
    from tests.test_strategies_arming import BREAK, CONF, H, b_doc
    from tests.test_strategies_hourly_engine import pass_at, put_in_service
    from tests.profile_scene import allocated_at
    store.seed(tmp_path)
    allocated_at(tmp_path, "500", "2026-09-01T00:00:00.000Z")
    monkeypatch.setattr(store, "cadence", lambda v: None)
    d = b_doc()
    d["result"]["composition"]["entry"]["order"] = {"kind": "limit", "price": "at_b"}
    put_in_service(tmp_path, d=d)
    for T in range(CONF, BREAK + H, H):
        pass_at(tmp_path, T)
    [r] = engine.recommendations(tmp_path)
    assert "order" not in r
