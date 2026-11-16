"""LOT 2 OF THE EXECUTION MANDATE — the recommendation as the circuit's input (review 2026-10-10):
a Testnet order proposal typed as Momentum's (a float limit and quantity cap the order runner reads),
under its strategy's key; the reasons no order can be sent, in Momentum's notifier's order; one live
proposal per (strategy, market), never replaced implicitly; one number source for every proposal; the
strategy's own risk in the size; the plan-shaped view; execution events appended, a filled one never
expired."""
from __future__ import annotations

import json
from decimal import Decimal as D

import pytest

from openinterests.research import recommendations as recs
from openinterests.research import recommendations_telegram as rt
from openinterests.research.machine.execution import client_id
from openinterests.research.machine.l4 import registry
from openinterests.research.machine.l4.approved_order import _ordre_de_la_fiche
from openinterests.research.momentum_breakout import testnet as tn
from openinterests.research.momentum_breakout import trader
from tests.l4_telegram_double import TelegramDouble
from tests.profile_scene import set_profile
from tests.test_recommendations_telegram import CHAT, ETH, JETON, NOW_S, SOL, URL, rec
from tests.conftest import SCENE_ACCOUNT

META = {"universe": [{"name": "SOL", "szDecimals": 2}, {"name": "ETH", "szDecimals": 4}]}


def scene(tmp_path, *rs, state=None):
    root, approval = tmp_path / "m", tmp_path / "a"
    approval.mkdir(parents=True)
    d = root / "recommendations"
    d.mkdir(parents=True)
    set_profile(root, "500")
    for r in rs:
        (d / f"{r['id']}.json").write_text(json.dumps(r))
    if state is not None:
        p = trader.paths(root)["state"]
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"at_ms": NOW_S * 1000, **state}))
    double = TelegramDouble(jeton=JETON, chat=CHAT)
    n = rt.Notifier(root=root, approval_dir=approval, transport=double, jeton=JETON, chat=CHAT,
                    now_ms=NOW_S * 1000, url=URL, testnet_info=lambda body: META)
    return root, approval, n


def proposals(approval):
    return [l for l in registry.read(approval / "intentions.jsonl")["lines"] if l.get("event") == "proposée"]


OPEN = {"open": True, "account": SCENE_ACCOUNT}         # the account whose Profile the scene set


def test_an_open_circuit_gives_a_testnet_order_proposal_the_runner_can_read(tmp_path):
    root, approval, n = scene(tmp_path, SOL, state=OPEN)
    n.run()
    [p] = proposals(approval)
    assert p["network"] == "testnet" and p["account"] == OPEN["account"]
    order = _ordre_de_la_fiche(p)                                           # fell with string fields
    assert order["limit_px"] <= float(SOL["entry"]["worst_entry"]) and isinstance(p["quantity"], float)
    assert p["cloid"] == client_id("rec:ttttt", "SOL", 1, "open")
    assert p["limit_px"] == tn.max_price(recs.as_plan(SOL), 2)


@pytest.mark.parametrize("state, r, why", [
    (None, SOL, "Testnet orders are off"),
    ({"open": False, "account": "0x1"}, SOL, "Testnet orders are not authorized"),
    (OPEN, rec("DOGE", "0.2", "0.19", "0.22", "250", "2.5"), "DOGE is not listed on Testnet"),
])
def test_why_no_order_in_momentum_s_order(tmp_path, state, r, why):
    root, approval, n = scene(tmp_path, r, state=state)
    n.run()
    [p] = proposals(approval)
    assert p["network"] == "paper" and p["order_type"] == f"none — {why}"


def test_one_live_proposal_per_strategy_and_market_never_replaced(tmp_path):
    later = {**SOL, "id": "ttttt--SOL-1791648000000", "issued_at": "2026-10-10T16:02:00.000Z"}
    root, approval, n = scene(tmp_path, SOL, later)
    n.run()
    assert [rt.rec_id_of(p) for p in proposals(approval)] == [SOL["id"]]
    n.run()
    assert [e["kind"] for e in recs.events_of(root, later["id"])] == ["not proposed"]   # said once
    from openinterests.research.machine.l4.lifecycle import VIVANTE, fin_locale
    etat = registry.read(approval / "intentions.jsonl")
    assert fin_locale(etat, proposals(approval)[0]["intention_id"])["fin"] == VIVANTE    # never invalidated


def test_one_number_source_for_every_strategy(tmp_path):
    root, approval, n = scene(tmp_path, SOL)
    reg = approval / "intentions.jsonl"
    from openinterests.research.machine.l4.proposal import Proposer
    from openinterests.research.momentum_breakout import intention as l4
    from tests.test_momentum_notify import plan as mplan
    w = Proposer(reg, strategy_id="paper:momentum-breakout-swing")
    w.propose(l4.fiche_for(mplan(), 40, NOW_S), boundary=40)
    w.close()
    n.run()
    assert max(int(p["intention_id"].split("-")[2]) for p in proposals(approval) if rt.is_recommendation(p)) == 41


def test_the_strategy_s_own_risk_sizes_the_order_momentum_s_unchanged(tmp_path):
    from openinterests.research.momentum_breakout import profile
    set_profile(tmp_path, "500")
    attach = lambda p: profile.attach(tmp_path, p)                     # noqa: E731 — the risk read with the plan
    plan = attach(recs.as_plan(SOL))
    one, _ = tn.size_at(plan, 110.93, 2)
    half, _ = tn.size_at(attach({**plan, "risk_fraction": "0.005"}), 110.93, 2)
    bare = {k: v for k, v in plan.items() if k != "risk_fraction"}
    #: a Momentum plan fiche (`scan_at`) takes Momentum's own 1 %; a plan with no fraction at all has no size (M1b)
    momentum, _ = tn.size_at(attach({**bare, "scan_at": "2026-10-01T00:00:00.000Z"}), 110.93, 2)
    assert half == (one / 2).quantize(D("0.01"), rounding="ROUND_DOWN") and momentum == one
    assert tn.size_at(attach(bare), 110.93, 2) == (None, profile.NO_FRACTION)


def test_the_plan_view_and_its_execution_events(tmp_path):
    r = {**SOL, "entry": {**SOL["entry"], "reference_price": ""}}
    assert recs.as_plan(r)["entry_window"]["level"] is None
    recs.note(tmp_path, r["id"], {"kind": "filled", "entry_price": "110.5", "size": "3.1", "at_ms": 1})
    v = recs.as_plan(r, events=recs.events_of(tmp_path, r["id"]), attempt="paper-rec-3-x")
    assert v["execution"]["state"] == "declared" and v["execution"]["declared"]["entry_price"] == "110.5"
    assert v["approval"] == {"intention_id": "paper-rec-3-x"}
    assert recs.filled(tmp_path, r["id"])


def test_a_filled_recommendation_is_never_expired(tmp_path):
    from openinterests.research.strategies import engine
    d = tmp_path / "recommendations"
    d.mkdir()
    for r in (SOL, ETH):
        (d / f"{r['id']}.json").write_text(json.dumps(r))
    recs.note(tmp_path, SOL["id"], {"kind": "filled", "entry_price": "110.5", "size": "3.1", "at_ms": 1})
    engine._expire(tmp_path, SOL["valid_until_ms"] + 1)
    st = {r["id"]: r["status"] for r in engine.recommendations(tmp_path)}
    assert st == {SOL["id"]: "open", ETH["id"]: "expired"}


SHORT = rec("SOL", "110", "112", "106", "2.5", "5", direction="short")


def test_a_short_is_a_testnet_sell_order_within_its_minimum_sell_price(tmp_path):
    root, approval, n = scene(tmp_path, SHORT, state=OPEN)
    n.run()
    [p] = proposals(approval)
    order = _ordre_de_la_fiche(p)
    assert p["network"] == "testnet" and p["side"] == "sell" and order["side"] < 0
    assert p["limit_px"] >= 110 and "at least the sell limit" in p["order_type"]


def test_a_direction_the_circuit_does_not_declare_stays_a_recommendation(tmp_path, monkeypatch):
    from openinterests.research import activations
    monkeypatch.setattr(activations, "DIRECTIONS", ("long",))
    monkeypatch.setattr(rt, "DIRECTIONS", ("long",))
    root, approval, n = scene(tmp_path, SHORT, state=OPEN)
    n.run()
    [p] = proposals(approval)
    assert p["network"] == "paper" and p["order_type"] == "none — short orders are not delivered yet"
