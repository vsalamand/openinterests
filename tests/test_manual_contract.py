"""THE MANUAL TRADE'S CONTRACT IN THE CIRCUIT (manual trade process mandate §1.1 – §1.4, lot 1; ratified by Vincent
2026-11-01): a record written by the trader's gesture — `origin: "manual"`, no strategy — kept apart from the
recommendations; admissible at the three points while it exists and is not revoked; sized on the Profile's max, never a
strategy's fraction; sealed « manual <id> » in the contract's form, with no end of time."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.research import manual
from openinterests.research import recommendations as recs
from openinterests.research import recommendations_telegram as rt
from openinterests.research.machine.l4.approved_order import millisecondes
from openinterests.account import profile
from openinterests.research.momentum_breakout import trader
from tests.profile_scene import set_profile
from tests.account_scene import mine

NOW = 1_793_000_000_000                                     # 2026-10-26, the scenes' clock


def _make(root, *, kind="limit", direction="long", price="100", stop="99.99", target="101", coin="AVAX", now=NOW):
    return manual.create(root, coin=coin, direction=direction, entry={"kind": kind, "price": price}, stop=stop,
                         target=target, now_ms=now)


# -- the record ------------------------------------------------------------------------------------------------------

def test_a_manual_record_is_kept_apart_in_the_contract_s_form_without_strategy(tmp_path):
    m = _make(tmp_path)
    assert m["schema"] == recs.SCHEMA and m["origin"] == "manual" and "strategy" not in m
    assert m["ends"] == {"contract": True, "fails": []} and m["valid_until_ms"] == recs.NO_END_MS
    assert (m["order"], m["target"]) == ({"kind": "limit", "price": "100"}, {"price": "101", "kind": "price"})
    assert recs.path_of(tmp_path, m["id"]) == mine(tmp_path) / "recommendations" / "manual" / f"{m['id']}.json"
    #: NO READER OF THE RECOMMENDATIONS TAKES IT FOR ONE: the Notifier, the lists and the open ones read `recs.read`
    assert recs.read(tmp_path) == [] and recs.open_ones(tmp_path, NOW) == []
    assert manual.read(tmp_path) == [m] and manual.live(tmp_path, "AVAX") == m


def test_a_market_entry_is_capped_one_percent_beyond_the_price_seen(tmp_path):
    long_ = _make(tmp_path, kind="market", price="100")
    short = _make(tmp_path, kind="market", direction="short", price="100", stop="101", target="99", coin="ETH")
    assert "order" not in long_ and (long_["entry"]["reference_price"], long_["entry"]["worst_entry"]) == ("100", "101")
    assert (short["entry"]["reference_price"], short["entry"]["worst_entry"]) == ("100", "99")


@pytest.mark.parametrize("direction, stop, target, why", [
    ("long", "100", "101", "the stop 100 is not under the entry 100"),
    ("long", "99", "100", "the Target 100 is not above the entry 100"),
    ("short", "99", "99.5", "the stop 99 is not above the entry 100"),
    ("short", "101", "100.5", "the Target 100.5 is not under the entry 100"),
])
def test_a_price_on_the_wrong_side_of_the_entry_is_refused(tmp_path, direction, stop, target, why):
    with pytest.raises(manual.Refused, match=why):
        _make(tmp_path, direction=direction, stop=stop, target=target)
    assert manual.read(tmp_path) == []


def test_one_manual_trade_per_market_until_it_is_cancelled(tmp_path):
    m = _make(tmp_path)
    with pytest.raises(manual.Refused, match="a manual trade on AVAX is already prepared"):
        _make(tmp_path, now=NOW + 1)
    recs.revoke(tmp_path, m["id"], at_ms=NOW + 2)
    assert manual.live(tmp_path, "AVAX") is None
    assert _make(tmp_path, now=NOW + 3)["id"] != m["id"]


# -- admissibility, at the three points ------------------------------------------------------------------------------

def test_admissible_two_branches(tmp_path):
    m = _make(tmp_path)
    plan = recs.as_plan(m, NOW)
    assert plan["origin"] == "manual" and "strategy" not in plan and plan["contract"] is True
    assert trader.admissible(tmp_path, plan) is None
    recs.revoke(tmp_path, m["id"], at_ms=NOW + 1)
    assert trader.admissible(tmp_path, plan) == "this manual trade was cancelled"
    #: GONE: never admissible
    assert trader.admissible(tmp_path, dict(plan, plan_id="manual-AVAX-1")) == "this manual trade was cancelled"
    #: A RECOMMENDATION: its version in service, unchanged — the same words
    rec_plan = {"plan_id": "r1", "strategy": {"id": "ttt", "version": 4, "name": "Ttt"}}
    assert trader.admissible(tmp_path, rec_plan) == "Ttt v4 is not in service any more"
    #: A RECOMMENDATION'S PLAN NEVER PASSES AS A MANUAL ONE: no strategy, no manual origin — nothing
    assert trader.admissible(tmp_path, {"plan_id": m["id"]}) == "the strategy's version cannot be established"


def test_the_approval_service_reads_the_same_rule_before_confirm(tmp_path):
    from openinterests.research.machine.l4.service import Service
    m = _make(tmp_path)
    svc = Service.__new__(Service)
    svc._momentum = tmp_path
    assert svc._not_in_service(recs.as_plan(m, NOW)) is None
    recs.revoke(tmp_path, m["id"], at_ms=NOW + 1)
    assert svc._not_in_service(recs.as_plan(m, NOW)) == "this manual trade was cancelled"


# -- the risk: the Profile's max, never a fraction ------------------------------------------------------------------

def test_a_manual_plan_is_sized_on_the_profile_s_max(tmp_path):
    set_profile(tmp_path, "500", risk=("usd", "5"))
    m = _make(tmp_path)
    plan = profile.attach(tmp_path, recs.as_plan(m, NOW))
    b = plan["risk_budget"]
    assert (b["usd"], b["source"], b["basis"], b["allocated_usd"]) == ("5.00", "max", "max $5", "500")
    assert "risk_fraction" not in recs.as_plan(m, NOW)
    #: A FRACTION SMUGGLED INTO A MANUAL PLAN IS NEVER READ
    assert profile.attach(tmp_path, dict(recs.as_plan(m, NOW), risk_fraction="0.0001"))["risk_budget"]["usd"] == "5.00"
    set_profile(tmp_path, "500", risk=("pct", "2"))
    assert profile.attach(tmp_path, recs.as_plan(m, NOW))["risk_budget"]["basis"] == "max 2% of $500"


@pytest.mark.parametrize("setup, why", [
    (lambda root: None, profile.NO_RISK),
    (lambda root: profile.write_profile(root, "500", at_ms=NOW), profile.NO_RISK),
])
def test_no_max_loss_and_no_risk_typed_no_figure(tmp_path, setup, why):
    setup(tmp_path)
    plan = profile.attach(tmp_path, recs.as_plan(_make(tmp_path), NOW))
    assert "risk_budget" not in plan and plan["risk_unset"] == why


# -- the sealed sheet -----------------------------------------------------------------------------------------------

def _sheet(root, m, number=7):
    return rt.testnet_proposal(m, number, NOW // 1000, account="0xabc", sz_decimals=2, root=root)


def test_the_review_s_case_five_units_risk_five_cents_sealed_manual(tmp_path):
    """Capital 500 $, max 5 $, entry 100, stop 99.99: 5 units (the value cap), an effective risk of 0.05 $."""
    set_profile(tmp_path, "500", risk=("usd", "5"))
    m = _make(tmp_path)
    fiche, why = _sheet(tmp_path, m)
    assert why == "" and fiche is not None
    assert fiche["objective"].startswith(f"manual {m['id']} · ")
    assert rt.rec_id_of(fiche) == m["id"]
    assert (fiche["order"], fiche["tif"], D(str(fiche["limit_px"])), D(str(fiche["quantity"]))) \
        == ("limit", "Gtc", D("100"), D("5"))
    assert D(str(fiche["quantity"])) * (D("100") - D("99.99")) == D("0.05")
    assert fiche["reason"] == "Manual · long" and "Target or stop first" in fiche["order_type"]
    assert "%" not in fiche["order_type"].split(";")[1]           # sized on the max, no fraction said
    #: NO END OF TIME: the sheet's send authorisation carries the « no end » mark, the order its contract's ends
    assert millisecondes(fiche["not_after"]) == recs.NO_END_MS


def test_a_manual_proposal_is_recognised_by_the_readers_predicates(tmp_path):
    set_profile(tmp_path, "500", risk=("usd", "5"))
    m = _make(tmp_path)
    fiche, _ = _sheet(tmp_path, m)
    line = dict(fiche, strategy_id=rt.MANUAL_KEY)
    assert rt.is_recommendation(line) and rt.is_manual(line) and rt.rec_id_of(line) == m["id"]
    assert not rt.is_manual(dict(line, strategy_id=rt.strategy_key("ttt")))


def test_a_market_sheet_is_today_s_immediate_entry_at_the_cap(tmp_path):
    set_profile(tmp_path, "500", risk=("usd", "5"))
    fiche, why = _sheet(tmp_path, _make(tmp_path, kind="market", direction="short", price="100", stop="101",
                                        target="98"))
    assert why == "" and "tif" not in fiche and D(str(fiche["limit_px"])) == D("99") and fiche["side"] == "sell"


def test_no_strategy_can_take_the_manual_key(tmp_path):
    from openinterests.research.strategies import store
    assert rt.MANUAL_KEY == rt.strategy_key("manual")
    with pytest.raises(store.StoreRefusal, match="reserved"):
        store.create(tmp_path, ident="manual", name="Manual", rules={}, now="2026-11-01T00:00:00Z")


def test_an_entry_chosen_never_moves_a_manual_target(tmp_path):
    """THE TARGET IS A PRICE, FIXED WHEN THE ENTRY CHANGES (mandate §1.3): a limit chosen keeps the manual Target — never
    the one a strategy's option was priced with (its R from that limit)."""
    m = _make(tmp_path, kind="market")
    choice = {"kind": recs.ENTRY_CHOICE, "name": "Fib 50%", "price": "99.5", "target": "99.9"}
    assert recs.chosen(m, [choice])["order"]["price"] == "99.5"
    assert recs.as_plan(m, NOW, [choice])["target"]["price"] == recs.chosen(m, [choice])["target"]["price"] == "101"
