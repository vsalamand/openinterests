"""THE ARMED MARKETS AND THEIR CYCLE (timeframe mandate §3.2–§3.4, §4): which markets a version's configuration is
armed on — so that a pass where only the entry's unit closed reads those markets alone — and the cycle's record:
armed, replaced, expired, invalidated, consumed, version retired.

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
ARMED, REPLACED, EXPIRED, INVALIDATED, CONSUMED, RETIRED = (
    "armed", "replaced", "expired", "invalidated", "consumed", "version retired")


def _path(root, ident: str) -> Path:
    return Path(root) / "recommendations" / DIR / f"{ident}.json"


def load(root, ident: str) -> "dict | None":
    try:
        got = json.loads(_path(root, ident).read_text())
        return got if isinstance(got, dict) and isinstance(got.get("markets"), dict) else None
    except (OSError, ValueError):
        return None


def markets(root, d: dict) -> list:
    """The markets the version `d` is armed on, its configurations not consumed; none for another version's file."""
    got = load(root, d["id"])
    if not got or got.get("version") != d["version"]:
        return []
    return sorted(c for c, m in got["markets"].items() if not m.get("consumed"))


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
    n = int(e["wait"]) if e["kind"] == "trigger" else 1
    old = load(root, d["id"])
    old = old["markets"] if old and old.get("version") == d["version"] else {}
    new, events = {}, []

    def say(coin, cid, what, why=None):
        events.append(dict({"close_ms": close_ms, "close": rec.iso(close_ms), "strategy": d["id"], "version": d["version"],
                            "coin": coin, "configuration": cid, "event": what}, **({"why": why} if why else {})))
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
                 "until_ms": conf["confirmed_ms"] + n * cf.STEP[tf], "consumed": bool(same and same.get("consumed"))}
        if not entry["consumed"] and consumed(coin, conf["id"]):
            entry["consumed"] = True
            say(coin, conf["id"], CONSUMED)
        new[coin] = entry
    _write(root, d["id"], {"version": d["version"], "sha256": doc.fingerprint(d), "close_ms": close_ms, "markets": new})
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
