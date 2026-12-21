"""THE PRICES BEFORE A SCENE'S CAPTURE: a market's change is its price shown against an earlier one (`columns.facts`), no
longer a figure of the hourly pass; a scene that says « this market is up 4 % on 24h » is given the earlier price that
makes it so, where the product reads it."""
from __future__ import annotations

from decimal import Decimal as D

#: a captured context's fields (`capture.FIELDS`)
MARK, FIELDS = 1, 5


def priced(cap: dict, bases: dict, markets: dict) -> tuple:
    """`(cap, bases)` where each market's `price_change` of `markets` (`{coin: {"price_change": {window: %}}}`) is what
    its mark did: 24h from Hyperliquid's previous day price, the others from the capture that window before. A market
    already in a base keeps its other fields; one that is not has its price there alone."""
    prev, out = dict(cap.get("prev_day") or {}), {w: dict(rows) for w, rows in bases.items()}
    for coin, said in markets.items():
        for w, x in (said.get("price_change") or {}).items():
            if coin not in cap["ctx"]:
                continue
            before = str(D(cap["ctx"][coin][MARK]) / (1 + D(str(x)) / 100))
            if w == "24h":
                prev[coin] = before
                continue
            row = list(out.setdefault(w, {}).get(coin) or [None] * FIELDS)
            row[MARK] = before
            out[w][coin] = row
    return dict(cap, prev_day=prev), out
