"""THE RISK STILL OPEN, AT APPROVAL — Momentum Breakout Swing rules v3, pure.

Vincent, 2026-10-02: several plans may run on one contract; the cumulated
risk is checked when a plan is approved, the plans staying visible. The
caps are PROPOSED — 1.5 % of the reference capital residual per instrument,
3 % for the portfolio — and enforced only once ratified (`enforce`).

The residual risk of a plan, at the stop:
- a declared trade still open: the size still held (declared size minus the
  declared sales) × (fill − the stop protecting it now: `protective_stop`),
  never below zero;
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


def protective_stop(fiche: dict) -> Decimal:
    """The stop protecting the trade now (Vincent's review, 2026-10-02): a
    measured trade's own active stop; otherwise the plan's — its trailing
    stop once active, else the initial stop. A trade's actual stop is not
    declared: the plan's recommended one stands for it."""
    trade = (fiche.get("running") or {}).get("trade")
    if trade and trade.get("stop"):
        return D(trade["stop"])
    tr = fiche["trailing"]
    if tr["active"] and tr["level"]:
        return max(D(tr["level"]), D(fiche["initial_stop"]))
    return D(fiche["initial_stop"])


def residual(fiche: dict) -> Decimal:
    """The plan's risk still open at the stop, in dollars."""
    ex = fiche["execution"]
    trade_open = (fiche["trade_result"] or {}).get("exit") is None
    if ex["state"] == "declared" and ex["declared"]:
        if not trade_open:
            return D(0)
        loss = (D(ex["declared"]["entry_price"]) - protective_stop(fiche)) * held(fiche)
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


def with_fill(fiches: list, plan: dict, risk_usd) -> dict:
    """The cumulated risk once a declared fill carries `risk_usd`: the cap at
    approval does not bound a manual fill, which is recorded as declared and
    only said to be over the proposed caps."""
    capital = D(plan["reference_capital_usd"])
    others = [f for f in fiches if f["plan_id"] != plan["plan_id"]]
    own = D(str(risk_usd))
    instrument = sum((residual(f) for f in others if f["instrument"] == plan["instrument"]),
                     D(0)) + own
    portfolio = sum((residual(f) for f in others), D(0)) + own
    pct = lambda x: (x / capital * 100).quantize(D("0.01"))
    over = []
    if pct(instrument) > INSTRUMENT_CAP:
        over.append(f"{plan['instrument']} {pct(instrument)} %, over the proposed cap of "
                    f"{INSTRUMENT_CAP} % per instrument")
    if pct(portfolio) > PORTFOLIO_CAP:
        over.append(f"all plans {pct(portfolio)} %, over the proposed cap of {PORTFOLIO_CAP} %")
    return {"instrument_pct": pct(instrument), "portfolio_pct": pct(portfolio), "over": over}
