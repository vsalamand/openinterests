"""THE SIGNAL, THE ALERTS AND THE SPOT VALUES OF A RECOMMENDATION'S TRADE PAGE (Vincent, 2026-10-13, reviews 17-designer-review
v3, the main view validated):

- the SIGNAL: the strategy version's trigger criterion — a divergence, a sweep, a structure, a breakout, a level —
  in the engine's words (« Bearish divergence », « Swing high swept », « Pullback in an uptrend »), its value as
  the record holds it, its timeframe and the signal candle's close (the record's `close`), and the chart's opening
  timeframe;
- the ALERTS, only when there is one: a criterion the capture judges failing now (the 24h volume floor, the
  funding, the open interest against 72 h or 24 h before), judged by the evaluator's own judges and said
  « ✗ name · now · rule »; and the kept 4h candles older than the last close, « Stale · name · as-of ».

- the SPOT values of the overview, read live (`spot.live`).

Outside the order path (the pages receive what this computes, `pages.render_live(top=…)`): read only, nothing
here judges a recommendation again or changes one."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from decimal import Decimal

from openinterests.research.momentum_breakout import chart, ui

D = Decimal
H4 = 4 * 3_600_000
#: the trigger criteria, the first found in a version's order of preference
TRIGGERS = ("divergence", "level.condition", "4h.structure_abc", "m.structure_abc", "m.structure_abc_short",
            "daily.close_above_20d_high", "m.breakout_high", "m.breakdown_low", "level.key")
#: a timeframe's words → the chart's button
CHART_TF = {"1h": "1h", "4h": "4h", "Daily": "1d", "Weekly": "1w"}
_CANDLE = {"4H": "4h", "1H": "1h", "1D": "Daily"}


def paris_day(ms_: int) -> str:
    return datetime.fromtimestamp(ms_ / 1000, timezone.utc).astimezone(ui.PARIS).strftime("%-d %b %H:%M")


def _close_ms(f) -> "int | None":
    got = (f.get("rec_signal") or {}).get("close_ms")
    return None if got is None else int(got)


def _criterion(doc: "dict | None", verdicts: list) -> tuple:
    """(the trigger criterion or None, its verdict or None)."""
    by = {v.get("element"): v for v in verdicts}
    crits = [c for c in ((doc or {}).get("selection") or {}).get("criteria", []) if c.get("enabled") is not False]
    for e in TRIGGERS:
        c = next((c for c in crits if c.get("element") == e), None)
        if c is not None:
            if e == "level.condition" and c.get("comparison") not in ("swept_above", "swept_below"):
                continue
            return c, by.get(e)
    for e in TRIGGERS:                                  # no version read: the record's own verdict
        if e in by:
            return None, by[e]
    return None, (verdicts[0] if verdicts else None)


def of(f: dict, doc: "dict | None") -> "dict | None":
    """`{words, values, timeframe, chart_tf, when, element}` of a recommendation's plan, or None (no verdict)."""
    from openinterests.research.recommendations import readable
    from openinterests.research.strategies import levels as lv
    verdicts = (f.get("rec_signal") or {}).get("verdicts") or []
    c, v = _criterion(doc, verdicts)
    if v is None:
        return None
    e, value = v["element"], str(v.get("value") or "")
    words, values, tf = re.sub(r"\s*\(.*\)$", "", v.get("label") or e), readable(value), "4h"
    if e == "divergence":
        if c is not None:
            words, tf = f"{c['comparison'].capitalize()} divergence", c["params"]["timeframe"]
        values = readable(value.split(" · ", 1)[1]) if " · " in value else readable(value)
    elif e == "level.condition":
        p = (c or {}).get("params") or {}
        above = (c or {}).get("comparison", "swept_above") == "swept_above"
        words = (f"Swing {p.get('side', 'high' if above else 'low')} swept" if p.get("kind", "period") == "pivot"
                 else f"{p.get('period', '')} · {lv.NAMES.get(p.get('level'), p.get('level', ''))} swept".strip(" ·"))
        tf = _CANDLE.get(p.get("candle"), "4h")
        m = re.search(r"(high|low) (\S+) (above|under) (\S+) ", value)
        if m:
            values = f"{m.group(2)} {'>' if m.group(3) == 'above' else '<'} {m.group(4)}"
    elif e.startswith("daily."):
        tf = "Daily"
    elif e == "level.key" and c is not None:
        tf = c["params"].get("timeframe", "4h")
    close = _close_ms(f)
    return {"element": e, "words": words, "values": values, "timeframe": tf, "chart_tf": CHART_TF.get(tf, "4h"),
            "when": paris_day(close) if close else ""}


def _now_reading(f, capture, oi_72h, oi_24h):
    from openinterests.research.strategies import evaluate as ev
    values = ((capture or {}).get("ctx") or {}).get(f["instrument"])
    if not values:
        return None
    t = capture["t_ms"]
    return ev.Reading(coin=f["instrument"], signal_candle_ms=t // H4 * H4 - H4, at_ms=t,
                      ctx={"oi_now": values[0], "mark": values[1], "funding": values[3], "day_notional": values[4]},
                      oi_d3=None if (oi_72h or {}).get(f["instrument"]) is None else (oi_72h[f["instrument"]], t),
                      oi_d1=None if (oi_24h or {}).get(f["instrument"]) is None else (oi_24h[f["instrument"]], t))


def alerts(f, doc, *, capture, oi_72h=None, oi_24h=None, candles_close_ms=None, now_ms: int) -> list:
    """`[(kind, text)]`: « fail » for a criterion the capture judges failing now, « stale » for kept candles older
    than the last 4h close — [] when everything passes and is fresh, or cannot be judged (never a guess)."""
    from openinterests.research.strategies import evaluate as ev
    from openinterests.research.strategies import words as w
    out = []
    r = _now_reading(f, capture, oi_72h, oi_24h)
    if r is not None and doc:
        floor = D(str(doc["selection"]["universe"]["notional_24h_floor"]))
        if D(str(r.ctx["day_notional"])) <= floor:
            out.append(("fail", f"✗ 24h volume · {ui.volume_text(r.ctx['day_notional']).replace(' Vol', '')} · "
                                f"over {w._money(floor)}"))
        for c in doc["selection"]["criteria"]:
            if c.get("enabled") is False or c.get("element") not in ("ctx.funding", "ctx.oi_vs_72h", "ctx.oi_vs_24h"):
                continue
            state, _value, _at, _why = ev._context(r, c)
            if state != ev.FAIL:
                continue
            label = (w.LABELS.get(c["element"]) or (c["element"],))[0]
            if c["element"] == "ctx.funding":
                now = f"{D(str(r.ctx['funding'])) * 100:.4f} %/h"
            else:
                before = (r.oi_d3 if c["element"] == "ctx.oi_vs_72h" else r.oi_d1)[0]
                now = ui.signed_pct((D(str(r.ctx["oi_now"])) / D(str(before)) - 1) * 100)
            out.append(("fail", f"✗ {label} · {now} · {w.rule(c).split(' (')[0]}"))
    last_close = now_ms // H4 * H4
    if candles_close_ms is not None and candles_close_ms < last_close:
        v = (of(f, doc) or {})
        label = next((x.get("label") for x in (f.get("rec_signal") or {}).get("verdicts") or ()
                      if x.get("element") == v.get("element")), None) or v.get("words") or "Candles"
        out.append(("stale", f"Stale · {re.sub(r'[ ]*[(].*[)]$', '', label)} · {paris_day(candles_close_ms)}"))
    return out


def tops(root, fiches, *, now_ms: int, capture, positions=(), get=None) -> dict:
    """`{plan_id: {"sig", "alerts", "spot"}}` of each recommendation's plan among `fiches` — its version read from
    the store, the open interests 72 h and 24 h before from the captures, its kept candles' close, the spot values
    of the markets with a recommendation or a position (`spot.live.read`)."""
    from openinterests.research.momentum_breakout import capture as cap
    from openinterests.research.spot import live
    from . import store
    recs = [f for f in fiches if f.get("rec_signal") is not None]
    coins = [f["instrument"] for f in recs] + sorted(positions)
    try:
        spot = live.read(root, coins, now_ms=now_ms, **({"get": get} if get else {}))
    except Exception:                                   # noqa: BLE001 — unknown, never the page unrendered
        spot = {}
    oi_72h, oi_24h = (cap.open_interests_at(root, now_ms - cap.D_MINUS_3_MS),
                      cap.open_interests_at(root, now_ms - cap.D_MINUS_1_MS))
    out = {}
    for f in recs:
        s = f.get("strategy") or {}
        try:
            doc = store.load(root, s.get("id"), s.get("version"))
        except Exception:                               # noqa: BLE001 — the record's own words then
            doc = None
        out[f["plan_id"]] = {"sig": of(f, doc), "spot": spot.get(f["instrument"]),
                             "alerts": alerts(f, doc, capture=capture, oi_72h=oi_72h, oi_24h=oi_24h,
                                              candles_close_ms=chart.kept_close(root, f["instrument"]), now_ms=now_ms)}
    return out
