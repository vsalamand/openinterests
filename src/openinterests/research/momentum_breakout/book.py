"""THE BOOK BEFORE CONFIRM AND THE FUNDING BEFORE THE ORDER — the swing product mandate, revision 4, lot 4.

Read-only, before Confirm: what the account would lose if every stop were hit — the open positions', the approved
attempts still pending and this trade's, each measured from its entry —, in dollars and in % of the allocated
capital (Profile › Capital and risk); the Long and Short counts and the sum per asset; the usable margin on the
order's DEX. A stop unknown leaves the sum unknown and a margin unread reads « unknown »: never zero, never flat.
Never the words « total risk ».

The funding before the order: what the position would pay (−) or receive (+) in a day at the 24h average hourly
rate, with the current rate beside it — never a total over the trade, whose length nobody knows.

Pure: the caller reads the account, the fiches and the rates.
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from . import ui

D = Decimal
CENT = D("0.01")


def _signed(side: str) -> int:
    return -1 if side == "short" else 1


def at_stop(leg: dict) -> "Decimal | None":
    """The leg's result at its stop, from its entry: `size × (stop − entry)`, a short's sign turned."""
    if leg.get("stop") is None or leg.get("entry") is None or leg.get("size") is None:
        return None
    return abs(D(leg["size"])) * (D(leg["stop"]) - D(leg["entry"])) * _signed(leg["side"])


def book(*, positions: list, pending: list, this: dict, capital, margin) -> dict:
    """`{at_stops_usd, pct, long, short, by_asset, margin_usd}`: the loss at the stops of `positions`, `pending`
    and `this` (None when one is unknown), its share of `capital` in % (None without one), the Long and Short
    counts, the sum per asset (a builder DEX's market joins its asset), and the usable margin as read."""
    legs = [*positions, *pending, this]
    each = [at_stop(x) for x in legs]
    total = None if any(x is None for x in each) else sum(each, D(0))
    by_asset: dict = {}
    for x, loss in zip(legs, each):
        asset = ui.short(x["coin"])
        by_asset[asset] = None if loss is None or by_asset.get(asset, D(0)) is None \
            else by_asset.get(asset, D(0)) + loss
    pct = (abs(total) / D(capital) * 100).quantize(D("0.1"), ROUND_HALF_UP) \
        if total is not None and capital else None
    return {"at_stops_usd": None if total is None else total.quantize(CENT, ROUND_HALF_UP), "pct": pct,
            "long": sum(1 for x in legs if x["side"] != "short"), "short": sum(1 for x in legs if x["side"] == "short"),
            "by_asset": {k: None if v is None else v.quantize(CENT, ROUND_HALF_UP) for k, v in by_asset.items()},
            "legs_by_asset": {a: sum(1 for x in legs if ui.short(x["coin"]) == a) for a in by_asset},
            "margin_usd": None if margin is None else D(margin), "capital": None if capital is None else D(capital)}


def money(x) -> str:
    x = D(x).quantize(CENT, ROUND_HALF_UP)
    return f'{"−" if x < 0 else ""}${abs(x):,.2f}'


def margin_text(margin) -> str:
    return "unknown" if margin is None else money(margin)


def lines(b: dict, *, this_asset: str) -> list:
    """The book's rows, `(label, value, aside)`: at the stops with its share, the sides, this asset's sum when
    something else already rides on it, the usable margin."""
    cap = b.get("capital")
    rows = [("At the stops", "unknown" if b["at_stops_usd"] is None else money(b["at_stops_usd"]),
             f"{b['pct']} % of ${cap.normalize():,f}" if b["pct"] is not None and cap else "")]
    rows.append(("Long · Short", f"{b['long']} · {b['short']}", ""))
    asset = ui.short(this_asset)
    if b["legs_by_asset"].get(asset, 0) > 1:
        v = b["by_asset"][asset]
        rows.append((f"{asset} at the stops", "unknown" if v is None else money(v), ""))
    rows.append(("Margin", margin_text(b["margin_usd"]), "usable" if b["margin_usd"] is not None else ""))
    return rows


# -- the funding before the order -------------------------------------------------------------------------------

def _pct_h(rate) -> Decimal:
    return (D(str(rate)) * 100).quantize(D("0.0001"), ROUND_HALF_UP)


def funding_day(*, notional, rates: list, current, short: bool) -> "dict | None":
    """`{per_day_usd, avg_h_pct, now_h_pct}`: the position's cash in a day at the mean of `rates` (Hyperliquid's
    `fundingHistory` over the last 24 h, hourly), a long paying a positive rate, a short receiving it. None when
    no rate is read."""
    if not rates:
        return None
    avg = sum((D(str(r["fundingRate"])) for r in rates), D(0)) / len(rates)
    day = D(notional) * avg * 24 * (1 if short else -1)
    return {"per_day_usd": day.quantize(CENT, ROUND_HALF_UP), "avg_h_pct": _pct_h(avg),
            "now_h_pct": None if current is None else _pct_h(current)}


def _pct_text(x) -> str:
    return f'{"−" if x < 0 else ""}{abs(x)} %/h'


def funding_text(f: dict) -> tuple:
    """`(value, aside)`: « ≈ −$0.31 per day », « 24h avg 0.0013 %/h · now 0.0013 %/h »."""
    now = f"now {_pct_text(f['now_h_pct'])}" if f.get("now_h_pct") is not None else "now unknown"
    return f"≈ {money(f['per_day_usd'])} per day", f"24h avg {_pct_text(f['avg_h_pct'])} · {now}"
