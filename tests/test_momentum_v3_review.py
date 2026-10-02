"""Vincent's review of rules v3 (2026-10-02), each finding a test before its fix:
1. the R « at the price now » under B; 2. a credible resistance inside the entry zone;
3. the residual risk after the stop has moved; then the 14-day block removed, the
Daily-qualified instruments told apart from the plans, and a manual fill over the caps."""
from __future__ import annotations

import copy
from decimal import Decimal as D

from openinterests.research.momentum_breakout import (plans, record, risk, targets,
                                                      telegram as tg)
from tests.momentum_v3_example import v3_fiche
from tests.test_momentum_targets import DECISION, STRUCTURE, history


# 1 · the R shown on a card sent before the move ----------------------------------------

def card(mark):
    return tg.plan_card(v3_fiche(), 1, price=(D(mark), record.ms("2026-10-02T00:00:49.000Z")))


def test_under_the_entry_level_no_current_r_only_at_the_entry_and_the_zone_s_top():
    text = card("3.450")
    #: entry 3.500 → Target 3.620: +0.38R; zone top 3.5333 (stop 3.180): +0.25R
    assert "R to the Target: +0.38R at the entry 3.500 · +0.25R at the zone's top 3.5333" in text
    assert "at the price now" not in text
    assert "fees ≈ 0.01R at the entry" in text


def test_inside_the_zone_the_current_r_is_shown():
    #: (3.620 − 3.52) / (3.52 − 3.180) = 0.29 R
    assert "+0.29R at the price now 3.52" in card("3.52")


# 2 · a credible resistance inside the entry zone --------------------------------------

def test_a_credible_resistance_inside_the_zone_bounds_it_and_is_the_target():
    """B 100, stop 96: the zone would reach 102; a previous ISO week high of 101,
    never closed above, sits inside: the zone ends one step under it, and it is
    the Target, nearest, with its reason."""
    cs = history(**{"37": {"h": 101}, "5": {"h": 130, "c": 98}})
    zone = targets.zone(cs, decision_ms=DECISION, entry="100", top="102", stop="96",
                        step=D("0.01"))
    assert zone == (D("100.99"), "under a credible resistance")
    t = targets.select(cs, decision_ms=DECISION, entry="100", zone_top=zone[0], stop="96",
                       structure=STRUCTURE)
    assert (t["price"], t["kind"], t["r_from_plan"]) == ("101", "previous week high", "0.25")


def test_a_credible_resistance_right_above_the_entry_leaves_no_zone():
    cs = history(**{"37": {"h": 100.005}, "5": {"h": 130, "c": 98}})
    assert targets.zone(cs, decision_ms=DECISION, entry="100", top="102", stop="96",
                        step=D("0.01")) == (None, "a credible resistance right above the entry")


# 3 · the residual risk after the stop has moved -----------------------------------------

def declared(**running):
    f = v3_fiche()
    f["decision"] = dict(f["decision"], choice="approved", at="2026-10-02T00:05:00.000Z")
    f["execution"] = {"state": "declared", "suggested": f["execution"]["suggested"],
                      "declared": {"at": "2026-10-02T00:09:00.000Z", "entry_price": "3.512",
                                   "size": "250", "confirmed_at": "2026-10-02T00:30:00.000Z",
                                   "venue": "Hyperliquid Testnet", "off_plan": []},
                      "risk_taken_usd": "83.00", "risk_taken_pct": "0.83", "sales": []}
    return f


def test_the_residual_risk_follows_the_trailing_stop_not_the_initial_one():
    f = declared()
    f["execution"]["declared"]["venue"] = "Hyperliquid Mainnet"
    assert risk.residual(f) == (D("3.512") - D("3.180")) * 250
    f["trailing"] = dict(f["trailing"], active=True, level="3.450")
    assert risk.residual(f) == (D("3.512") - D("3.450")) * 250
    f["trailing"] = dict(f["trailing"], level="3.600")
    assert risk.residual(f) == 0                        # the stop protects a gain


def test_a_measured_trade_uses_its_own_stop():
    f = declared()
    f["execution"]["declared"]["venue"] = "Hyperliquid Mainnet"
    f["running"] = {"plan": None, "trade": {"as_of": "2026-10-02T06:00:00.000Z", "held_s": 1,
                                            "funding_usd": "0", "funding_hours": 0,
                                            "missing_hours": 0, "stop": "3.500"}}
    assert risk.residual(f) == (D("3.512") - D("3.500")) * 250


# then: the 14-day block, Daily-qualified vs plan, a manual fill over the caps -----------

def test_a_stop_on_one_plan_no_longer_blocks_a_new_structure():
    stopped = v3_fiche(status="closed")
    stopped["result"] = dict(stopped["result"], exit={"reason": "initial stop",
                                                      "at": "2026-10-02T01:00:00.000Z",
                                                      "price": "3.17"})
    assert plans._blocked_v3("COINA", [stopped], record.ms("2026-10-03T00:00:00.000Z")) is None


def test_a_manual_mainnet_fill_larger_than_planned_is_recorded_and_its_risk_said(monkeypatch):
    from tests.test_momentum_admin import admin, form
    from tests.momentum_v3_example import PID
    a, _store, _r = admin(tmp_path_factory_free(), v3_fiche())
    fields = dict(at="2026-10-02 02:09", entry_price="3.52", size="600")
    #: Testnet (today's venue): the Mainnet counter does not move, nothing is said
    _status, page = a.post(f"/momentum/{PID}/review", {}, form(a, **fields))
    assert "Mainnet risk" not in page
    status, page = a.post(f"/momentum/{PID}/review", {}, form(a, **fields,
                                                             venue="Hyperliquid Mainnet"))
    #: (3.52 − 3.180) × 600 = $204 on a $10 000 reference: 2.04 % > the 1.5 % per instrument
    assert status == 200 and "COINA 2.04 % over the 1.5 % per-instrument benchmark" in page
    assert "not a maximum loss" in page


def tmp_path_factory_free():
    import tempfile
    from pathlib import Path
    return Path(tempfile.mkdtemp())


# the counter is Mainnet risk: a Testnet declaration changes nothing (Vincent, 2026-10-02) --

def test_a_testnet_trade_is_never_mainnet_risk():
    """Vincent, 2026-10-02 evening: Testnet trades do not count as Mainnet
    risk — neither its position nor the plan's planned risk."""
    f = declared()                                      # approved, declared on Testnet, 250 at 3.512
    assert risk.residual(f) == 0
    f["execution"]["sales"] = [{"at": "2026-10-02T00:20:00.000Z", "price": "3.60",
                                "size": "250", "confirmed_at": "2026-10-02T00:30:00.000Z"}]
    assert risk.residual(f) == 0


def test_a_plan_approved_as_a_testnet_order_is_not_waiting_on_mainnet():
    f = declared()
    f["execution"] = dict(f["execution"], state="not entered", declared=None)
    assert risk.residual(f) == D("75.00")              # a paper approval still waits
    assert risk.residual(f, frozenset({f["plan_id"]})) == 0


def test_a_mainnet_trade_replaces_the_planned_risk_by_its_own():
    f = declared()
    f["execution"]["declared"]["venue"] = "Hyperliquid Mainnet"
    f["trade_result"] = {"state": "open", "exit": None}
    assert risk.residual(f) == (D("3.512") - D("3.180")) * 250


# the venue of a declared execution is chosen (Vincent's Mainnet path, 2026-10-02) ----------

def test_an_execution_declared_on_mainnet_is_recorded_measured_and_counted(tmp_path):
    from tests.test_momentum_admin import admin, form
    from tests.momentum_v3_example import PID
    f = v3_fiche()
    f["decision"] = dict(f["decision"], choice="approved", at="2026-10-02T00:05:00.000Z")
    a, store, _r = admin(tmp_path, f)
    fields = dict(at="2026-10-02 02:09", entry_price="3.512", size="200",
                  venue="Hyperliquid Mainnet")
    status, page = a.post(f"/momentum/{PID}/review", {}, form(a, **fields))
    assert status == 200 and "Executed on <b>Hyperliquid Mainnet</b>" in page
    assert a.post(f"/momentum/{PID}/confirm", {}, form(a, **fields))[0] == 303
    g = store.load(PID)
    assert g["execution"]["declared"]["venue"] == "Hyperliquid Mainnet"
    assert g["trade_result"] is not None and record.measured(g)
    assert risk.residual(g) == (D("3.512") - D("3.180")) * 200


def test_the_venue_defaults_to_testnet_and_an_unknown_one_is_refused(tmp_path):
    from tests.test_momentum_admin import admin, form
    from tests.momentum_v3_example import PID
    f = v3_fiche()
    f["decision"] = dict(f["decision"], choice="approved", at="2026-10-02T00:05:00.000Z")
    a, store, _r = admin(tmp_path, f)
    status, page = a.post(f"/momentum/{PID}/review", {}, form(
        a, at="2026-10-02 02:09", entry_price="3.512", size="200", venue="Binance"))
    assert status == 400 and "The venue is Hyperliquid Testnet or Hyperliquid Mainnet." in page
    assert a.post(f"/momentum/{PID}/confirm", {}, form(
        a, at="2026-10-02 02:09", entry_price="3.512", size="200"))[0] == 303
    assert store.load(PID)["execution"]["declared"]["venue"] == "Hyperliquid Testnet"
