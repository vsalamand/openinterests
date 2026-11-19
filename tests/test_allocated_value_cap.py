"""THE PER-POSITION VALUE CAP IS THE ALLOCATED CAPITAL (Vincent, 2026-10-13; swing product mandate §0bis point 4):
no longer the $500 reference capital (`capital.json`, `plan["reference_capital_usd"]`) but the allocated capital set
in Profile › Capital and risk (`profile.json` `allocated_usd`), read at the same moment as the risk — the Approve
quote, the Confirm check, the trader at the send. No allocated capital: « Allocated capital not set », no fallback.
The sealed fiche's quantity cap and its notional estimate are sealed on it too."""
from __future__ import annotations

import json
from decimal import Decimal as D

import pytest

from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the SDK types the trader signs with

from openinterests.research.momentum_breakout import profile, quotes
from openinterests.research.momentum_breakout import testnet as tn
from openinterests.research.paper.model import fmt_usd
from tests.momentum_v3_example import v3_fiche
from tests.profile_scene import set_profile
from tests.test_momentum_margin import WITHIN

#: the plans below keep the old $500 reference: every figure here would differ if it still capped the value
REFERENCE = "500"


def _plan(root, *, short=False, stop, fraction="0.05", max_price=None):
    p = {"initial_stop": stop, "reference_capital_usd": REFERENCE, "risk_fraction": fraction,
         **({"direction": "short"} if short else {}),
         **({"entry_window": {"max_price": max_price}} if max_price else {})}
    return profile.attach(root, p)


@pytest.mark.parametrize("short, stop", [(False, "99"), (True, "101")])
def test_the_value_is_capped_at_the_allocated_capital(tmp_path, short, stop):
    """$300 allocated, a wide risk (5 % of $300 = $15, max 100 %): $15 over a $1 stop is 15 units ($1,500) —
    capped at $300 / 100 = 3 units, not at the $500 reference (5 units)."""
    set_profile(tmp_path, "300")
    assert tn.size_at(_plan(tmp_path, short=short, stop=stop), "100", 2) == (D("3"), "")


@pytest.mark.parametrize("short, stop", [(False, "99"), (True, "101")])
def test_an_allocated_capital_above_500_lets_a_position_exceed_500(tmp_path, short, stop):
    """$10,000 allocated, max $100: $100 over a $1 stop is 100 units ($10,000) — under the $10,000 cap."""
    set_profile(tmp_path, "10000", ("usd", "100"))
    size, why = tn.size_at(_plan(tmp_path, short=short, stop=stop, fraction="0.01"), "100", 2)
    assert why == "" and size == D("100") and size * 100 > D(REFERENCE)


def test_no_allocated_capital_no_size_and_no_fallback_on_the_reference(tmp_path):
    profile.write_risk(tmp_path, "usd", "5", at_ms=0)
    profile.write_max_drawdown(tmp_path, "100", at_ms=0)
    plan = _plan(tmp_path, stop="99")
    assert tn.size_at(plan, "100", 2) == (None, "Allocated capital not set")


@pytest.mark.parametrize("short, stop, max_price, cap", [
    (False, "90", "101", "3.33"),           # a long's: $300 at the stop 90 → 3.333 → 3.33
    (True, "110", "95", "3.15"),            # a short's: $300 at its minimum sell price 95 → 3.157 → 3.15
])
def test_the_quantity_cap_is_sealed_on_the_allocated_capital(tmp_path, short, stop, max_price, cap):
    set_profile(tmp_path, "300")
    assert tn.quantity_cap(_plan(tmp_path, short=short, stop=stop, max_price=max_price), 2) == D(cap)


def test_the_momentum_fiche_seals_the_allocated_capital(tmp_path):
    """v3 example (stop 3.18): $300 allocated → at most 300 / 3.18 = 94.33 → 94 units, « at most $300 »."""
    set_profile(tmp_path, "300")
    plan = profile.attach(tmp_path, v3_fiche())
    assert plan["reference_capital_usd"] != "300"
    fiche, why = tn.fiche_for(plan, 1, 1_790_000_000, account="0x" + "a" * 40, sz_decimals=0)
    assert why == "" and fiche["quantity"] == 94.0
    assert fiche["notional_estimate"] == f"at most {fmt_usd(D('300'))}"
    assert fiche["exposure_after"].startswith("at most 94 ")


def test_the_recommendation_proposal_seals_the_allocated_capital(tmp_path):
    from openinterests.research import recommendations as recs
    from tests.test_recommendations_proposal import OPEN, proposals, scene
    from tests.test_recommendations_telegram import SOL
    root, approval, n = scene(tmp_path, SOL, state=OPEN)
    set_profile(root, "300")
    n.run()
    [p] = proposals(approval)
    plan = profile.attach(root, recs.as_plan(SOL))
    assert p["quantity"] == float(tn.quantity_cap(plan, 2))
    assert p["notional_estimate"] == f"at most {fmt_usd(D('300'))}"


@pytest.mark.parametrize("short, stop, book", [(False, "99", "100"), (True, "101", "100")])
def test_an_allocation_changed_between_approve_and_confirm_is_a_new_quote(tmp_path, short, stop, book):
    """Approve quotes on $300 (the value cap binds); $200 before Confirm: the quote is no longer sendable as it is."""
    set_profile(tmp_path, "300")
    plan = _plan(tmp_path, short=short, stop=stop, max_price="99" if short else "101")
    q, why = quotes.quote(plan, book=book, sz_decimals=2, limit_px="99" if short else "101", free="100000",
                          bounds=WITHIN, max_leverage=10)
    assert why == "" and D(q["qty"]) == tn.floor_size(D("300") / D(q["limit_px"]), 2)
    assert q["base"] == "300"
    set_profile(tmp_path, "200")
    moved = quotes.sendable(q, _plan(tmp_path, short=short, stop=stop), book=book, sz_decimals=2, free="100000",
                            bounds=WITHIN, max_leverage=10)
    assert moved.startswith("the size at the limit is now")
    set_profile(tmp_path, "300")
    assert quotes.sendable(q, _plan(tmp_path, short=short, stop=stop), book=book, sz_decimals=2, free="100000",
                           bounds=WITHIN, max_leverage=10) == ""


def test_a_quote_above_the_sealed_quantity_is_refused(tmp_path):
    """The fiche sealed its quantity on the allocated capital of the time; raised since, the size the rule gives
    can exceed it: no quote (the runner would refuse it at the send)."""
    set_profile(tmp_path, "300")
    plan = _plan(tmp_path, stop="99", max_price="101")
    sealed = tn.quantity_cap(plan, 2)
    set_profile(tmp_path, "10000")
    plan = _plan(tmp_path, stop="99", max_price="101")
    q, why = quotes.quote(plan, book="100", sz_decimals=2, limit_px="101", free="100000", bounds=WITHIN, max_leverage=10,
                          sealed_qty=sealed)
    size, _ = tn.size_at(plan, tn.entry_limit(D("100"), 2, "101"), 2)
    assert q is None and why == (f"the size {size} is above the {sealed} sealed when this order was proposed: "
                                 "the allocated capital changed since")


def test_the_service_refuses_a_quote_above_the_sealed_quantity(tmp_path, sdk_types):
    """End to end: proposed on $10,000 (sealed 3144 at the stop 3.18), raised to $100,000 before Approve: the
    size the rule gives (1 % of $100,000 over 0.2769 → 3611) is above it — Approve shows why, nothing is sent."""
    from tests.momentum_v3_example import PID
    from tests.test_momentum_testnet_trader import TN
    t = TN(tmp_path)
    t.notify()
    set_profile(t.sc.root, "100000")
    got = t.sc.press("a", PID)
    assert got["condition"] == "cotation" and got["reponse"] == (
        "the size 3611 is above the 3144 sealed when this order was proposed: the allocated capital changed since")
    t.sc.press("c", PID)
    t.cycle(dt=2)
    assert t.orders(buy=True) == []


def test_the_sent_line_and_the_quote_name_the_allocated_capital_as_the_base(tmp_path, sdk_types):
    from tests.momentum_v3_example import PID
    from tests.test_momentum_testnet_trader import TN
    t = TN(tmp_path)
    set_profile(t.sc.root, "20000")
    t.notify()
    t.sc.press("a", PID)
    assert t.sc.press("c", PID)["verdict"] == "approuvée"
    lines = [json.loads(l) for l in (t.sc.approval / quotes.FILE).read_text().splitlines()]
    assert {l["base"] for l in lines} == {"20000"}


def test_a_confirmed_quote_above_the_sealed_quantity_is_not_sendable(tmp_path):
    """At Confirm and at the send: a quote over the sealed quantity is never sent as it is."""
    set_profile(tmp_path, "10000")
    plan = _plan(tmp_path, stop="99", max_price="101")
    q, why = quotes.quote(plan, book="100", sz_decimals=2, limit_px="101", free="100000", bounds=WITHIN, max_leverage=10)
    assert why == ""
    assert quotes.sendable(q, plan, book="100", sz_decimals=2, free="100000", bounds=WITHIN, max_leverage=10,
                           sealed_qty=D(q["qty"])) == ""
    assert quotes.sendable(q, plan, book="100", sz_decimals=2, free="100000", bounds=WITHIN, max_leverage=10,
                           sealed_qty=D("3.03")).startswith(f"the size {q['qty']} is above the 3.03 sealed")
