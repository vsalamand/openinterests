"""MOMENTUM EXPORTED FROM THE CODE (mandate §4): v1 to v4 as documents, their criteria in
the order the engine judges them, their thresholds read from its constants, and their
fingerprints pinned — a change of the engine changes them, and this test says so."""
from __future__ import annotations

from openinterests.research.strategies import document as doc
from openinterests.research.strategies import momentum as mom

V3_ORDER = ["daily.close_vs_ema", "daily.rsi", "daily.adx", "daily.relative_strength_7d",
            "4h.structure_abc", "4h.change_24h", "4h.change_7d", "ctx.oi_vs_72h", "ctx.funding"]


def elements(v):
    return [c["element"] for c in v["selection"]["criteria"]]


def test_the_versions_conform_and_chain():
    """v5 is Vincent's own saved version in the store, never an export: v6 follows v4."""
    vs = mom.versions()
    assert [v["version"] for v in vs] == [1, 2, 3, 4, 6]
    assert [v["from_version"] for v in vs] == [None, 1, 2, 3, 4]
    assert all(doc.validate(v) == [] for v in vs) and {v["id"] for v in vs} == {mom.ID}


def test_v3_and_v4_judge_in_the_engine_s_order_with_its_thresholds():
    """pivot4h: liquidity · Daily context (50 EMA · RSI · ADX · 7-day outperformance) ·
    structure · 24 h cap · 7-day cap · open interest · funding."""
    v3 = mom.version(3)
    assert elements(v3) == V3_ORDER and v3["clock"] == "4h-close"
    c = {x["element"]: x for x in v3["selection"]["criteria"]}
    assert c["daily.rsi"]["values"] == ["55", "75"] and c["daily.adx"]["values"] == ["22"]
    assert c["4h.change_24h"] == {"element": "4h.change_24h", "params": {}, "comparison": "at_most",
                                  "values": ["0.30"]}
    assert c["4h.change_7d"]["values"] == ["0.60"] and c["ctx.funding"]["values"] == ["0.0001"]
    assert v3["selection"]["universe"] == {"markets": "all", "notional_24h_floor": "5000000"}
    assert v3["risk"]["risk_per_plan"] == "0.01" and v3["risk"]["r_at_limit"] == "2"
    assert v3["risk"]["stop_max"] == "0.10" and v3["risk"]["validity_hours"] == 48
    assert v3["risk"]["exposure"] == {"per_instrument": "0.015", "book": "0.03", "mode": "alert"}


def test_v4_differs_from_v3_by_its_target_and_its_exit_only():
    """Vincent, 2026-10-07: « v3 avant, v4 aujourd'hui »."""
    v3, v4 = mom.version(3), mom.version(4)
    assert v3["selection"] == v4["selection"] and v3["risk"] == v4["risk"]
    t3, t4 = v3["result"]["template"], v4["result"]["template"]
    assert {k for k in t3 if t3[k] != t4[k]} == {"target_above_b", "sale_at_target", "trailing"}
    assert (t3["target_above_b"], t4["target_above_b"]) == ("none", "0.02")
    assert (t3["sale_at_target"], t4["sale_at_target"]) == ("a third", "the whole position")
    assert t4["trailing"] == "none" and doc.fingerprint(v3) != doc.fingerprint(v4)


def test_v1_adds_the_market_cap_on_hyperliquid_s_own_market_to_v2():
    v1, v2 = mom.version(1), mom.version(2)
    assert elements(v1) == ["retired.market_cap", *elements(v2)]
    assert (v1["selection"]["universe"]["markets"], v2["selection"]["universe"]["markets"]) == ("first", "all")
    assert elements(v2)[-1] == "retired.breakout_volume" and v2["clock"] == "session-openings"
    assert v2["risk"]["risk_per_plan"] == "0.0075" and v2["result"]["kind"] == "plan:daily-breakout-long"


def test_the_fingerprints_are_pinned():
    assert {v["version"]: doc.fingerprint(v)[:12] for v in mom.versions()} == FINGERPRINTS


FINGERPRINTS = {1: "93d95990edff", 2: "054e3ecac83d", 3: "cc25bb3c1cce", 4: "55fc55ebb718", 6: "5347708599ba"}


def test_v6_is_v4_without_a_limit_on_plans_per_detection(tmp_path):
    """Vincent, 2026-10-08: no cap on plans per detection; v1–v4 keep their « 6 », frozen. The v6 in service is the
    register's first line, no constant (timeframe mandate §5, lot 6)."""
    v4, v6 = mom.version(4), mom.version(6)
    assert v4["risk"]["plans_per_detection"] == 6 and "plans_per_detection" not in v6["risk"]
    assert {k: x for k, x in v4["risk"].items() if k != "plans_per_detection"} == v6["risk"]
    assert v4["selection"] == v6["selection"] and v4["result"] == v6["result"] and v6["from_version"] == 4
    from openinterests.research.strategies import store
    from tests.momentum_register import in_service
    assert not hasattr(store, "IN_SERVICE_BEFORE_THE_REGISTER")
    store.seed(tmp_path)
    in_service(tmp_path)
    assert store.running(tmp_path) == {mom.ID: 6}
    assert store.register(tmp_path)[0]["sha256"] == doc.fingerprint(v6)
