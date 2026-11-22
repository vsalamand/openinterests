"""A PLAN COMPOSED OF SEPARATE MODULES (Strategy Builder v3 mandate §1bis): direction, entry
condition, stop, Target and validity — the size is the risk rules' — each a choice among
options, none fixed by a template on Vincent's behalf. A–B–C is ONE entry option, Momentum
Long's, with its natural stop (one step under C) and Target (the key level the rule in
service selects).

Stored under `result.composition`, every value a string; absent from the versions saved
before it, which are READ as their composition (`read`) and never rewritten. A plan composed
here is a preview exploration: no detection, order path or message reads it (the guard tests).
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation

from .levels import NAMES

DIRECTIONS = ("long", "short")
ENTRIES = {"structure": "4h structure confirmed (A–B–C, the close between C and B; a short's A′–B′–C′)",
           "signal_candle": "the close of a signal candle, every active criterion passing"}
SIGNAL_TIMEFRAMES = ("1h", "4h", "Daily")
STOPS = {"c": "one price step beyond C", "signal_extreme": "one price step beyond the signal candle",
         "extreme_n": "one price step beyond the extreme of the last N candles", "level": "one price step beyond a key level",
         "share": "a fixed share of the reference price"}
TARGETS = {"key_level": "the key level the rule in service selects", "r_multiple": "a multiple of the risk",
           "level": "a key level chosen in the levels matrix"}
VALIDITIES = {"hours": "hours", "candles": "candles of the signal timeframe"}
LEVEL_PERIODS = ("4H", "Daily", "Weekly", "Monthly", "Quarterly", "Yearly")

#: THE EXPLORATION DEFAULTS (§1bis.8): shown, editable, labelled — they decide nothing
DEFAULTS = {"direction": "long", "entry": {"kind": "signal_candle", "timeframe": "4h", "max_over": "0.01"},
            "stop": {"kind": "signal_extreme"}, "target": {"kind": "r_multiple", "r": "2"},
            "validity": {"kind": "candles", "n": "6"}}


def read(doc: dict) -> "dict | None":
    """The document's composition: stored, or read from its kind — never written back."""
    r = doc["result"]
    if r.get("composition"):
        return r["composition"]
    if r["kind"] == "plan:4h-structure-long":                  # Momentum Long, rules v3
        return {"direction": "long", "entry": {"kind": "structure"}, "stop": {"kind": "c"},
                "target": {"kind": "key_level"},
                "validity": {"kind": "hours", "hours": str(doc["risk"]["validity_hours"])}}
    return None                                                # watch, alert, the kept Daily breakout


def _num(x, lo, hi, *, whole=False) -> bool:
    try:
        v = Decimal(x)
    except (InvalidOperation, TypeError, ValueError):
        return False
    return lo <= v <= hi and (not whole or v == v.to_integral_value())


def check(comp, *, has_structure: bool, has_short_structure: bool = False, criteria=()) -> list:
    """Every way `comp` departs from the composer's options; empty when it conforms. The
    structure entry reads the side's own structure: a long the A–B–C, a short the A′–B′–C′.
    The module « after the fill » is optional (lot 6b): absent, the plan is held as before."""
    p = "$.result.composition"
    if not isinstance(comp, dict) or set(comp) - {"after_fill"} != {"direction", "entry", "stop", "target", "validity"}:
        return [f"{p}: direction, entry, stop, target and validity"]
    errors = []
    if any(not isinstance(comp[k], dict) or not all(isinstance(v, str) for v in comp[k].values())
           for k in ("entry", "stop", "target", "validity")):
        return [f"{p}: each module an object of strings"]
    d, e, s, t, v = comp["direction"], comp["entry"], comp["stop"], comp["target"], comp["validity"]
    if d not in DIRECTIONS:
        errors.append(f"{p}.direction: long or short")
    if e.get("kind") == "structure":
        if set(e) != {"kind"}:
            errors.append(f"{p}.entry: the structure entry takes no parameter")
        if d == "short":
            if not has_short_structure:
                errors.append(f"{p}.entry: the structure entry of a short needs the 4h A′–B′–C′ criterion")
        elif not has_structure:
            errors.append(f"{p}.entry: the structure entry needs the 4h structure criterion")
    elif e.get("kind") == "signal_candle":
        if set(e) != {"kind", "timeframe", "max_over"} or e["timeframe"] not in SIGNAL_TIMEFRAMES \
                or not _num(e["max_over"], Decimal(0), Decimal("0.2")):
            errors.append(f"{p}.entry: a signal timeframe ({', '.join(SIGNAL_TIMEFRAMES)}) and a share 0–20 %")
    else:
        errors.append(f"{p}.entry.kind: {' or '.join(ENTRIES)}")
    kinds = {"c": {"kind"}, "signal_extreme": {"kind"}, "extreme_n": {"kind", "n"},
             "level": {"kind", "level", "period"}, "share": {"kind", "share"}}
    if s.get("kind") not in kinds or set(s) != kinds[s["kind"]]:
        errors.append(f"{p}.stop: one of {', '.join(STOPS)} with its parameter")
    elif s["kind"] == "c" and e.get("kind") != "structure":
        errors.append(f"{p}.stop: « beyond C » needs the structure entry")
    elif s["kind"] == "signal_extreme" and e.get("kind") != "signal_candle":
        errors.append(f"{p}.stop: « beyond the signal candle » needs the signal-candle entry")
    elif s["kind"] == "extreme_n" and not _num(s["n"], 1, 299, whole=True):
        errors.append(f"{p}.stop.n: a whole number of candles, 1 to 299")
    elif s["kind"] == "level" and (s["level"] not in NAMES or s["period"] not in LEVEL_PERIODS):
        errors.append(f"{p}.stop: a level of the matrix")
    elif s["kind"] == "share" and not _num(s["share"], Decimal("0.0001"), Decimal("0.99")):
        errors.append(f"{p}.stop.share: a share above 0 and under 100 %")
    tk = {"key_level": {"kind"}, "r_multiple": {"kind", "r"}, "level": {"kind", "level", "period"}}
    if t.get("kind") not in tk or set(t) != tk[t["kind"]]:
        errors.append(f"{p}.target: one of {', '.join(TARGETS)} with its parameter")
    elif t["kind"] == "r_multiple" and not _num(t["r"], Decimal("0.1"), Decimal(100)):
        errors.append(f"{p}.target.r: a multiple of the risk above 0")
    elif t["kind"] == "level" and (t["level"] not in NAMES or t["period"] not in LEVEL_PERIODS):
        errors.append(f"{p}.target: a level of the matrix")
    vk = {"hours": {"kind", "hours"}, "candles": {"kind", "n"}}
    if v.get("kind") not in vk or set(v) != vk[v["kind"]]:
        errors.append(f"{p}.validity: hours or candles")
    elif v["kind"] == "hours" and not _num(v["hours"], 1, 24 * 90, whole=True):
        errors.append(f"{p}.validity.hours: a whole number of hours")
    elif v["kind"] == "candles" and (e.get("kind") != "signal_candle" or not _num(v["n"], 1, 500, whole=True)):
        errors.append(f"{p}.validity: candles need the signal-candle entry and a whole number")
    if "after_fill" in comp:
        from . import after_fill
        errors += after_fill.check(comp["after_fill"], comp, criteria)
    return errors
