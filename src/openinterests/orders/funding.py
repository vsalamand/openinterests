"""THE FUNDING BEFORE THE ORDER — the swing product mandate, revision 4, lot 4.

What the position would pay (−) or receive (+) in a day at the 24h average hourly rate of the order's network
(Testnet, where it would pay it): « ≈ −$0.31 per day » — never a total over the trade, whose length nobody knows;
no rate read, no figure, never a zero. The book before Confirm is not shown (Vincent, 2026-10-14) and not computed.
"""
from __future__ import annotations

import json
import urllib.request
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from openinterests.app import ui

D = Decimal
CENT = D("0.01")
RATES_FILE = "web-funding-rates.json"
H_MS = 3_600_000


def per_day(*, notional, rates: list, short: bool) -> "Decimal | None":
    """The position's cash in a day at the mean of `rates` (Hyperliquid's `fundingHistory`, hourly, last 24 h): a long
    pays a positive rate, a short receives it. None when no rate is read."""
    if not rates:
        return None
    avg = sum((D(str(r["fundingRate"])) for r in rates), D(0)) / len(rates)
    return (D(notional) * avg * 24 * (1 if short else -1)).quantize(CENT, ROUND_HALF_UP)


def text(day) -> str:
    """« ≈ −$0.31 per day »."""
    return f'≈ {"−" if day < 0 else ""}${abs(day):,.2f} per day'


def view(rates: "dict | None", f: dict, n: dict) -> "str | None":
    """The order card's Funding value for this plan at the figures `n` its Confirm would send; no size or no rate:
    None, no row."""
    got = (rates or {}).get(f["instrument"])
    if not got or n.get("qty") is None:
        return None
    day = per_day(notional=D(n["qty"]) * D(str(n["basis"])), rates=got, short=ui.is_short(f))
    return None if day is None else text(day)


def _post(body: dict, *, timeout=6):
    from openinterests.app.market_page import circuit_info
    req = urllib.request.Request(circuit_info(), data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def rates(root, coins, *, now_ms: int, post=_post) -> dict:
    """`{coin: [last 24 h of hourly rates]}` on Testnet, `fundingHistory` kept per coin for the hour; a coin unread is
    absent — no figure, never a zero."""
    path = Path(root) / RATES_FILE if root else None
    hour = now_ms // H_MS
    kept = {}
    if path is not None:
        try:
            kept = json.loads(path.read_text())
        except (OSError, ValueError):
            kept = {}
    if kept.get("hour") != hour:
        kept = {"hour": hour, "coins": {}}
    out, changed = {}, False
    for coin in sorted(set(coins)):
        if coin not in kept["coins"]:
            try:
                got = post({"type": "fundingHistory", "coin": coin, "startTime": int(now_ms - 24 * H_MS)})
                kept["coins"][coin] = [{"time": x["time"], "fundingRate": x["fundingRate"]} for x in got]
                changed = True
            except Exception:                           # noqa: BLE001 — unread: no figure
                continue
        out[coin] = kept["coins"][coin]
    if changed and path is not None:
        try:
            path.write_text(json.dumps(kept))
        except OSError:
            pass
    return out
