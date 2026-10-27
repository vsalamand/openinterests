"""THE SWEEP OF A KEY LEVEL — the swing failure's building block (Vincent, 2026-10-12), pure.

A swing failure is not a criterion: it is a strategy composed in the Builder. Its block is the
key-level condition (`level.condition`) with two comparisons and a second kind of level:

- the LEVEL, two kinds never interchangeable:
    `period` the matrix's level (Level × Period, `levels.matrix`) as it stood when the candle opened;
    `pivot`  a confirmed swing pivot of the condition's own candle — strict over `strength`
             candles each side (`pivot4h._pivots`' rule with that strength), confirmed at the
             `strength`-th close after it, and UNTOUCHED: no close beyond it since its
             confirmation. A pivot confirmed after a candle opened is never swept by that candle;
             of the untouched pivots the candle's wick crosses, the most recent is its level;
- `swept_above`: a closed candle whose high is strictly above the level and whose close is at or
  under it — a rejection, read Short; `swept_below` is the mirror, read Long. A wick beyond that
  also CLOSES beyond is a breakout: refused, said in words;
- the LIFE: the rejection passes at its close and for the next `life` closes of its own timeframe
  (default 12), so that other conditions of the strategy can join; a close back beyond the level
  ends it (the level is broken);
- AGAIN: `yes`, a new rejection of the same level is a new signal; `no`, the level is spent after
  its first rejection (a period level is the same while its value is; a pivot is its candle).

`judge` returns the most recent living rejection — the ANCHOR a recommendation is identified by
(`engine.signal_key`) and whose wick a signal-candle stop stays beyond (`composer.plan`) — or why
there is none. Nothing here reads a file or the network.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from . import levels as lv

D = Decimal
SWEEPS = ("swept_above", "swept_below")
#: The side a sweep reads (`store.contradiction`, the Builder's tag)
SIDE = {"swept_above": "short", "swept_below": "long"}
KINDS = ("period", "pivot")
#: A CLOSE BEYOND A PIVOT OR B (M3, revision 4): the event of an identifiable trigger level
CLOSES = ("closes_above", "closes_below")
PIVOT_SIDES = ("high", "low")
STRENGTHS = ("2", "3", "5")
AGAIN = ("yes", "no")
LIFE = "12"
LIFE_RANGE = (1, 100)
STEP = {"4H": 14_400_000, "1H": 3_600_000, "1D": 86_400_000}
SAID = {"4H": "4h", "1H": "1h", "1D": "Daily"}


def is_sweep(c: dict) -> bool:
    return c.get("element") == "level.condition" and c.get("comparison") in SWEEPS


def kind(c: dict) -> str:
    return (c.get("params") or {}).get("kind", "period")


def life(c: dict) -> int:
    return int((c.get("params") or {}).get("life", LIFE))


def again(c: dict) -> bool:
    return (c.get("params") or {}).get("again", "yes") == "yes"


def check(c: dict) -> list:
    """The level condition's parameters coherent with its kind and comparison, or why not."""
    p, cmp, out = c["params"], c["comparison"], []
    k = p.get("kind", "period")
    if k == "key":
        #: THE AUTOMATIC KEY LEVEL (2026-10-27): the engine chooses the reference, an Entry trigger read by a close
        #: beyond it — nothing else to name
        if {"level", "period", "side", "strength"} & set(p):
            out.append("a key level names no level, period, side or strength: the engine chooses it")
        if cmp not in CLOSES:
            out.append("a key level is read by a close beyond it (closes above or closes below)")
        if c.get("role") not in (None, "entry"):
            out.append("a key level is an Entry trigger")
    elif k == "b":
        #: B OF THE CONFIRMED STRUCTURE (M3, revision 4): a close beyond it, nothing else to name
        if {"level", "period", "side", "strength"} & set(p):
            out.append("B names no level, period, side or strength")
        if cmp not in CLOSES:
            out.append("B is read by a close beyond it (closes above or closes below)")
    elif k == "pivot":
        if not {"side", "strength"} <= set(p) or {"level", "period"} & set(p):
            out.append("a swing pivot names its side and strength, no level or period")
        if cmp not in SWEEPS + CLOSES:
            out.append("a swing pivot is read by a sweep or a close beyond it")
        elif p.get("side") and p["side"] != ("high" if cmp in ("swept_above", "closes_above") else "low"):
            out.append(f"{cmp.replace('_', ' ')} reads a swing {'high' if cmp in ('swept_above', 'closes_above') else 'low'}")
    elif not {"level", "period"} <= set(p) or {"side", "strength"} & set(p):
        out.append("a period level names its level and period, no side or strength")
    if cmp not in SWEEPS and {"life", "again"} & set(p):
        out.append("life and again belong to a sweep")
    return out


def _utc(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%-d %b %H:%M UTC")


def pivots(cs: list, strength: int, side: str) -> list:
    """Strict pivots of `side` over `strength` candles each side: [(index, price)]."""
    key, out = ("h" if side == "high" else "l"), []
    for p in range(strength, len(cs) - strength):
        around = cs[p - strength:p] + cs[p + 1:p + strength + 1]
        if all((cs[p][key] > k[key]) if side == "high" else (cs[p][key] < k[key]) for k in around):
            out.append((p, cs[p][key]))
    return out


def last_pivot(cs: list, strength: int, side: str, before: int) -> "tuple | None":
    """THE LAST CONFIRMED SWING PIVOT (M3, revision 4) known when candle `before` opens — confirmed by the close of
    the `strength`-th candle after it, never sooner: (price, its candle's open ms), or None."""
    got = [(j, price) for j, price in pivots(cs[:before], strength, side) if j + strength + 1 <= before]
    if not got:
        return None
    j, price = got[-1]
    return price, cs[j]["t"]


def _beyond(price, level, above: bool) -> bool:
    return price > level if above else price < level


class _Levels:
    """The level each candle is judged against, as known when it opened."""

    def __init__(self, c: dict, cs: list, *, daily: list, four: list, step: int):
        self.c, self.cs, self.step, self.daily, self.four = c, cs, step, daily, four
        p = c["params"]
        self.above = c["comparison"] == "swept_above"
        if kind(c) == "pivot":
            self.n = int(p["strength"])
            self.pivots = pivots(cs, self.n, p["side"])
            self.what = f"swing {p['side']}"
        else:
            self.what = f"{p['period']} · {lv.NAMES[p['level']]}"

    def at(self, i: int):
        """(level, identity, the first candle it is known from, its words, the instant it comes from — the pivot's
        candle or the period's start) crossed by candle i's wick, or None (no level crossed), or the reason the
        level is not known."""
        k = self.cs[i]
        wick = k["h"] if self.above else k["l"]
        if kind(self.c) == "pivot":
            crossed = [(j, price) for j, price in self.pivots if j + self.n + 1 <= i and _beyond(wick, price, self.above)
                       and not any(_beyond(x["c"], price, self.above) for x in self.cs[j + self.n + 1:i])]
            if not crossed:
                return None
            j, price = crossed[-1]
            return price, ("pivot", j), j + self.n + 1, f"{self.what} of {_utc(self.cs[j]['t'])}", self.cs[j]["t"]
        p = self.c["params"]
        cell = lv.matrix(self.daily, self.four, at_ms=k["t"])[p["period"]][p["level"]]
        if cell.get("state") == lv.UNDECIDABLE:
            return cell.get("reason") or f"{self.what} not known"
        price = D(str(cell["value"]))
        if not _beyond(wick, price, self.above):
            return None
        start = cell["period"][1] if p["level"].startswith("prev_") else cell["period"][0]
        first = next((x for x, y in enumerate(self.cs) if y["t"] >= start), i)
        return price, ("period", price), first, self.what, int(start)


def judge(c: dict, cs: list, *, daily: list, four: list, candle: str) -> dict:
    """{"state": "pass" | "fail" | "undecidable", "reason", "anchor"} on closed candles `cs` of the
    condition's timeframe (the last the latest closed). The anchor: the rejection candle, its level."""
    if not cs:
        return {"state": "undecidable", "reason": f"no closed {candle} candle", "anchor": None}
    step, said = STEP[candle], SAID[candle]
    levels = _Levels(c, cs, daily=daily, four=four, step=step)
    above, last, n = levels.above, len(cs) - 1, life(c)
    over, under = ("above", "under") if above else ("under", "above")
    first_reason = None
    for i in range(last, max(-1, last - n - 1), -1):
        got = levels.at(i)
        if got is None:
            continue
        if isinstance(got, str):
            if i == last:
                return {"state": "undecidable", "reason": got, "anchor": None}
            continue
        price, ident, known, words, origin = got
        k = cs[i]
        if _beyond(k["c"], price, above):                     # the wick and the close beyond: a breakout
            first_reason = first_reason or (
                f"breakout: the {said} close {k['c']} {over} {price} ({words}), not a failure" if i == last else
                f"level broken: a {said} close {over} {price} on {_utc(k['t'])}")
            continue
        if not again(c) and any(_beyond(x["h"] if above else x["l"], price, above) and not _beyond(x["c"], price, above)
                                for x in cs[known:i]):
            continue                                          # the level is spent: its first rejection holds it
        broke = next((x for x in cs[i + 1:] if _beyond(x["c"], price, above)), None)
        if broke is not None:
            first_reason = first_reason or f"level broken: a {said} close {over} {price} on {_utc(broke['t'])}"
            continue
        wick = k["h"] if above else k["l"]
        return {"state": "pass", "reason": None,
                "value": f"rejected {_utc(k['t'])}: {'high' if above else 'low'} {wick} {over} {price} ({words}), "
                         f"close {k['c']} back {under}",
                "anchor": {"t": k["t"], "close_ms": k["t"] + step, "candle": candle, "side": c["comparison"],
                           "high": str(k["h"]), "low": str(k["l"]), "close": str(k["c"]), "level": str(price),
                           #: WHERE THE LEVEL COMES FROM, for the chart's segment (lot 1, 2026-10-13)
                           "level_at": origin}}
    return {"state": "fail", "anchor": None,
            "reason": first_reason or f"no rejection of a {levels.what} in the last {n + 1} {said} candles"}
