"""THE SIGNAL, THE ALERTS AND THE SPOT VALUES OF A RECOMMENDATION'S TRADE PAGE (Vincent, 2026-10-13, reviews 17-designer-review
v3, the main view validated):

- the SIGNAL: the strategy version's trigger criterion — a divergence, a sweep, a structure, a breakout, a level —
  in the engine's words (« Bearish divergence », « Swing high swept », « Pullback in an uptrend »), its value as
  the record holds it, its timeframe and the signal candle's close (the record's `close`), and the chart's opening
  timeframe;
- the ALERTS, only when there is one: a criterion the capture judges failing now (the 24h volume floor, the
  funding, the open interest against 72 h or 24 h before), judged by the evaluator's own judges and said
  « ✗ name · now · rule »; and the kept 4h candles older than the last close, « Stale · name · as-of ».

- the SPOT values of the overview, from the cache the refresh after each render keeps (`spot.live`).

Outside the order path (the pages receive what this computes, `pages.render_live(top=…)`): read only, nothing
here judges a recommendation again or changes one."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from decimal import Decimal

from openinterests.research.momentum_breakout import ui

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
    crits = [(i, c) for i, c in enumerate(((doc or {}).get("selection") or {}).get("criteria", []))
             if c.get("enabled") is not False]
    mine = by_criterion(doc, verdicts) if crits else {}
    for e in TRIGGERS:
        i, c = next(((i, c) for i, c in crits if c.get("element") == e), (None, None))
        if c is not None:
            if e == "level.condition" and c.get("comparison") not in ("swept_above", "swept_below"):
                continue
            return c, mine.get(i)
    for e in TRIGGERS:                                  # no version read: the record's own verdict
        if e in by:
            return None, by[e]
    return None, (verdicts[0] if verdicts else None)


def _of_v2(f: dict, doc: dict, cfg: dict) -> dict:
    """WHY, FOR A VERSION ON ITS UNITS' CLOSES (timeframe mandate §2): its two moments, each with its unit and the
    Builder's names — « Setup · Daily » Pullback A-B-C · confirmed 29 Sep 02:00, then « Entry · 1H » Breakout ·
    6-candle high · 6 Oct 00:00 (or « At confirmation »). The chart opens on the entry's unit."""
    from . import configuration as cf, roles, words
    seen = cf.read(doc)
    crit = [c for c in doc["selection"]["criteria"] if c.get("enabled") is not False]
    setup = " + ".join(words.rule_name(c) for c in crit if c.get("role") == roles.SETUP) or "Pullback A-B-C"
    e = seen["entry"]
    trig = (f.get("rec_signal") or {}).get("trigger") or {}
    close = int(trig["signal_close_ms"]) if trig.get("signal_close_ms") else _close_ms(f)
    #: A PREPARED ENTRY'S TRIGGER IS ITS OWN CLOSE (M3), never the close its wait was written at
    if (f.get("wait") or {}).get("triggered_ms"):
        close = int(f["wait"]["triggered_ms"])
    entry = (" + ".join(words.rule_name(c) for c in crit if c.get("role") == roles.ENTRY)
             if e["kind"] == "trigger" else "At confirmation")
    tf = e["timeframe"]
    return {"element": "configuration", "words": setup, "values": "", "timeframe": tf,
            "chart_tf": CHART_TF.get(tf, "4h"), "when": paris_day(close) if close else "", "entry_ms": close,
            "events": [[f"Setup · {cf.WORDS[cfg['timeframe']]}", setup, f"confirmed {paris_day(int(cfg['confirmed_ms']))}"],
                       [f"Entry · {cf.WORDS[tf]}", entry, f"triggered {paris_day(close)}" if close else ""]]}


def of(f: dict, doc: "dict | None") -> "dict | None":
    """`{words, values, timeframe, chart_tf, when, element}` of a recommendation's plan, or None (no verdict)."""
    cfg = (f.get("rec_signal") or {}).get("configuration")
    if cfg and doc:
        return _of_v2(f, doc, cfg)
    from openinterests.research.recommendations import readable
    from openinterests.research.strategies import levels as lv
    verdicts = (f.get("rec_signal") or {}).get("verdicts") or []
    c, v = _criterion(doc, verdicts)
    if v is None:
        return None
    e, value = v["element"], str(v.get("value") or "")
    #: THE TRIGGER THE ENGINE RECORDED SAYS ITS TIMEFRAME AND ITS CANDLE'S CLOSE (grouped validation, 2026-10-15:
    #: xyz:HOOD's Daily breakdown read « 4h · 15 Oct 14:00 », the pass's close): the record's own, before the 4h
    trig = (f.get("rec_signal") or {}).get("trigger") or {}
    words, values = re.sub(r"\s*\(.*\)$", "", v.get("label") or e), readable(value)
    tf = trig.get("timeframe") if trig.get("timeframe") in CHART_TF else "4h"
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
    elif e in ("4h.structure_abc", "m.structure_abc"):
        words = "A-B-C confirmed"                            # the event, in the v6 words (Vincent, 2026-10-13)
    elif e == "m.structure_abc_short":
        words = "A′-B′-C′ confirmed"
    elif e.startswith("daily."):
        tf = "Daily"
    elif e == "level.key" and c is not None:
        tf = c["params"].get("timeframe", "4h")
    close = int(trig["signal_close_ms"]) if trig.get("signal_close_ms") else _close_ms(f)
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


#: A CONDITION IN THE CHECKLIST'S SHORT WORDS (the designer's v5, Vincent 2026-10-13): element → label
SHORT = {"universe": "Vol 24h", "daily.close_vs_ema": "Trend", "m.close_vs_ema": "Trend", "daily.rsi": "RSI D",
         "daily.adx": "ADX D", "daily.relative_strength_7d": "Strength 7d", "daily.relative_strength_24h_7d": "Strength",
         "daily.change_24h": "Δ 24h", "4h.change_24h": "Δ 24h", "daily.change_7d": "Δ 7d", "4h.change_7d": "Δ 7d",
         "ctx.oi_vs_72h": "OI vs 72h", "ctx.oi_vs_24h": "OI vs 24h", "ctx.funding": "Funding", "m.funding": "Funding",
         "m.rsi": "RSI", "m.adx": "ADX", "m.volume": "Vol", "m.relative_strength": "Strength",
         "m.ema_vs_ema": "EMA", "m.change": "Δ", "m.range_width": "Range", "m.volume_change": "Vol change", "m.oi_change": "OI change",
         "m.spot_volume_change": "Spot vol change", "m.spot_cvd": "Spot CVD",
         "level.key": "Level", "level.condition": "Level"}
_PCT = ("daily.change_24h", "daily.change_7d", "4h.change_24h", "4h.change_7d", "m.change", "m.volume_change",
        "m.spot_volume_change",
        "m.oi_change")
_FUND = ("ctx.funding", "m.funding")
_MONEY = ("universe", "m.volume")


def _pct(x, sign=True) -> str:
    return ui.signed_pct(D(str(x)) * 100) if sign else f"{(D(str(x)) * 100).quantize(D('0.1'))} %"


def _pct_rule(x) -> str:
    """A rule's bound in %: « +30 % », « −1 % », « +2.5 % » — no trailing zero."""
    v = (D(str(x)) * 100).normalize()
    return f"{'+' if v > 0 else '−' if v < 0 else ''}{abs(v):f} %"


def _money(x) -> str:
    return ui.money_short(D(str(x)))


def _value(c: dict, raw, *, short: bool) -> str:
    """A rule's value as the Checklist shows it: the trend as the distance to its EMA, the strength as both, ETH,
    BTC or none, a change in %, an amount abbreviated; « — » when none was read."""
    from openinterests.research.recommendations import readable
    e = c["element"]
    if raw is None or raw == "":
        return "none" if "relative_strength" in e else "—"
    raw = str(raw)
    try:
        if e in ("daily.close_vs_ema", "m.close_vs_ema", "ctx.oi_vs_72h", "ctx.oi_vs_24h"):
            a, b = raw.split(" vs ")
            return ui.signed_pct((D(a) / D(b.split()[0]) - 1) * 100)
        if "relative_strength" in e:
            who = [x.strip() for x in raw.replace(",", "·").split("·") if x.strip()]
            return "both" if len(who) >= 2 else (who[0] if who else "none")
        if e in _PCT:
            return _pct(raw)
        if e == "m.range_width":
            return _pct(raw, sign=False)
        if e in _FUND:
            f = D(raw) * 100
            return ("−" if f < 0 else "") + f"{abs(f):.4f} %/h"
        if e == "m.spot_cvd":                         # signed, as the trade page's « CVD 24h » (lot C)
            x = D(raw)
            return ("+" if x > 0 else "−" if x < 0 else "") + _money(abs(x)) + " · Binance spot"
        if e in _MONEY:
            return _money(raw)
        if e in ("daily.rsi", "daily.adx", "m.rsi", "m.adx"):
            return f"{D(raw).quantize(D('0.1'))}"
        if e == "m.ema_vs_ema":
            #: THE FAST EMA'S GAP TO THE SLOW ONE, ONE FIGURE (designer review, 2026-10-18): « +8.9 % », comparable
            #: between Detection and Now — never two prices to six digits
            a, b = re.fullmatch(r"EMA \d+ (\S+) vs EMA \d+ (\S+)", raw).groups()
            return ui.signed_pct((D(a) / D(b) - 1) * 100)
    except Exception:                                   # noqa: BLE001 — the value as read
        pass
    return readable(raw)


def _rule(c: dict, floor=None) -> str:
    """The rule in a few signs: « > $5M », « D close > EMA 50 », « 55–75 », « > 22 », « > BTC or ETH », « ≤ +30 % »."""
    e, cmp, v = c["element"], c.get("comparison"), c.get("values") or []
    from . import words
    if e == "universe":
        return f"> {words._money(floor)}"
    if e in ("daily.close_vs_ema", "m.close_vs_ema"):
        return f"D close {'>' if cmp == 'closes_above' else '<'} EMA {c['params'].get('n', '50')}"
    if "relative_strength" in e:
        return "> BTC or ETH" if cmp != "underperforms" else "< BTC or ETH"
    if e == "m.ema_vs_ema":                             # the rule named once: « EMA D · 21 > 50 »
        return f"{c['params']['fast']} {'>' if cmp == 'fast_above' else '<'} {c['params']['slow']}"
    if cmp in ("rising", "falling"):
        return cmp
    if e == "m.range_width":                            # a width has no sign: « < 12 % »
        fmt = lambda x: f"{(D(str(x)) * 100).normalize():f} %"      # noqa: E731
        return {"below": lambda: f"< {fmt(v[0])}", "above": lambda: f"> {fmt(v[0])}",
                "at_most": lambda: f"≤ {fmt(v[0])}", "at_least": lambda: f"≥ {fmt(v[0])}"}[cmp]()
    fmt = (lambda x: _pct_rule(x)) if e in _PCT else (lambda x: ("−" if D(x) < 0 else "") + f"{abs(D(x)) * 100:.2f} %/h") \
        if e in _FUND else (lambda x: words._money(x)) if e in _MONEY else (lambda x: f"{D(x).normalize():f}")
    try:
        return {"between": lambda: f"{fmt(v[0])}–{fmt(v[1])}", "above": lambda: f"> {fmt(v[0])}",
                "below": lambda: f"< {fmt(v[0])}", "at_most": lambda: f"≤ {fmt(v[0])}",
                "at_least": lambda: f"≥ {fmt(v[0])}"}[cmp]()
    except (KeyError, IndexError, ArithmeticError):
        return words.rule(c).split(" (")[0]


GAPPED = ("daily.relative_strength_7d", "daily.relative_strength_24h_7d")


def gap_part(g) -> "list | None":
    """`[("+12.3 pts", "pos")]`: one gap in points, coloured by its sign (zero neutral); None when not recorded."""
    if g is None:
        return None
    g = D(str(g))
    return [(f"{'+' if g > 0 else '−' if g < 0 else ''}{abs(g):.1f} pts", "pos" if g > 0 else "neg" if g < 0 else "")]


def named(c: dict) -> str:
    """A condition's short name, a Builder criterion's window said: « ADX D », « Δ 24h », « RSI 4h » (lot 6a)."""
    e, w = c["element"], (c.get("params") or {}).get("window")
    label = SHORT.get(e, e)
    if e == "m.range_width":                            # « Range 20D », « Range 12×4h »
        from .words import range_window
        return f"{label} {range_window(c)}"
    return label if not (e.startswith("m.") and w) or e == "m.close_vs_ema" else f"{label} {_TF.get(w, w)}"


_TF = {"1D": "D", "1W": "W"}


def abstain_rule(c: dict) -> str:
    """AN ABSTENTION'S OWN RULE (lot 6a): the stored criterion's exact complement, as its author set it
    (`roles.flip`) — stored « < 0.01 %/h », it reads « ≥ 0.01 %/h »."""
    from . import roles
    return _rule(roles.flip(c))


def abstains_when(c: dict) -> str:
    """« ADX D ≥ 25 », « Funding ≥ 0.01 %/h »: what makes the strategy abstain, in the Conditions' words."""
    return f"{named(c)} {abstain_rule(c)}"


def checklist(f, doc, *, capture, now_doc=None, oi_72h=None, oi_24h=None, detection_volume=None, now_ms: int,
              pass_running: bool = False) -> dict:
    """THE CHECKLIST (Vincent, 2026-10-13, the designer's v5 with his corrections): the CONDITIONS of the version
    only (`roles`), one row each — `{label, rule, detection, now, state}`, state `pass` (white), `fail` (red),
    `stale` (amber) or `unknown` — the 24h volume and the capture's rules read at the capture, the others at the
    engine's last close (`engine.recheck`), stale when that close is not the last one. Never an event: the trigger
    is the Signal's. `{"rows", "at_ms"}`."""
    from . import evaluate as ev, roles
    if not doc:
        return {"rows": [], "at_ms": (capture or {}).get("t_ms")}
    floor = D(str(doc["selection"]["universe"]["notional_24h_floor"]))
    #: THE 24H VOLUME FLOOR IS THE UNIVERSE'S RULE, not a criterion of the strategy (Vincent, 2026-10-14): no row; the
    #: floor stays in the Builder and in the refusals, the detection unchanged. A VERSION WITH ROLES (lot 6a): its rows
    #: in two groups, the context then what makes it abstain, each abstention said as such; without roles, as before
    grouped = any("role" in c for c in doc["selection"]["criteria"])
    #: AN IDENTIFIABLE LEVEL'S CLOSE AT THE ENTRY IS THE TRIGGER (M3, revision 4): Entry and Why say it, never here
    from .armed import level_name
    crits = [(i, c) for i, c in enumerate(doc["selection"]["criteria"])
             if c.get("enabled") is not False and roles.role(c) == roles.CONDITION
             and not (c.get("role") == "entry" and level_name(c, False) is not None)]
    #: EACH CRITERION ITS OWN VALUES (2026-10-15): read by its place in the version, never by its type
    then_of = by_criterion(doc, (f.get("rec_signal") or {}).get("verdicts"))
    r = _now_reading(f, capture, oi_72h, oi_24h)
    last = now_ms // H4 * H4
    nd = now_doc or {}
    #: DURING A NORMAL ENGINE PASS (`engine.pass_running`), the previous close's reading is the latest there is
    fresh = nd.get("close_ms") == last or (pass_running and nd.get("close_ms") == last - H4)
    later = by_criterion(doc, (nd.get("recs") or {}).get(f["plan_id"]))
    rows = []
    for i, c in crits:
        e = c["element"]
        if e == "universe" or e.startswith("ctx."):
            if r is None:
                now, state = "—", "unknown"
            elif e == "universe":
                ntl = D(str(r.ctx["day_notional"]))
                now, state = _money(ntl), ("pass" if ntl > floor else "fail")
            else:
                st, val, _at, _why = ev._context(r, c)
                now = _value(c, val, short=True) if val is not None else "—"
                state = {ev.PASS: "pass", ev.FAIL: "fail"}.get(st, "unknown")
        else:
            v = later.get(i)
            if v is None:
                now, state = "—", "stale" if nd else "unknown"
            else:
                now = _value(c, v.get("value"), short=True)
                state = ("stale" if not fresh else {ev.PASS: "pass", ev.FAIL: "fail"}.get(v.get("state"), "unknown"))
        detection = _value(c, detection_volume if e == "universe" else (then_of.get(i) or {}).get("value"), short=True)
        #: THE STRENGTH, ONE ROW PER COMPARATOR (Vincent, 2026-10-14): « vs BTC », « vs ETH », each its gap in points
        #: as the engine recorded it; none against the asset itself; the criterion's state on both
        then, now_gaps = (then_of.get(i) or {}).get("gaps") or {}, (later.get(i) or {}).get("gaps") or {}
        if e in GAPPED and (then or now_gaps):
            for n in (x for x in ("BTC", "ETH") if x != f["instrument"] and (x in then or x in now_gaps)):
                rows.append(_in_group({"label": SHORT.get(e) or e, "rule": f"vs {n}", "state": state,
                                       "detection": gap_part(then.get(n)) or "—", "now": gap_part(now_gaps.get(n)) or "—"},
                                      c, grouped, rule=False))
            continue
        rows.append(_in_group({"label": SHORT.get(e) or (e,)[0], "rule": _rule(c, floor), "state": state,
                               "detection": detection, "now": now}, c, grouped))
    out = {"rows": rows, "at_ms": (capture or {}).get("t_ms"), "stale_close_ms": None if fresh else nd.get("close_ms")}
    if grouped:
        out.update(rows=sorted(rows, key=lambda x: x["role"] == roles.ABSTAIN), grouped=True)
    return out


def by_criterion(doc: dict, verdicts) -> dict:
    """`{place in the version's criteria: verdict}` — ONE RULE FOR EVERY STRATEGY (2026-10-15): a verdict carries its
    criterion's place (`engine`, `"criterion"`); a record written before reads by position, its verdicts being the
    enabled criteria in order (the universe's apart); otherwise by type only where the version has one criterion of
    that type. A verdict no rule attributes is left out — its row reads « — », never another criterion's value."""
    allc = doc["selection"]["criteria"]
    on = [i for i, c in enumerate(allc) if c.get("enabled") is not False]
    vs = [v for v in verdicts or () if v.get("element") != "universe"]
    if vs and all("criterion" in v for v in vs):
        return {int(v["criterion"]): v for v in vs}
    if len(vs) == len(on) and all(v.get("element") == allc[i]["element"] for v, i in zip(vs, on)):
        return dict(zip(on, vs))
    out = {}
    for v in vs:
        mine = [i for i in on if allc[i]["element"] == v.get("element")]
        if len(mine) == 1:
            out[mine[0]] = v
    return out


def _in_group(row: dict, c: dict, grouped: bool, rule: bool = True) -> dict:
    """A row of a version with roles (lot 6a): its role and its group's word; its name with its window, an
    abstention's rule as what makes the strategy abstain — a strength row keeps its own « vs BTC »."""
    from . import roles
    if not grouped:
        return row
    row.update(role=c["role"], group=roles.WORDS[c["role"]])
    if rule:
        row.update(label=named(c), rule=abstain_rule(c) if c["role"] == roles.ABSTAIN else row["rule"])
    return row



def trigger_words(c: dict) -> str:
    """A trigger in WHY's words and its timeframe: « A-B-C confirmed · 4h », « Bearish divergence · Daily »."""
    from . import levels as lv, words
    e, p = c["element"], c.get("params") or {}
    if e == "divergence":
        return f"{c['comparison'].capitalize()} divergence · {p['timeframe']}"
    if e in ("4h.structure_abc", "m.structure_abc", "m.structure_abc_short"):
        return f"{'A′-B′-C′' if e.endswith('short') else 'A-B-C'} confirmed · {p.get('window', '4h')}"
    if e == "level.condition" and c["comparison"] in ("swept_above", "swept_below"):
        what = (f"Swing {p.get('side')} swept" if p.get("kind", "period") == "pivot"
                else f"{p.get('period')} · {lv.NAMES.get(p.get('level'), p.get('level'))} swept")
        return f"{what} · {_CANDLE.get(p.get('candle'), '4h')}"
    label, where, _said = words.criterion(c)
    return f"{label} · {where}"


def _groups_v2(doc: dict, crits: list) -> list:
    """A VERSION ON ITS UNITS' CLOSES (timeframe mandate §4): « Setup » and « Entry » in the place of « Trigger » —
    each with its unit and the Builder's names (`words.rule`): « Daily · Pullback A-B-C », « 1H · Breakout ·
    6-candle high » or « Daily · At confirmation » —, then Context and Abstains when as before."""
    from . import configuration as cf, roles, words
    seen = cf.read(doc)
    unit = cf.WORDS[seen["configuration"]["timeframe"]]
    setup = [words.rule_name(c) for c in crits if c.get("role") == roles.SETUP]
    e = seen["entry"]
    entry = ([f"{cf.WORDS[e['timeframe']]} · " + " + ".join(words.rule_name(c) for c in crits if c.get("role") == roles.ENTRY)]
             if e["kind"] == "trigger" else [f"{unit} · At confirmation"])
    out = [[roles.WORDS[roles.SETUP], [f"{unit} · " + " + ".join(setup)] if setup else []],
           [roles.WORDS[roles.ENTRY], entry],
           [roles.WORDS[roles.CONTEXT], [f"{named(c)} {_rule(c)}" for c in crits if c.get("role") == roles.CONTEXT]],
           [roles.WORDS[roles.ABSTAIN], [abstains_when(c) for c in crits if c.get("role") == roles.ABSTAIN]]]
    return [x for x in out if x[1]]


def groups(doc: "dict | None") -> "list | None":
    """`[[« Context », texts], [« Trigger », texts], [« Abstains when », texts]]` — each group with a criterion, its
    texts in the version's order — of a version with roles; None without (the card then reads as before). The
    words travel with the record, so the card reads no strategy code. The volume floor is the universe's: not
    listed."""
    from . import roles
    crits = [c for c in ((doc or {}).get("selection") or {}).get("criteria", []) if c.get("enabled") is not False]
    if not any("role" in c for c in crits):
        return None
    from .document import last_closed
    if last_closed(doc):
        return _groups_v2(doc, crits)
    say = {roles.CONTEXT: lambda c: f"{named(c)} {_rule(c)}", roles.TRIGGER: trigger_words, roles.ABSTAIN: abstains_when}
    out = [[roles.WORDS[g], [say[g](c) for c in crits if c.get("role") == g]] for g in roles.ROLES]
    return [x for x in out if x[1]]


def tops(root, fiches, *, now_ms: int, capture, positions=()) -> dict:
    """`{plan_id: {"sig", "alerts", "spot"}}` of each recommendation's plan among `fiches` — its version read from
    the store, the open interests 72 h and 24 h before from the captures, its kept candles' close, the spot values
    of the markets with a recommendation or a position from their cache alone (`spot.live.cached`: no venue is read
    in the render, `spot.live.refresh` reads them after it)."""
    from openinterests.research.momentum_breakout import capture as cap
    from openinterests.research.spot import live
    from . import store
    recs = [f for f in fiches if f.get("rec_signal") is not None]
    coins = [f["instrument"] for f in recs] + sorted(positions)
    try:
        spot = live.cached(root, coins)
    except Exception:                                   # noqa: BLE001 — unknown, never the page unrendered
        spot = {}
    oi_72h, oi_24h = (cap.open_interests_at(root, now_ms - cap.D_MINUS_3_MS),
                      cap.open_interests_at(root, now_ms - cap.D_MINUS_1_MS))
    try:
        now_doc = json.loads((Path(root) / "recommendations" / "now.json").read_text())
    except (OSError, ValueError):
        now_doc = None
    #: A NORMAL ENGINE PASS RUNNING (2026-10-15): the PREVIOUS close's data is not « stale » until the pass records
    #: the close or its bound passes — data older than that, or no marker, stays stale as before
    from . import engine
    running = engine.pass_running(root, now_ms=now_ms)
    from openinterests.research.momentum_breakout import chart
    #: ONE READ PER VERSION AND PER MARKET'S CANDLES in a render (2026-10-14): the ended recommendations accumulate
    docs, closes, out = {}, {}, {}

    def version(s):
        key = (s.get("id"), s.get("version"))
        if key not in docs:
            try:
                docs[key] = store.load(root, *key)
            except Exception:                           # noqa: BLE001 — the record's own words then
                docs[key] = None
        return docs[key]

    for f in recs:
        doc = version(f.get("strategy") or {})
        issued = (f.get("entry") or {}).get("at")
        vol = cap.value_at(root, f["instrument"], _ms(issued), cap.DAY_NOTIONAL) if issued else None
        check = checklist(f, doc, capture=capture, now_doc=now_doc, oi_72h=oi_72h, oi_24h=oi_24h,
                          detection_volume=None if vol is None else vol[0], now_ms=now_ms, pass_running=running)
        from openinterests.research.spot import lists
        venues = ", ".join(lists.VENUES[v][0].split()[0] for v in lists.sources(f["instrument"])) or "—"
        if f["instrument"] not in closes:
            closes[f["instrument"]] = chart.kept_close(root, f["instrument"])
        stale = stale_of(closes[f["instrument"]], check.get("stale_close_ms"), now_ms=now_ms, running=running)
        #: THE CVD NAMES THE VENUES IT SUMS (Vincent, 2026-10-15, `spot.live.combine`): the cached value's; not in the
        #: cache, the page reads Binance spot alone (`ui.LIVE_JS`) and says so
        held = (spot.get(f["instrument"]) or {}).get("cvd")
        cvd_source = live.source_name(held) or ("Binance spot" if "binance-spot" in lists.sources(f["instrument"])
                                                else None)
        out[f["plan_id"]] = {"sig": of(f, doc), "spot": spot.get(f["instrument"]), "check": check, "venues": venues,
                             "cvd_source": cvd_source, "cvd_flows": (held or {}).get("flows"),
                             "cvd_pair": (lists.source(f["instrument"], "binance-spot") or (None,))[0],
                             #: THE BOOKS' VENUES AND PAIRS, for the page to read what the cache lacks (2026-10-14)
                             "books": [[v, pair] for v, (pair, _scale) in sorted(lists.sources(f["instrument"]).items())],
                             "stale_ms": stale}
    return out


def stale_of(kept, rules_stale, *, now_ms: int, running: bool) -> "int | None":
    """THE PAGE'S DATA STALE (a blocking reason, v6): the candles kept (`kept`) or the rules read (`rules_stale`, the
    checklist's) before the last 4h close — the earliest, or None; the previous close's while a normal pass runs."""
    last = now_ms // H4 * H4
    xs = [x for x in (kept if kept is not None and kept < last else None, rules_stale)
          if x is not None and not (running and x == last - H4)]
    return min(xs) if xs else None


def stale_ms(root, coin: str, *, now_ms: int) -> "int | None":
    """A market's `stale_ms` as its trade page reads it (`tops`), without the page: ONE RULE — the recaps send only
    what that page lets decide (Notifications framing, rev 2.1)."""
    from openinterests.research.momentum_breakout import chart
    from . import engine
    try:
        nd = json.loads((Path(root) / "recommendations" / "now.json").read_text())
    except (OSError, ValueError):
        nd = {}
    running = engine.pass_running(root, now_ms=now_ms)
    last = now_ms // H4 * H4
    fresh = nd.get("close_ms") == last or (running and nd.get("close_ms") == last - H4)
    return stale_of(chart.kept_close(root, coin), None if fresh else nd.get("close_ms"), now_ms=now_ms,
                    running=running)


def _ms(iso) -> int:
    return int(datetime.fromisoformat(str(iso).replace("Z", "+00:00")).timestamp() * 1000)
