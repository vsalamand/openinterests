"""THE TARGET OF A RULES-v3 PLAN — pure.

Vincent, 2026-10-02: every proposed plan carries an entry, an invalidation
and a numeric Target; one third is recommended for sale there, the current
trailing stop keeps the rest. Revised the same day for the anticipated
entry: the levels are judged against the ENTRY ZONE (from the entry level
up to its top), and an observed obstacle, its credibility for this trade
and the proposed Target are told apart.

- OBSTACLES: every observed level above the entry (`levels.observed`:
  previous ISO week and month highs and lows, confirmed weekly swing highs
  and lows, the Hyperliquid all-time high, from the contract's Daily candles
  closed before the detection), each shown with its distance and why it is,
  or is not, a credible resistance — never hidden.
- CREDIBLE: a high (a week's, a month's, a weekly swing's, the all-time
  high) with no Daily close above it since it formed. A former support (a
  low above the price) or a high closed above since is shown, never chosen.
- THE TARGET: the nearest credible level strictly above the entry zone's
  top AND at least 2 % above B (Vincent, 2026-10-07: « la Target ne doit pas
  être B, mais le key level au-dessus »): a level closer to B is B's own top,
  shown as an obstacle, never the Target. Without one, the PROJECTION of the structure itself on its confirmed
  4h anchors — A the leg's low, B the entry pivot high, C the higher low:
  C + k × (B − A), the first of k = 1.0, 1.272, 1.618, 2.618 above both. Otherwise NO TARGET: the instrument stays a candidate without
  a plan; no Target is ever invented.

Nothing here reads a file or the network.
"""
from __future__ import annotations

from decimal import Decimal

from openinterests.ideas import plan_levels as levels
from openinterests.orders import record as rec

D = Decimal
SHARE = "1/3"
DAILY, STRUCTURE = "Hyperliquid Daily candles", "Hyperliquid 4h structure"
PROJECTIONS = (("structure projection 1.0", D("1.0")),
               ("Fibonacci 1.272 extension", D("1.272")),
               ("Fibonacci 1.618 extension", D("1.618")),
               ("Fibonacci 2.618 extension", D("2.618")))
KINDS = rec.TARGET_KINDS
HIGHS = ("previous week high", "previous month high", "weekly swing high",
         "Hyperliquid all-time high")
NO_LEVEL = "no defensible Target"
#: THE TARGET LIES THIS FAR ABOVE B AT LEAST — the gap under which two key levels are
#: one on the chart (`chart.KEY_APART`).
ABOVE_B = D("0.02")


def _r(price: Decimal, entry: Decimal, stop: Decimal) -> str:
    return str(((price - entry) / (entry - stop)).quantize(D("0.01")))


def _broken_at(level: dict, daily: list) -> "int | None":
    """The first Daily close above the level after the day it formed."""
    price, formed = D(level["price"]), rec.ms(level["at"])
    return next((k["t"] for k in daily if k["t"] > formed and k["c"] > price), None)


def obstacles(daily: list, *, decision_ms: int, entry, stop) -> list:
    """Every observed level above the entry, nearest first, one per price,
    each `{price, kind, at, r_from_plan, credible, why}`."""
    entry, stop = D(str(entry)), D(str(stop))
    seen, out = set(), []
    for lv in sorted(levels.observed(daily, decision_ms),
                     key=lambda x: (D(x["price"]), levels.PRIORITY.index(x["kind"]))):
        price = D(lv["price"])
        if price <= entry or price in seen:
            continue
        seen.add(price)
        if lv["kind"] not in HIGHS:
            credible, why = False, "a former support, not a resistance"
        else:
            broken = _broken_at(lv, daily)
            credible = broken is None
            why = ("a resistance with no Daily close above it since it formed" if credible
                   else f"closed above on {rec.iso(broken)[:10]}: no longer a resistance")
        out.append({"price": lv["price"], "kind": lv["kind"], "at": lv["at"],
                    "r_from_plan": _r(price, entry, stop), "credible": credible, "why": why})
    return out


def zone(daily: list, *, decision_ms: int, entry, top, stop, step) -> tuple:
    """(the entry zone's top, why it was bounded or None): a credible
    resistance inside the zone bounds it one price step under it — buying
    above it would buy into it — and becomes the Target; one right above the
    entry leaves no zone: (None, why)."""
    entry, top, step = D(str(entry)), D(str(top)), D(str(step))
    for o in obstacles(daily, decision_ms=decision_ms, entry=entry, stop=stop):
        price = D(o["price"])
        if o["credible"] and price <= top:
            bounded = (price - step).quantize(step)
            if bounded <= entry:
                return None, "a credible resistance right above the entry"
            return bounded, "under a credible resistance"
    return top, None


def select(daily: list, *, decision_ms: int, entry, zone_top, stop,
           structure: "dict | None", above_b: "Decimal | None" = ABOVE_B) -> "dict | str":
    """The Target `{price, kind, level_at, source, share, r_from_plan,
    anchors, obstacles}`, or the reason there is none. `daily`: the contract's
    Daily candles closed before the detection, oldest first, Decimals;
    `structure`: A, B, C (`pivot4h.structure`)."""
    entry, top, stop = D(str(entry)), D(str(zone_top)), D(str(stop))
    obs = obstacles(daily, decision_ms=decision_ms, entry=entry, stop=stop)
    #: `above_b`: the rule's own, unless a strategy document replays another — None, no
    #: floor at all, as rules v3 had until 2026-10-07 (Strategy Editor)
    floor = (top if structure is None or above_b is None
             else max(top, D(str(structure["entry"])) * (1 + above_b)))
    credible = [o for o in obs if o["credible"] and D(o["price"]) > top and D(o["price"]) >= floor]
    if credible:
        t = credible[0]
        return {"price": t["price"], "kind": t["kind"], "level_at": t["at"], "source": DAILY,
                "share": SHARE, "r_from_plan": t["r_from_plan"], "anchors": None,
                "obstacles": [o for o in obs if D(o["price"]) <= D(t["price"])]}
    if structure is None:
        return f"{NO_LEVEL}: no credible level above the entry zone, no structure to project"
    a, b, c = (D(str(structure[k])) for k in ("origin", "entry", "low"))
    for kind, k in PROJECTIONS:
        price = c + k * (b - a)
        if price > top and price >= floor:
            q = D(1).scaleb(min(b.as_tuple().exponent, c.as_tuple().exponent))
            price = price.quantize(q)
            return {"price": str(price), "kind": kind,
                    "level_at": rec.iso(structure["entry_at"]), "source": STRUCTURE,
                    "share": SHARE, "r_from_plan": _r(price, entry, stop),
                    "anchors": {"a": str(a), "a_at": rec.iso(structure["origin_at"]),
                                "b": str(b), "b_at": rec.iso(structure["entry_at"]),
                                "c": str(c), "c_at": rec.iso(structure["low_at"])},
                    "obstacles": [o for o in obs if D(o["price"]) <= price]}
    return f"{NO_LEVEL}: every projection of the structure lies inside the entry zone or within 2 % of B"


def r_shown(target, price, stop) -> str:
    """THE R TO THE TARGET AS EVERY SCREEN SHOWS IT: from the exact prices,
    rounded once to a tenth, half up, signed (« +1.6 »). One definition for
    the list, the card and the confirmation (2026-10-02)."""
    from decimal import ROUND_HALF_UP
    p, st = Decimal(str(price)), Decimal(str(stop))
    r = ((Decimal(str(target["price"])) - p) / (p - st)).quantize(Decimal("0.1"),
                                                                  rounding=ROUND_HALF_UP)
    return f"{'+' if r >= 0 else '−'}{abs(r)}"


def rr(target_price, price, stop) -> Decimal:
    """(Target − price) / (price − stop), rounded once to a tenth, half up."""
    from decimal import ROUND_HALF_UP
    p, st = Decimal(str(price)), Decimal(str(stop))
    return ((Decimal(str(target_price)) - p) / (p - st)).quantize(Decimal("0.1"),
                                                                  rounding=ROUND_HALF_UP)


#: WHICH PRICE THE PLAN'S RR IS MEASURED FROM, as every screen names it.
RR_FROM = {"detection": "the detection price", "buy limit": "the buy limit",
           "fill": "the fill"}


def plan_rr(fiche: dict) -> dict:
    """THE PLAN'S RR (Vincent, 2026-10-03): ONE number per plan, the same on the
    list, the card and the plan's page. Before any fill it is measured from the
    plan's reference price, set once at issuance (`execution.suggested`): the
    price at the detection, or the buy limit when the detection price was above
    it. Once a fill exists, the fill's average price replaces it. The buy limit
    is what keeps RR ≥ 2 at any fill under it; it is never the RR shown.
    `{"rr", "price", "basis"}`, basis in RR_FROM."""
    declared = fiche["execution"].get("declared")
    if declared:
        price, basis = Decimal(str(declared["entry_price"])), "fill"
    else:
        price = Decimal(str(fiche["execution"]["suggested"]["entry_price"]))
        basis = ("buy limit" if price >= Decimal(fiche["entry_window"]["max_price"])
                 else "detection")
    return {"rr": rr(fiche["target"]["price"], price, fiche["initial_stop"]),
            "price": price, "basis": basis}


def r_at(target_price, price, stop) -> str:
    """The R from `price` to a level, two decimals (the plan's record)."""
    return _r(D(str(target_price)), D(str(price)), D(str(stop)))


def r_from(target: dict, price, stop) -> str:
    """The Target's distance in R from another price (current, or a fill)."""
    return _r(D(target["price"]), D(str(price)), D(str(stop)))


def fees_r(target: dict, price, stop, taker) -> str:
    """The estimated taker fees, in and out at the Target, in R from `price`."""
    price, stop = D(str(price)), D(str(stop))
    return str((D(str(taker)) * (price + D(target["price"])) / (price - stop))
               .quantize(D("0.01")))
