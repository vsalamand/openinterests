#!/usr/bin/env python3
"""THE INCIDENT REGISTER — technical errors detected, analysed and followed to their resolution.

    python scripts/machine/incidents.py list
    python scripts/machine/incidents.py note <unit> "<what the analysis found>"
    python scripts/machine/incidents.py resolve <unit> "<what resolved it: a commit, a change>"

Vincent, 2026-11-03 (manual trade mandate §0septies.6): « Telegram : recommandations uniquement sur Testnet. […] Les
erreurs techniques sont détectées, analysées et suivies jusqu'à résolution ; les enregistrer sans les examiner ne
suffit pas. » A failed unit (`momentum_unit_alert.py`) and a trader that stopped answering (`momentum_trader_watch.py`)
append their incident to `$OI_ALERT_STATE/incidents.jsonl`. This reads it: an incident is a unit's failures since its
last resolution; it stays OPEN until a resolution is written with its words, and a failure after it opens it again.
Each analysis is noted beside it. Nothing here restarts, changes or sends anything.
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

REGISTER = Path(os.environ.get("OI_ALERT_STATE") or "/var/lib/openinterests/alerts") / "incidents.jsonl"


def _rows(reg: Path) -> list:
    try:
        lines = reg.read_text().splitlines()
    except OSError:
        return []
    out = []
    for raw in lines:
        try:
            out.append(json.loads(raw))
        except ValueError:
            continue
    return out


def open_incidents(reg: Path = REGISTER) -> list:
    """Each unit's failures since its last resolution, oldest first by their first failure: `{unit, name, count,
    first_ms, last_ms, last_error, last_text, analysis}`."""
    groups: dict = {}
    for r in _rows(reg):
        unit = r.get("unit")
        if not unit:
            continue
        event = r.get("event")
        if event == "resolved":
            groups.pop(unit, None)
            continue
        if event == "analysis":
            if unit in groups:
                groups[unit]["analysis"].append(r.get("note") or "")
            continue
        g = groups.setdefault(unit, {"unit": unit, "name": r.get("name") or unit, "count": 0, "first_ms": r["at_ms"],
                                     "last_ms": r["at_ms"], "last_error": None, "last_text": "", "analysis": []})
        g["count"] += 1
        g["last_ms"] = r["at_ms"]
        g["last_error"] = r.get("error") or g["last_error"]
        g["last_text"] = r.get("text") or g["last_text"]
    return sorted(groups.values(), key=lambda g: g["first_ms"])


def _append(reg: Path, row: dict) -> None:
    reg.parent.mkdir(parents=True, exist_ok=True)
    with reg.open("a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def _utc(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def main(argv=None, *, reg: Path = REGISTER, clock=time.time) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] not in ("list", "note", "resolve"):
        print(__doc__, file=sys.stderr)
        return 2
    if argv[0] == "list":
        found = open_incidents(reg)
        for g in found:
            print(f"OPEN {g['unit']} · {g['count']} failure{'s' if g['count'] != 1 else ''} · "
                  f"{_utc(g['first_ms'])} → {_utc(g['last_ms'])}")
            print(f"     last: {g['last_text']}" + (f" · {g['last_error']}" if g["last_error"] else ""))
            for note in g["analysis"]:
                print(f"     analysis: {note}")
        print(f"{len(found)} open incident{'s' if len(found) != 1 else ''}")
        return 0
    if len(argv) != 3 or not argv[2].strip():
        print(f"{argv[0]}: a unit and its words", file=sys.stderr)
        return 2
    unit, words = argv[1], argv[2].strip()
    if unit not in {g["unit"] for g in open_incidents(reg)}:
        print(f"{unit}: no open incident", file=sys.stderr)
        return 2
    event = "analysis" if argv[0] == "note" else "resolved"
    _append(reg, {"at_ms": int(clock() * 1000), "unit": unit, "event": event, "note": words})
    print(f"{unit}: {event} noted")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
