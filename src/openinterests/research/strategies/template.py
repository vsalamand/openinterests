"""THE 4H STRUCTURE PLAN TEMPLATE, IN CODE (mandate §2, §6): the only thing that turns a
selected instrument into an entry, a stop, a Target and a size — computed as the engine
computes a rules-v3 plan (`plans._fiche_v3`), under the document's risk rules and its
Target's floor above B. It returns numbers to show; nothing here issues, sizes or
sends an order, and no order path reads it (`tests/test_strategies_guard.py`).
"""
from __future__ import annotations

from decimal import ROUND_DOWN, Decimal

from openinterests.research.momentum_breakout import plans, targets

D = Decimal
STOP_LIMIT = "10 % stop limit"


def _floor(above_b: str) -> "D | None":
    """The Target's floor above B: « none » (rules v3 until 2026-10-07) or a fraction."""
    return None if above_b == "none" else D(above_b)


def size_at(capital, fraction: Decimal, distance: Decimal, sz: int) -> Decimal:
    """The size one risk fraction of `capital` buys at `distance` to the stop, rounded down
    to the asset's step — never raised, not even to reach Hyperliquid's minimum order."""
    return (D(str(capital)) * fraction / distance).quantize(D(10) ** -sz, rounding=ROUND_DOWN)


def plan(doc: dict, candidate: dict, *, sz: int, capital_usd, daily: list, decision_ms: int) -> "dict | str":
    """The plan's numbers, or the reason there is none. `candidate`: the detection's own
    (its 4h `facts` with the structure, its `mark`); `daily`: the contract's Daily candles
    closed by the detection's 4h close, its whole history."""
    risk_rules, template = doc["risk"], doc["result"]["template"]
    stop_max, fraction = D(risk_rules["stop_max"]), D(risk_rules["risk_per_plan"])
    r_at_limit = D(risk_rules["r_at_limit"])
    st = candidate["facts"]["structure"]
    entry, low = D(str(st["entry"])), D(str(st["low"]))
    step = plans.price_step(low, sz)
    stop = (low - step).quantize(step)
    now = D(str(candidate.get("mark") or candidate["facts"]["close"]))
    if now <= stop:
        return "the price is at or under the stop"
    pstep = plans.price_step(entry, sz)
    top = (stop / (1 - stop_max)).quantize(pstep, rounding=ROUND_DOWN)
    basis = STOP_LIMIT if stop_max == plans.MAX_STOP_DISTANCE else f"{(stop_max * 100).normalize():f} % stop limit"
    if not daily:
        return f"{targets.NO_LEVEL}: the Daily history could not be read"
    bounded, why = targets.zone(daily, decision_ms=decision_ms, entry=now, top=top, stop=stop, step=pstep)
    if bounded is None:
        return f"no plan: {why}"
    if why:
        top, basis = bounded, why
    target = targets.select(daily, decision_ms=decision_ms, entry=now, zone_top=top, stop=stop,
                            structure=st, above_b=_floor(template.get("target_above_b", "none")))
    if isinstance(target, str):
        return target
    by_r = ((D(target["price"]) + r_at_limit * stop) / (1 + r_at_limit)).quantize(pstep, rounding=ROUND_DOWN)
    if by_r < top:
        top, basis = by_r, f"{r_at_limit.normalize():f}R to the Target"
    distance = top - stop
    capital = D(str(capital_usd))
    size = size_at(capital, fraction, distance, sz)
    if size <= 0:
        return "size below the asset's minimum step"
    risk = size * distance
    ref = now if now < top else top
    return {"plan_price": str(top), "buy_limit": str(top), "limit_basis": basis, "initial_stop": str(stop),
            "size_ref": str(size), "risk_ref_usd": str(risk), "reference_capital_usd": str(capital),
            "target": {"price": target["price"], "kind": target["kind"], "level_at": target["level_at"],
                       "source": target["source"], "r_from_plan": targets.r_at(target["price"], ref, stop)},
            "plan_reference_price": str(ref),
            #: §1bis.4 of the Builder v3 mandate: the price at detection, and B named for what it is
            "reference_price": str(now), "structure_high": str(entry)}
