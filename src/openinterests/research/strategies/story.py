"""A DIVERGENCE TOLD (mandate §7; mock-up screens 11 and 12): for one instrument, its latest
divergence of the criterion's side — the price pivots, RSI and the Binance USDⓈ-M CVD at
them, each diverging or not — then the alert it raised (live, extended, expired) and the
message the alert would carry. The message is shown, never sent: no runtime honours an
alert in this delivery. Times are Paris'; the CVD's levels are cumulated over the stated
window, which changes no verdict (the verdict reads the net delta between the pivots).
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from openinterests.market import binance
from . import divergence as dv
from . import evaluate as ev
from . import words

D = Decimal
WINDOW_DAYS = 30
LIFE = 12                                               # candles, as `divergence.alerts`
STATE = {dv.PASS: "diverges", dv.FAIL: "does not diverge"}


def paris(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, timezone.utc).astimezone(ZoneInfo("Europe/Paris")).strftime("%-d %b %H:%M")


def _signed(x: Decimal) -> str:
    s = words._short(abs(x))
    return f"{'−' if x < 0 else '+' if x > 0 else ''}{s}"


def tell(r: ev.Reading, c: dict, now_ms: int) -> "dict | None":
    """{"state": Alert | Expired | No alert, "why", "rows": [[label, figure, how]], "message"}."""
    got = ev.divergence_events(r, c)
    if isinstance(got, str):
        return None
    cs, events, alerts = got
    p, side = c["params"], c["comparison"]
    if not events:
        return {"state": "No alert", "why": f"no {side} divergence on the candles read", "rows": [], "message": None}
    #: THE DIVERGENCE TOLD: the live alert's latest, as the evaluator reads it; else the latest one
    live = next((a for a in alerts if a["ended_ms"] is None), None)
    e = events[-1] if live is None else next(x for x in events if x["state"] == dv.PASS
                                             and x["confirmed_ms"] == (live["extended"] or [live["fired_ms"]])[-1])
    bear, step = side == "bearish", ev.DIVERGENCE_TF[p["timeframe"]][0]
    (ta, pa), (tb, pb) = e["first"], e["second"]
    #: THE PIVOTS' DATES: a Weekly pivot is its week (Monday), any other its candle's time
    span = (f"week of {paris(ta).rsplit(' ', 1)[0]} → week of {paris(tb).rsplit(' ', 1)[0]}"
            if p["timeframe"] == "Weekly" else f"{paris(ta)} → {paris(tb)} Paris")
    rows = [[f"Price pivot {'highs' if bear else 'lows'}", f"{pa} → {pb}",
             f"{span} · {'higher high' if bear else 'lower low'} · confirmed {paris(e['confirmed_ms'])}"]]
    if p["indicator"] != "cvd":
        ra, rb, state = e["rsi"]
        rows.append(["RSI 14 at the pivots", "unknown" if ra is None or rb is None else f"{ev._q(ra)} → {ev._q(rb)}",
                     f"{'lower high' if bear else 'higher low'}: {STATE[state]}" if state in STATE else "undecidable"])
    if p["indicator"] != "rsi":
        net, state, why = e["cvd"]
        spot = p.get("cvd") == "spot"
        name = ev.source_name(r.coin, spot)
        src = (r.spot if spot else r.deltas or {}) or {}
        src = src.get(ev.DIVERGENCE_TF[p["timeframe"]][1])
        if state == dv.UNDECIDABLE:
            missing = f"kline missing for the candle of {paris(why)} Paris" if isinstance(why, int) else why
            rows.append(["CVD at the pivots", "unknown", f"{name} · {missing} · undecidable"])
        else:
            since = now_ms - WINDOW_DAYS * ev.DAY
            level = lambda t: sum((v for k, v in src.items() if since <= k <= t), D(0))      # noqa: E731
            shown = f"{_signed(level(ta))} → {_signed(level(tb))}" if ta >= since else "before the window"
            rows.append(["CVD at the pivots", shown, f"{name} · net {_signed(net)} between the pivots · "
                         f"{'lower high' if bear else 'higher low'}: {STATE[state]} · cumulated over {WINDOW_DAYS} days"])
    alert = next((a for a in alerts if e["confirmed_ms"] in (a["fired_ms"], *a["extended"])), None)
    if alert is None:
        why = ({"rsi": "RSI cannot be judged", "cvd": "the CVD cannot be judged", "both": "RSI and the CVD cannot both be judged",
                "either": "neither RSI nor the CVD can be judged"} if e["state"] == dv.UNDECIDABLE else
               {"rsi": "RSI does not diverge", "cvd": "the CVD does not diverge", "both": "RSI and the CVD do not both diverge",
                "either": "neither RSI nor the CVD diverges"})[p["indicator"]]
        return {"state": "No alert", "why": why, "rows": rows, "message": None}
    until = (alert["extended"] or [alert["fired_ms"]])[-1] + LIFE * step
    cmp = "above" if bear else "below"
    life = f"a {p['timeframe']} close {cmp} {alert['level']} or {paris(until)} Paris"
    ext = len(alert["extended"])
    how = f"fired {paris(alert['fired_ms'])}" + (f" · extended {ext}×" if ext else "")
    if alert["ended_ms"] is None:
        rows.append(["Alert lives until", life, how])
        said = [f"Price {pa} → {pb} ({paris(ta)} → {paris(tb)})"]
        if p["indicator"] != "cvd":
            said.append(f"RSI {ev._q(e['rsi'][0])} → {ev._q(e['rsi'][1])}")
        if p["indicator"] != "rsi":
            said.append(f"CVD {'lower' if bear else 'higher'} ({binance.SPOT_NAME if p.get('cvd') == 'spot' else binance.NAME})")
        message = (f"{r.coin} · {side} divergence {p['timeframe']}\n" + ", ".join(said) + f". Confirmed at the "
                   f"{paris(e['confirmed_ms'])[-5:]} close. Valid until a {p['timeframe']} close {cmp} {alert['level']}, "
                   f"at the latest {paris(until)}. Not a plan.")
        return {"state": "Alert", "why": how, "rows": rows, "message": message}
    rows.append(["Alert ended", paris(alert["ended_ms"]), f"{how} · {alert['end']}"])
    return {"state": "Expired", "why": "one alert" + (f", extended {ext}×" if ext else "") + f", ended {'after' if alert['end'].endswith('candles') else 'by'} {alert['end']}",
            "rows": rows, "message": None}
