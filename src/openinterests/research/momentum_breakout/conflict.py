"""THE CONFLICT MARK — the swing product mandate, revision 4, lot 4, §0bis.5: the mark starts with the same market.

Two open recommendations on one market, whatever their strategies and sides, each carry the mark: the other's
strategy and side, and the rule that decides between them — one trade per market, applied at Approve. No priority
between strategies: the trader decides. Pure."""
from __future__ import annotations

from . import ui

RULE = "one trade per market"


def conflicts(fiches, *, now_ms: int) -> dict:
    """`{plan_id: [{strategy, side, number}, …]}`: for each recommendation open now (`ui.is_candidate`), the others
    open on its market. A recommendation alone on its market is absent."""
    open_ = [f for f in fiches if ui.is_candidate(f, now_ms)]
    out = {}
    for f in open_:
        others = [{"strategy": ui.strategy_name(g), "side": "Short" if ui.is_short(g) else "Long",
                   "number": (g.get("approval") or {}).get("number")}
                  for g in open_ if g is not f and g["instrument"] == f["instrument"]]
        if others:
            out[f["plan_id"]] = others
    return out


def words(others: list) -> str:
    """« Conflict · Ttttt Short · one trade per market »."""
    return f"Conflict · {', '.join(o['strategy'] + ' ' + o['side'] for o in others)} · {RULE}"


def mark(fiches, *, now_ms: int) -> list:
    """The fiches, each open recommendation in conflict carrying its `conflicts` (the others), the rest unchanged."""
    got = conflicts(fiches, now_ms=now_ms)
    return [dict(f, conflicts=got[f["plan_id"]]) if f.get("plan_id") in got else f for f in fiches]
