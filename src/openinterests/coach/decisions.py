"""VINCENT'S ANSWERS TO THE WEEK'S QUESTION (99-pre-order-review-s5, screen 3, Vincent 2026-12-20: « Oui je valide »;
technical design 2.6.0, AD-103): `<root>/<network>/coach/<person>/decisions.json`, `{"v": 1, "decisions": {unit:
{kind, answer, state, at_ms, message_id, since, before}}}`, one decision per unit (a fact and a horizon,
`coach.effects.unit`).

- `state` the row's state his press asked for, « shown » or « trace » (« Show », « Keep orange »: shown; « Hide »,
  « Keep hidden »: trace): a decision pins it, whatever the packaged row or an earlier answer left. `before` the
  decision a question asked again replaced, restored by « Change answer » on that question (one level).

- WRITTEN BY ONE WRITER, the approval service at his press (`coach.question.press`), under its press lock, in one step
  (a part file, then `os.replace`); READ by the night (`coach.night.person_pass`), which applies only the decisions
  recorded before its own cut-off.
- THE CUT-OFF is 00:20 UTC, the night's start: an answer reads « from <the UTC day of the next cut-off> ».
- `kind` the proposal's (« trace costs », PO-REQ-92; « to trace », PO-REQ-94), `answer` « y » (the proposal: Show,
  Hide) or « n » (Keep), `since` whether its message already reads « since » (AD-102).
- AN UNREADABLE FILE IS SAID (`Unreadable`), never read as « no decision »: a press refuses to write over it, the
  night keeps the version's own decisions.

Pure but for the file. Imports nothing of the orders, the execution, the accounts or the app."""
from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path

FILE = "decisions.json"
V = 1
KINDS = ("trace costs", "to trace")
ANSWERS = ("y", "n")
SHOWN, TRACE = "shown", "trace"
#: THE STATE EACH PRESS ASKS FOR: « Show » / « Keep hidden » on a trace row, « Hide » / « Keep orange » on a shown one
STATES = {("trace costs", "y"): SHOWN, ("trace costs", "n"): TRACE, ("to trace", "y"): TRACE,
          ("to trace", "n"): SHOWN}
DAY_MS = 86_400_000
#: THE NIGHT'S START (`deploy/openinterests-night.timer`, 00:20 UTC)
CUTOFF_MS = 20 * 60_000


class Unreadable(Exception):
    """`decisions.json` present but not a decisions file."""


def path(person_dir) -> Path:
    return Path(person_dir) / FILE


def _valid(d, nested: bool = True) -> bool:
    if not (isinstance(d, dict) and d.get("kind") in KINDS and d.get("answer") in ANSWERS
            and d.get("state") == STATES[(d["kind"], d["answer"])] and type(d.get("at_ms")) is int
            and type(d.get("message_id")) is int and isinstance(d.get("since"), bool)):
        return False
    before = d.get("before")
    return before is None or (nested and _valid(before, nested=False) and before.get("before") is None)


def read(person_dir) -> dict:
    """The file, `{"v": 1, "decisions": {}}` when absent; `Unreadable` when it is not one."""
    try:
        text = path(person_dir).read_text(encoding="utf-8")
    except FileNotFoundError:
        return {"v": V, "decisions": {}}
    except OSError as exc:
        raise Unreadable(type(exc).__name__) from None
    try:
        doc = json.loads(text)
    except ValueError:
        raise Unreadable("not JSON") from None
    if not isinstance(doc, dict) or doc.get("v") != V or not isinstance(doc.get("decisions"), dict) \
            or not all(isinstance(u, str) and "@" in u and _valid(d) for u, d in doc["decisions"].items()):
        raise Unreadable("not a decisions file")
    return doc


def write(person_dir, doc: dict) -> None:
    """THE FILE REPLACED IN ONE STEP: a part file, then `os.replace` (never a torn file under the night's read)."""
    folder = Path(person_dir)
    folder.mkdir(parents=True, exist_ok=True)
    target = path(folder)
    part = target.with_name(f".{FILE}.{os.getpid()}")
    part.write_text(json.dumps(doc, sort_keys=True, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(part, target)


def answer(doc: dict, unit: str, *, kind: str, answer: str, at_ms: int, message_id: int) -> dict:
    """`doc` with `unit`'s decision recorded for the question `message_id` (a new document; `ValueError` on a kind or an
    answer it does not know). A decision on an earlier question of the unit is kept as `before`."""
    if kind not in KINDS or answer not in ANSWERS:
        raise ValueError(f"no such decision: {kind} {answer}")
    out = {"v": V, "decisions": dict(doc.get("decisions") or {})}
    old = out["decisions"].get(unit)
    before = (dict(old, before=None) if old and old["message_id"] != int(message_id)
              else (old or {}).get("before"))
    out["decisions"][unit] = {"kind": kind, "answer": answer, "state": STATES[(kind, answer)], "at_ms": int(at_ms),
                              "message_id": int(message_id), "since": False, "before": before}
    return out


def erase(doc: dict, unit: str) -> dict:
    """« Change answer »: `unit`'s decision replaced by the one it replaced (`before`), else none."""
    out = {"v": V, "decisions": {u: d for u, d in (doc.get("decisions") or {}).items() if u != unit}}
    before = ((doc.get("decisions") or {}).get(unit) or {}).get("before")
    if before:
        out["decisions"][unit] = dict(before, before=None)
    return out


def cutoff_before(t_ms: int) -> int:
    """The last cut-off at or before `t_ms`."""
    day = int(t_ms) // DAY_MS * DAY_MS
    return day + CUTOFF_MS if int(t_ms) >= day + CUTOFF_MS else day - DAY_MS + CUTOFF_MS


def cutoff_after(t_ms: int) -> int:
    """The first cut-off strictly after `t_ms`: the night that applies an answer recorded at `t_ms`."""
    return cutoff_before(t_ms) + DAY_MS


def day(t_ms: int) -> str:
    """« Mar 2 »: a cut-off's UTC day, as the answer's line says it."""
    d = dt.datetime.fromtimestamp(int(t_ms) / 1000, dt.timezone.utc)
    return f"{d:%b} {d.day}"


def applied(doc: dict, now_ms: int) -> dict:
    """THE DECISIONS A NIGHT STARTED AT `now_ms` APPLIES: those recorded before its own cut-off, `{unit: {kind, state,
    at_ms}}`; a decision recorded after it, its `before` when it has one (the earlier answer stays in force until the
    night that applies the new one)."""
    cut = cutoff_before(now_ms)
    out = {}
    for u, d in sorted((doc.get("decisions") or {}).items()):
        d = d if d["at_ms"] < cut else d.get("before")
        if d and d["at_ms"] < cut:
            out[u] = {"kind": d["kind"], "state": d["state"], "at_ms": d["at_ms"]}
    return out
