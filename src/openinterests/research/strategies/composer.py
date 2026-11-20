"""THE COMPOSER'S ARITHMETIC, IN PREVIEW (Strategy Builder v3 mandate §1bis, lot 6b).

A composed plan is built from its modules on the reading's closed candles: the reference
price, the worst allowed entry price (the maximum buy price of a long, the minimum sell
price of a short), the stop, the Target, the validity, and — at the worst allowed entry
price, the single convention of §1bis.4 — the size, the loss at the stop and the
risk-reward. Every plan carries two statuses (§1bis.5): « Preview exploration », and either
« Within the trader's limits today » or « Not executable today » with every reason; nothing
the trader would refuse disappears. The structure entry with its own companions (beyond C,
the key level) is Momentum Long's: it is `template.plan`, unchanged.

Pure: the reading, the Daily history and the capital are given. No order path reads it.
"""
from __future__ import annotations

import re
from decimal import ROUND_DOWN, ROUND_UP, Decimal

from openinterests.research.momentum_breakout import indicators, pivot4h, plans, targets

from . import composition as cp
from . import evaluate as ev
from . import levels as lv
from . import limits, short_abc, template

D = Decimal
STEP_MS = {"1h": 3_600_000, "4h": ev.H4, "Daily": ev.DAY}
EXPLORATION = ("Preview exploration — simulated on recorded candles; not an approved plan; "
               "no detection runs it, no order reads it.")


def _signal(r: ev.Reading, tf: str, f: "ev._Facts | None" = None) -> "tuple | str":
    """(the signal candle, the closed candles of its timeframe) or why not — closed by the judged instant for a
    version on its units' closes (timeframe mandate §3.1)."""
    src = r.four_hours if tf == "4h" else r.daily if tf == "Daily" else (r.candles or {}).get("1h", "1h candles not read")
    if isinstance(src, str):
        return src
    end = (f or ev._Facts(r)).until(r.at_ms if tf == "1h" else r.signal_candle_ms + ev.H4)
    cs = [k for k in src if k["t"] + STEP_MS[tf] <= end]
    return (cs[-1], cs) if cs else f"no closed {tf} candle"


def _level(r: ev.Reading, spec: dict, f: "ev._Facts | None" = None) -> "D | str":
    daily = [] if isinstance(r.daily, str) else r.daily
    four = [] if isinstance(r.four_hours, str) else r.four_hours
    cell = lv.matrix(daily, four, at_ms=(f or ev._Facts(r)).until(r.signal_candle_ms + ev.H4))[spec["period"]][spec["level"]]
    if cell.get("value") is None:
        return f"{spec['period']} {lv.NAMES[spec['level']]}: {cell.get('reason') or 'not read'}"
    return D(str(cell["value"]))


def _atr_1d(r: ev.Reading, f=None) -> "D | str":
    """WILDER'S ATR 14 OF THE DAILY CANDLES CLOSED AT THE JUDGED CLOSE (framing 61 §5.4), `indicators.atr_last` on the
    last `indicators.WINDOW` of them — frozen there: a later day never enters. The Daily closed at the last 00:00 UTC
    unread, or the Daily unread, is undecided (`ideas.UNDECIDED`), never a guessed stop."""
    end = (f or ev._Facts(r)).until(r.signal_candle_ms + ev.H4)
    if isinstance(r.daily, str) or not any(k["t"] == end // ev.DAY * ev.DAY - ev.DAY for k in r.daily):
        return "undecided: ATR 14 · 1D: " + (r.daily if isinstance(r.daily, str) else "the last Daily close not read")
    cs = [{x: D(str(k[x])) for x in "hlc"} for k in r.daily if k["t"] + ev.DAY <= end][-indicators.WINDOW:]
    if len(cs) < 15:
        return f"ATR 14 · 1D: {len(cs)} closed Daily candles, 15 needed"
    return indicators.atr_last(cs, 14)


def stop_of(s: dict, long: bool, *, candle, cs, ref, step, r: ev.Reading, f=None, anchor=None,
            bound=None) -> "D | str":
    """THE STOP OF A COMPOSED PLAN, before its rounding (one place, read by `_plan` and by the trade ideas' judge,
    `ideas.plan_of`): beyond the signal candle — with a sweep, beyond the rejection's wick (Vincent, 2026-10-12) —,
    beyond the extreme of the last N candles, beyond a key level, a share away from the reference, or a multiple of the
    Daily ATR 14 beyond the entry `bound` (framing 61 §5.4)."""
    if s["kind"] == "atr":
        atr = _atr_1d(r, f)
        if isinstance(atr, str):
            return atr
        stop = bound - D(s["mult"]) * atr if long else bound + D(s["mult"]) * atr
        #: A STOP AT OR UNDER ZERO IS NO STOP (security review): a volatile cheap asset is refused with its reason, never
        #: handed to the price grid, where it would stop the whole judging pass
        return stop if stop > 0 else f"the {s['mult']} × ATR stop ({stop:f}) is at or under zero"
    if s["kind"] == "signal_extreme":
        wick = anchor if anchor is not None else candle
        return D(str(wick["low" if anchor else "l"])) - step if long else D(str(wick["high" if anchor else "h"])) + step
    if s["kind"] == "extreme_n":
        last = cs[-int(s["n"]):]
        return min(D(str(k["l"])) for k in last) - step if long else max(D(str(k["h"])) for k in last) + step
    if s["kind"] == "level":
        lvl = _level(r, s, f)
        if isinstance(lvl, str):
            return lvl
        return lvl - step if long else lvl + step
    return (ref * (1 - D(s["share"]))) if long else (ref * (1 + D(s["share"])))


def target_of(t: dict, long: bool, *, worst, stop, step, r: ev.Reading, f=None) -> "dict | str":
    """THE TARGET OF A COMPOSED PLAN, a multiple of the risk or a key level (one place, as `stop_of`)."""
    if t["kind"] == "r_multiple":
        px = r_target(long, worst, stop, t["r"], step)
    else:
        px = _level(r, t, f)
        if isinstance(px, str):
            return px
    #: A TARGET AT OR UNDER ZERO IS NO TARGET (Vincent, 2026-11-20: `io:SNDK` repriced ≈ $810 → ≈ $89 in a day, a
    #: short's 2 R Target drawn at −$1,260.9): refused with its reason, as a stop at or under zero (`stop_of`)
    if px <= 0:
        return f"the Target ({px:f}) is at or under zero"
    if t["kind"] == "r_multiple":
        return {"price": str(px), "kind": f"{D(t['r']).normalize():f} R"}
    return {"price": str(px), "kind": f"{t['period']} {lv.NAMES[t['level']]}"}


def statuses(doc: dict, comp: dict, worst, stop, at: str = "the worst allowed entry price") -> dict:
    """§1bis.5: the exploration status, and the execution status with every reason — measured from `worst`, the price
    `at` names (a limit's, in the Builder preview)."""
    reasons = []                                        # a short is executed since #861 (lot 5): no reason
    distance = abs(D(str(worst)) - D(str(stop))) / D(str(worst))
    top, _how = limits.EXECUTION["stop_max"]
    if distance > top:
        reasons.append(f"stop {(distance * 100).quantize(D('0.1'))} % from {at} — "
                       f"the trader's limit is {(top * 100).normalize():f} %")
    #: an exploration of a version before; a version on its units' closes is written to be executed (timeframe mandate)
    from .document import last_closed
    if doc["result"]["kind"] == "plan:composed" and not last_closed(doc):
        reasons.append("this composition is not the one in service")
    return {"exploration": EXPLORATION, "executable": not reasons, "reasons": reasons}


def r_target(long: bool, base, stop, r, step) -> D:
    """A TARGET IN R: `r` times the distance from `base` to the stop, beyond `base`, on the price grid `step` — the
    composer's one arithmetic, at the worst allowed entry price (at once) or at a limit's price (`at_limit`)."""
    base, stop, r = D(str(base)), D(str(stop)), D(str(r))
    return (base + r * (base - stop) if long else base - r * (stop - base)).quantize(step)


#: A TARGET WRITTEN AS A MULTIPLE OF THE RISK (« 2 R »); any other kind is a level, fixed
R_KIND = re.compile(r"(\d+(?:\.\d+)?) R")


def at_limit(direction: str, limit, stop, target: dict, sz: int) -> dict:
    """A LIMIT'S TARGET, IN R FROM ITS LIMIT (Vincent, 2026-10-30, option b): « 2 R bruts au prix limite » — no fees, no
    funding. A limit never fills worse than its price: A's, placed at Confirm (at B, N % from the close), and C's, placed
    at its trigger (on the level, the automatic key level's included), measure their Target from the limit as the order
    sends it — representable, rounded as the sheet rounds it —, never from the worst allowed entry price an entry at
    once is bounded by. The engine, the Builder preview and so the cards, the pages, the chart and the trader read this
    one Target. A Target at a level, or a limit not beyond its stop (the size rule refuses it), is left as it is."""
    from openinterests.research.machine.l4.intention import BUY, SELL, representable_price
    m = R_KIND.fullmatch(str(target.get("kind", "")))
    long = direction != "short"
    px = representable_price(float(D(str(limit))), side=BUY if long else SELL, sz_decimals=sz, ecart=D(0))
    if m is None or px is None:
        return target
    px, stop = D(str(px)), D(str(stop))
    if (px <= stop) if long else (px >= stop):
        return target
    return dict(target, price=str(r_target(long, px, stop, m.group(1), plans.price_step(px, sz))))


def _short_structure_plan(doc: dict, comp: dict, r: ev.Reading, *, sz: int, capital_usd, daily_full: list) -> "dict | str":
    """THE SHORT A′–B′–C′ WITH ITS OWN COMPANIONS (Vincent, 2026-10-12): stop one step above
    C′, the key-level Target under B′, the minimum sell price leaving the R at the limit
    (`short_abc.plan`) — from the 4h close, as the study defines it."""
    st = ev.short_structure(r)
    if isinstance(st, str):
        return f"no confirmed structure: {st}"
    risk = doc["risk"]
    got = short_abc.plan(st, daily_full, decision_ms=r.at_ms, sz=sz, stop_max=risk["stop_max"],
                         r_at_limit=risk.get("r_at_limit") or "2")
    if isinstance(got, str):
        return got
    stop, worst, tp = got["stop"], got["min_sell"], D(got["target"]["price"])
    distance = stop - worst
    size = template.size_at(capital_usd, D(risk["risk_per_plan"]), distance, sz)
    if size <= 0:
        return "size below the asset's minimum step"
    close_ms = r.signal_candle_ms + ev.H4
    return {"direction": "short", "reference_price": str(got["close"]), "worst_entry": str(worst),
            "reference_how": "the close of the signal candle", "initial_stop": str(stop),
            "target": got["target"], "zone_bottom": str(got["zone_bottom"]),
            "valid_until_ms": close_ms + int(comp["validity"]["hours"]) * 3_600_000, "size_ref": str(size),
            "loss": str(size * distance), "rr": str(((worst - tp) / distance).quantize(D("0.1"))),
            "status": statuses(doc, comp, worst, stop), "entry_tf": "4h", "signal_close_ms": close_ms,
            "structure": {k: st[k] for k in ("side", "origin", "origin_at", "entry", "entry_at", "low", "low_at",
                                             "confirmed_at")}}


def plan(doc: dict, r: ev.Reading, *, sz: int, capital_usd, daily_full: list, armed: "dict | None" = None,
         waiting_level=None) -> "dict | str":
    """The composed plan's numbers, or the reason the arithmetic cannot build one. A strategy whose
    sweep of a key level passes carries its REJECTION candle (`sweep`): the signal's identity, and
    the wick a signal-candle stop stays one step beyond (Vincent, 2026-10-12). A version on its units'
    closes builds its plan at its entry (`armed`, `arming.state`, read here when not given)."""
    anchor = ev.sweep_anchor(doc, r)
    got = _plan(doc, r, sz=sz, capital_usd=capital_usd, daily_full=daily_full, anchor=anchor, armed=armed,
                waiting_level=waiting_level)
    if isinstance(got, dict) and anchor is not None:
        got = dict(got, sweep=anchor)
    return got


def _plan(doc: dict, r: ev.Reading, *, sz: int, capital_usd, daily_full: list, anchor: "dict | None",
          armed: "dict | None" = None, waiting_level=None) -> "dict | str":
    comp = cp.read(doc)
    if comp is None:
        return "no plan: this result builds none"
    from . import configuration
    f = ev.facts(doc, r)
    long = comp["direction"] == "long"
    e, s, t, v = comp["entry"], comp["stop"], comp["target"], comp["validity"]
    v2 = configuration.is_v2(comp)
    if v2:
        #: CONFIGURATION → ENTRY (timeframe mandate §1): the reference is the entry candle's close; the stop reads the
        #: configuration — C, its signal candle, its unit's last N candles; the validity counts from the entry's close
        from dataclasses import replace
        from . import arming
        armed = armed or arming.state(doc, r)
        if waiting_level is not None:
            #: A CONFIGURATION THAT WAITS (Mainnet readiness plan, M3, lot P3): the reference is the trigger's level
            #: read now — B's cap its share above; the stop and the Target as at the entry; valid until the wait ends
            if armed["state"] != arming.WAITING or armed.get("configuration") is None:
                return "no plan: nothing waits for its trigger"
        elif armed["state"] != arming.ENTRY:
            return "no plan: " + "; ".join(armed["reasons"] or [armed["state"]])
        conf = armed["configuration"]
        tf = conf["timeframe"] if e["kind"] == "confirmation" else e["timeframe"]
        if waiting_level is not None:
            ref, close_ms, how = D(str(waiting_level)), r.closed_at_ms, "the trigger's level"
        else:
            at_entry = replace(r, closed_at_ms=armed["entry_ms"])
            got = _signal(at_entry, tf, ev._Facts(at_entry, True))
            if isinstance(got, str):
                return got
            ref = D(str(got[0]["c"]))
            close_ms, how = armed["entry_ms"], "the close of the entry candle"
        raw = ref * (1 + D(e["max_over"])) if long else ref * (1 - D(e["max_over"]))
        candle, cs, facts = conf.get("candle"), arming.r_candles(r, conf), {"structure": conf.get("structure")}
    elif not long and e["kind"] == "structure" and s["kind"] == "c" and t["kind"] == "key_level":
        return _short_structure_plan(doc, comp, r, sz=sz, capital_usd=capital_usd, daily_full=daily_full)
    if e["kind"] == "structure" and s["kind"] == "c" and t["kind"] == "key_level":
        #: MOMENTUM LONG'S OWN COMPOSITION: the template in service's arithmetic, unchanged
        facts = pivot4h.structure_facts([k for k in r.four_hours if k["t"] <= r.signal_candle_ms])
        out = template.plan(doc, {"facts": facts, "mark": r.ctx["mark"]}, sz=sz, capital_usd=capital_usd,
                            daily=daily_full, decision_ms=r.at_ms)
        if isinstance(out, str):
            return out
        stop, worst = D(out["initial_stop"]), D(out["buy_limit"])
        return dict(out, direction="long", worst_entry=out["buy_limit"], reference_how="the mark at detection", valid_until_ms=r.signal_candle_ms + ev.H4
                    + int(doc["risk"]["validity_hours"]) * 3_600_000, loss=str(D(out["size_ref"]) * (worst - stop)),
                    rr=str(((D(out["target"]["price"]) - worst) / (worst - stop)).quantize(D("0.1"))),
                    status=statuses(doc, comp, worst, stop),
                    entry_tf="4h", signal_close_ms=r.signal_candle_ms + ev.H4, structure=facts["structure"])
    # -- the reference price and the worst allowed entry price ------------------------------
    if v2:
        pass
    elif e["kind"] == "signal_candle":
        got = _signal(r, e["timeframe"], f)
        if isinstance(got, str):
            return got
        candle, cs = got
        ref = D(str(candle["c"]))
        tf = e["timeframe"]
        raw = ref * (1 + D(e["max_over"])) if long else ref * (1 - D(e["max_over"]))
    else:                                                   # the structure entry, other companions
        if long:
            facts = pivot4h.structure_facts([k for k in r.four_hours if k["t"] <= r.signal_candle_ms])
        else:                                               # the short's A′–B′–C′, in the long's slots
            got = ev.short_structure(r)
            facts = {"structure": got if isinstance(got, dict) else None}
        if facts["structure"] is None:
            return "no confirmed structure"
        candle, cs, tf = None, [k for k in r.four_hours if k["t"] <= r.signal_candle_ms], "4h"
        ref = D(str(r.ctx["mark"]))
        raw = ref
    if not v2:
        close_ms = (candle["t"] + STEP_MS[tf]) if candle is not None else r.signal_candle_ms + ev.H4
        how = "the close of the signal candle" if candle is not None else "the mark at detection"
    step = plans.price_step(ref, sz)
    worst = (raw.quantize(step, rounding=ROUND_DOWN) if long else raw.quantize(step, rounding=ROUND_UP))
    # -- the stop ------------------------------------------------------------------------------
    if s["kind"] == "c":                                    # C, or the short's C′: one step beyond it
        low = D(str(facts["structure"]["low"]))
        stop = low - plans.price_step(low, sz) if long else low + plans.price_step(low, sz)
    else:
        stop = stop_of(s, long, candle=candle, cs=cs, ref=ref, step=step, r=r, f=f, anchor=anchor, bound=worst)
        if isinstance(stop, str):
            return stop
    #: ON ITS OWN PRICE GRID for a version on its units' closes: one step under C at 9.0 stays 8.9999 when the
    #: reference, 11.3, has a coarser grid — a version before keeps its rounding (timeframe mandate §6)
    #: NO STOP AT OR UNDER ZERO, whatever its kind (security review): refused before the price grid, and after it
    if stop <= 0:
        return f"the stop {stop:f} is at or under zero"
    stop = stop.quantize(plans.price_step(stop, sz) if v2 else step)
    if stop <= 0:
        return f"the stop {stop:f} rounds to zero on this market's price grid"
    if (long and stop >= worst) or (not long and stop <= worst):
        return f"the stop {stop.normalize():f} is not {'under' if long else 'above'} the worst allowed entry price {worst.normalize():f}"
    risk_distance = abs(worst - stop)
    # -- the Target ----------------------------------------------------------------------------
    if t["kind"] in ("r_multiple", "level"):
        target = target_of(t, long, worst=worst, stop=stop, step=step, r=r, f=f)
        if isinstance(target, str):
            return target
    else:
        if not daily_full:
            return f"{targets.NO_LEVEL}: the Daily history could not be read"
        if not long:
            return "no plan: the key-level rule in service selects a level above the entry, for a long — choose a multiple of the risk or a level"
        got = targets.select(daily_full, decision_ms=r.at_ms, entry=ref, zone_top=worst, stop=stop,
                             structure=None, above_b=None)
        if isinstance(got, str):
            return got
        target = {"price": got["price"], "kind": got["kind"]}
    tp = D(target["price"])
    if (long and tp <= worst) or (not long and tp >= worst):
        return f"the Target {tp.normalize():f} is not beyond the worst allowed entry price {worst.normalize():f}"
    # -- the validity, the size at the worst allowed entry price -------------------------------
    until = close_ms + (int(v["hours"]) * 3_600_000 if v["kind"] == "hours" else int(v["n"]) * STEP_MS[tf])
    if waiting_level is not None and "wait" in e:           # B and C wait until the wait ends
        until = conf["confirmed_ms"] + int(e["wait"]) * configuration.STEP[conf["timeframe"]]
    size = template.size_at(capital_usd, D(doc["risk"]["risk_per_plan"]), risk_distance, sz)
    if size <= 0:
        return "size below the asset's minimum step"
    return {"direction": comp["direction"], "reference_price": str(ref), "worst_entry": str(worst),
            "reference_how": how,
            "initial_stop": str(stop), "target": target, "valid_until_ms": until, "size_ref": str(size),
            "loss": str(size * risk_distance), "rr": str((abs(tp - worst) / risk_distance).quantize(D("0.1"))),
            "status": statuses(doc, comp, worst, stop),
            #: where the chart reads (usability §2.2): the entry's timeframe, its close, the structure
            "entry_tf": tf, "signal_close_ms": close_ms,
            "structure": facts["structure"] if v2 or e["kind"] == "structure" else None,
            **({"configuration": {k: conf[k] for k in ("kind", "timeframe", "confirmed_ms")}} if v2 else {})}
