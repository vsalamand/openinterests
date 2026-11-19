"""WHAT THE TRADER EXECUTES TODAY (Strategy Builder v2 mandate §2.5): read from the code
that sizes and issues plans, never from a strategy document. A draft takes any positive
risk value; the page shows these limits beside each field and marks a value beyond one
in amber. Nothing here changes them: no order path reads a document.
"""
from __future__ import annotations

from decimal import Decimal

from openinterests.research.momentum_breakout import plans, scan
from openinterests.account import risk

D = Decimal
#: field → (the limit executed today, how it applies); the exposure caps only alert. NO RISK PER PLAN HERE
#: (Mainnet readiness plan, M1b): the trader takes the strategy's own fraction of the allocated capital, capped by the
#: Profile's max risk — the economic parameters are the Profile's (Vincent, 2026-10-19).
EXECUTION = {
    "stop_max": (plans.MAX_STOP_DISTANCE, "the widest stop below the maximum buy price"),
    "exposure.per_instrument": (risk.INSTRUMENT_ALERT / 100, "alert only"),
    "exposure.book": (risk.PORTFOLIO_ALERT / 100, "alert only"),
}


#: WHAT EACH LIMIT IS TODAY (Builder v3 §8.6): applied by the trader when it sizes or refuses
#: an order, applied by the detection in service, or a threshold that only alerts.
KIND = {"stop_max": "trader", "exposure.per_instrument": "alert", "exposure.book": "alert"}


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
