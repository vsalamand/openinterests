"""THE LAST SHARES OF THE REFERENCE CAPITAL, ALIGNED ON THE ALLOCATED CAPITAL — the swing product mandate, revision 4,
lot 4, and §0bis.4 (the per-position cap is the allocated capital of Profile › Capital and risk, no longer the $500
reference). Display only: the risk taken, the order's size and the plan's limits do not move. Written before the
change: each figure below read a share of the $500 reference capital."""
from __future__ import annotations

import re
from decimal import Decimal as D

from tests.test_momentum_profile import NOW, _set
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the SDK types the trader signs with


def test_the_card_s_risk_share_is_of_the_allocated_capital():
    from openinterests.research.momentum_breakout import telegram as tg
    from tests.momentum_v3_example import v3_fiche
    f = v3_fiche()
    f["risk_budget"] = {"allocated_usd": "400"}
    assert tg.risk_pct_text(f, "4") == "1"              # $4 of $400, not 0.8 of $500


def test_the_position_block_s_risk_line_is_a_share_of_the_allocated_capital():
    from openinterests.research.momentum_breakout import web
    from tests.momentum_v3_example import v3_fiche
    f = v3_fiche()
    f["risk_budget"] = {"allocated_usd": "400"}
    p = {"entry": D("3.45"), "size": D("14"), "stop": D("3.18"), "target": D("3.62"), "risk": D("3.78"),
         "rr": "0.6", "plus_2r": D("3.99"), "at": "2026-10-03T08:00:00.000Z", "mark": None, "pnl": None,
         "r": None, "sign": 1}
    line = next(x for x in web._trade_block(f, p) if "Risk" in x)
    assert "0.94 % of $400 at the stop" in line and "$500" not in line


def test_the_trade_again_sum_is_a_share_of_the_allocated_capital():
    from openinterests.research.momentum_breakout import market
    from tests.momentum_v3_example import v3_fiche
    f = v3_fiche()
    f["risk_budget"] = {"allocated_usd": "400"}
    f["trades"] = [{"number": 3, "intention_id": "i3"}]
    n = {"qty": D("10"), "basis": D("3.45"), "stop": D("3.18")}
    said = market.again_block(f, n, {"i3": {"closed": {"pnl_usd": "-2.30"}}})
    #: −2.30 − 10 × 0.27 = −5.00 → 1.3 % of $400 (1.0 % of $500 before)
    assert re.search(r"1\.3 % of the \$400 capital", said)


def test_a_recommendation_s_testnet_proposal_states_the_allocated_capital_and_its_risk(tmp_path):
    from openinterests.research import recommendations_telegram as rt
    _set(tmp_path, "400", ("pct", "1"))
    r = {"id": "ttttt--ALGO-1", "instrument": "ALGO", "direction": "long", "status": "open", "network": "mainnet",
         "entry": {"how": "the close", "reference_price": "0.12773", "worst_entry": "0.12900"},
         "stop": "0.11780", "target": {"kind": "2 R", "price": "0.15140"},
         "risk": {"base": "reference", "base_amount": "500", "per_plan": "0.01", "size": "446", "loss": "4.99520",
                  "estimate": True, "base_set_at": "2026-09-29T18:51:36.375Z"},
         "strategy": {"id": "ttttt", "name": "Ttttt", "sha256": "61ee660cc61325d3c4304bb5517a95f5e9289ac33e68c8e6f7ccb427"
                      "b437a04e", "version": 3},
         "valid_until": "2026-10-12T16:00:00.000Z", "valid_until_ms": 1791820800000,
         "issued_at": "2026-10-11T16:02:00.449Z", "verdicts": []}
    from openinterests.research.momentum_breakout import record
    (tmp_path / "capital.json").write_text('{"reference_usd": "500", "set_at": "2026-09-29T18:51:36.375Z"}')  # retired
    fiche, why = rt.testnet_proposal(r, 60, NOW // 1000, account="0xabc", sz_decimals=0, root=tmp_path)
    assert why == ""
    assert fiche["funded_capital"] == "400" and fiche["risk_to_stop"] == "4.00"


def test_the_trade_s_message_states_its_risk_as_a_share_of_the_allocated_capital(tmp_path, sdk_types):
    from tests.test_momentum_testnet_trader import TN
    tn = TN(tmp_path)
    _set(tn.sc.root, "400", ("usd", "5"))
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    tn.cycle(dt=11)
    facts = [l["facts"] for l in tn.log("message") if l.get("facts")]
    assert facts and {x["capital"] for x in facts} == {"400"}
