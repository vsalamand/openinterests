"""THE TRADE HYPOTHESES — BREAK AND BOUNCE (framing `openinterests-reviews/81-trading-intelligence/SPEC-HYPOTHESES.md`;
objections O56 to O58 resolved in `81-trading-intelligence/O56-O58.md`; Vincent, 2026-11-30: « Nous retenons le système
Break/Bounce du dossier 81 et la direction produit C »). Pure.

ONE OBJECT, the persistent trade hypothesis (§1): a market, a side, a scenario — Break (a level gives way) or Bounce (a
level holds) —, the level and what borders it, its trigger, its invalidation, its objective. Judged at each 4h close
(§4), from closed candles only:

- `levels`, THE ONE REPLACEABLE FUNCTION (§3, §10): a market's levels — groups of strong 4h pivots of one kind whose
  prices lie within half a Daily ATR 14 of each other, each with its contacts and, when it has one, its crossing. Nothing
  else here knows how a level is made;
- `derive`: the hypotheses whose structure holds at a close (§4, « Quelles hypothèses peuvent exister »), for a side
  the product's 4h trend reading allows;
- `judge`: one market at one close, from its registry lines (`ideas/registry.py`, the minimal memory of §4) — births,
  confirmations, plans (§5), ends, and the theoretical position that follows each Ready idea (`ideas/theoretical.py`)
  — and the hypothesis it has in view (§6);
- `rank`: the markets' hypotheses in view, Ready before Watching, then the count of elements, then the distance (§6).

THE IDENTITY (§1; O56): `(market, side, scenario, date of the level's first contact)` AS IT STOOD AT BIRTH, then kept.
A hypothesis derived at a later close whose level shares a contact (a strong pivot's candle) with the level of a
hypothesis already born — living or ended — of the same market, side and scenario IS that hypothesis: never born twice,
never reborn once ended. Its level, contacts, invalidation and objective are the ones its birth line wrote: what the
user reads while it is Watching does not move under him.

THE PLAN (§5; O58): the entry zone from the event's close to the worst price — `pivot4h`'s convention, the lower (for a
long) of close + 0.5 R and the price at which the stop lies 10 % away; the net reward-to-risk counted FROM THAT WORST
PRICE on each side, net of the market's taker fee at each execution's price: `(|C − W| − f·(W + C)) ÷ (|W − P| + f·(W +
P))`. One theoretical position per hypothesis, followed to its exit by the ticket's policy (`theoretical.manage`), and
one per market at a time: the market stays taken until that position is out — or was never filled while its idea lived
—, whatever the idea's own end (O58).

A LIVING READY IS EXECUTABLE OR NOT (Vincent's D6 decision, `81-trading-intelligence/DECISIONS-2026-11-30.md`; O59):
`execution` says whether the current price lies in its zone; a return toward the stop ends nothing, the price past the
far edge toward the target ends it `late`. The theoretical position fills only in the zone. No idea of a universe whose
session rule is pending (Stocks, Indices: spec §9.4) is published; `home` gives the Home's Ready and its first five
Watching by the one ranking (O60).

Every number of the system comes from its versioned rules file (`ideas/systems/break-bounce/v<n>.json`, read through
`ideas/system_rules.py`); this module holds none. It reads no clock, no file, no network, and imports no order, account,
execution, journal or page module (`tests/test_hypotheses.py`).
"""
from __future__ import annotations

from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal

from openinterests.orders import record as rec      # the day an observed level formed, as `targets` reads it

from . import indicators, measures, plan_levels, targets
from . import theoretical as th
from .strategies import sweep
from openinterests.market import market_reading, readings

D = Decimal
SYSTEM = "break-bounce"
H, H4, DAY = 3_600_000, 14_400_000, 86_400_000
SIDES = {"long": 1, "short": -1}
BREAK, BOUNCE = "break", "bounce"
HIGH, LOW = "high", "low"
WATCHING, READY, ENDED = "watching", "ready", "ended"
#: THE REGISTRY'S KIND OF A HYPOTHESIS'S OWN LINES (§4, « Mémoire minimale »: one line at birth, one at each change)
KIND = "hypothesis"
BORN, CONFIRMED, END = "born", "ready", "ended"
#: WHY A HYPOTHESIS ENDS — Watching (§4, « Le cycle de vie ») and the plan refused (§5)
INVALIDATED, OUT_OF_WINDOW, TREND_TURNED = "invalidated", "level_out_of_window", "trend_turned"
STOP_TOO_FAR, NO_TARGET, TARGET_IN_ZONE, RR_BELOW = ("stop_too_far", "no_target", "target_in_entry_zone",
                                                      "net_rr_below_minimum")
MARKET_TAKEN = "market_taken"
#: A BREAK'S EVENT ON A CLOSE NOT JUDGED IN ITS OWN PASS: never confirmed on a later close
EVENT_NOT_JUDGED = "event_not_judged"
#: A PLAN WHOSE DATA WAS NOT READ (constructor's reading Q-REFUSAL-ORDER: « non lu » first)
NOT_READ_PLAN = "not_read"
#: THE READY IDEA'S ENDS, the ones the product's ideas already have (`trade_ideas`: `stop`, `target`, `validity`, `late`;
#: `sent` is the user's, outside this computation) and the invalidation (§4)
STOP, TARGET, VALIDITY, LATE = "stop", "target", "validity", "late"
#: AN ELEMENT'S VERDICT (§6; O57): a verdict not read is said and never counted as « neutral »
FAVORABLE, UNFAVORABLE, NEUTRAL, NOT_READ = "favorable", "unfavorable", "neutral", "not_read"
#: THE CONFIGURATION NAME (§1): it qualifies, it never detects
NAMES = {(BREAK, True): "Continuation", (BREAK, False): "Range Breakout", (BOUNCE, True): "Pullback",
         (BOUNCE, False): "Range"}


class NotEvaluable(Exception):
    """A close the data cannot judge: never a pass, never a fail."""


def parameters(rules: dict) -> dict:
    """The version's parameters as `{name: value}`, every number a Decimal or an int (the rules file is the one place
    they are written)."""
    out = {}
    for section in rules["parameters"].values():
        for name, entry in section.items():
            v = entry["value"]
            out[name] = D(v) if isinstance(v, str) else v
    return out


def _beyond(x, level, s: int) -> bool:
    """`x` strictly beyond `level` in the direction `s` (+1 above, −1 below)."""
    return x > level if s > 0 else x < level


def _closed(candles, step: int, at_ms: int) -> list:
    return [k for k in candles if k["t"] + step <= at_ms]


# -- the levels: THE ONE REPLACEABLE FUNCTION (§3, §10) -------------------------------------------------------------

def levels(four_hours: list, atr_daily, p: dict) -> list:
    """The levels of a market on its last `window_candles` closed 4h candles (§3): for each kind, the strong pivots
    (`sweep.pivots`, strength `strong_pivot`, inside the window) taken in time order, each joining the group whose
    FIRST CONTACT lies strictly within `level_group_atr_daily` × the Daily ATR 14 of it — anchored, never chained
    (constructor's reading Q-GROUP, `DECISIONS-2026-11-30.md`): the nearest such anchor, else a new group. A group's
    price is its extreme. Each level: `{kind, price, contacts}` — the opening times of its pivots' candles, oldest
    first — and `crossed_ms`, the first close beyond it after its last contact (above a high, below a low), `back`
    whether a close has come back since."""
    k = four_hours[-p["window_candles"]:]
    gap = p["level_group_atr_daily"] * D(str(atr_daily))
    out = []
    for kind, s in ((HIGH, 1), (LOW, -1)):
        groups = []
        for i, price in sweep.pivots(k, p["strong_pivot"], kind):
            near_ = [g for g in groups if abs(price - g[0][1]) < gap]
            if near_:
                min(near_, key=lambda g: abs(price - g[0][1])).append((i, price))
            else:
                groups.append([(i, price)])
        for g in groups:
            price = max(x[1] for x in g) if s > 0 else min(x[1] for x in g)
            idx = sorted(i for i, _ in g)
            crossed = next((i for i in range(idx[-1] + 1, len(k)) if _beyond(k[i]["c"], price, s)), None)
            back = crossed is not None and any(_beyond(price, k[i]["c"], s) for i in range(crossed + 1, len(k)))
            out.append({"kind": kind, "price": price, "contacts": [k[i]["t"] for i in idx],
                        "crossed_ms": None if crossed is None else k[crossed]["t"], "back": back})
    return out


RESISTANCE, SUPPORT, FORMER_RESISTANCE, FORMER_SUPPORT, NO_ROLE = (
    "resistance", "support", "former_resistance", "former_support", "none")


def role(level: dict, close, s: int) -> str:
    """A level's role for side `s` at a close (§3, « Côté long (le short est le miroir) »): for a long, a resistance is
    a level of highs never crossed above the price, a support a level of lows never crossed under it, a former
    resistance a level of highs crossed upward, under the price, no close back under it; the short's mirror reads its
    resistance and support as the long's, and its former support as the level of lows crossed downward, above the
    price, no close back above it. Any other level has no role."""
    crossed, high = level["crossed_ms"] is not None, level["kind"] == HIGH
    if not crossed:
        if high and level["price"] > close:
            return RESISTANCE
        if not high and level["price"] < close:
            return SUPPORT
        return NO_ROLE
    if level["back"]:
        return NO_ROLE
    if high and s > 0 and level["price"] < close:
        return FORMER_RESISTANCE
    if not high and s < 0 and level["price"] > close:
        return FORMER_SUPPORT
    return NO_ROLE


# -- the hypotheses whose structure holds (§4) -----------------------------------------------------------------------

def allowed(trend_4h, s: int) -> "bool | None":
    """The side the 4h trend reading allows (§4): « up » longs only, « down » shorts only, « none » both; a trend
    not read allows nothing new (None)."""
    if trend_4h is None:
        return None
    return trend_4h == "none" or trend_4h == ("up" if s > 0 else "down")


def derive(four_hours: list, lv: list, s: int, trend_4h: str, atr_4h, p: dict) -> list:
    """The hypotheses of side `s` whose structure holds on the closed candles (§4), each `{side, scenario, level,
    first_contact_ms, contacts, invalidation, objective, objective_kind, floor, tolerance, aligned}` — `objective`
    known at birth for a range's Bounce only. Prices are real prices on both sides: the short is the long's mirror
    by its definitions, never by negated prices."""
    if not allowed(trend_4h, s):
        return []
    k = four_hours[-p["window_candles"]:]
    c = k[-1]["c"]
    aligned = trend_4h == ("up" if s > 0 else "down")
    down = LOW if s > 0 else HIGH
    ahead, behind, former_ = ((RESISTANCE, SUPPORT, FORMER_RESISTANCE) if s > 0
                              else (SUPPORT, RESISTANCE, FORMER_SUPPORT))
    near = lambda xs: sorted(xs, key=lambda x: s * x["price"])
    #: the level to break, ahead of the price (a long's resistance, a short's support)
    res = near(x for x in lv if role(x, c, s) == ahead)
    #: A 4h ATR NOT READ: no Bounce is born on a guessed margin
    tol = None if atr_4h is None else p["bounce_tolerance_atr_4h"] * D(str(atr_4h))
    side = "long" if s > 0 else "short"
    out = []
    if res:
        r = res[0]
        floors = [(i, x) for i, x in sweep.pivots(k, p["strong_pivot"], down) if k[i]["t"] > r["contacts"][-1]]
        if floors and (aligned or len(r["contacts"]) >= p["range_min_contacts"]):
            i, floor = min(floors, key=lambda f: s * f[1])
            if not any(_beyond(floor, x["c"], s) for x in k[i + 1:]):
                out.append(_hyp(side, BREAK, r, invalidation=floor, floor=floor, aligned=aligned))
    if tol is None:
        return out
    if aligned:
        former = near(x for x in lv if role(x, c, s) == former_)
        former.reverse()                                           # the nearest under the price (above, for a short)
        if former:
            f = former[0]
            out.append(_hyp(side, BOUNCE, f, invalidation=f["price"] - s * tol, tolerance=tol, aligned=True))
    else:
        support = near(x for x in lv if role(x, c, s) == behind)
        support.reverse()
        if support:
            sp = support[0]
            ranged = [r for r in res if any(t > sp["contacts"][0] for t in r["contacts"])]
            if ranged:
                out.append(_hyp(side, BOUNCE, sp, invalidation=sp["price"] - s * tol, tolerance=tol, aligned=False,
                                objective=ranged[0]["price"], objective_kind="the range's other edge"))
    return out


def _hyp(side, scenario, level, *, invalidation, aligned, floor=None, tolerance=None, objective=None,
         objective_kind=None) -> dict:
    return {"side": side, "scenario": scenario, "level": level["price"], "first_contact_ms": level["contacts"][0],
            "contacts": list(level["contacts"]), "invalidation": invalidation, "floor": floor, "tolerance": tolerance,
            "objective": objective, "objective_kind": objective_kind, "aligned": aligned}


def identity(coin: str, h: dict) -> str:
    """The hypothesis's identity (§1), written at birth and kept (O56)."""
    return f"{coin}:{h['side']}:{h['scenario']}:{h['first_contact_ms']}"


def same_structure(h: dict, born: dict) -> bool:
    """O56: a derived hypothesis IS one already born when side and scenario agree and its level shares a contact with
    the level that one was born on."""
    return (h["side"], h["scenario"]) == (born["side"], born["scenario"]) and bool(
        set(h["contacts"]) & set(born["contacts"]))


# -- the confirmation and the plan (§4, §5) --------------------------------------------------------------------------

def first_close_event(h: dict, four_hours: list, since_ms: int) -> "tuple | None":
    """THE FIRST CLOSE, AFTER `since_ms`, BEYOND THE INVALIDATION — or, for a Break, beyond its level — on the closed
    candles: `(INVALIDATED | CONFIRMED, index)`, or None. A close not judged in its own pass is never skipped: a later
    judgment sees it, and never takes a later close for the first one."""
    s = SIDES[h["side"]]
    inv, level = D(h["invalidation"]), D(h["level"])
    for i, x in enumerate(four_hours):
        if x["t"] + H4 <= since_ms:
            continue
        if _beyond(inv, x["c"], s):
            return INVALIDATED, i
        if h["scenario"] == BREAK and _beyond(x["c"], level, s):
            return CONFIRMED, i
    return None


def confirmed(h: dict, four_hours: list, *, band) -> "int | None":
    """The index of the contact candle a Bounce's confirmation reads, or -1 for a Break, when the last closed candle
    confirms the hypothesis born at `h["born_ms"]` (§4): a Break, the first 4h close beyond the level; a Bounce, a
    candle after the birth touching the level within `band` — half the 4h ATR OF THE JUDGED CLOSE (O65, decided by
    Vincent 2026-11-30: the oracle's reading of §4; None when that ATR is not read: no confirmation) — without a close
    beyond that margin, then the first close beyond that contact candle's extreme. None otherwise. The hypothesis's
    invalidation stays the one written at birth (O56)."""
    s = SIDES[h["side"]]
    k, last = four_hours, len(four_hours) - 1
    c = k[last]["c"]
    level = D(h["level"])
    if h["scenario"] == BREAK:
        first = first_close_event(h, k, h["born_ms"])
        return -1 if first == (CONFIRMED, last) else None
    if band is None:
        return None
    tol = D(str(band))
    ext, far = ("h", "l") if s > 0 else ("l", "h")
    touches = [j for j in range(last) if k[j]["t"] + H4 > h["born_ms"] and not _beyond(k[j][far], level + s * tol, s)]
    if not touches:
        return None
    j = touches[-1]
    if any(_beyond(level - s * tol, x["c"], s) for x in k[j:]):
        return None
    if not _beyond(c, k[j][ext], s) or any(_beyond(x["c"], k[j][ext], s) for x in k[j + 1:last]):
        return None
    return j


def entry_bound(close, stop, s: int, p: dict) -> Decimal:
    """THE ZONE'S WORST PRICE (§5, `pivot4h.max_price`'s convention on both sides): for a long the lower of close +
    0.5 R and stop ÷ (1 − 10 %); for a short the higher of close − 0.5 R and stop ÷ (1 + 10 %)."""
    by_r = close + p["entry_half_r"] * (close - stop)
    by_stop = stop / (1 - s * p["max_stop_distance"])
    return min(by_r, by_stop) if s > 0 else max(by_r, by_stop)


def net_rr(*, s: int, worst, stop, target, fee_rate) -> Decimal:
    """O58: the net reward-to-risk from the zone's worst price `W`, the taker fee `f` paid at each execution's own
    price: `(s·(C − W) − f·(W + C)) ÷ (s·(W − P) + f·(W + P))`."""
    f = D(str(fee_rate))
    return (s * (target - worst) - f * (worst + target)) / (s * (worst - stop) + f * (worst + stop))


def _credible(daily: list, decision_ms: int, beyond_price, s: int) -> list:
    """The higher scale's credible levels beyond a price, nearest first (§3, `plan_levels.observed`, credible in
    `targets`' sense): for a long, a high (`targets.HIGHS`) with no Daily close above it since it formed
    (`targets.obstacles`); for a short its mirror — a low with no Daily close below it since it formed."""
    if s > 0:
        return [D(o["price"]) for o in targets.obstacles(daily, decision_ms=decision_ms, entry=beyond_price,
                                                         stop=beyond_price - 1) if o["credible"]]

    lows = [x for x in plan_levels.observed(daily, decision_ms) if x["kind"] in LOW_KINDS]
    #: THE ALL-TIME LOW, the all-time high's mirror (constructor's reading Q-LADDER-ABOVE): the lowest Daily low
    known = [(D(x["price"]), rec.ms(x["at"])) for x in lows]
    if daily:
        known.append(plan_levels._extreme(daily, False))
    out = set()
    for price, formed in known:
        if price < beyond_price and not any(k["t"] > formed and k["c"] < price for k in daily):
            out.add(price)
    return sorted(out, reverse=True)


#: THE LOWS OF THE HIGHER SCALE, the mirror of `targets.HIGHS` (the all-time low is read from the Daily candles)
LOW_KINDS = ("previous week low", "previous month low", "weekly swing low")


def plan(h: dict, four_hours: list, daily: list, lv: list, j: int, *, step_of, fee_rate, p: dict, close_ms: int) -> dict:
    """The plan of a confirmed hypothesis (§5), its levels designated by their definition BEFORE any ratio: `{close,
    worst, stop, target, target_kind, net_rr, valid_until_ms}`, or `{refused: why}`. `step_of(price)`: the market's
    price step there."""
    s = SIDES[h["side"]]
    k = four_hours
    c = k[-1]["c"]
    level = D(h["level"])
    if h["scenario"] == BREAK:
        fine = [(i, x) for i, x in sweep.pivots(k, p["fine_pivot"], LOW if s > 0 else HIGH)]
        if not fine:
            return {"refused": STOP_TOO_FAR, "why": "no fine pivot against the move"}
        pivot = fine[-1][1]
    else:
        #: « un pas de prix au-delà du plus bas du contact » (§5): the contact candle's own extreme, nothing after it
        pivot = k[j]["l"] if s > 0 else k[j]["h"]
    stop = pivot - s * step_of(pivot)
    out = {"close": c, "stop": stop, "valid_until_ms": close_ms + p["ready_validity_4h"] * H4}
    target, kind = _target(h, k, daily, lv, c, s, close_ms)
    if kind == NOT_READ_PLAN:
        return dict(out, refused=NOT_READ_PLAN, why="Daily candles not read: the higher scale is unknown")
    if not _beyond(c, stop, s) or abs(c - stop) / c > p["max_stop_distance"]:
        return dict(out, refused=STOP_TOO_FAR)
    worst = entry_bound(c, stop, s, p)
    #: W OFF THE PRICE GRID (constructor's reading Q-GRID): rounded toward the inside of the zone, never past its bound
    step = D(str(step_of(worst)))
    worst = (worst / step).to_integral_value(rounding=ROUND_FLOOR if s > 0 else ROUND_CEILING) * step
    out.update(worst=worst, target=target, target_kind=kind)
    if target is None:
        return dict(out, refused=NO_TARGET)
    out["net_rr"] = net_rr(s=s, worst=worst, stop=stop, target=target, fee_rate=fee_rate)
    if not _beyond(target, worst, s):
        return dict(out, refused=TARGET_IN_ZONE)
    if out["net_rr"] < p["min_net_rr"]:
        return dict(out, refused=RR_BELOW)
    return out


def _target(h, k, daily, lv, c, s, close_ms) -> tuple:
    """The objective by the fixed order of §5, before any ratio."""
    if h["scenario"] == BOUNCE:
        if not h["aligned"]:
            return D(h["objective"]), "the range's other edge"
        last = h["contacts"][-1]
        ext = "h" if s > 0 else "l"
        seen = [x[ext] for x in k if x["t"] >= last]
        return (max(seen) if s > 0 else min(seen)), "extreme since the level's last contact"
    up = HIGH if s > 0 else LOW
    #: THE NEXT level: never the hypothesis's own, re-read with a new contact since its birth (O56: it shares one)
    own = set(h["contacts"])
    nxt = sorted((x["price"] for x in lv if x["kind"] == up and x["crossed_ms"] is None and _beyond(x["price"], c, s)
                  and not own & set(x["contacts"])), key=lambda x: s * x)
    if nxt:
        return nxt[0], "next strong level"
    closed_days = _closed(daily, DAY, close_ms)
    try:
        #: THE HIGHER SCALE READ WHOLE: closed Daily candles without a missing day, up to the last one closed
        measures.require_closed(closed_days, DAY, close_ms)
    except measures.Gap:
        closed_days = []
    if not closed_days:
        return None, NOT_READ_PLAN                  # the higher scale unknown: never « no credible level »
    credible = _credible(closed_days, close_ms, c, s)
    if credible:
        return credible[0], "credible higher-scale level"
    level, floor = D(h["level"]), D(h["floor"])
    return level + (level - floor), "projection: level + height to the floor"


# -- the elements and the selection (§6; O57) -----------------------------------------------------------------------

def elements(h: dict, context: dict, *, at_confirmation: "dict | None" = None) -> dict:
    """`{element: verdict}` for the elements that APPLY to this hypothesis (§6), each favorable, unfavorable, neutral
    (read, neither) or NOT READ — never counted, never a neutral (O57). `context`: `trend_1d`, `reference_trend_1d`
    (the market's universe's reference, None not read), `reference` (the reference's name, None when the universe has
    none), `is_reference`, `relative_strength` (« better », « worse », « even » or None); `at_confirmation`, frozen in
    the Ready line: `participation` (`readings.activity`'s « heavy », « thin », « usual » or None) and `positioning`
    (`readings.positioning`'s « rising », « falling », « steady » or None)."""
    want = "up" if h["side"] == "long" else "down"
    against = "down" if want == "up" else "up"

    def trend(x):
        return NOT_READ if x is None else FAVORABLE if x == want else UNFAVORABLE if x == against else NEUTRAL

    out = {"daily_context": trend(context.get("trend_1d")),
           "maturity": FAVORABLE if len(h["contacts"]) >= 2 else NEUTRAL}
    if context.get("reference") and not context.get("is_reference"):
        out["reference_market"] = trend(context.get("reference_trend_1d"))
        rs = context.get("relative_strength")
        out["relative_strength"] = (NOT_READ if rs is None else FAVORABLE if rs == "better"
                                    else UNFAVORABLE if rs == "worse" else NEUTRAL)
    if at_confirmation is not None:
        v = at_confirmation.get("participation")
        out["participation"] = (NOT_READ if v is None else FAVORABLE if v == "heavy" else UNFAVORABLE if v == "thin"
                                else NEUTRAL)
        if h["scenario"] == BREAK:
            v = at_confirmation.get("positioning")
            out["positioning"] = (NOT_READ if v is None else FAVORABLE if v == "rising"
                                  else UNFAVORABLE if v == "falling" else NEUTRAL)
    return out


#: THE READINGS' WORDS AN ELEMENT READS (`readings.activity`, `readings.positioning`): the one definition the user sees
_PARTICIPATION = (("Heavy volume", "heavy"), ("Thin volume", "thin"), ("Usual volume", "usual"))
_POSITIONING = (("OI rising", "rising"), ("OI falling", "falling"), ("Positioning steady", "steady"))


def _word(said: dict, words) -> "str | None":
    if said["tone"] == readings.NA:
        return None
    return next((v for prefix, v in words if said["words"].startswith(prefix)), None)


#: THE PERIOD THE CONFIRMATION'S PARTICIPATION AND POSITIONING ARE READ AT (§6: « `Volume ×` 4 h »)
PERIOD = "4h"


def context_from(coin: str, f: dict, reference_row: "dict | None" = None) -> dict:
    """`judge`'s `context` from the market's row of Markets' facts (`app/columns.facts`, as lot 1's
    `market_reading.reading` reads it) and its universe's reference's row: the trends on 4h and the Daily
    (`readings.trend`), the reference (`market_reading.REFERENCES`) and its Daily trend, the 4h participation and
    positioning in Data's words (`readings.activity`, `readings.positioning`); what a row could not give stays None —
    not read. The relative strength has no definition yet (§6): None, not read."""
    universe = f.get("type")
    ref = market_reading.REFERENCES.get(universe) if universe else None
    return {"trend_4h": readings.trend(f, PERIOD), "trend_1d": readings.trend(f, "1D"),
            "reference": ref, "is_reference": ref == coin,
            "reference_trend_1d": None if reference_row is None else readings.trend(reference_row, "1D"),
            "relative_strength": None, "universe": universe,
            "participation_4h": _word(readings.activity(f, PERIOD), _PARTICIPATION),
            "positioning_4h": _word(readings.positioning(f, PERIOD), _POSITIONING)}


def count(verdicts: dict) -> tuple:
    """(favorable minus unfavorable, how many not read) — the count reads only what was read (O57)."""
    vs = list(verdicts.values())
    return vs.count(FAVORABLE) - vs.count(UNFAVORABLE), vs.count(NOT_READ)


#: THE ELEMENTS SHOWN, NEVER RANKED (O67): the relative strength, undefined in V1
UNRANKED = ("relative_strength",)


def rank(views: list) -> list:
    """THE MARKETS' HYPOTHESES IN VIEW, ranked (§6; O57): the Ready before the Watching; then the count, highest
    first; at an equal count the one with fewer elements not read; then the distance of its trigger to the price, in
    Daily ATR, nearest first; the market's name last, so that the order never depends on the input's.

    THE RELATIVE STRENGTH NEVER RANKS (O67, Vincent 2026-11-30: « exclue cet élément du calcul du rang, y compris du
    départage par nombre d'éléments non lus, pour tous les marchés en V1 »): not implemented in V1, it would rank the
    markets without a reference ahead; `elements` still says it « not read » for the Admin."""
    def key(v):
        n, unread = count({k: x for k, x in v["elements"].items() if k not in UNRANKED})
        return (0 if v["state"] == READY else 1, -n, unread, v["distance_atr_daily"], v["coin"])
    return sorted(views, key=key)


# -- the registry's lines, folded (§4, « Mémoire minimale ») ----------------------------------------------------------

def _s(x):
    return None if x is None else str(x)


def fold(lines: list, coin: str) -> dict:
    """A market's hypotheses as its registry lines say them: `{identity: {born, ready, ended, trade}}`, in birth
    order; `trade`, the theoretical position's lines by event."""
    out = {}
    for x in lines:
        if x.get("coin") != coin:
            continue
        if x.get("kind") == KIND:
            hyp = out.setdefault(x["hypothesis"], {"born": None, "ready": None, "ended": None, "trade": {}})
            hyp[{BORN: "born", CONFIRMED: "ready", END: "ended"}[x["event"]]] = x
        elif x.get("kind") in th.TRADE_KINDS and x.get("hypothesis"):
            out.setdefault(x["hypothesis"], {"born": None, "ready": None, "ended": None, "trade": {}})[
                "trade"][x["event"]] = x
    return out


def _taken(hyps: dict) -> "str | None":
    """O58: the hypothesis whose theoretical position still holds the market — a Ready idea whose position is neither
    out (`exited`) nor known never filled (`unfilled`)."""
    for ident, x in hyps.items():
        if x["ready"] is not None and not ({"exited", "unfilled"} & set(x["trade"])):
            return ident
    return None


# -- one market at one close -------------------------------------------------------------------------------------

def judge(coin: str, *, rules: dict, close_ms: int, at_ms: int, four_hours: list, daily: list, hourly: list,
          context: dict, costs: dict, funding: dict, step_of, lines: list) -> dict:
    """ONE MARKET AT THE 4h CLOSE `close_ms`, judged at `at_ms` (the instant its lines are published), from its
    closed candles (Decimal `{t, o, h, l, c, v}`, oldest first; a candle not closed at `close_ms` is never read), its
    `context` (`elements`' fields, and `trend_4h`), its `costs` (`theoretical.market_costs`), its hourly `funding`
    `{hour_ms: rate}`, `step_of(price)` its price step, and this system's registry `lines` written so far.

    Returns `{lines, living, view, why}`: the NEW registry lines of this close (born, ready, ended; the theoretical
    position's signal, steps and end) — replaying a close returns the same lines, which the registry writes once —, the
    hypotheses living after the close, and the one in view (§6); `why` when the close cannot be judged."""
    p = parameters(rules)
    head = {"system_id": rules["id"], "version": rules["version"], "sha256": rules["sha256"], "mode": None,
            "close_ms": close_ms, "coin": coin}
    unread = lambda why: {"lines": [], "living": [], "view": None, "why": why, "not_read": why}
    k = _closed(four_hours, H4, close_ms)
    if not k or k[-1]["t"] + H4 != close_ms:
        return unread("the 4h candle of this close is missing")
    if len(k) < p["window_candles"]:
        return unread(f"{len(k)} closed 4h candles, {p['window_candles']} needed")
    window = k[-p["window_candles"]:]
    try:
        measures.require_closed(window, H4, close_ms)
    except measures.Gap:
        return unread("4h series not contiguous")
    #: THE ATRs: read by the caller (`context["atr_1d"]`, `["atr_4h"]`, None when not read) or computed here, as the
    #: product's indicators compute them
    try:
        atr_d = context["atr_1d"] if "atr_1d" in context else indicators.atr_last(
            _closed(daily, DAY, close_ms)[-indicators.WINDOW:], p["atr_period"])
        atr_4 = context["atr_4h"] if "atr_4h" in context else indicators.atr_last(
            k[-indicators.WINDOW:], p["atr_period"])
    except indicators.TooShort as exc:
        return unread(str(exc))
    if atr_d is None:
        return unread("daily ATR 14 not read")
    atr_d = D(str(atr_d))
    atr_4 = None if atr_4 is None else D(str(atr_4))
    if costs.get("fee_rate") is None:
        return unread("costs not evaluable: " + str(costs.get("reason")))
    lv = levels(window, atr_d, p)
    #: A BOUNCE'S CONTACT BAND AT THIS CLOSE (O65): half the 4h ATR read at it, None when not read
    band = None if atr_4 is None else p["bounce_tolerance_atr_4h"] * atr_4
    hyps = fold(lines, coin)
    new = []
    c = window[-1]["c"]
    trend_4h = context.get("trend_4h")

    def line(ident, event, x, **more):
        body = dict(head, kind=KIND, event=event, hypothesis=ident, setup_id=x["scenario"], scenario=x["scenario"],
                    side=x["side"], **more)
        body["id"] = f"{rules['id']}/v{rules['version']}/{ident}/{event}"
        return body

    # 1. the Ready ideas' ends, first: an entry is never made at or after a definitive end (O66)
    unread_ends = {}
    for ident, x in hyps.items():
        b = x["born"]
        if x["ready"] is None or x["ended"] is not None:
            continue
        end = _idea_end(_thawed(b), x["ready"], window, hourly, close_ms)
        if end["why"]:
            new.append(line(ident, END, b, reason=end["why"], state=READY, ended_ms=end["at"],
                            end_hour_ms=end["hour"], end_hour_known=end["hour_known"]))
        elif end.get("not_read"):
            unread_ends[ident] = end["not_read"]
    hyps = fold(lines + new, coin)

    # 2. the theoretical positions: a market freed at this close can take a new Ready idea at it
    for ident, x in hyps.items():
        if x["ready"] is not None:
            new += _trade(ident, x, head, rules, close_ms=close_ms, at_ms=at_ms, hourly=hourly, costs=costs,
                          funding=funding, window=window, p=p)
    hyps = fold(lines + new, coin)

    # 3. the Watching hypotheses living at the previous close: ended, confirmed, or kept
    last = len(window) - 1
    for ident, x in hyps.items():
        b = x["born"]
        if b is None or x["ended"] is not None or x["ready"] is not None or b["close_ms"] >= close_ms:
            continue
        h = _thawed(b)
        s = SIDES[h["side"]]
        first = first_close_event(h, window, h["born_ms"])
        if first is not None and first[0] == INVALIDATED:
            #: the first close beyond the invalidation, judged now if its own pass did not
            new.append(line(ident, END, b, reason=INVALIDATED, state=WATCHING,
                            ended_ms=window[first[1]]["t"] + H4))
            continue
        if h["contacts"][-1] < window[0]["t"]:
            new.append(line(ident, END, b, reason=OUT_OF_WINDOW, state=WATCHING))
            continue
        if trend_4h is None:
            continue                                  # not read: no confirmation at this close (`not_read` says it)
        if trend_4h == ("down" if s > 0 else "up"):
            new.append(line(ident, END, b, reason=TREND_TURNED, state=WATCHING))
            continue
        if first is not None and first[1] != last:
            #: a Break's first close beyond its level fell on a close not judged: never confirmed on a later one
            new.append(line(ident, END, b, reason=EVENT_NOT_JUDGED, state=WATCHING,
                            ended_ms=window[first[1]]["t"] + H4))
            continue
        if h["scenario"] == BOUNCE and band is None:
            continue                                  # the contact band not read at this close (O65): not judged
        j = confirmed(h, window, band=band)
        if j is not None:
            taken = _taken(fold(lines + new, coin))
            pl = plan(h, window, daily, lv, j, step_of=step_of, fee_rate=costs["fee_rate"], p=p, close_ms=close_ms)
            kept = {k_: _s(v) for k_, v in pl.items() if k_ != "refused"}
            #: THE REFUSALS' ORDER (constructor's reading Q-REFUSAL-ORDER): not read, the market taken, the plan's own
            if pl.get("refused") == NOT_READ_PLAN:
                new.append(line(ident, END, b, reason="plan refused: " + NOT_READ_PLAN, state=WATCHING, plan=kept))
            elif taken is not None:
                new.append(line(ident, END, b, reason=MARKET_TAKEN, state=WATCHING, taken_by=taken, plan=kept))
            elif "refused" in pl:
                new.append(line(ident, END, b, reason="plan refused: " + pl["refused"], state=WATCHING, plan=kept))
            else:
                at_conf = {"participation": context.get("participation_4h"),
                           "positioning": context.get("positioning_4h")}
                ok, held = publishable(rules, context.get("universe"))
                ready = line(ident, CONFIRMED, b, published_ms=at_ms, at_confirmation=at_conf,
                             plan={k_: _s(v) for k_, v in pl.items()}, publishable=ok, held=held)
                new.append(ready)
                sig = dict(head, kind="signal", event="signal", hypothesis=ident, setup_id=b["scenario"],
                           side=b["side"], signal_ms=close_ms, published_ms=at_ms, E=_s(pl["worst"]),
                           P=_s(pl["stop"]), C=_s(pl["target"]), universe=context.get("universe"))
                sig["id"] = f"{rules['id']}/v{rules['version']}/{ident}/signal"
                new.append(sig)
            continue

    # the hypotheses derived at this close: born once, never twice, never again once ended (O56)
    known = [_thawed(x["born"]) for x in fold(lines + new, coin).values() if x["born"] is not None]
    for side, s in SIDES.items():
        for h in derive(window, lv, s, trend_4h, atr_4, p):
            if any(same_structure(h, b) for b in known):
                continue
            ident = identity(coin, h)
            b = line(ident, BORN, h, level=_s(h["level"]), first_contact_ms=h["first_contact_ms"],
                     contacts=h["contacts"], invalidation=_s(h["invalidation"]), floor=_s(h["floor"]),
                     tolerance=_s(h["tolerance"]), objective=_s(h["objective"]), objective_kind=h["objective_kind"],
                     aligned=h["aligned"], configuration=NAMES[(h["scenario"], h["aligned"])], born_ms=close_ms)
            new.append(b)
            known.append(_thawed(b))

    hyps = fold(lines + new, coin)
    living = [dict(_thawed(x["born"]), identity=i, state=READY if x["ready"] is not None else WATCHING,
                   contact_band=band if x["born"]["scenario"] == BOUNCE else None,
                   ready=x["ready"],
                   execution=None if x["ready"] is None else (
                       {"state": NOT_READ, "toward": None, "why": unread_ends[i]} if i in unread_ends
                       else execution(x["ready"]["plan"], x["born"]["side"], c)))
              for i, x in hyps.items() if x["born"] is not None and x["ended"] is None]
    v = view(coin, living, context, c, atr_d)
    if v is not None:
        v["publishable"], v["held"] = publishable(rules, context.get("universe"))
    return {"lines": new, "living": living, "view": v, "why": None,
            "not_read": "trend 4h not read" if trend_4h is None else None}


def _thawed(b: dict) -> dict:
    """A birth line read back as the hypothesis it froze."""
    out = dict(b)
    for f in ("level", "invalidation", "floor", "tolerance", "objective"):
        out[f] = None if b.get(f) is None else D(b[f])
    return out


def view(coin: str, living: list, context: dict, close, atr_daily) -> "dict | None":
    """THE HYPOTHESIS IN VIEW ON A MARKET (§6): its Ready idea while it lives — the one in play —, else the valid
    hypothesis whose trigger is nearest the price in Daily ATR; with its elements and its distance."""
    if not living:
        return None

    def dist(h):
        return abs(D(str(close)) - h["level"]) / D(str(atr_daily))
    #: ONE SCENARIO PER MARKET AT A TIME (constructor's reading Q-TIE): a Ready first; at an equal distance in a range,
    #: the Bounce while no level gives way
    rng = context.get("trend_4h") == "none"
    h = min(living, key=lambda x: (0 if x["state"] == READY else 1, dist(x),
                                   0 if rng and x["scenario"] == BOUNCE else 1, x["identity"]))
    at_conf = (h.get("ready") or {}).get("at_confirmation")
    return {"coin": coin, "identity": h["identity"], "state": h["state"], "side": h["side"],
            "scenario": h["scenario"], "level": h["level"], "invalidation": h["invalidation"],
            "configuration": h["configuration"], "distance_atr_daily": dist(h), "execution": h.get("execution"),
            "plan": (h.get("ready") or {}).get("plan"), "universe": context.get("universe"),
            "elements": elements(h, context, at_confirmation=at_conf)}


# -- the Ready idea's ends and its theoretical position (§4, §5; O58) -------------------------------------------------

def _idea_end(h: dict, ready: dict, window: list, hourly: list, close_ms: int) -> dict:
    """Why the Ready idea ends at this close (§4): on a closed 1h candle since its confirmation, its stop touched, its
    target touched, or THE PRICE PAST THE ZONE'S FAR EDGE TOWARD THE TARGET (`late`, every Ready: Vincent's D6
    decision, `81-trading-intelligence/DECISIONS-2026-11-30.md` — « on ne court pas après le prix »); its invalidation
    closed beyond; its validity reached. A return toward the stop ends nothing: the idea lives, out of its zone
    (`execution`). `_ready_end`'s answer."""
    return _ready_end(ready, h["invalidation"], hourly, window, close_ms)


def _ready_end(ready: dict, invalidation, hourly, four_hours, until_ms: int) -> dict:
    """A Ready idea's first end up to `until_ms`, from closed candles only, whatever was judged before: `{why, at,
    hour, hour_known}` — a touch (`_touched`); a 4h close beyond its invalidation, the first since its confirmation (a
    close not judged in its own pass is never missed); its validity reached. The earliest wins; at one instant, a touch
    first, so that `validity` is never written where a touch is proven. `hour`: the start of the hour the end occurred
    in (O66: what may still be entered in it, `_entry_ok`). `{why: None}` while it lives; `{why: None, not_read: ...}`
    when a missing candle — an hour, or a 4h candle since the confirmation — leaves it unknown and no certain end
    precedes the gap."""
    s = SIDES[ready["side"]]
    fours = {x["t"]: x for x in four_hours}
    #: THE 4h CANDLES COVER THE IDEA'S LIFE, every closed block from its confirmation (O59): else not read
    gap4 = next((t for t in range(int(ready["close_ms"]), until_ms - H4 + 1, H4) if t not in fours), None)
    touch = _touched(ready, hourly, four_hours, until_ms)
    found = []
    if touch["why"]:
        found.append((touch["at"], 0, touch["why"], touch["hour"], touch["hour_known"]))
    inv = D(str(invalidation))
    beyond = next((x for x in four_hours if x["t"] + H4 > ready["close_ms"] and x["t"] + H4 <= until_ms
                   and _beyond(inv, x["c"], s)), None)
    if beyond is not None:
        found.append((beyond["t"] + H4, 1, INVALIDATED, beyond["t"] + H4 - H, True))
    until = int(ready["plan"]["valid_until_ms"])
    if until_ms >= until:
        found.append((until, 2, VALIDITY, until, False))         # nothing entered from the hour it ends at
    unknown_from = min([t for t in (gap4, None if touch["read"] else touch["from"]) if t is not None], default=None)
    if unknown_from is not None:
        #: UNKNOWN IS NEVER « NOTHING HAPPENED »: only an end certain before the first candle not read stands
        found = [f for f in found if f[0] <= unknown_from]
        if not found:
            what = "4h candle" if unknown_from == gap4 else "1h candle"
            return {"why": None, "not_read": f"{what} {unknown_from} not read"}
    if not found:
        return {"why": None}
    at, _rank, why, hour, known = min(found)
    return {"why": why, "at": at, "hour": hour, "hour_known": known}


def _touch_of(x: dict, pl: dict, s: int) -> "str | None":
    """What a candle touched: its stop first, then past the far edge (`late` — the target lies past it: one no longer
    enters, constructor's reading Q-LATE-TARGET), then its target; None."""
    far, near = (x["h"], x["l"]) if s > 0 else (x["l"], x["h"])
    if not _beyond(near, pl["stop"], s):
        return STOP
    if _beyond(far, pl["worst"], s):
        return LATE
    if not _beyond(pl["target"], far, s):
        return TARGET
    return None


def _touched(ready: dict, hourly, four_hours, until_ms: int) -> dict:
    """The first touch of a Ready idea's stop, far edge or target from its close to `until_ms`, hour by hour: `{why,
    at, hour, hour_known: True, read: True}` — `at` the close of the hour that touched, `hour` its start. AN HOUR
    MISSING IS NEVER « NOTHING TOUCHED »: the hours read before it count in order; then its closed 4h candle decides
    for the remainder of the block — a touch it proves, not seen in the hours read, ended the idea in an hour not read
    or later: dated at the close of the first later hour read that shows it, else at the 4h close; the hour of the end
    unknown from the first hour not read (`hour_known` False: nothing is entered from it) —; without its 4h candle
    closed, `{why: None, read: False, from: <the hour not read>}`."""
    s = SIDES[ready["side"]]
    pl = {k: D(ready["plan"][k]) for k in ("worst", "stop", "target")}
    hours = {x["t"]: x for x in hourly}
    fours = {x["t"]: x for x in four_hours}
    t = int(ready["close_ms"])
    while t + H <= until_ms:
        x = hours.get(t)
        if x is not None:
            why = _touch_of(x, pl, s)
            if why:
                return {"why": why, "at": t + H, "hour": t, "hour_known": True, "read": True}
            t += H
            continue
        block = t // H4 * H4
        k = fours.get(block) if block + H4 <= until_ms else None
        if k is None:
            return {"why": None, "read": False, "from": t}
        why = _touch_of(k, pl, s)
        if why:
            later = [u for u in range(t + H, block + H4, H) if u in hours and _touch_of(hours[u], pl, s)]
            at = later[0] + H if later else block + H4
            return {"why": why, "at": at, "hour": t, "hour_known": False, "read": True}
        t = block + H4
    return {"why": None, "read": True}


def _entry_ok(end: dict, k: dict, pl: dict, s: int) -> bool:
    """O66 IN THE HOUR AN END OCCURS IN: an entry certainly before the end is kept — at the hour's open when the open
    lies in the zone, always; inside the hour for a `late` end when it opened short of the far edge (the price crosses
    the zone before passing W) —, any other entry in that hour is ambiguous: none. An end whose hour is not known gives
    no entry from it."""
    if not end.get("hour_known", True):
        return False
    near, far = D(pl["close"]), D(pl["worst"])
    o = k["o"]
    if not _beyond(near, o, s) and not _beyond(o, far, s):
        return True
    return end["why"] == LATE and not _beyond(o, far, s)


def _fill(r: dict, end: "dict | None", *, hourly, costs: dict, instant_ms: int) -> dict:
    """The theoretical fill of a Ready idea (`theoretical.fill`, in its zone: O59) with its end (O66): no entry after
    it; in its own hour, only what `_entry_ok` keeps."""
    pl, s = r["plan"], SIDES[r["side"]]
    args = dict(s=s, E=pl["worst"], published_ms=r["published_ms"], entry_slip=costs.get("entry_slip"),
                hourly=list(hourly), instant_ms=instant_ms, near=pl["close"])
    if not end or not end.get("why"):
        return th.fill(idea_end_ms=int(pl["valid_until_ms"]), **args)
    hour = int(end["hour"])
    f = th.fill(idea_end_ms=hour + H, **args)
    if f["status"] == th.FILLED and f["hour_t"] == hour:
        k = next(x for x in hourly if x["t"] == hour)
        if not _entry_ok(end, k, pl, s):
            f = th.fill(idea_end_ms=hour, **args)
    return f


#: A LIVING READY'S EXECUTION STATE (D6, « Vivante n'est pas exécutable »; O59)
EXECUTABLE, OUT_OF_ZONE = "executable", "out_of_zone"


def execution(plan: dict, side: str, price) -> dict:
    """IS A LIVING READY EXECUTABLE AT `price` (D6; O59): `executable` while the price lies in its entry zone, from the
    event's close to the zone's worst price; else `out_of_zone`, with the side it lies on — `stop` (the idea lives
    and may become executable again) or `target` (beyond the far edge: its `late` end is written at the next
    judgment). The one function the server's pre-send control and every surface read; it never says whether the idea
    has ended — the registry does — nor anything of the order's own checks (R8)."""
    s = SIDES[side]
    p, near, far = D(str(price)), D(str(plan["close"])), D(str(plan["worst"]))
    if _beyond(near, p, s):
        return {"state": OUT_OF_ZONE, "toward": "stop"}
    if _beyond(p, far, s):
        return {"state": OUT_OF_ZONE, "toward": "target"}
    return {"state": EXECUTABLE, "toward": None}


def publishable(rules: dict, universe) -> "tuple[bool, str | None]":
    """MAY AN IDEA OF THIS UNIVERSE BE PUBLISHED (spec §9.4; D6: « à résoudre avant toute publication d'idées sur ces
    marchés »): not while its session rule is pending in the rules file, nor when its universe was not read."""
    pending = (rules["rules"].get("publication") or {}).get("session_rule_pending") or []
    if universe is None:
        return False, "universe not read"
    if universe in pending:
        return False, f"{universe}: session rule pending (spec §9.4)"
    return True, None


def home(views: list, rules: dict) -> dict:
    """THE HOME'S TRADE IDEAS (D6: « Cinq Watching sur la Home, puis See all »; O60): every Ready in view, ranked, then
    the first `home_watching` Watching of the same ranking (`rank`: the count, fewer not read, the distance) — never
    filled up to the number, never another order for the Home."""
    ranked = rank([v for v in views if v.get("publishable", True)])
    n = parameters(rules)["home_watching"]
    watching = [v for v in ranked if v["state"] == WATCHING]
    ready = [v for v in ranked if v["state"] == READY]
    return {"ready": ready, "watching": watching[:n], "watching_total": len(watching), "counts": ready_counts(ready)}


def ready_counts(ready_views: list, prices: "dict | None" = None) -> dict:
    """O62 (D7): THE LIVING READY CONFIRMED AGAINST THOSE EXECUTABLE NOW — « 4 Ready · 0 in zone » —, overall and per
    universe: `{"overall": {"ready", "executable"}, "by_universe": {universe: {...}}}`. `prices` `{coin: price}`, the
    live prices the caller read; a market without one is counted by its state at its last judged close. A count, never
    a permission: the pre-send control (`send_check`) decides each send."""
    out = {"overall": {"ready": 0, "executable": 0}, "by_universe": {}}
    for v in ready_views:
        price = (prices or {}).get(v["coin"])
        state = execution(v["plan"], v["side"], price)["state"] if price is not None else (
            (v.get("execution") or {}).get("state"))
        for bucket in (out["overall"], out["by_universe"].setdefault(v.get("universe"),
                                                                     {"ready": 0, "executable": 0})):
            bucket["ready"] += 1
            bucket["executable"] += state == EXECUTABLE
    return out


def idea_end_at(x: dict, *, hourly, four_hours, now_ms: int) -> dict:
    """A Ready idea's end at `now_ms` (its folded lines `x`): the one its registry wrote, else `_ready_end` on the closed
    candles up to `now_ms` — its stop, far edge or target touched, a 4h close beyond its invalidation, its validity
    reached —, or `not_read`."""
    if x["ended"] is not None:
        e = x["ended"]
        at = int(e.get("ended_ms") or e["close_ms"])
        return {"why": e["reason"], "at": at, "hour": int(e.get("end_hour_ms") or at),
                "hour_known": e.get("end_hour_known", True)}
    return _ready_end(x["ready"], x["born"]["invalidation"], hourly, four_hours, now_ms)


def position_at(lines: list, coin: str, identity_: str, *, hourly, four_hours, costs: dict, now_ms: int) -> dict:
    """THE THEORETICAL POSITION OF A READY IDEA AT `now_ms` (O58), from the closed candles up to it — between two
    judged closes too: `pending` (not filled while its idea lives), `unfilled` (its idea ended first: no entry after a
    definitive end, O66), `open`, `exited` with its kind and the instant its hour closed — or `not read` when a missing
    hour leaves it unknown, never `open` past it."""
    x = fold(lines, coin)[identity_]
    r, pl = x["ready"], x["ready"]["plan"]
    s = SIDES[r["side"]]
    end = idea_end_at(x, hourly=hourly, four_hours=four_hours, now_ms=now_ms)
    if end.get("not_read"):
        return {"status": NOT_READ, "why": end["not_read"]}
    present = {k["t"] for k in hourly}
    first = -(-int(r["published_ms"]) // H) * H
    gap = next((t for t in range(first, now_ms - H + 1, H) if t not in present), None)
    instant = now_ms if gap is None else gap                     # nothing is read past an hour not read
    f = _fill(r, end, hourly=hourly, costs=costs, instant_ms=instant)
    if f["status"] != th.FILLED:
        if f["status"] == th.UNFILLED:
            return {"status": "unfilled"}
        return {"status": "pending"} if gap is None else {"status": NOT_READ, "why": f"1h candle {gap} not read"}
    g = th.manage(s=s, P=pl["stop"], C=pl["target"], filled={"price": f["price"], "hour_t": f["hour_t"]},
                  stop_slip=costs.get("stop_slip"), hourly=list(hourly), instant_ms=instant)
    if g["status"] == th.ENDED:
        return {"status": "exited", "kind": g["kind"], "price": g["price"], "exit_at": g["hour_t"] + H,
                "fill_price": f["price"], "fill_hour_t": f["hour_t"]}
    if gap is not None:
        return {"status": NOT_READ, "why": f"1h candle {gap} not read", "fill_price": f["price"]}
    return {"status": "open", "fill_price": f["price"], "fill_hour_t": f["hour_t"]}


def taken_at(lines: list, coin: str, *, hourly, four_hours, costs: dict, now_ms: int) -> "str | None":
    """O58 BETWEEN TWO JUDGED CLOSES: the Ready idea whose theoretical position still holds the market at `now_ms`."""
    for ident, x in fold(lines, coin).items():
        #: a position not read holds the market: UNKNOWN is never FLAT
        if x["ready"] is not None and position_at(lines, coin, ident, hourly=hourly, four_hours=four_hours,
                                                  costs=costs, now_ms=now_ms)["status"] in ("open", "pending",
                                                                                           NOT_READ):
            return ident
    return None


def send_check(lines: list, coin: str, identity_: str, price, *, hourly, four_hours, now_ms: int) -> dict:
    """WHAT THE SERVER'S PRE-SEND CONTROL READS (D6, D7; O59), at the live `price` and the instant `now_ms` it read
    itself, with the market's closed 1h and 4h candles up to it — NO DEFAULT: the idea is a Ready of this market, not
    ended in the registry nor since (its stop, far edge or target touched, a 4h close beyond its invalidation, its
    validity past), every hour since its close read, and `execution` says executable — else refused, with why. It
    returns the zone, the side, the stop, the target and the end, never a permission to skip the order path's own
    checks (the ticket's preparation and the user's explicit confirmation, R8): nothing here prepares or sends an
    order, and a display's state — stabilized or not — never enters it."""
    x = fold(lines, coin).get(identity_)
    if x is None or x["ready"] is None:
        return {"allowed": False, "why": "not a Ready idea of this market"}
    pl, side = x["ready"]["plan"], x["ready"]["side"]
    end = idea_end_at(x, hourly=hourly, four_hours=four_hours, now_ms=now_ms)
    out = {"side": side, "zone": {"near": pl["close"], "far": pl["worst"]}, "stop": pl["stop"], "target": pl["target"],
           "valid_until_ms": int(pl["valid_until_ms"]), "ended": end["why"], "ended_at": end.get("at")}
    if end["why"] is not None:
        return dict(out, allowed=False, why=f"the idea ended: {end['why']}")
    if end.get("not_read"):
        return dict(out, allowed=False, why=f"not read: {end['not_read']}")
    if not x["ready"].get("publishable"):
        return dict(out, allowed=False, why=x["ready"].get("held") or "not published")
    if price is None:
        return dict(out, allowed=False, why="not read: no live price")
    ex = execution(pl, side, price)
    if ex["state"] != EXECUTABLE:
        return dict(out, allowed=False, why=f"out of zone, toward the {ex['toward']}", execution=ex)
    return dict(out, allowed=True, why=None, execution=ex)


def _trade(ident: str, x: dict, head: dict, rules: dict, *, close_ms, at_ms, hourly, costs, funding, window,
           p) -> list:
    """The theoretical position of a Ready idea (`ideas/theoretical.py`): filled from the idea's publication while the
    idea lives, then held by the ticket's policy to its stop or target WHATEVER THE IDEA'S END (O58); its result in R
    net of fees, funding and slippage. New lines only: `step` filled, `unfilled`, `step` exited, `end` (or
    `end_not_evaluable` until a rate or a price exists)."""
    r, tr = x["ready"], x["trade"]
    s = SIDES[r["side"]]
    pl = r["plan"]
    base = dict(head, hypothesis=ident, setup_id=r["setup_id"], side=r["side"], signal_ms=r["close_ms"],
                E=pl["worst"], P=pl["stop"], C=pl["target"], universe=tr.get("signal", {}).get("universe"))
    mk = lambda kind, event, **more: dict(base, kind=kind, event=event, **more,
                                          id=f"{rules['id']}/v{rules['version']}/{ident}/{event}")
    out = []
    end = None if x["ended"] is None else idea_end_at(x, hourly=hourly, four_hours=window, now_ms=close_ms)
    #: FROM THE READY CLOSE, where its end is read from, not from its publication an hour later (O69)
    first = int(r["close_ms"])
    #: THE HOURS NOT OBSERVED SINCE THE READY CLOSE (O69): every line of the position carries those up to its event
    gaps = lambda last: unobserved_hours(hourly, first, last)
    filled = tr.get("filled")
    if filled is None and "unfilled" not in tr:
        #: sent only in the zone (O59), never after a definitive end (O66)
        f = _fill(r, end, hourly=hourly, costs=costs, instant_ms=close_ms)
        if f["status"] == th.FILLED:
            filled = mk("step", "filled", fill_price=f["price"], fill_hour_t=f["hour_t"], how=f["how"],
                        unobserved_hours=gaps(f["hour_t"]))
            out.append(filled)
        elif f["status"] == th.UNFILLED:
            return [mk("unfilled", "unfilled", unobserved_hours=gaps(_last_entry_hour(end, pl)))]
        else:
            return out
    if filled is not None and "exited" not in tr:
        g = th.manage(s=s, P=pl["stop"], C=pl["target"], filled={"price": filled["fill_price"],
                                                                 "hour_t": filled["fill_hour_t"]},
                      stop_slip=costs.get("stop_slip"), hourly=hourly, instant_ms=close_ms)
        if g["status"] == th.ENDED:
            out.append(mk("step", "exited", exit_kind=g["kind"], exit_price=g["price"], exit_hour_t=g["hour_t"],
                          gap=g["gap"], unobserved_hours=gaps(g["hour_t"])))
            tr = dict(tr, exited=out[-1])
    ex = tr.get("exited")
    if ex is not None and "end" not in tr:
        trade = {"s": s, "E": pl["worst"], "P": pl["stop"], "fill_price": filled["fill_price"],
                 "fill_hour_t": filled["fill_hour_t"], "exit_price": ex["exit_price"], "exit_hour_t": ex["exit_hour_t"]}
        prices = {k["t"]: k["o"] for k in hourly}
        ev = th.evaluate(trade, fee_rate=costs.get("fee_rate"), funding=funding, prices=prices)
        event = th.END if ev["status"] == "evaluated" else th.END_NOT_EVALUABLE
        if event not in tr:
            #: the hours its exit was judged without stay its own, even when they arrive later
            missed = sorted(set(gaps(ex["exit_hour_t"])) | set(ex.get("unobserved_hours") or []))
            out.append(mk("end", event, exit_kind=ex["exit_kind"], exit_hour_t=ex["exit_hour_t"],
                          gross_r=ev["gross_r"], fees_r=ev["fees_r"], funding_r=ev["funding_r"], net_r=ev["net_r"],
                          reason=ev["reason"], unobserved_hours=missed,
                          certainty=UNCERTAIN if missed else CERTAIN))
    return out


#: A THEORETICAL RESULT'S CERTAINTY (O69): `uncertain` when its position lived through an hour not observed — a stop
#: or a target could hide in it (the shared brick's M8-3 judges the next hour present) —, never shown as certain
CERTAIN, UNCERTAIN = "certain", "uncertain"


def _last_entry_hour(end: "dict | None", pl: dict) -> int:
    """The last hour an entry could have been made in (O69): up to the hour the idea ended in — an hour in which the
    end itself is unknown or a fill at its open is kept (`_entry_ok`) — and the hour before its validity's close."""
    if not end or not end.get("why"):
        return int(pl["valid_until_ms"]) - H
    return int(end["hour"]) - H if end["why"] == VALIDITY else int(end["hour"])


def unobserved_hours(hourly, first_ms: int, last_ms: int) -> list:
    """The hours from `first_ms` to `last_ms` included that the 1h candles do not hold (O69)."""
    present = {int(k["t"]) for k in hourly}
    return [t for t in range(int(first_ms), int(last_ms) + 1, H) if t not in present]


def audit_trade(lines: list, coin: str, identity_: str, *, hourly, four_hours, costs: dict, funding: dict,
                now_ms: int) -> dict:
    """THE COHERENCE OF A THEORETICAL POSITION WITH ITS RECORDED RESULT (O69: « Vérifie la cohérence entre la position
    observée et son résultat enregistré »): the position replayed from its Ready line and the candles up to `now_ms`,
    through the same functions the judgment uses, compared field by field with its registry lines; the hours not
    observed in its life. `{consistent, differences, unobserved_hours}` — consistent only when every recorded line is
    the one the candles give and no hour of its life is missing."""
    x = fold(lines, coin)[identity_]
    r, rec_ = x["ready"], x["trade"]
    pl, s = r["plan"], SIDES[r["side"]]
    first = int(r["close_ms"])
    end = idea_end_at(x, hourly=hourly, four_hours=four_hours, now_ms=now_ms)
    f = _fill(r, end if end.get("why") else None, hourly=hourly, costs=costs, instant_ms=now_ms)
    got, diffs = {}, []
    if f["status"] == th.FILLED:
        got["filled"] = {"fill_price": f["price"], "fill_hour_t": f["hour_t"]}
        g = th.manage(s=s, P=pl["stop"], C=pl["target"], filled={"price": f["price"], "hour_t": f["hour_t"]},
                      stop_slip=costs.get("stop_slip"), hourly=list(hourly), instant_ms=now_ms)
        if g["status"] == th.ENDED:
            got["exited"] = {"exit_kind": g["kind"], "exit_price": g["price"], "exit_hour_t": g["hour_t"]}
            trade = {"s": s, "E": pl["worst"], "P": pl["stop"], "fill_price": f["price"], "fill_hour_t": f["hour_t"],
                     "exit_price": g["price"], "exit_hour_t": g["hour_t"]}
            ev = th.evaluate(trade, fee_rate=costs.get("fee_rate"), funding=funding,
                             prices={k["t"]: k["o"] for k in hourly})
            got[th.END if ev["status"] == "evaluated" else th.END_NOT_EVALUABLE] = {"net_r": ev["net_r"]}
    elif f["status"] == th.UNFILLED:
        got["unfilled"] = {}
    #: M9-8: an `end_not_evaluable` written while a rate was missing, then its `end` once read, is one coherent history;
    #: a registry not yet given the `end` the rates now allow is behind, not wrong
    if th.END in got and th.END not in rec_ and th.END_NOT_EVALUABLE in rec_:
        got[th.END_NOT_EVALUABLE] = got.pop(th.END)
    if th.END_NOT_EVALUABLE in rec_ and th.END in rec_:
        got.setdefault(th.END_NOT_EVALUABLE, {})
    for event, fields in got.items():
        line = rec_.get(event)
        if line is None:
            diffs.append(f"{event}: the candles give it, the registry does not")
            continue
        for k, v in fields.items():
            same = (str(line.get(k)) == str(v) if k == "exit_kind" or v is None or line.get(k) is None
                    else D(str(line.get(k))) == D(str(v)))
            if not same and not (event == th.END_NOT_EVALUABLE and k == "net_r"):
                diffs.append(f"{event}.{k}: recorded {line.get(k)}, the candles give {v}")
    for event in set(rec_) - set(got) - {"signal"}:
        diffs.append(f"{event}: recorded, the candles do not give it")
    #: ITS LIFE, ONLY: up to its exit; a non-fill up to its last hour to enter; else up to the instant
    if "exited" in got:
        last = got["exited"]["exit_hour_t"]
    elif "unfilled" in got:
        last = _last_entry_hour(end, pl)
    else:
        last = now_ms - H
    missed = unobserved_hours(hourly, first, last)
    return {"consistent": not diffs and not missed, "differences": diffs, "unobserved_hours": missed}
