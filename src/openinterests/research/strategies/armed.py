"""THE ARMED MARKETS AND THEIR CYCLE (timeframe mandate §3.2–§3.4, §4): which markets a version's configuration is
armed on — so that a pass where only the entry's unit closed reads those markets alone — and the cycle's record:
armed, replaced, expired, invalidated, consumed, version retired — and the judgments a candle not served left
UNDECIDABLE (§3.1), judged again at the next passes while their close is still the last of its unit, « superseded »
once a newer one exists: never judged late.

The truth stays the candles' (`arming.state`, judged again at every pass): this file is a list of markets to look at,
rewritten whole by each pass that judges the version, never a state trusted over a candle. Unknown never disarms: a
market undecidable, or not judged at a pass, keeps its entry until its wait ends.
`<root>/recommendations/armed/<strategy>.json`; the cycle appended to `<root>/recommendations/arming.jsonl`."""
from __future__ import annotations

import json
import os
from pathlib import Path

from openinterests.research.momentum_breakout import record as rec

from . import arming
from . import configuration as cf
from . import document as doc

DIR, LOG = "armed", "arming.jsonl"
_NO_END = 4_102_444_800_000                             # `recommendations.NO_END_MS`: a wait without a count
ARMED, REPLACED, EXPIRED, INVALIDATED, CONSUMED, RETIRED, SUPERSEDED = (
    "armed", "replaced", "expired", "invalidated", "consumed", "version retired", "superseded")


def _path(root, ident: str) -> Path:
    return Path(root) / "recommendations" / DIR / f"{ident}.json"


def load(root, ident: str) -> "dict | None":
    try:
        got = json.loads(_path(root, ident).read_text())
        return got if isinstance(got, dict) and isinstance(got.get("markets"), dict) else None
    except (OSError, ValueError):
        return None


def _last(unit: str, close_ms: int, at_ms: int) -> bool:
    """`close_ms` is still the last close of `unit` at the hour `at_ms`."""
    return at_ms // cf.STEP[unit] * cf.STEP[unit] == close_ms


def pending(root, d: dict, at_ms: int) -> list:
    """The markets of the version `d` whose judgment waits for a candle, its close still the last of its unit."""
    got = load(root, d["id"])
    if not got or got.get("version") != d["version"]:
        return []
    return sorted(c for c, p in (got.get("pending") or {}).items() if _last(p["unit"], p["close_ms"], at_ms))


def markets(root, d: dict, at_ms: "int | None" = None) -> list:
    """The markets the version `d` is armed on, its configurations not consumed — and, at the hour `at_ms`, those
    whose judgment waits for a candle; none for another version's file."""
    got = load(root, d["id"])
    if not got or got.get("version") != d["version"]:
        return []
    armed_ = {c for c, m in got["markets"].items() if not m.get("consumed")}
    return sorted(armed_ | (set(pending(root, d, at_ms)) if at_ms is not None else set()))


def invalidation_words(doc: dict) -> str:
    """EVERY INVALIDATION, COMPACT (Vincent, 2026-10-18): the configuration's own — under C, above C′, beyond the
    signal candle — then each written one, on its unit once: « Daily close < C or < EMA 50 »."""
    from . import levels as lv
    seen = cf.read(doc)
    g = seen["configuration"]
    long_ = (doc["result"].get("composition") or {}).get("direction", "long") == "long"
    parts = [f"{'<' if long_ else '>'} " + (("C" if long_ else "C′") if g["kind"] == "structure" else "signal candle")]
    for x in g.get("invalidation") or ():
        of = (("B" if long_ else "B′") if x["of"] == "b" else f"EMA {x['n']}" if x["of"] == "ema"
              else f"{x['period']} {lv.NAMES.get(x['level'], x['level'])}")
        parts.append(f"{'<' if x['close'] == 'below' else '>'} {of}")
    return f"{cf.WORDS[g['timeframe']]} close " + " or ".join(parts)


#: A PERIOD'S UNIT IN WORDS (M3, revision 4): « previous week high »
PERIOD_UNITS = {"4H": "4H", "Daily": "day", "Weekly": "week", "Monthly": "month", "Quarterly": "quarter", "Yearly": "year"}
PARTS = {"open": "open", "prev_high": "high", "prev_low": "low", "prev_mid": "mid"}


def _origin(period: str, ms: int) -> str:
    """WHERE A FIXED LEVEL COMES FROM, IN ITS PERIOD'S OWN TERMS (M3, revision 4), Paris time: « 21 Oct 08:00 » for a
    4H or an hour, « 13 Oct » for a day or a week (its first day), « Sep 2026 », « Q3 2026 », « 2025 »."""
    from datetime import datetime, timezone
    from zoneinfo import ZoneInfo
    at = datetime.fromtimestamp(ms / 1000, timezone.utc).astimezone(ZoneInfo("Europe/Paris"))
    if period in ("4H", "hour"):
        return f"{at.day} {at:%b %H:%M}"
    if period in ("Daily", "Weekly"):
        return f"{at.day} {at:%b}"
    if period == "Monthly":
        return f"{at:%b %Y}"
    if period == "Quarterly":
        return f"Q{(at.month - 1) // 3 + 1} {at.year}"
    return f"{at.year}"


def level_name(c: dict, short: bool, level: "dict | None" = None) -> "str | None":
    """AN IDENTIFIABLE LEVEL BY ITS NAME (M3, revision 4) — never an extreme renamed « resistance »: « B »; « last
    swing high »; « previous week high », « Weekly open ». `level`, the wait's sealed one: named by its origin, a
    name its period's turn never makes wrong — « Weekly high of 13 Oct », « swing high of 21 Oct 06:00 ». None: not
    one of them."""
    p = c.get("params") or {}
    kind = p.get("kind", "period")
    if c["element"] != "level.condition" or c["comparison"] not in ("closes_above", "closes_below"):
        return None
    if kind == "b":
        return "B′" if short else "B"
    if kind == "pivot":
        return f"swing {p['side']} of {_origin('hour', level['origin_ms'])}" if level else f"last swing {p['side']}"
    if kind == "key":
        #: THE AUTOMATIC KEY LEVEL (2026-10-27): the reference retained, by its period's name and origin — « Weekly
        #: high of 20 Oct » —; before one is retained, the rule
        if level and level.get("period") in PERIOD_UNITS and level.get("part") in PARTS:
            return f"{level['period']} {PARTS[level['part']]} of {_origin(level['period'], level['origin_ms'])}"
        return "a key level"
    if p.get("level") not in PARTS:
        return None
    part, period = PARTS[p["level"]], p["period"]
    if level:
        return f"{period} {part} of {_origin(period, level['origin_ms'])}"
    return f"{period} open" if part == "open" else f"previous {PERIOD_UNITS[period]} {part}"


def entry_words(doc: dict, level: "dict | None" = None) -> str:
    """WHAT MUST HAPPEN TO ENTER, SHORT (Vincent, 2026-10-18): the trigger as the charts name it — « 1H close >
    6-candle high », « 1H close > B » —, another entry criterion as its rule reads on a card (« 1H RSI 14 55–75 »);
    several joined by « and »; an entry at the confirmation, the confirmation itself. `level`: a wait's sealed level,
    its criterion named by its origin (`level_name`)."""
    from . import trade_top, words
    seen = cf.read(doc)
    e, tf = seen["entry"], seen["configuration"]["timeframe"]
    if e["kind"] != "trigger":
        return f"{cf.WORDS[tf]} confirmation"
    u = cf.WORDS[e["timeframe"]]
    short = (doc["result"].get("composition") or {}).get("direction") == "short"
    said = []
    for i, c in enumerate(doc["selection"]["criteria"]):
        if c.get("enabled") is False or c.get("role") != "entry":
            continue
        name = level_name(c, short, level if level and level.get("index") == i else None)
        if name is not None:
            said.append(f"{u} close {'>' if c['comparison'] == 'closes_above' else '<'} {name}")
        elif c["element"] in ("m.breakout_high", "m.breakdown_low"):
            high = c["element"] == "m.breakout_high"
            said.append(f"{u} close {'>' if high else '<'} {c['params'].get('n', '20')}-candle {'high' if high else 'low'}")
        else:
            said.append(f"{u} {words.LABELS.get(c['element'], (c['element'],))[0]} {trade_top._rule(c)}")
    return " and ".join(said) or f"{u} entry"


#: MARKETS' « WATCHING », written by each pass for the pages, which read no strategy document (§6, §8.6)
VIEW = "watching.json"


def watching(root, docs: list) -> list:
    """MARKETS' « WATCHING » (swing trader experience mandate, lot 5): one row per configuration armed and not
    consumed of each version in service (`docs`) — exactly the engine's file —: the market, the strategy and its
    units, the entry it waits for, its invalidation, its wait's end and its unit (the candles left are the page's)."""
    out = []
    for d in docs:
        got = load(root, d["id"])
        if not got or got.get("version") != d["version"]:
            continue
        seen = cf.read(d)
        tf, e = seen["configuration"]["timeframe"], seen["entry"]
        for coin, m in sorted(got["markets"].items()):
            if m.get("consumed"):
                continue
            trigger = e["kind"] == "trigger"
            out.append({"coin": coin, "strategy": d["name"], "strategy_id": d["id"],
                        "pair": f"{cf.WORDS[tf]} → {cf.WORDS[e['timeframe']]}" if trigger else cf.WORDS[tf],
                        #: the trigger in its own words, and EVERY invalidation — never one standing for all
                        "waits": entry_words(d), "invalidation": invalidation_words(d),
                        "until_ms": m["until_ms"], "unit": cf.WORDS[tf],
                        "step_ms": cf.STEP[tf]})
    return out


def write_view(root, docs: list) -> None:
    """The view rewritten whole; nothing armed, none — a view left by a pass before removed."""
    p = Path(root) / "recommendations" / VIEW
    rows = watching(root, docs)
    if not rows:
        p.unlink(missing_ok=True)
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.tmp")
    tmp.write_text(json.dumps({"rows": rows}, sort_keys=True))
    os.replace(tmp, p)


def cycle(root) -> list:
    p = Path(root) / "recommendations" / LOG
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def _note(root, events: list) -> None:
    if not events:
        return
    p = Path(root) / "recommendations" / LOG
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as f:
        for e in events:
            f.write(json.dumps(e, sort_keys=True) + "\n")


def _write(root, ident: str, body: dict) -> None:
    p = _path(root, ident)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.tmp")
    tmp.write_text(json.dumps(body, sort_keys=True))
    os.replace(tmp, p)


def update(root, d: dict, states: dict, *, close_ms: int, consumed=lambda coin, cid: False) -> list:
    """The version `d`'s armed markets after the pass of `close_ms` judged the markets of `states` ({coin: arming
    state}); the others are kept until their wait ends. Returns the cycle's events, appended to the log."""
    seen = cf.read(d)
    tf, e = seen["configuration"]["timeframe"], seen["entry"]
    n = (int(e["wait"]) if "wait" in e else None) if e["kind"] == "trigger" else 1
    got = load(root, d["id"])
    mine = bool(got and got.get("version") == d["version"])
    old, waiting = (got["markets"], dict(got.get("pending") or {})) if mine else ({}, {})
    new, events = {}, []

    def say(coin, cid, what, why=None):
        events.append(dict({"close_ms": close_ms, "close": rec.iso(close_ms), "strategy": d["id"], "version": d["version"],
                            "coin": coin, "configuration": cid, "event": what}, **({"why": why} if why else {})))
    #: A JUDGMENT WAITING FOR A CANDLE: decided now, dropped; its close no longer the last, « superseded »
    for coin, p in sorted(waiting.items()):
        a = states.get(coin)
        if not _last(p["unit"], p["close_ms"], close_ms):
            waiting.pop(coin)
            say(coin, None, SUPERSEDED, f"{cf.WORDS[p['unit']]} close {rec.iso(p['close_ms'])} judged never: superseded")
        elif a is not None and a.get("missing") is None:
            waiting.pop(coin)
    for coin, a in sorted(states.items()):
        if a.get("missing") is not None:
            waiting[coin] = {"unit": a["missing"]["unit"], "close_ms": a["missing"]["close_ms"]}
    for coin in sorted(set(old) | set(states)):
        prev, a = old.get(coin), states.get(coin)
        conf = (a or {}).get("configuration")
        if a is None or a["state"] == arming.UNDECIDABLE:
            if prev and prev["until_ms"] > close_ms:
                new[coin] = prev                         # unknown never disarms
            elif prev and not prev.get("consumed"):
                say(coin, prev["id"], EXPIRED)
            continue
        if a["state"] == arming.INVALIDATED:
            if prev and not prev.get("consumed") and prev["id"] == conf["id"]:
                say(coin, prev["id"], INVALIDATED, a["reasons"][0])
            continue
        if conf is None or a["state"] not in (arming.WAITING, arming.ENTRY):
            if prev and not prev.get("consumed"):
                say(coin, prev["id"], EXPIRED)
            continue
        if prev and prev["id"] != conf["id"] and not prev.get("consumed"):
            say(coin, prev["id"], REPLACED)
        same = prev if prev and prev["id"] == conf["id"] else None
        if same is None:
            say(coin, conf["id"], ARMED)
        entry = {"id": conf["id"], "confirmed_ms": conf["confirmed_ms"],
                 #: NO WAIT COUNTED (§ 3): no end by candles — its Setup's failure, a newer one, its invalidation end it
                 "until_ms": _NO_END if n is None else conf["confirmed_ms"] + n * cf.STEP[tf],
                 "consumed": bool(same and same.get("consumed"))}
        if not entry["consumed"] and consumed(coin, conf["id"]):
            entry["consumed"] = True
            say(coin, conf["id"], CONSUMED)
        new[coin] = entry
    _write(root, d["id"], {"version": d["version"], "sha256": doc.fingerprint(d), "close_ms": close_ms, "markets": new,
                           "pending": waiting})
    _note(root, events)
    return events


def retire(root, running: dict, *, close_ms: int) -> list:
    """Deactivate, or Apply of another version (§3.4): the waits of a version no longer in service fall, « version
    retired », its file removed — the version in service arms from its own closes."""
    d = Path(root) / "recommendations" / DIR
    events = []
    for p in sorted(d.glob("*.json")) if d.exists() else []:
        got = load(root, p.stem)
        if got is not None and running.get(p.stem) == got.get("version"):
            continue
        for coin, m in sorted(((got or {}).get("markets") or {}).items()):
            if not m.get("consumed"):
                events.append({"close_ms": close_ms, "close": rec.iso(close_ms), "strategy": p.stem,
                               "version": got.get("version"), "coin": coin, "configuration": m["id"], "event": RETIRED})
        p.unlink()
    _note(root, events)
    return events
