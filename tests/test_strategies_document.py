"""THE STRATEGY DOCUMENT (mandate §4): its shape, the closed catalogue, the risk bounds
written in code, and the rules' fingerprint."""
from __future__ import annotations

import copy

import pytest

from openinterests.research.strategies import document as doc


def crit(element, comparison, *values, **params):
    return {"element": element, "params": params, "comparison": comparison, "values": list(values)}


def a_strategy(**over):
    d = {"schema": doc.SCHEMA, "id": "s", "name": "S", "version": 1, "from_version": None,
         "created_at": "2026-10-07T12:00:00.000Z", "rules_text": "",
         "selection": {"universe": {"markets": "all", "notional_24h_floor": "5000000"},
                       "criteria": [crit("daily.rsi", "between", "55", "75", n="14"),
                                    crit("4h.structure_abc", "confirmed")]},
         "result": {"kind": "plan:4h-structure-long", "template": {"target_above_b": "0.02"}},
         "risk": {"capital_base": "reference", "risk_per_plan": "0.01", "stop_max": "0.10",
                  "r_at_limit": "2", "validity_hours": 48, "plans_per_detection": 6,
                  "exposure": {"per_instrument": "0.015", "book": "0.03", "mode": "alert"}},
         "clock": "4h-close"}
    d.update(over)
    return d


def test_a_conforming_strategy_has_no_error():
    assert doc.validate(a_strategy()) == [] and doc.check(a_strategy())


@pytest.mark.parametrize("bad, said", [
    (crit("daily.vwap", "above", "1"), "not in the catalogue"),
    (crit("daily.rsi", "outperforms", n="14"), "comparison"),
    (crit("daily.rsi", "between", "75", "55", n="14"), "the lower bound first"),
    (crit("daily.rsi", "between", "55", n="14"), "between takes 2"),
    (crit("daily.close_vs_ema", "closes_above", n="34"), "params.n"),
    (crit("daily.rsi", "above", "x", n="14"), "decimal strings"),
])
def test_a_criterion_outside_the_closed_catalogue_is_refused(bad, said):
    d = a_strategy()
    d["selection"]["criteria"].append(bad)
    errors = doc.validate(d)
    assert errors and any(said in e for e in errors), errors


@pytest.mark.parametrize("name, value", [("risk_per_plan", "0.045"), ("stop_max", "0.20"),
                                         ("validity_hours", 120), ("plans_per_detection", 7),
                                         ("r_at_limit", "0.5")])
def test_a_draft_takes_any_positive_risk_value(name, value):
    """Strategy Builder v2 §2.5: no bound in a draft — 4.5 % per plan included."""
    d = a_strategy()
    d["risk"][name] = value
    assert doc.validate(d) == []
    d["risk"]["exposure"]["book"] = "0.05"
    assert doc.validate(d) == []


@pytest.mark.parametrize("name, value, said", [("risk_per_plan", "0", "above 0"), ("risk_per_plan", "-0.01", "above 0"),
                                               ("stop_max", "1", "below 1"), ("validity_hours", 0, "at least 1"),
                                               ("plans_per_detection", 0, "at least 1"), ("r_at_limit", "0", "above 0")])
def test_a_risk_value_that_means_nothing_is_refused(name, value, said):
    d = a_strategy()
    d["risk"][name] = value
    assert any(f"$.risk.{name}" in e and said in e for e in doc.validate(d))
    d = a_strategy()
    d["risk"]["exposure"]["per_instrument"] = "-0.01"
    assert any("exposure.per_instrument" in e for e in doc.validate(d))


def test_the_4h_plan_template_needs_the_4h_structure():
    d = a_strategy()
    d["selection"]["criteria"] = d["selection"]["criteria"][:1]
    assert any("needs the 4h structure" in e for e in doc.validate(d))
    d["result"]["kind"] = "watch"
    assert doc.validate(d) == []


def test_an_editor_never_writes_a_retired_element_nor_a_kept_only_result():
    d = a_strategy()
    d["selection"]["criteria"].append(crit("retired.market_cap", "above", "50000000"))
    assert doc.validate(d) == [] and any("retired" in e for e in doc.validate(d, editable=True))
    d = a_strategy(result={"kind": "plan:daily-breakout-long", "template": {}})
    assert any("kept-only" in e for e in doc.validate(d, editable=True))


def test_the_fingerprint_is_the_rules_never_the_name_the_number_or_the_date():
    a, b = a_strategy(), a_strategy(name="Other", version=7, created_at="2026-10-08T00:00:00.000Z")
    assert doc.fingerprint(a) == doc.fingerprint(b) and len(doc.fingerprint(a)) == 64
    c = copy.deepcopy(a)
    c["selection"]["criteria"][0]["values"] = ["55", "70"]
    assert doc.fingerprint(c) != doc.fingerprint(a)
    shuffled = dict(reversed(list(a.items())))
    assert doc.fingerprint(shuffled) == doc.fingerprint(a)


def test_a_non_conforming_document_raises():
    with pytest.raises(doc.InvalidStrategy):
        doc.check(a_strategy(clock="1h-close"))
