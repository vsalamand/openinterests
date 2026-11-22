"""WHAT THE TRADER EXECUTES TODAY (Strategy Builder v2 mandate §2.5, §7.5): the limits a
page shows beside the draft's risk are read from the code that sizes and issues plans —
1 % per plan, a stop at most 10 % below the buy limit, six plans per detection, exposure
alerts at 1.5 % and 3 % — and a draft value above one is named, never refused."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.ideas import plans, scan
from openinterests.execution import testnet
from openinterests.account import risk
from openinterests.ideas.strategies import document as doc
from openinterests.ideas.strategies import limits, momentum


def test_the_limits_are_the_code_s():
    assert {k: str(v[0]) for k, v in limits.EXECUTION.items()} == {
        "stop_max": "0.10",
        "exposure.per_instrument": "0.015", "exposure.book": "0.03"}
    #: no risk per plan (M1b): the strategy's own fraction, capped by the Profile's max
    assert "risk_per_plan" not in limits.EXECUTION and not hasattr(testnet, "RISK_FRACTION")
    assert limits.EXECUTION["stop_max"][0] == plans.MAX_STOP_DISTANCE
    #: no cap on plans per detection since 2026-10-08 (Vincent): neither a limit nor a constant
    assert "plans_per_detection" not in limits.EXECUTION and not hasattr(scan, "PLANS_PER_SCAN")
    assert limits.EXECUTION["exposure.book"][0] == risk.PORTFOLIO_ALERT / 100


def test_a_draft_value_above_a_limit_is_named_never_refused():
    v4 = momentum.version(4)
    assert limits.beyond(v4["risk"]) == {}                              # Momentum runs within them
    r = dict(v4["risk"], risk_per_plan="0.045", stop_max="0.10", plans_per_detection=7,
             exposure=dict(v4["risk"]["exposure"], book="0.05", per_instrument="0.015"))
    assert limits.beyond(r) == {"exposure.book": D("0.03")}   # an old 7 limits nothing; 4.5 % is the Profile's to cap
    assert doc.validate({**v4, "risk": r}) == []
