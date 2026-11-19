"""THE MAINNET RISK, AT APPROVAL — Momentum Breakout Swing rules v3, pure.

Vincent, 2026-10-02: several plans may run on one contract; the cumulated
risk is shown when a plan is approved, as an ALERT, never a condition: 1.5 %
of the reference capital per instrument and 3 % overall are benchmarks —
going over them blocks neither Approve nor Confirm; the decision is
Vincent's. With 1 % per new plan, they are reached at the second plan on an
instrument and the fourth overall.

TWO MAINNET RISKS, never mixed, and an estimate at the stops — never a
maximum loss (gaps and fees come on top):
- POSITIONS: a trade declared on Mainnet, still open: the size still held ×
  (fill − the stop protecting it now: `protective_stop`), never below zero;
- PLANS WAITING: an approved plan still open, not executed on Mainnet: its
  planned risk (its reference risk).
A TESTNET TRADE COUNTS AS NEITHER (Vincent, 2026-10-02): a plan executed on
Testnet, or approved as a Testnet order (`testnet` — the plan ids the
caller read in the approval registry), adds no Mainnet risk.
"""
from __future__ import annotations

from decimal import Decimal

D = Decimal
#: ALERT BENCHMARKS, % of the reference capital: never a refusal.
INSTRUMENT_ALERT = D("1.5")
PORTFOLIO_ALERT = D("3")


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


def position(fiche: dict) -> Decimal:
    """The Mainnet position's risk still open at the stop, or 0."""
    from openinterests.research.momentum_breakout import record
    ex = fiche["execution"]
    if not record.measured(fiche) or (fiche["trade_result"] or {}).get("exit") is not None:
        return D(0)
    loss = (D(ex["declared"]["entry_price"]) - protective_stop(fiche)) * held(fiche)
    return max(loss, D(0))


def on_testnet(fiche: dict, testnet=frozenset()) -> bool:
    """Executed on Testnet, or approved as a Testnet order."""
    d = fiche["execution"]["declared"]
    return fiche["plan_id"] in testnet or bool(d and d["venue"] != _price_venue())


def _price_venue() -> str:
    from openinterests.research.momentum_breakout import record
    return record.PRICE_VENUE


def waiting(fiche: dict, testnet=frozenset()) -> Decimal:
    """The planned risk of an approved plan still open, not executed on
    Mainnet — never a Testnet trade's."""
    from openinterests.research.momentum_breakout import record
    if record.measured(fiche) or on_testnet(fiche, testnet):
        return D(0)
    if fiche["decision"]["choice"] == "approved" and fiche["status"] == "active":
        return D(fiche["risk_ref_usd"])
    return D(0)


def residual(fiche: dict, testnet=frozenset()) -> Decimal:
    """Both Mainnet risks of a plan, at the stop."""
    return position(fiche) + waiting(fiche, testnet)


def _pct(x: Decimal, capital: Decimal) -> Decimal:
    return (x / capital * 100).quantize(D("0.01"))


def _over(coin: str, instrument: Decimal, portfolio: Decimal) -> list:
    out = []
    if instrument > INSTRUMENT_ALERT:
        out.append(f"{coin} {instrument} % over the {INSTRUMENT_ALERT} % per-instrument benchmark")
    if portfolio > PORTFOLIO_ALERT:
        out.append(f"all plans {portfolio} % over the {PORTFOLIO_ALERT} % overall benchmark")
    return out


def exposure(fiches: list, plan: dict, testnet=frozenset()) -> dict:
    """What approving `plan` would leave at risk on Mainnet, in % of its
    reference capital: the positions, the plans waiting (this one included,
    unless it is a Testnet order), its instrument and the total, and the
    benchmarks gone over — an alert."""
    capital = D(plan["reference_capital_usd"])
    others = [f for f in fiches if f["plan_id"] != plan["plan_id"]]
    counted = not on_testnet(plan, testnet)
    own = D(plan["risk_ref_usd"]) if counted else D(0)
    positions = sum((position(f) for f in others), D(0))
    pending = sum((waiting(f, testnet) for f in others), D(0)) + own
    instrument = sum((residual(f, testnet) for f in others
                      if f["instrument"] == plan["instrument"]), D(0)) + own
    out = {"positions_pct": _pct(positions, capital), "waiting_pct": _pct(pending, capital),
           "instrument_pct": _pct(instrument, capital),
           "portfolio_pct": _pct(positions + pending, capital),
           "instrument_alert": INSTRUMENT_ALERT, "portfolio_alert": PORTFOLIO_ALERT,
           "counted": counted}
    out["over"] = _over(plan["instrument"], out["instrument_pct"], out["portfolio_pct"])
    return out


def with_fill(fiches: list, plan: dict, risk_usd) -> dict:
    """The Mainnet risk once a declared Mainnet fill carries `risk_usd` in
    place of the plan's planned risk — said against the benchmarks, never
    refused: a manual fill is recorded as declared."""
    capital = D(plan["reference_capital_usd"])
    others = [f for f in fiches if f["plan_id"] != plan["plan_id"]]
    own = D(str(risk_usd))
    instrument = sum((residual(f) for f in others if f["instrument"] == plan["instrument"]),
                     D(0)) + own
    portfolio = sum((residual(f) for f in others), D(0)) + own
    i, p = _pct(instrument, capital), _pct(portfolio, capital)
    return {"instrument_pct": i, "portfolio_pct": p, "over": _over(plan["instrument"], i, p)}
