"""THE JOURNAL'S AND PERFORMANCE'S TOTALS — the swing product mandate, revision 4, lot 4.

Per strategy and for the portfolio, net dollars and net R after fills, fees and funding, in two readings never
summed: the trades EXECUTED (`testnet.net_result`) and the REFERENCE plans followed (`follow.py`'s net). The number
of trades beside every total; a net unknown is counted apart, never as zero; a few trades never declare a strategy
a winner — no threshold here. Pure."""
from __future__ import annotations

from decimal import Decimal

D = Decimal


def _sum(rows: list) -> dict:
    known = [x for x in rows if x["usd"] is not None]
    return {"usd": sum((x["usd"] for x in known), D(0)) if known else None,
            "r": sum((x["r"] for x in known if x["r"] is not None), D(0)) if known else None,
            "n": len(rows), "unknown": len(rows) - len(known), "won": sum(1 for x in known if x["usd"] > 0)}


def totals(rows: list) -> dict:
    """`{"by_strategy": {name: total}, "portfolio": total}` of `rows` (`{strategy, usd, r}`), a total being
    `{usd, r, n, unknown, won}`; the portfolio's sums the strategies' rows, so it equals the sum of their totals."""
    by: dict = {}
    for x in rows:
        by.setdefault(x["strategy"], []).append(x)
    return {"by_strategy": {k: _sum(v) for k, v in by.items()}, "portfolio": _sum(rows)}


def readings(*, executed: list, reference: list) -> dict:
    """The two readings, side by side and never summed."""
    return {"executed": totals(executed), "reference": totals(reference)}


def r_text(x) -> str:
    from .market import r_text as r
    return r(x)


def count_text(total: dict, word: str) -> str:
    """« 3 trades · −2.7R », « 1 plan · +0.2R · 1 unknown », « 0 plans »."""
    n = total["n"]
    parts = [f"{n} {word}{'s' if n != 1 else ''}"]
    if total["r"] is not None:
        parts.append(r_text(total["r"]))
    if total["unknown"]:
        parts.append(f"{total['unknown']} unknown")
    return " · ".join(parts)
