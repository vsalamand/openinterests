"""THE RISK STILL OPEN, AT APPROVAL — Momentum Breakout Swing rules v3, pure.

Vincent, 2026-10-02: several plans may run on one contract; the cumulated
risk is checked when a plan is approved, the plans staying visible. The
caps are PROPOSED — 1.5 % of the reference capital residual per instrument,
3 % for the portfolio — and enforced only once ratified (`enforce`).

The residual risk of a plan, at the stop:
- a declared trade still open: the size still held (declared size minus the
  declared sales) × (fill − initial stop), never below zero;
- an approved plan whose execution is not declared yet, still open: its
  planned risk (the plan's 0.75 %);
- any other plan (pending, rejected, expired, closed): none.

Nothing here reads a file or the network.
"""
from __future__ import annotations

from decimal import Decimal

D = Decimal
INSTRUMENT_CAP = D("1.5")          # % of the reference capital, proposed
PORTFOLIO_CAP = D("3")             # % of the reference capital, proposed


def held(fiche: dict) -> Decimal:
    """The size of the declared trade still held."""
    d = fiche["execution"]["declared"]
    if not d:
        return D(0)
    return D(d["size"]) - sum((D(s["size"]) for s in fiche["execution"].get("sales", [])), D(0))


def residual(fiche: dict) -> Decimal:
    """The plan's risk still open at the stop, in dollars."""
    ex = fiche["execution"]
    trade_open = (fiche["trade_result"] or {}).get("exit") is None
    if ex["state"] == "declared" and ex["declared"]:
        if not trade_open:
            return D(0)
        loss = (D(ex["declared"]["entry_price"]) - D(fiche["initial_stop"])) * held(fiche)
        return max(loss, D(0))
    if fiche["decision"]["choice"] == "approved" and fiche["status"] == "active":
        return D(fiche["risk_ref_usd"])
    return D(0)


def exposure(fiches: list, plan: dict, *, enforce: bool = False) -> dict:
    """What approving `plan` would leave open, in % of its reference capital:
    on its instrument and in the portfolio, with the proposed caps and, when
    `enforce`, the refusal."""
    capital = D(plan["reference_capital_usd"])
    others = [f for f in fiches if f["plan_id"] != plan["plan_id"]]
    own = D(plan["risk_ref_usd"])
    instrument = sum((residual(f) for f in others if f["instrument"] == plan["instrument"]),
                     D(0)) + own
    portfolio = sum((residual(f) for f in others), D(0)) + own
    pct = lambda x: (x / capital * 100).quantize(D("0.01"))
    out = {"instrument_pct": pct(instrument), "portfolio_pct": pct(portfolio),
           "instrument_cap": INSTRUMENT_CAP, "portfolio_cap": PORTFOLIO_CAP,
           "enforced": enforce, "refusal": None}
    if out["instrument_pct"] > INSTRUMENT_CAP:
        out["over"] = f"{plan['instrument']} would carry {out['instrument_pct']} % (cap {INSTRUMENT_CAP} %)"
    elif out["portfolio_pct"] > PORTFOLIO_CAP:
        out["over"] = f"the portfolio would carry {out['portfolio_pct']} % (cap {PORTFOLIO_CAP} %)"
    else:
        out["over"] = None
    if enforce and out["over"]:
        out["refusal"] = f"Risk cap: {out['over']}; Approve is refused."
    return out
