"""THE SYSTEM REGISTRY (lot C2, framing `openinterests-reviews/77-trade-like-a-machine/v2/17-checkpoint-final.md` §5;
`03-specifications-des-moteurs.md` M9 « Le registre »): what a trading system computed at each close, written once and
never erased, under

    <root>/system-registry/<system_id>.jsonl          one JSON line per record, appended

— the observed records' shape (`ideas/observed.py`), under the state root that the daily backup copies
(`scripts/machine/state_backup.py`). Unlike the ideas' book, which forgets an idea 30 days after its end, nothing here
is ever rewritten nor removed: this module only appends, and offers no other write.

EVERY LINE CARRIES ITS IDENTITY, or none of the lines is written:
- `system_id`, `version` and `sha256`: a released version of the system's rules (`ideas/system_rules.py`), whose pin
  the sha256 must be;
- `setup_id`: one of that version's setups, or null. Null means the line is about no setup: a market state (M1) is
  judged per reference, before any setup exists, so it is always null; a selection line (M2 boxes, M4 reasons) is
  null until a configuration gives the asset a setup (M3), then names it; a plan, its cancellation, a signal, a
  non-fill, a policy step and an end are always a setup's, never null;
- `mode`: one of its version's `modes` — RDT Swing's `relative-strength` or `absolute-trend` on every line (03,
  conventions: « Chaque ligne du registre porte le mode ») —, null for a system without modes (Break / Bounce);
- `kind`, one of `KINDS`; `close_ms`, the close the line judges (the reference instant, passed in, never the clock's).

THEORETICAL ONLY: no kind is an executed result. A user's orders and fills stay in his Journal; they never share this
table. Written by the system's computation alone: this module imports no order, account or execution module.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
from pathlib import Path

from . import system_rules

DIR = "system-registry"
SCHEMA = "system-registry/1"
MODES = ("relative-strength", "absolute-trend")
#: THE KINDS 03 M9 LISTS, and what their `setup_id` is: False never a setup (null), True always one, None either
KINDS = {"market": False, "selection": None, "plan": True, "cancel": True, "signal": True, "unfilled": True,
         "step": True, "end": True,
         #: A TRADE HYPOTHESIS'S BIRTH AND EACH CHANGE OF ITS STATE (`ideas/hypotheses.py`; SPEC-HYPOTHESES.md §4,
         #: « Mémoire minimale »): always a scenario's, its setup
         "hypothesis": True}


class RegistryRefusal(Exception):
    """A line refused: nothing of its batch is written."""


def path(root, system_id: str) -> Path:
    if not system_rules.valid_id(system_id):                # the store's id rule, before a path is built of it
        raise RegistryRefusal("a system id is 3 to 40 lowercase letters, digits and single hyphens")
    return Path(root) / DIR / f"{system_id}.jsonl"


def _checked(line) -> dict:
    if not isinstance(line, dict):
        raise RegistryRefusal("a registry line is an object")
    missing = [k for k in ("system_id", "version", "sha256", "setup_id", "mode", "kind", "close_ms") if k not in line]
    if missing:
        raise RegistryRefusal(f"a registry line without its identity: {', '.join(missing)} missing")
    try:
        rules = system_rules.load(line["system_id"], line["version"])
    except system_rules.RulesRefusal as exc:
        raise RegistryRefusal(f"a registry line names no released version: {exc}") from None
    if line["sha256"] != rules["sha256"]:
        raise RegistryRefusal(f"{line['system_id']} v{line['version']} is sha256 {rules['sha256']}, "
                              f"not {line['sha256']}")
    kind = line["kind"]
    if kind not in KINDS:
        raise RegistryRefusal(f"no registry line is a {kind!r}: the kinds are {', '.join(KINDS)}")
    setup = line["setup_id"]
    if setup is not None and setup not in rules["setups"]:
        raise RegistryRefusal(f"{setup!r} is not a setup of {line['system_id']} v{line['version']}")
    if KINDS[kind] is True and setup is None:
        raise RegistryRefusal(f"a {kind} line is a setup's: its setup_id cannot be null")
    if KINDS[kind] is False and setup is not None:
        raise RegistryRefusal(f"a {kind} line is about no setup: its setup_id is null")
    #: THE MODES ARE THE VERSION'S (`modes` of its rules file): a system without modes writes a null mode
    modes = tuple(rules.get("modes") or ())
    if not modes and line["mode"] is not None:
        raise RegistryRefusal(f"{line['system_id']} has no mode: a line's mode is null")
    if modes and line["mode"] not in modes:
        raise RegistryRefusal(f"a registry line's mode is one of {', '.join(modes)}")
    c = line["close_ms"]
    if not isinstance(c, int) or isinstance(c, bool) or c <= 0:
        raise RegistryRefusal("a registry line's close_ms is the instant it judges, in milliseconds")
    return dict(line, schema=SCHEMA)


def _text(line: dict) -> str:
    #: ASCII ON DISK: no byte to tear inside a character, no U+2028 or U+0085 for a reader to split a line on
    return json.dumps(line, sort_keys=True, ensure_ascii=True, allow_nan=False, separators=(",", ":"))


def append(root, lines: list) -> int:
    """Appends the lines, each to its system's file, after every one of them is checked: a single refusal writes
    none. Returns how many were written.

    ONCE, BY ITS ID (« une clôture rejouée rend les mêmes lignes »): every line carries an `id` — the one its writer
    gave (a theoretical trade's line: system, version, signal, event), else the sha256 of its content. A line whose
    `id` is already written with the same content is not written again, so that a close replayed adds nothing;
    written with another content, it is refused with its batch — a replay that disagrees never lands over it, nor
    beside it. That refusal needs an `id` its writer gave: a line known by its content alone that differs is another
    line, written beside the first. A result that becomes known later is another event, under its own id (a
    theoretical trade's `end_not_evaluable`, then its `end`): it is written beside, never over.

    ONE WRITER AT A TIME: the system's file is locked from the read of what is written to the write."""
    batch = {}
    for line in lines:
        got = _checked(line)
        if "id" in got and (not isinstance(got["id"], str) or not got["id"]):
            raise RegistryRefusal("a registry line's id is a non-empty string")
        try:
            if "id" not in got:
                got["id"] = "sha256:" + hashlib.sha256(_text(got).encode()).hexdigest()
            text = _text(got)
        except (TypeError, ValueError) as exc:
            raise RegistryRefusal(f"a registry line is plain JSON: {exc}") from None
        batch.setdefault(got["system_id"], []).append((got["id"], text))
    #: ONE WRITER AT A TIME, FROM THE READ TO THE WRITE: each system's file is locked (`flock`, exclusive) before what
    #: is written is read, so that two writers replaying one close never both find it unwritten
    fds = {}
    try:
        for system_id in sorted(batch):
            p = path(root, system_id)
            p.parent.mkdir(parents=True, exist_ok=True)
            #: O_APPEND, NEVER A TRUNCATION: what is there stays byte for byte
            fds[system_id] = os.open(p, os.O_RDWR | os.O_APPEND | os.O_CREAT, 0o644)
            fcntl.flock(fds[system_id], fcntl.LOCK_EX)
        out = {}
        for system_id, got in sorted(batch.items()):
            seen = {x["id"]: _text(x) for x in read(root, system_id) if isinstance(x, dict) and "id" in x}
            for line_id, text in got:
                known = seen.get(line_id)
                if known is not None:
                    if known != text:
                        raise RegistryRefusal(f"{line_id} is already written with another content: a replay that "
                                              "disagrees is never written")
                    continue
                seen[line_id] = text
                out.setdefault(system_id, []).append(text + "\n")
        for system_id, texts in sorted(out.items()):
            fd = fds[system_id]
            #: a line torn by a crash is closed by a newline first, never repaired, so that the next line starts whole
            size = os.fstat(fd).st_size
            torn = size > 0 and os.pread(fd, 1, size - 1) != b"\n"
            data = (("\n" if torn else "") + "".join(texts)).encode()
            while data:                                  # a short write is finished, never lost in silence
                data = data[os.write(fd, data):]
            os.fsync(fd)
    finally:
        for fd in fds.values():
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)
    return sum(len(t) for t in out.values())


def read(root, system_id: str) -> list:
    """The system's lines, in the order written; a line torn by a crash is not one."""
    p = path(root, system_id)
    out = []
    #: BYTES, SPLIT ON NEWLINES ONLY: a torn line — whatever its bytes — is skipped alone, never the file
    for x in (p.read_bytes().split(b"\n") if p.exists() else []):
        try:
            out.append(json.loads(x.decode("utf-8")))
        except ValueError:                               # UnicodeDecodeError and JSONDecodeError alike
            continue
    return out
