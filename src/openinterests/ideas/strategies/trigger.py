"""THE TRIGGER, RECORDED (swing product mandate, lot 1; the trade page Vincent validated on 2026-10-13,
reviews 17-designer-review v3): what the chart draws on a recommendation — the signal candle's timeframe and
close; a sweep's level, the instant it comes from and the rejection candle; a divergence's two dated pivots and
their RSI; a structure's dated A·B·C. Written beside the verdicts at issue, from the same reading: nothing here
judges, so no verdict changes. Pure."""
from __future__ import annotations

from decimal import Decimal

from . import evaluate as ev

D = Decimal
#: The candle names of a sweep, in the words of a timeframe
_TF = {"4H": "4h", "1H": "1h", "1D": "Daily"}


def _q(x) -> str:
    return f"{D(x).quantize(D('0.1')):f}"


def _divergence(doc: dict, r) -> "dict | None":
    """The live divergence a passing criterion reads (`evaluate._divergence`'s): its two pivots, or None."""
    for c in doc["selection"]["criteria"]:
        if c.get("enabled") is False or c.get("element") != "divergence" or r is None:
            continue
        got = ev.divergence_events(r, c)
        if isinstance(got, str) or not got[0]:
            continue
        _cs, events, alerts = got
        live = [e for e in events if e["state"] == ev.PASS]
        if not live or not any(a["ended_ms"] is None for a in alerts):
            continue
        last = max(live, key=lambda e: e["confirmed_ms"])
        ra, rb = last["rsi"][:2]
        return {"pivots_timeframe": c["params"]["timeframe"],
                "pivots": [{"t_ms": int(last["first"][0]), "price": str(last["first"][1]),
                            "rsi": None if ra is None else _q(ra)},
                           {"t_ms": int(last["second"][0]), "price": str(last["second"][1]),
                            "rsi": None if rb is None else _q(rb)}]}
    return None


def drawing(doc: dict, r, plan: dict) -> dict:
    """`{timeframe, signal_close_ms}` and, when the plan has them, `level`, `pivots`, `abc`."""
    out = {"timeframe": plan.get("entry_tf") or "4h", "signal_close_ms": int(plan["signal_close_ms"])}
    s = plan.get("sweep")
    if s:
        out["level"] = {"price": str(s["level"]), "from_ms": s.get("level_at"), "candle_ms": int(s["t"]),
                        "timeframe": _TF.get(s.get("candle"), "4h")}
    st = plan.get("structure")
    if st:
        out["abc"] = [{"name": n, "price": f"{D(str(st[p])).normalize():f}", "t_ms": int(st[a])}
                      for n, p, a in (("A", "origin", "origin_at"), ("B", "entry", "entry_at"), ("C", "low", "low_at"))]
    #: A CONFIGURATION'S UNIT (timeframe mandate §2): its letters on its unit, its B and C named on a shorter one
    if plan.get("configuration"):
        from . import plan_chart
        out["abc_timeframe"] = plan["configuration"]["timeframe"]
        out["named"] = plan_chart.named(plan)
    div = _divergence(doc, r)
    if div:
        out.update(div)
    return out

