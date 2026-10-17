"""THE SHORT A′–B′–C′ STRUCTURE AND ITS PLAN, pure (Vincent, 2026-10-12) — the mirror of
Momentum Long's 4h structure (`pivot4h.structure`), as the study defines it
(reviews 13-strategy-builder-step0/short-abc-v2), on closed 4h candles:

    B′  the most recent confirmed pivot LOW — refused if a 4h close fell under it since
        its confirmation;
    A′  the most recent confirmed pivot HIGH before B′ (where the leg down started);
    C′  the most recent confirmed pivot HIGH after B′, lower than A′ (a lower high) —
        refused if a 4h close rose above it since its confirmation;
    the last 4h close strictly between B′ and C′;
    THE MINIMUM LEG (Vincent's decision, short only): |C′ − B′| ≥ 1 × ATR 14 on the 4h
    candles closed at the decision — the mean of their last 14 true ranges, the study's
    measure — otherwise refused.

The pivots are the long's own (`pivot4h._pivots`: strict over two candles each side,
confirmed at the second close after). The structure is returned in the long's slots —
`origin` A′, `entry` B′, `low` C′ — so the chart's letters and a plan's identity read it
as they read the long's; `side` says it is the short's.

THE PLAN (structure entry, stop above C′, key-level Target):
    stop        one price step above C′;
    zone        from the close down to the higher of close − ½ risk and the stop limit
                (stop ÷ 1.10 for 10 %); a credible support inside bounds it one step above;
    Target      the nearest credible support strictly under the zone's bottom AND at least
                2 % under B′ — previous week low, previous month low, weekly swing low,
                Hyperliquid all-time low; credible = no Daily close under it since it
                formed. Else the projection C′ − k × (A′ − B′), the first k of 1.0, 1.272,
                1.618, 2.618 under both bounds. Else no plan;
    minimum sell price  max(zone bottom, (Target + 2 × stop) ÷ 3) — 2 the R at the limit;
    kept when the close is at or above the minimum sell price.

Nothing here reads a file or the network.
"""
from __future__ import annotations

from decimal import Decimal

from openinterests.research.momentum_breakout import levels, pivot4h, plans
from openinterests.research.momentum_breakout import record as rec

D = Decimal
H4, DAY = pivot4h.FOUR_HOURS_MS, pivot4h.DAY_MS
SIDE = pivot4h.PIVOT_SIDE
ATR_N = 14
#: THE MINIMUM LEG, in ATR 14 on 4h (Vincent, 2026-10-12)
MIN_LEG_ATR = D(1)
BELOW_B = D("0.02")
LOWS = ("previous week low", "previous month low", "weekly swing low", "Hyperliquid all-time low")
PROJECTIONS = (("structure projection 1.0", D("1.0")), ("Fibonacci 1.272 extension", D("1.272")),
               ("Fibonacci 1.618 extension", D("1.618")), ("Fibonacci 2.618 extension", D("2.618")))
NO_TARGET = "no defensible Target: no credible support 2 % under B′, every projection inside the zone"


def atr(candles: list, n: int = ATR_N) -> "Decimal | None":
    """The mean of the last `n` true ranges, or None with fewer than n + 1 candles."""
    if len(candles) < n + 1:
        return None
    tr = [max(k["h"] - k["l"], abs(k["h"] - p["c"]), abs(k["l"] - p["c"])) for p, k in zip(candles, candles[1:])]
    return sum(tr[-n:]) / n


#: a unit's word in a refusal, by the duration of its candle
UNIT = {3_600_000: "1h", H4: "4h", DAY: "Daily"}


def structure(candles: list, step: int = H4) -> "dict | str":
    """A′, B′, C′ from closed 4h candles (the last the latest closed), or the first rule
    that refuses them, in words. ANY UNIT (timeframe mandate §6): `step` dates the
    confirmation and names the unit; the minimum leg is in ATR 14 of the same candles."""
    u = UNIT[step]
    last = len(candles) - 1
    piv = pivot4h._pivots(candles, last)
    lows = [p for p in piv if p[2] == "L"]
    if not lows:
        return "no confirmed pivot low"
    b = lows[-1]
    if any(k["c"] < b[1] for k in candles[b[0] + SIDE + 1:]):
        return f"B′ broken: a {u} close under it since its confirmation"
    after = [p for p in piv if p[2] == "H" and p[0] > b[0]]
    before = [p for p in piv if p[2] == "H" and p[0] < b[0]]
    if not after:
        return "no pivot high after B′ yet"
    if not before:
        return "no pivot high before B′"
    c, a = after[-1], before[-1]
    if not c[1] < a[1]:
        return "C′ not under A′: no lower high"
    if any(k["c"] > c[1] for k in candles[c[0] + SIDE + 1:]):
        return f"C′ broken: a {u} close above it since its confirmation"
    close = candles[-1]["c"]
    if not b[1] < close < c[1]:
        return "the close is not between B′ and C′"
    width = atr(candles)
    if width is None or width <= 0:
        return f"{u} history too short for ATR 14"
    leg = abs(c[1] - b[1]) / width
    if leg < MIN_LEG_ATR:
        return f"B′→C′ leg {leg.quantize(D('0.01'))} × ATR 14, under {MIN_LEG_ATR} × ATR 14"
    t = lambda i: candles[i]["t"]                                   # noqa: E731
    return {"side": "short", "origin": a[1], "origin_at": t(a[0]), "entry": b[1], "entry_at": t(b[0]),
            "low": c[1], "low_at": t(c[0]), "confirmed_at": t(c[0] + SIDE) + step,
            "close": close, "atr_14": width, "leg_atr": leg}


def _observed(daily: list, decision_ms: int) -> list:
    out = levels.observed(daily, decision_ms)
    closed = [k for k in daily if k["t"] + DAY <= decision_ms]
    if closed:                                         # the mirror of the all-time high the long reads
        k = min(closed, key=lambda k: k["l"])
        out.append({"price": str(k["l"]), "kind": "Hyperliquid all-time low", "at": rec.iso(k["t"])})
    return out


def supports(daily: list, decision_ms: int, entry) -> list:
    """Every observed level under `entry`, nearest first, one per price, each
    `{price, kind, at, credible, why}`: a low with no Daily close under it since it formed is
    credible; a high under the price is a former resistance, shown, never chosen."""
    entry, seen, out = D(str(entry)), set(), []
    for lv in sorted(_observed(daily, decision_ms), key=lambda x: -D(x["price"])):
        p = D(lv["price"])
        if p >= entry or p in seen:
            continue
        seen.add(p)
        if lv["kind"] not in LOWS:
            out.append(dict(lv, credible=False, why="a former resistance, not a support"))
            continue
        formed = rec.ms(lv["at"])
        broken = next((k["t"] for k in daily if formed < k["t"] and k["t"] + DAY <= decision_ms and k["c"] < p), None)
        out.append(dict(lv, credible=broken is None,
                        why="a support with no Daily close under it since it formed" if broken is None
                        else f"closed under on {rec.iso(broken)[:10]}: no longer a support"))
    return out


def plan(st: dict, daily: list, *, decision_ms: int, sz: int, stop_max=D("0.10"), r_at_limit=D(2)) -> "dict | str":
    """The short plan's prices from the structure `st` and the Daily candles closed by the
    decision, or the reason there is none. `{stop, zone_bottom, bounded_by, target,
    min_sell, rr_at_min, close}`."""
    a, b, c, close = (D(str(st[k])) for k in ("origin", "entry", "low", "close"))
    stop_max, r_at_limit = D(str(stop_max)), D(str(r_at_limit))
    step = plans.price_step(c, sz)
    stop = c + step
    risk = stop - close
    bottom, bounded = max(close - risk / 2, stop / (1 + stop_max)).quantize(step), None
    if not daily:
        return "no defensible Target: the Daily history could not be read"
    obs = supports(daily, decision_ms, close)
    for o in obs:
        p = D(o["price"])
        if o["credible"] and p >= bottom:
            nb = (p + step).quantize(step)
            if nb >= close:
                return "no plan: a credible support right under the close"
            bottom, bounded = nb, o["kind"]
            break
    floor = min(bottom, b * (1 - BELOW_B))
    cred = [o for o in obs if o["credible"] and D(o["price"]) < bottom and D(o["price"]) <= floor]
    if cred:
        target = {"price": str(D(cred[0]["price"])), "kind": cred[0]["kind"], "level_at": cred[0]["at"]}
    else:
        target = None
        for kind, k in PROJECTIONS:
            p = c - k * (a - b)
            if p < bottom and p <= floor and p > 0:
                target = {"price": str(p.quantize(step)), "kind": kind, "level_at": None}
                break
        if target is None:
            return NO_TARGET
    tp = D(target["price"])
    min_sell = max(bottom, ((tp + r_at_limit * stop) / (1 + r_at_limit)).quantize(step))
    if close < min_sell:
        return (f"no plan: the close {close.normalize():f} is under the minimum sell price "
                f"{min_sell.normalize():f} — less than {r_at_limit.normalize():f} R to the Target")
    return {"close": close, "stop": stop, "zone_bottom": bottom, "bounded_by": bounded, "target": target,
            "min_sell": min_sell, "rr_at_min": ((min_sell - tp) / (stop - min_sell)).quantize(D("0.1")),
            "step": step}
