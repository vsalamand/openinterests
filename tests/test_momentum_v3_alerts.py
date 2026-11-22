"""Vincent, 2026-10-02: no blocking cap at approval — 1.5 % per instrument and
3 % overall are alert benchmarks; the alert tells the Mainnet positions apart
from the approved plans still waiting for their entry, never a maximum loss;
Testnet adds to neither. New v3 plans risk 1 % of the reference capital."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.ideas import plans
from openinterests.notify import momentum_texts as tg
from openinterests.account import risk
from tests.momentum_v3_example import PID, v3_fiche
from tests.test_momentum_v3_flow import scene


def approved(pid, coin="COINA", **over):
    f = v3_fiche(plan_id=pid, instrument=coin, **over)
    f["decision"] = dict(f["decision"], choice="approved", at="2026-10-02T00:05:00.000Z")
    return f


def mainnet(pid, coin="COINA"):
    f = approved(pid, coin)
    f["execution"] = {"state": "declared", "suggested": f["execution"]["suggested"],
                      "declared": {"at": "2026-10-02T00:09:00.000Z", "entry_price": "3.512",
                                   "size": "250", "confirmed_at": "2026-10-02T00:30:00.000Z",
                                   "venue": "Hyperliquid Mainnet", "off_plan": []},
                      "risk_taken_usd": "83.00", "risk_taken_pct": "0.83", "sales": []}
    f["trade_result"] = {"state": "open", "exit": None}
    return f


def test_new_v3_plans_risk_one_percent():
    assert plans.RISK_FRACTION_V3 == D("0.01")
    assert plans.RISK_FRACTION == D("0.0075")                 # rules v2, as issued


def test_the_alert_tells_positions_apart_from_plans_waiting_and_never_refuses():
    others = [mainnet("mbs-COINA-a"), approved("mbs-COINA-b"),
              approved("mbs-COINB-c", coin="COINB")]
    testnet = approved("mbs-COINA-t")
    testnet["execution"] = dict(mainnet("x")["execution"])
    testnet["execution"]["declared"] = dict(testnet["execution"]["declared"],
                                           venue="Hyperliquid Testnet")
    plan = v3_fiche()
    x = risk.exposure(others + [testnet, plan], plan)
    #: positions: (3.512 − 3.180) × 250 = $83 → 0.83 %; waiting: b, c and this plan, $75
    #: each — the Testnet-executed t counts for nothing (Vincent, 2026-10-02 evening:
    #: Testnet trades are no Mainnet risk)
    assert x["positions_pct"] == D("0.83") and x["waiting_pct"] == D("2.25")
    assert x["instrument_pct"] == D("2.33") and x["portfolio_pct"] == D("3.08")
    assert x["over"] == ["COINA 2.33 % over the 1.5 % per-instrument benchmark",
                         "all plans 3.08 % over the 3 % overall benchmark"]
    assert "refusal" not in x


def test_the_card_shows_the_mainnet_alert_only_when_a_benchmark_is_gone_over(tmp_path):
    """The benchmarks alert, never refuse (Vincent, 2026-10-02); on the short
    card the alert is one line, and only when it applies."""
    sc = scene(tmp_path, mark="3.450")
    for pid in ("mbs-COINA-a", "mbs-COINA-b"):
        sc.store.save(approved(pid))
    sc.run()
    sc.open(PID)
    text = sc.double.envoyes[sc.card(PID)]["text"]
    assert "⚠️ Mainnet risk alert: COINA 2.25 % over the 1.5 % per-instrument benchmark" in text
    sc2 = scene(tmp_path / "quiet", mark="3.450")
    sc2.run()
    sc2.open(PID)
    assert "Mainnet risk" not in sc2.double.envoyes[sc2.card(PID)]["text"]


def test_no_configuration_can_turn_the_benchmarks_into_a_refusal():
    from openinterests.execution.l4 import service
    config = service.configuration({"OI_TG_TOKEN_AGENT": "t", "OI_TG_CHAT_AGENT": "1",
                                    "OI_APPROVAL_DIR": "/tmp/x",
                                    "OI_MOMENTUM_RISK_CAPS": "enforce"})
    assert "risk_caps" not in config
    assert tg.approval_refusal(v3_fiche() | {"exposure_at_press": {"over": ["x"]}},
                               ("3.45", 0)) is None
