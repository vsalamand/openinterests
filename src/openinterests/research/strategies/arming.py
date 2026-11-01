"""THE ARMED CONFIGURATION (timeframe mandate §3.2–§3.4), derived from the candles, never stored: at the judged
instant T, for one version on its units' closes and one market —

1. the CONFIGURATION is the most recent one confirmed within its wait: the close of its unit that first shows it
   (a structure's (B, C) — or a short's (B′, C′) — or the close at which every Setup criterion passes). A newer one
   replaces it; one older than the wait has expired. At the confirmation only: the configuration's last close;
2. it is INVALIDATED by a later close of its unit beyond C (a short: above C′), beyond the far side of the signal
   candle, or beyond what the version writes (`invalidation`) — never by a close above B unless written;
3. the ENTRY is judged at the last close of its unit, STRICTLY after the confirmation (at 00:00 the 1h closing with
   the Daily is not eligible) and before the wait's N-th close of the configuration; Context, Abstains when and the
   universe at their last close at T.

`state` says « entry », « waiting », « none », « invalidated » or « undecidable », with its reasons; the engine
(lot 5) keeps what the candles cannot say — a recommendation still open, a fill that consumed the configuration.
Pure: nothing here reads a file or the network."""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal as D

from openinterests.research.momentum_breakout import indicators, pivot4h

from . import configuration as cf
from . import evaluate as ev
from . import levels as lv

WINDOW = {"1h": "1h", "4h": "4h", "Daily": "1D"}
ENTRY, WAITING, NONE, INVALIDATED, UNDECIDABLE = "entry", "waiting", "none", "invalidated", "undecidable"


def _at(r: ev.Reading, close_ms: int) -> ev.Reading:
    return replace(r, closed_at_ms=close_ms)


def _confirmed(doc: dict, r: ev.Reading, cfg: dict, close_ms: int, long: bool) -> "dict | str | None":
    """The configuration seen at the close `close_ms` — `{"id", "structure" | "candle"}` — None when there is none,
    or why it cannot be judged."""
    rc = _at(r, close_ms)
    f = ev._Facts(rc, True)
    if cfg["kind"] == "structure":
        s, at = ev.structure_on(f, WINDOW[cfg["timeframe"]], short=not long)
        if at is None:
            return s
        return None if isinstance(s, str) else {"id": f"{s['entry']}-{s['low']}-{s['entry_at']}-{s['low_at']}", "structure": s}
    setups = [c for c in doc["selection"]["criteria"] if c.get("enabled") is not False and c.get("role") == "setup"]
    if not setups:                                      # a draft's signal without its Setup: never confirmed
        return None
    vs = [ev.judge(c, rc, f) for c in setups]
    bad = next((v for v in vs if v.state != ev.PASS), None)
    if bad is not None:
        return None if bad.state == ev.FAIL else f"{bad.element}: {bad.reason or bad.state}"
    got = f.candles(WINDOW[cfg["timeframe"]])
    return got if isinstance(got, str) else {"id": str(close_ms), "candle": got[0][-1]}


def _broken(doc: dict, r: ev.Reading, cfg: dict, conf: dict, closes: list, long: bool) -> "str | None":
    """Why the configuration is invalidated by one of `closes` — the closes of its unit after its confirmation — or
    None: its definition (C, the signal candle's far side), then what the version writes."""
    s, k = conf.get("structure"), conf.get("candle")
    ref = s["low"] if s else (k["l"] if long else k["h"])
    word = cf.WORDS[cfg["timeframe"]]
    #: ITS DEFINITION'S INVALIDATION, A CHOICE IN THE CONTRACT'S FORM (§ 7): written `{"of": "definition"}`; a version
    #: before keeps it always
    own = (doc["result"].get("composition") or {}).get("ends") != cf.CONTRACT or any(
        x.get("of") == "definition" for x in cfg.get("invalidation", []))
    for i, c in enumerate(closes):
        if own and ((c["c"] < ref) if long else (c["c"] > ref)):
            name = ("C" if long else "C′") if s else "the signal candle"
            return f"{word} close {c['c']} {'under' if long else 'above'} {name} {ref}"
        for x in cfg.get("invalidation", []):
            if x["of"] == "definition":
                continue
            if x["of"] == "b":
                level, name = s["entry"], "B" if long else "B′"
            elif x["of"] == "ema":
                hist = [h for h in r_candles(r, cfg, full=True) if h["t"] <= c["t"]]
                if len(hist) < int(x["n"]):
                    continue
                level, name = indicators.ema_last(hist, int(x["n"])), f"EMA {x['n']}"
            else:
                four = [] if isinstance(r.four_hours, str) else r.four_hours
                cell = lv.matrix([] if isinstance(r.daily, str) else r.daily, four,
                                 at_ms=c["t"] + cf.STEP[cfg["timeframe"]])[x["period"]][x["level"]]
                if cell.get("value") is None:
                    continue
                level, name = D(str(cell["value"])), f"{x['period']} {lv.NAMES[x['level']]}"
            if (c["c"] > level) if x["close"] == "above" else (c["c"] < level):
                return f"{word} close {c['c']} {x['close']} {name} {level if x['of'] != 'ema' else f'{level:.6g}'}"
    return None


def r_candles(r: ev.Reading, cfg: dict, full: bool = False) -> list:
    """The configuration unit's closed candles; `full`, every one read (an EMA's, R4)."""
    got = ev._Facts(r, True).candles(WINDOW[cfg["timeframe"]], full=full)
    return [] if isinstance(got, str) else got[0]


def missing(doc: dict, r: ev.Reading) -> "dict | None":
    """THE DATA A JUDGMENT NEEDS (§3.1): for each unit the version reads — its configuration's, its entry's, its
    criteria's — the candle that closed last at the judged instant. The first one not served, Daily first:
    `{"unit", "close_ms", "why": « 1H candle closed 11:00 not served »}`; None when all are."""
    seen = cf.read(doc)
    units = {seen["configuration"]["timeframe"]} | {seen["entry"]["timeframe"]}
    units |= {cf.unit(c) for c in doc["selection"]["criteria"] if c.get("enabled") is not False} - {None}
    for u in sorted(units, key=lambda u: -cf.STEP[u]):
        step = cf.STEP[u]
        last = r.closed_at_ms // step * step
        src = r.daily if u == "Daily" else r.four_hours if u == "4h" else (r.candles or {}).get("1h")
        if isinstance(src, list) and any(k["t"] + step == last for k in src):
            continue
        hm = f"{last // 3_600_000 % 24:02d}:00"
        return {"unit": u, "close_ms": last, "why": f"{cf.WORDS[u]} candle closed {hm} not served"}
    return None


def _watched(doc: dict, r: ev.Reading, cfg: dict, last: int, step: int, long: bool, kept: "dict | None"):
    """THE SETUP WATCHED WITHOUT A WAIT (Builder cadrage 42, § 3; the engine's per-market state, `armed.update`):
    `[(confirmed_ms, configuration)]` of the Setup still shown at the last close, None once it no longer is — its
    failure is its criteria's own end (a divergence beyond its second pivot, a level closed back past, a structure
    under C) —, or why it is undecidable. Its confirmation is the one kept for it; a Setup seen first, the close that
    first showed it, within the history read; a newer Setup replaces it."""
    now = _confirmed(doc, r, cfg, last, long)
    if not isinstance(now, dict):
        return now
    if kept and kept.get("id") == now["id"]:
        return [(int(kept["confirmed_ms"]), now)]
    hist = r_candles(r, cfg)
    first = hist[0]["t"] if hist else last
    c = last
    while c - step >= first:
        before = _confirmed(doc, r, cfg, c - step, long)
        if not isinstance(before, dict) or before["id"] != now["id"]:
            break
        c -= step
    return [(c, now)]


def state(doc: dict, r: ev.Reading, sealed: "dict | None" = None, kept: "dict | None" = None) -> dict:
    """The market's state at `r.closed_at_ms` for the version `doc` (one on its units' closes). `sealed`: an
    authorised wait's fixed level — `{"configuration", "index", "level"}` —, the value confirmed its Entry criterion
    at `index` is judged against on that configuration (M3, revision 4): a new value of its definition never
    triggers it."""
    seen = cf.read(doc)
    cfg, e = seen["configuration"], seen["entry"]
    long = (doc["result"].get("composition") or {}).get("direction", "long") == "long"
    step, T = cf.STEP[cfg["timeframe"]], r.closed_at_ms
    last = T // step * step
    #: NO WAIT COUNTED (§ 3, the contract's form): None — its Setup watched until its own end (`_watched`)
    n = (int(e["wait"]) if "wait" in e else None) if e["kind"] == "trigger" else 1
    #: CONTEXT, ABSTAINS WHEN AND THE UNIVERSE at their last close at T, read whatever the configuration
    rest = [c for c in doc["selection"]["criteria"] if c.get("role") not in ("setup", "entry")]
    context = ev.evaluate(dict(doc, selection=dict(doc["selection"], criteria=rest)), r)
    out = {"state": NONE, "configuration": None, "reasons": [], "candles_left": None, "context": context,
           "entry_verdicts": None}
    gap = missing(doc, r)
    if gap is not None:                                 # unknown is never a pass, nor a « none »
        return dict(out, state=UNDECIDABLE, reasons=[gap["why"]], missing=gap)
    #: the most recent configuration confirmed within the wait, newest first: confirmed at c when seen at c, not
    #: as the same one at the close before
    if n is None:
        got = _watched(doc, r, cfg, last, step, long, kept)
        if isinstance(got, str):
            return dict(out, state=UNDECIDABLE, reasons=[got])
        if got is None and kept:
            #: THE SETUP WATCHED NO LONGER SHOWN: its invalidation, if one is chosen and a close passed it, is said as
            #: such; otherwise its Setup failed — its watching ends, never a count
            was = _confirmed(doc, r, cfg, int(kept["confirmed_ms"]), long)
            if isinstance(was, dict) and was["id"] == kept.get("id") and seen["invalidates"]:
                closes = [k for k in r_candles(r, cfg) if int(kept["confirmed_ms"]) < k["t"] + step <= T]
                why = _broken(doc, r, cfg, was, closes, long)
                if why is not None:
                    return dict(out, state=INVALIDATED, reasons=[why],
                                configuration=dict(was, confirmed_ms=int(kept["confirmed_ms"]), kind=cfg["kind"],
                                                   timeframe=cfg["timeframe"]))
            return dict(out, reasons=[f"its Setup no longer holds · {cf.WORDS[cfg['timeframe']]}"])
        seen_at = got or []
    before = _confirmed(doc, r, cfg, last - n * step, long) if n is not None else None
    seen_at = seen_at if n is None else []
    for j in range(n - 1, -1, -1) if n is not None else ():
        c = last - j * step
        now = _confirmed(doc, r, cfg, c, long)
        if isinstance(now, str):
            return dict(out, state=UNDECIDABLE, reasons=[now])
        if now is not None and (not isinstance(before, dict) or before["id"] != now["id"]):
            seen_at.append((c, now))
        before = now
    if not seen_at:
        return dict(out, reasons=[f"no setup confirmed · {cf.WORDS[cfg['timeframe']]}"])
    confirmed_ms, conf = seen_at[-1]
    out.update(configuration=dict(conf, confirmed_ms=confirmed_ms, kind=cfg["kind"], timeframe=cfg["timeframe"]),
               candles_left=None if n is None else n - (last - confirmed_ms) // step)
    after = [k for k in r_candles(r, cfg) if confirmed_ms < k["t"] + step <= T]
    if seen["invalidates"]:
        why = _broken(doc, r, cfg, conf, after, long)
        if why is not None:
            return dict(out, state=INVALIDATED, reasons=[why])
    if e["kind"] == "confirmation":
        entry_ms = confirmed_ms
        out["entry_verdicts"] = []
    else:
        estep = cf.STEP[e["timeframe"]]
        entry_ms = T // estep * estep
        #: THE AUTOMATIC KEY LEVEL (2026-10-27): the close that confirms the setup may be its crossing — the breakout
        #: that coincides with the confirmation is never ignored; every other trigger stays strictly after it
        if entry_ms < confirmed_ms or (entry_ms == confirmed_ms and not any(is_key(c) for c in doc["selection"]["criteria"]
                                                                          if c.get("enabled") is not False and c.get("role") == "entry")):
            return dict(out, state=WAITING, reasons=["no entry close after the confirmation yet"])
        re_ = _at(r, entry_ms)
        fe = ev._Facts(re_, True)
        got = fe.candles(WINDOW[e["timeframe"]])
        out["entry_close"] = None if isinstance(got, str) else got[0][-1]["c"]
        entries = [(i, c) for i, c in enumerate(doc["selection"]["criteria"])
                   if c.get("enabled") is not False and c.get("role") == "entry"]
        mine = sealed if sealed and sealed.get("configuration") == conf["id"] else None
        vs = [_entry_verdict(c, re_, fe, conf, D(str(mine["level"])) if mine and mine["index"] == i else None,
                             setup_unit=cfg["timeframe"], long=long)
              for i, c in entries]
        out["entry_verdicts"] = vs
        bad = next((v for v in vs if v.state != ev.PASS), None)
        if bad is not None:
            return dict(out, state=WAITING if bad.state == ev.FAIL else UNDECIDABLE, entry_ms=entry_ms,
                        reasons=[f"{bad.element}: {bad.reason or bad.state}"])
    out["entry_ms"] = entry_ms
    if not context["selected"]:
        first = context["first"]
        return dict(out, state=WAITING if e["kind"] == "trigger" and first.state == ev.FAIL else
                    NONE if first.state == ev.FAIL else UNDECIDABLE, reasons=[f"{first.element}: {first.reason or first.state}"])
    return dict(out, state=ENTRY)


def _entry_verdict(c: dict, r: ev.Reading, f, conf: dict, level: "D | None", *, setup_unit: str = "4h",
                   long: bool = True) -> ev.Verdict:
    """AN ENTRY CRITERION'S VERDICT (M3, revision 4): a close beyond B against its structure's B; a fixed level
    sealed by an authorised wait against that value — the AUTOMATIC KEY LEVEL's included: once authorised, its
    sealed level is the only one that counts —; an automatic key level not sealed by the crossing of a reference at
    this close (`key_level`); otherwise its own judge."""
    kind = (c.get("params") or {}).get("kind")
    if level is None and is_key(c):
        got = f.candles(WINDOW[cf.unit(c)])
        if isinstance(got, str):
            return ev.Verdict(c["element"], ev.UNDECIDABLE, None, None, got)
        cs, at = got
        k = key_level(r, r.closed_at_ms, cs, setup_unit, long, crossed=True)
        if "why" in k:
            return ev.Verdict(c["element"], ev.UNDECIDABLE if k["unknown"] else ev.FAIL, None, at, k["why"])
        if not k["crossed"]:
            return ev.Verdict(c["element"], ev.FAIL, None, at,
                              f"no key level crossed · next {k['name']} {k['level']}")
        return ev.Verdict(c["element"], ev.PASS, f"{k['name']} {k['level']}", at, None)
    if level is None and not (c["element"] == "level.condition" and kind == "b"):
        return ev.judge(c, r, f)
    if level is None:
        if not conf.get("structure"):
            return ev.Verdict(c["element"], ev.UNDECIDABLE, None, None, "B needs a structure")
        level = D(str(conf["structure"]["entry"]))
    got = f.candles(WINDOW[cf.unit(c)])
    if isinstance(got, str):
        return ev.Verdict(c["element"], ev.UNDECIDABLE, None, None, got)
    cs, at = got
    above = c["comparison"] == "closes_above"
    close = D(str(cs[-1]["c"]))
    ok = close > level if above else close < level
    said = "B" if kind == "b" else "the level confirmed"
    return ev.Verdict(c["element"], ev.PASS if ok else ev.FAIL, f"{close} vs {level}", at,
                      None if ok else f"close not {'above' if above else 'below'} {said} {level}")


#: THE ENTRY CRITERIA WHOSE NEXT CLOSE PASSES A LEVEL READ NOW (Mainnet readiness plan, M3, lot P3): the N-candle high
#: (a Long's breakout), the N-candle low (a Short's breakdown), an EMA. Another trigger names no level: no cap.
LEVELS = ("m.breakout_high", "m.breakdown_low", "m.close_vs_ema")


def trigger_level(doc: dict, r: ev.Reading, a: "dict | None" = None) -> "dict | str":
    """THE TRIGGER'S LEVEL, read at `r.closed_at_ms` from the entry unit's closed candles — what the next close must
    pass: `{"level", "element", "at_ms"}`, or why not. What a Confirm before the trigger seals B's cap on, and C's
    « the trigger's level frozen at Confirm »."""
    e = cf.read(doc)["entry"]
    if e["kind"] != "trigger":
        return "only a trigger entry has a trigger's level"
    long = (doc["result"].get("composition") or {}).get("direction", "long") == "long"
    estep = cf.STEP[e["timeframe"]]
    at = r.closed_at_ms // estep * estep
    facts = ev._Facts(_at(r, at), True)
    got = facts.candles(WINDOW[e["timeframe"]])
    if isinstance(got, str):
        return got
    cs = got[0]
    for i, c in enumerate(doc["selection"]["criteria"]):
        el = c["element"]
        if c.get("enabled") is False or c.get("role") != "entry":
            continue
        if is_key(c):
            #: THE AUTOMATIC KEY LEVEL: at an entry, the reference just crossed — the limit of a fresh crossing is on
            #: it —; for a NEW WAIT, the nearest ahead only: a wait never retains a level the price is already beyond
            k = key_level(r, at, cs, cf.read(doc)["configuration"]["timeframe"], long,
                          crossed=bool(a) and a.get("state") == ENTRY)
            if "why" in k:
                return k["why"]
            return dict(k, element=el, at_ms=at, index=i, sealed=True)
        if el == "level.condition":
            #: AN IDENTIFIABLE LEVEL (M3, revision 4): fixed once known — its value and origin sealed at Confirm
            fixed = _fixed_level(c, r, at, cs, a, long)
            if fixed is None:
                continue
            return fixed if isinstance(fixed, str) else dict(fixed, element=el, at_ms=at, index=i, sealed=True)
        if el not in LEVELS:
            continue
        n = int(c["params"].get("n", "20"))
        if len(cs) < n:
            return f"history too short: {n} closed {cf.WORDS[e['timeframe']]} candles needed, {len(cs)} available"
        if el == "m.breakout_high" and long:
            level = max(D(str(k["h"])) for k in cs[-n:])
        elif el == "m.breakdown_low" and not long:
            level = min(D(str(k["l"])) for k in cs[-n:])
        elif el == "m.close_vs_ema":
            whole = facts.candles(WINDOW[e["timeframe"]], full=True)       # an EMA on the whole history read (R4)
            level = D(str(indicators.ema_last(cs if isinstance(whole, str) else whole[0], n)))
        else:
            continue
        #: A MOBILE FAMILY (revision 3, kept by revision 4): its criterion evolves under the cap frozen at Confirm
        return {"level": level, "element": el, "at_ms": at, "index": i, "sealed": False}
    return ("the trigger names no level: a cap needs the N-candle high or low, an EMA, B, a fixed period level or the "
            "last confirmed pivot as an Entry criterion")


def keyed(doc: dict) -> bool:
    """A version whose trigger is the automatic key level."""
    return any(is_key(c) for c in doc["selection"]["criteria"] if c.get("enabled") is not False and c.get("role") == "entry")


def is_key(c: dict) -> bool:
    """The automatic key level (2026-10-27): a `level.condition` of kind « key »."""
    return c.get("element") == "level.condition" and (c.get("params") or {}).get("kind") == "key"


def key_level(r: ev.Reading, at: int, cs: list, setup_unit: str, long: bool, *, crossed: bool) -> dict:
    """THE AUTOMATIC KEY LEVEL AT THE CLOSE `at` (Playbook v15, 2026-10-27), among the references known then
    (`levels.key_references`), `cs` the entry unit's candles closed by `at`:
    - CROSSED (`crossed`): a reference the previous close had not passed and this one passes (a Long: previous close
      ≤ L < close) — the highest of them (a Short: the lowest);
    - otherwise AHEAD: the nearest one strictly beyond the close.
    Equal prices: the name of the longest period. `{"level", "kind", "name", "origin_ms", "period", "part",
    "crossed"}`, or `{"why", "unknown"}` — unknown when a reference that exists is not known, never « none »."""
    refs, why = lv.key_references(r.daily, r.four_hours, at_ms=at, setup_unit=setup_unit)
    if why is not None:
        return {"why": why, "unknown": True}
    if not cs:
        return {"why": "no entry candle closed", "unknown": True}
    close, prev = D(str(cs[-1]["c"])), (D(str(cs[-2]["c"])) if len(cs) > 1 else None)
    rank = {tf: i for i, tf in enumerate(lv.TIMEFRAMES)}
    hit = [x for x in refs if prev is not None and ((prev <= x[0] < close) if long else (prev >= x[0] > close))] \
        if crossed else []
    if hit:
        far = (max if long else min)(x[0] for x in hit)
        pick, was = max([x for x in hit if x[0] == far], key=lambda x: rank[x[1]]), True
    else:
        ahead = [x for x in refs if (x[0] > close if long else x[0] < close)]
        if not ahead:
            return {"why": f"no key level {'above' if long else 'below'}", "unknown": False}
        near = (min if long else max)(x[0] for x in ahead)
        pick, was = max([x for x in ahead if x[0] == near], key=lambda x: rank[x[1]]), False
    value, tf, el, origin = pick
    return {"level": value, "kind": "period", "name": f"{tf} · {lv.NAMES[el]}", "origin_ms": origin, "period": tf,
            "part": el, "crossed": was}


def _fixed_level(c: dict, r: ev.Reading, at: int, cs: list, a: "dict | None", long: bool) -> "dict | str | None":
    """AN IDENTIFIABLE LEVEL A CLOSE MUST PASS (M3, revision 4): B of the confirmed structure; a period's Open or
    Previous High/Low/Mid — judged by ELEMENT, never by the matrix's state: a Current High/Low/Mid moves during the
    wait and is refused; the last swing pivot confirmed by the closed candles, never one not yet confirmed.
    `{"level", "kind", "name", "origin_ms"}`, why not, or None when the criterion is no close beyond a level on the
    side of the version."""
    from . import sweep as sw
    if c["comparison"] != ("closes_above" if long else "closes_below"):
        return None
    p = c["params"]
    kind = p.get("kind", "period")
    if kind == "b":
        s = ((a or {}).get("configuration") or {}).get("structure")
        if not s:
            return "B is known once its structure is confirmed"
        return {"level": D(str(s["entry"])), "kind": "b", "name": "B", "origin_ms": int(s["entry_at"])}
    if kind == "pivot":
        got = sw.last_pivot(cs, int(p["strength"]), p["side"], len(cs))
        if got is None:
            return f"no confirmed swing {p['side']} yet"
        return {"level": D(str(got[0])), "kind": "pivot", "name": f"swing {p['side']}", "origin_ms": int(got[1])}
    el, tf = p["level"], p["period"]
    if el.startswith("cur_"):
        return f"{tf} · {lv.NAMES[el]} moves during the wait: a prepared entry needs a fixed level"
    cell = lv.matrix([] if isinstance(r.daily, str) else r.daily, [] if isinstance(r.four_hours, str) else r.four_hours,
                     at_ms=at)[tf][el]
    if cell.get("state") == lv.UNDECIDABLE:
        return cell.get("reason") or f"{tf} · {lv.NAMES[el]} not known"
    return {"level": D(str(cell["value"])), "kind": "period", "name": f"{tf} · {lv.NAMES[el]}",
            "origin_ms": int(cell["period"][0])}


def verdicts(doc: dict, a: dict) -> list:
    """One verdict per criterion of `doc`, in its order, where its role reads it: a Setup criterion passed at the
    confirmation (or not, with the state's reason), an Entry criterion at the entry's close (not computed before the
    confirmation), the others at their last close — the preview's rows and the engine's record alike."""
    conf = a["configuration"]
    ctxv, entv = iter(a["context"]["verdicts"]), iter(a["entry_verdicts"] or [])
    out = []
    for c in doc["selection"]["criteria"]:
        if c.get("role") == "setup":
            out.append(ev.Verdict(c["element"], ev.PASS if conf else ev.FAIL if a["state"] != UNDECIDABLE
                                  else ev.UNDECIDABLE, None, conf and conf["confirmed_ms"],
                                  None if conf else a["reasons"][0]))
        elif c.get("role") == "entry":
            out.append(next(entv, ev.Verdict(c["element"], ev.NOT_COMPUTED, None, None, "after the confirmation")))
        else:
            out.append(next(ctxv))
    return out


def trigger_named(doc: dict, a: dict) -> list:
    """THE TRIGGER'S LEVEL NAMED IN THE CHART (timeframe mandate §2): the high (a short: the low) its entry close broke —
    « 6-candle high » — on the entry's unit; none for an entry at the confirmation."""
    entries = [c for c in doc["selection"]["criteria"] if c.get("enabled") is not False and c.get("role") == "entry"]
    tf = cf.read(doc)["entry"]["timeframe"]
    out = []
    for v, c in zip(a.get("entry_verdicts") or [], entries):
        if c["element"] in ("m.breakout_high", "m.breakdown_low") and v.value:
            side = "high" if c["element"] == "m.breakout_high" else "low"
            out.append({"price": float(v.value), "title": f"{c['params'].get('n', '20')}-candle {side}", "timeframe": tf,
                        "kind": "trigger"})
    return out


def wait_identity(coin: str, armed: dict) -> str:
    """A WAIT'S IDENTITY (Mainnet readiness plan, M3): the market and the configuration — no entry's close yet."""
    cfg = armed["configuration"]
    s = cfg.get("structure")
    return (pivot4h.identity(coin, s) if s else f"{coin}-{cfg['confirmed_ms']}") + "-w"


def identity(coin: str, armed: dict) -> str:
    """A recommendation's identity (§3.7): the market, the configuration — a structure's (B, C), a signal's close —
    and the entry's close."""
    cfg = armed["configuration"]
    s = cfg.get("structure")
    head = pivot4h.identity(coin, s) if s else f"{coin}-{cfg['confirmed_ms']}"
    return f"{head}-e{armed['entry_ms']}"
