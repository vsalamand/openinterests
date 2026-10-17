"""THE MODULE « AFTER THE FILL » OF A COMPOSITION (swing product mandate, revision 4, lot 6b; §0bis.8).

Stored as `result.composition.after_fill`, every value a string, so the version's fingerprint covers it: approving
a version approves its rule. Absent — every version saved before it, Momentum's v6 among them — the plan is held
to its stop or Target as before, and the fingerprint does not move.

- `{"kind": "hold"}` — explicit: kept until the stop or the Target;
- `{"kind": "time_exit", "n": "12"}` — closed at the N-th close of the entry's timeframe after the fill;
- `{"kind": "structural_exit", "level": L}` — closed after a CLOSE of the entry's timeframe beyond a named level,
  against the trade, never a wick. THE LEVELS (lot 2's finding: the fiches need levels the matrix does not hold),
  each resolved to a price at issue from the reading that issued the signal, and frozen on the recommendation:
  - `signal_candle` — the signal candle's far side (a long its low, a short its high); with a sweep, the
    rejection candle's, as the signal-candle stop reads it;
  - `c` — C of the 4h structure (a short's C′), with the structure entry;
  - `swept` — the level a sweep swept, period or pivot, with a sweep criterion;
  - `broken` — the high of the N candles a breakout closed above (a short: the low a breakdown closed under);
  - `matrix` — a level of the matrix, `name` and `period`, as the stop and the Target name one.

`resolve` turns the module into the rule a recommendation records (`exit_rules`); a level it cannot read issues
no recommendation — never a silent `hold`. No order path reads this module (the guard tests)."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research import exit_rules as xr

from . import levels as lv

KINDS = {"hold": "kept until the stop or the Target", "time_exit": "N candles of the entry's timeframe",
         "structural_exit": "a close beyond a named level"}
LEVELS = {"signal_candle": "the signal candle", "c": "C", "swept": "the swept level",
          "broken": "the broken high or low", "matrix": "a level of the matrix"}
BREAKOUTS = {"long": ("m.breakout_high", "daily.close_above_20d_high"), "short": ("m.breakdown_low",)}


def _num(x, lo, hi) -> bool:
    try:
        v = D(x)
    except Exception:                                   # noqa: BLE001
        return False
    return lo <= v <= hi and v == v.to_integral_value()


def _active(criteria) -> list:
    return [c for c in criteria or () if isinstance(c, dict) and c.get("enabled") is not False]


TIMEFRAMES = ("4h", "Daily")
SAME_AS_STOP = {("c", "c"): "« C » is one price step from the stop beyond C",
                ("signal_candle", "signal_extreme"): "« the signal candle » is one price step from the stop beyond it"}


def entry_timeframe(comp: dict) -> str:
    """The timeframe the exit reads: the structure's 4h, or the signal candle's — for a version on its units' closes,
    its configuration's unit (« Daily close < C », timeframe mandate §3.6)."""
    if comp.get("configuration"):
        return comp["configuration"]["timeframe"]
    e = comp.get("entry") or {}
    return "4h" if e.get("kind") == "structure" else e.get("timeframe") or "4h"


def at_activation(doc: dict) -> "str | None":
    """Why a version's rule after the fill cannot be activated, or None (revision 2: 4h or Daily closes only)."""
    comp = (doc.get("result") or {}).get("composition") or {}
    m = comp.get("after_fill")
    if not m or m.get("kind") == "hold" or entry_timeframe(comp) in TIMEFRAMES or comp.get("configuration"):
        return None
    return (f"the exit rule reads {entry_timeframe(comp)} closes; the engine runs at 4h closes: "
            f"an exit on candles is 4h or Daily only")


def check(module, comp: dict, criteria=()) -> list:
    """Every way the module departs from its options; empty when it conforms."""
    from .composition import LEVEL_PERIODS
    from .sweep import is_sweep
    p = "$.result.composition.after_fill"
    if not isinstance(module, dict) or not all(isinstance(v, str) for v in module.values()):
        return [f"{p}: an object of strings"]
    k = module.get("kind")
    if k == "hold":
        return [] if set(module) == {"kind"} else [f"{p}: hold takes no parameter"]
    #: THE ENGINE RUNS AT 4H CLOSES (Vincent, 2026-10-14, revision 2): an exit on candles reads 4h or Daily ones only
    tf = entry_timeframe(comp)
    #: a version on its units' closes is judged at every hour's close: any of its units
    if k in ("time_exit", "structural_exit") and tf not in TIMEFRAMES and not comp.get("configuration"):
        return [f"{p}: an exit on candles reads 4h or Daily closes only — the engine runs at 4h closes, "
                f"this entry is {tf}"]
    if k == "time_exit":
        return [] if set(module) == {"kind", "n"} and _num(module["n"], 1, 500) else [
            f"{p}.n: a whole number of candles, 1 to 500"]
    if k != "structural_exit":
        return [f"{p}.kind: {' or '.join(KINDS)}"]
    level, entry = module.get("level"), (comp.get("entry") or {}).get("kind")
    if comp.get("configuration"):                       # a configuration reads as the entry of then
        entry = "structure" if comp["configuration"]["kind"] == "structure" else "signal_candle"
    #: A LEVEL ONE PRICE STEP FROM THE STOP, BY CONSTRUCTION (revision 2): no price between them
    stop = comp.get("stop") or {}
    if (level, stop.get("kind")) in SAME_AS_STOP:
        return [f"{p}: {SAME_AS_STOP[(level, stop.get('kind'))]} — no price between them"]
    if level == "matrix":
        if set(module) != {"kind", "level", "name", "period"} or module["name"] not in lv.NAMES \
                or module["period"] not in LEVEL_PERIODS:
            return [f"{p}: a level of the matrix"]
        if stop.get("kind") == "level" and (stop.get("level"), stop.get("period")) == (module["name"], module["period"]):
            return [f"{p}: the stop's own level, one price step beyond it — no price between them"]
        return []
    if level not in LEVELS or set(module) != {"kind", "level"}:
        return [f"{p}.level: one of {', '.join(LEVELS)}"]
    elements = {c.get("element") for c in _active(criteria)}
    if level == "c" and entry != "structure":
        return [f"{p}: « C » needs the structure entry"]
    if level == "signal_candle" and entry != "signal_candle":
        return [f"{p}: « the signal candle » needs the signal-candle entry"]
    if level == "swept" and not any(is_sweep(c) for c in _active(criteria)):
        return [f"{p}: « the swept level » needs a sweep criterion"]
    if level == "broken" and not elements & set(BREAKOUTS[comp.get("direction", "long")]):
        return [f"{p}: « the broken high or low » needs the breakout criterion of the direction"]
    return []


def resolve(comp: dict, plan: dict, *, verdicts=(), reading=None, sz=None) -> "dict | str":
    """The rule a recommendation records — `{kind, …}` resolved to figures — or why it is not issued: its level not
    read, AT the stop, BEYOND it, or with no price of the contract between them (revision 2; `sz` the size decimals
    that set the price grid)."""
    m = comp.get("after_fill") or {"kind": "hold"}
    #: ON THE CONFIGURATION'S UNIT for a version on its units' closes (timeframe mandate §1: a 1H entry moves none of
    #: the plan's durations); a version before, its entry's, as always
    tf = entry_timeframe(comp) if comp.get("configuration") else plan.get("entry_tf") or "4h"
    if m["kind"] == "hold":
        return {"kind": xr.HOLD}
    if m["kind"] == "time_exit":
        return {"kind": xr.TIME, "n": int(m["n"]), "timeframe": tf}
    long = plan.get("direction", comp["direction"]) == "long"
    level = m["level"]
    if level == "c":
        st = plan.get("structure") or {}
        price, name = st.get("low"), "C" if long else "C′"
    elif level == "swept":
        price, name = (plan.get("sweep") or {}).get("level"), "swept level"
    elif level == "broken":
        names = BREAKOUTS["long" if long else "short"]
        price = next((v.value for v in verdicts if v.element in names), None)
        name = "broken high" if long else "broken low"
    elif level == "signal_candle":
        anchor = plan.get("sweep")
        if anchor:
            price = anchor["low" if long else "high"]
        else:
            from .composer import _signal
            got = _signal(reading, tf) if reading is not None else "not read"
            price = None if isinstance(got, str) else got[0]["l" if long else "h"]
        name = "signal candle low" if long else "signal candle high"
    else:
        from .composer import _level
        got = _level(reading, {"level": m["name"], "period": m["period"]}) if reading is not None else "not read"
        price = None if isinstance(got, str) else got
        name = f"{m['period']} {lv.NAMES[m['name']]}"
    if price is None:
        return f"the exit rule's level ({LEVELS[level]}) is not read"
    price = D(str(price))
    if plan.get("initial_stop") is not None:
        stop = D(str(plan["initial_stop"]))
        said = f"the exit rule's level {name} {price.normalize():f}"
        gap = price - stop if long else stop - price
        if gap == 0:
            return f"{said} is at the stop {stop.normalize():f}"
        if gap < 0:
            return f"{said} is beyond the stop {stop.normalize():f}"
        from openinterests.research.momentum_breakout.plans import price_step
        if sz is not None and gap <= price_step(price, int(sz)):
            return f"{said} leaves no price between it and the stop {stop.normalize():f}"
    return {"kind": xr.STRUCTURAL, "timeframe": tf, "level": level, "name": name,
            "price": f"{D(str(price)).normalize():f}", "side": "below" if long else "above"}
