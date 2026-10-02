"""THE TARGET OF A RULES-v3 PLAN — pure.

Vincent, 2026-10-02: every proposed plan carries an entry, an invalidation
and a numeric Target; one third is recommended for sale there, the current
trailing stop keeps the rest. The Target starts from the levels actually
met above the entry, without first imposing a wanted R:

- THE NEAREST OBSERVED LEVEL strictly above the signal 4h candle's high — a
  level the breakout has not reached yet — among the plan's indicative
  levels (`levels.observed`: previous ISO week and month highs and lows,
  confirmed weekly swing highs and lows, the Hyperliquid all-time high),
  from the contract's Daily candles closed before the signal candle opened;
- IN PRICE DISCOVERY (no observed level above), the first three-point
  Fibonacci extension above that high — C + k × (B − A), k = 1.272, 1.618,
  2.618 — only on CONFIRMED anchors: A a Daily fractal low, B the next
  fractal high after it, both confirmed (two Daily candles closed after
  them) before the signal; C the lowest low after B, strictly between A and
  B;
- otherwise NO TARGET: the instrument stays a candidate without a plan; no
  Target is ever invented.

Nothing here reads a file or the network.
"""
from __future__ import annotations

from decimal import Decimal

from . import levels
from . import record as rec

D = Decimal
SHARE = "1/3"
SOURCE = "Hyperliquid Daily candles"
FIB = (("1.272", D("1.272")), ("1.618", D("1.618")), ("2.618", D("2.618")))
KINDS = rec.TARGET_KINDS
SIDE = 2
NO_LEVEL = "no defensible Target"


def _pivots(candles: list) -> list:
    """Confirmed Daily fractal pivots (index, price, 'H' | 'L'): beyond the two
    candles before and after; all of them closed."""
    out = []
    for i in range(SIDE, len(candles) - SIDE):
        around = candles[i - SIDE:i] + candles[i + 1:i + SIDE + 1]
        if all(candles[i]["h"] > k["h"] for k in around):
            out.append((i, candles[i]["h"], "H"))
        if all(candles[i]["l"] < k["l"] for k in around):
            out.append((i, candles[i]["l"], "L"))
    return out


def anchors(candles: list) -> "dict | None":
    """A, B, C of the three-point extension from closed Daily candles, or
    None when an anchor is missing or C is not strictly between A and B."""
    piv = _pivots(candles)
    highs = [p for p in piv if p[2] == "H"]
    if not highs:
        return None
    b = highs[-1]
    lows = [p for p in piv if p[2] == "L" and p[0] < b[0]]
    after = candles[b[0] + 1:]
    if not lows or not after:
        return None
    a = lows[-1]
    c_price = min(k["l"] for k in after)
    c_at = next(k["t"] for k in after if k["l"] == c_price)
    if not a[1] < c_price < b[1]:
        return None
    return {"a": str(a[1]), "a_at": rec.iso(candles[a[0]]["t"]),
            "b": str(b[1]), "b_at": rec.iso(candles[b[0]]["t"]),
            "c": str(c_price), "c_at": rec.iso(c_at)}


def _r(price: Decimal, plan_price: Decimal, stop: Decimal) -> str:
    return str(((price - plan_price) / (plan_price - stop)).quantize(D("0.01")))


def select(daily: list, *, decision_ms: int, candle_high, plan_price, stop) -> "dict | str":
    """The Target `{price, kind, level_at, source, share, r_from_plan,
    anchors}`, or the reason there is none. `daily`: the contract's Daily
    candles closed before the signal candle opened, oldest first, Decimals."""
    high, entry, stop = D(str(candle_high)), D(str(plan_price)), D(str(stop))
    ref = max(high, entry)
    above = [lv for lv in levels.observed(daily, decision_ms) if D(lv["price"]) > ref]
    if above:
        lv = min(above, key=lambda x: (D(x["price"]), levels.PRIORITY.index(x["kind"])))
        return {"price": lv["price"], "kind": lv["kind"], "level_at": lv["at"],
                "source": SOURCE, "share": SHARE,
                "r_from_plan": _r(D(lv["price"]), entry, stop), "anchors": None}
    abc = anchors(daily)
    if abc is None:
        return f"{NO_LEVEL}: price discovery, Fibonacci anchors not confirmed"
    a, b, c = D(abc["a"]), D(abc["b"]), D(abc["c"])
    for name, k in FIB:
        price = c + k * (b - a)
        if price > ref:
            q = D(1).scaleb(min(b.as_tuple().exponent, c.as_tuple().exponent))
            price = price.quantize(q)
            return {"price": str(price), "kind": f"Fibonacci {name} extension",
                    "level_at": abc["b_at"], "source": SOURCE, "share": SHARE,
                    "r_from_plan": _r(price, entry, stop), "anchors": abc}
    return f"{NO_LEVEL}: price discovery, every Fibonacci extension under the breakout"


def r_from(target: dict, price, stop) -> str:
    """The Target's distance in R from another entry (a declared fill)."""
    return _r(D(target["price"]), D(str(price)), D(str(stop)))
