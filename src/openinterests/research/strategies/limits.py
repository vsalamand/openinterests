"""WHAT THE TRADER EXECUTES TODAY (Strategy Builder v2 mandate §2.5): read from the code
that sizes and issues plans, never from a strategy document. A draft takes any positive
risk value; the page shows these limits beside each field and marks a value beyond one
in amber. Nothing here changes them: no order path reads a document.
"""
from __future__ import annotations

from decimal import Decimal

from openinterests.research.momentum_breakout import plans, risk, scan, testnet

D = Decimal
#: field → (the limit executed today, how it applies). The Testnet trader and the plans share
#: the 1 % (`testnet.RISK_FRACTION`, `plans.RISK_FRACTION_V3`); the exposure caps only alert.
EXECUTION = {
    "risk_per_plan": (plans.RISK_FRACTION_V3, "per plan, at the maximum buy price"),
    "stop_max": (plans.MAX_STOP_DISTANCE, "the widest stop below the maximum buy price"),
    "plans_per_detection": (scan.PLANS_PER_SCAN, "plans one detection issues at most"),
    "exposure.per_instrument": (risk.INSTRUMENT_ALERT / 100, "alert only"),
    "exposure.book": (risk.PORTFOLIO_ALERT / 100, "alert only"),
}
assert testnet.RISK_FRACTION == plans.RISK_FRACTION_V3, "the trader and the plans size alike"


#: WHAT EACH LIMIT IS TODAY (Builder v3 §8.6): applied by the trader when it sizes or refuses
#: an order, applied by the detection in service, or a threshold that only alerts.
KIND = {"risk_per_plan": "trader", "stop_max": "trader", "plans_per_detection": "detection",
        "exposure.per_instrument": "alert", "exposure.book": "alert"}


def _value(r: dict, field: str):
    a, _, b = field.partition(".")
    return (r.get(a) or {}).get(b) if b else r.get(a)


def beyond(r: dict) -> dict:
    """{field: the executed limit} for each risk value of `r` above what the trader executes."""
    out = {}
    for field, (limit, _how) in EXECUTION.items():
        v = _value(r, field)
        if v is not None and D(str(v)) > D(str(limit)):
            out[field] = limit
    return out
