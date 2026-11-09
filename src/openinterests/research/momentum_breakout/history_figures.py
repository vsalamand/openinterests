"""THE FIGURES OF A HISTORY PERIOD (Portfolio mandate, lot B, §1.4) — pure, from the reads of `account_history`.

A period is one of Hyperliquid's rolling windows (`day`, `week`, `month`, `allTime`: « 24h · 7d · 30d · All »),
bounded by its first and last points. Its result is Hyperliquid's own: the last value of `pnlHistory`, the change of
the account's value without its deposits and withdrawals. It splits into four parts over the same bounds — an event
counts when its instant is after the first point (whose P&L is zero, everything before it included) and not after
the last — for All, everything up to the last point: Hyperliquid starts its `allTime` points after the account's first
deposit (Testnet, 2026-11-09: the deposit at 2026-08-31 07:20 UTC, the first point at 2026-09-02 22:50, worth 0):
- Trades: Σ `closedPnl` of the fills;
- Fees: Σ `fee` of the fills;
- Funding: Σ `usdc` of the funding rows;
- Open P&L change: the rest, result − (Trades − Fees + Funding) — the change of the unrealized P&L of the positions,
  opened before the period or in it, and the funding Hyperliquid stamps at a day's 00:00 when a bound falls in that
  day (§1.4, 0.33 ¢ measured on 30d and All).
A part whose read is missing is None — « Not available for this period » —, never zero; Open P&L change with it.
"""
from __future__ import annotations

from decimal import Decimal

from .market import _q as cents

D = Decimal
#: THE CHIPS AND THE PERIODS THEY ARE (§1.4)
CHIPS = {"24h": "day", "7d": "week", "30d": "month", "All": "allTime"}
#: THE TRANSFERS THAT ARE INTERNAL (§1.4): between the account's own DEXes or classes — no line
INTERNAL = ("accountClassTransfer",)


def _sum(rows, value) -> Decimal:
    return sum((D(str(value(x))) for x in rows), D(0))


def transfers(ledger, address: str, inside) -> list:
    """The deposits and withdrawals of the period, oldest first: `{time, amount, label, type}`, `amount` signed — what
    arrived (+) or left (−) the account. A `send` from the address to itself between two DEXes and an
    `accountClassTransfer` are internal: no line."""
    me, out = (address or "").lower(), []
    for x in ledger:
        if not inside(int(x["time"])):
            continue
        d = x["delta"]
        kind = d.get("type")
        if kind == "deposit":
            amount = D(d["usdc"])
        elif kind == "withdraw":
            amount = -D(d["usdc"])
        elif kind in ("internalTransfer", "send"):
            src, dst = d.get("user", "").lower(), d.get("destination", "").lower()
            value, fee = D(d["usdc"] if kind == "internalTransfer" else d["usdcValue"]), D(d.get("fee") or 0)
            if src == dst:
                continue                                # the address to itself: internal
            if dst == me:
                amount = value - fee if kind == "internalTransfer" else value   # 1 000 with a 1 fee: 999 arrived
            elif src == me:
                amount = -(value + fee) if kind == "send" else -value
            else:
                continue
        else:
            continue                                    # INTERNAL, and any type the mandate does not list
        out.append({"time": int(x["time"]), "amount": amount, "type": kind,
                    "label": "Deposit" if amount > 0 else "Withdrawal"})
    return out


def is_closing(x) -> bool:
    """A fill that closes, all or part of a position: « Close Long », « Close Short », a flip (« Long > Short »), or
    any fill Hyperliquid gives a realized P&L."""
    return x.get("dir", "").startswith("Close") or ">" in x.get("dir", "") or D(x.get("closedPnl") or 0) != 0


def closings(fills, inside) -> list:
    """The trades closed in the period, newest first: the closing fills of one order (`coin`, `oid`) grouped as one
    line — `{coin, oid, dir, time (its last fill), size, closed_pnl, fees}`. The Journal's trade (open → close, net
    after funding) is the app's record, by intention; this is the account's, the app's orders and the others."""
    out = {}
    for x in fills:
        if not inside(int(x["time"])) or not is_closing(x):
            continue
        g = out.setdefault((x["coin"], x["oid"]), {"coin": x["coin"], "oid": x["oid"], "dir": x["dir"], "time": 0,
                                                   "size": D(0), "closed_pnl": D(0), "fees": D(0)})
        g["time"] = max(g["time"], int(x["time"]))
        g["size"] += D(x["sz"])
        g["closed_pnl"] += D(x["closedPnl"])
        g["fees"] += D(x["fee"])
    return sorted(out.values(), key=lambda g: -g["time"])


def period_figures(portfolio, period: str, fills, funding, ledger, *, address=None) -> "dict | None":
    """A period's figures (§1.4), exact. `portfolio` is `account_history.portfolio`'s answer; `fills`, `funding`
    and `ledger` its other reads, None when unread. None without a portfolio read or a point in the period."""
    try:
        p = portfolio["periods"][period]
        pnl, value = p["pnlHistory"], p["accountValueHistory"]
        start, end = int(pnl[0][0]), int(pnl[-1][0])
    except (TypeError, KeyError, IndexError):
        return None

    def inside(ms: int) -> bool:
        return (period == "allTime" or start < ms <= end) and ms <= end
    result = D(str(pnl[-1][1]))
    out = {"period": period, "from_ms": start, "to_ms": end, "at_ms": portfolio.get("at_ms"),
           "fresh": portfolio.get("fresh"), "result": result,
           "curve": [(int(t), D(str(v))) for t, v in value],
           "trades": None, "fees": None, "funding": None, "open_change": None, "closed": None, "transfers": None}
    if fills is not None:
        mine = [x for x in fills if inside(int(x["time"]))]
        out["trades"], out["fees"] = _sum(mine, lambda x: x["closedPnl"]), _sum(mine, lambda x: x["fee"])
        out["closed"] = closings(fills, inside)
    if funding is not None:
        out["funding"] = _sum((x for x in funding if inside(int(x["time"]))), lambda x: x["delta"]["usdc"])
    if None not in (out["trades"], out["funding"]):
        out["open_change"] = result - (out["trades"] - out["fees"] + out["funding"])
    if ledger is not None and address:
        out["transfers"] = transfers(ledger, address, inside)
    return out


def shown(figures: dict) -> dict:
    """The figures as the screen gives them (§1.4): each part rounded to the cent, the result rounded from its exact
    value — not from the parts. An unknown part stays None."""
    return {k: None if figures[k] is None else cents(figures[k])
            for k in ("result", "trades", "fees", "funding", "open_change")}
