"""THE STRATEGY STORE (mandate §4): versions and drafts as files, under the editor's root
(`<OI_MOMENTUM_DIR>/strategies/`), the specialists store's mechanics
(`openinterests.specialists.store`):

    <id>/strategy.json   identity: id, name, created_at
    <id>/v<n>.json       a version, immutable: the document and its rules' sha256
    <id>/draft.json      one per strategy, rewritten on each edit, removed on save
    <id>/draft.prev.json the draft before the last edit (or none), for one Undo; removed on save

A VERSION IS NEVER REWRITTEN: saving a draft writes the next version, and saving one
whose rules are its base version's writes none. Momentum's versions are exported from
the code once (`seed`). Which version RUNS is the engine's, never the store's: today
Momentum v4 (`RUNNING`); nothing saved here runs.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from . import document as doc
from . import momentum

ROOT_NAME = "strategies"
#: THE ONE STRATEGY THAT RUNS, AND ITS VERSION — read from the engine, never chosen here.
RUNNING = {momentum.ID: max(momentum.DATES)}
_ID = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")


class StoreRefusal(Exception):
    """An operation refused before anything is written."""


def _write(path: Path, obj, *, new: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if new and path.exists():
        raise StoreRefusal(f"{path.name} already exists — a version is never rewritten")
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=1) + "\n")
    os.replace(tmp, path)


def _read(path: Path):
    return json.loads(path.read_text()) if path.exists() else None


#: The generic draft page (strategies/edit/) and the editor's routes (/api/strategies/<verb>)
RESERVED = frozenset({"edit", "new", "preview", "levels"})


def _dir(root, ident: str) -> Path:
    if not isinstance(ident, str) or not _ID.match(ident) or not 3 <= len(ident) <= 40:
        raise StoreRefusal("a strategy id is 3 to 40 lowercase letters, digits and single hyphens")
    return Path(root) / ROOT_NAME / ident


def seed(root) -> list:
    """Momentum's versions exported once; the ones already written are left as they are."""
    d = _dir(root, momentum.ID)
    if not (d / "strategy.json").exists():
        _write(d / "strategy.json", {"id": momentum.ID, "name": momentum.NAME,
                                     "created_at": momentum.DATES[1]}, new=True)
    written = []
    for v in momentum.versions():
        path = d / f"v{v['version']}.json"
        if not path.exists():
            _write(path, dict(v, sha256=doc.fingerprint(v)), new=True)
            written.append(v["version"])
    return written


def strategies(root) -> list:
    base = Path(root) / ROOT_NAME
    return [_read(p) for p in sorted(base.glob("*/strategy.json"))] if base.exists() else []


def versions(root, ident) -> list:
    d = _dir(root, ident)
    nums = sorted(int(m.group(1)) for p in d.glob("v*.json") if (m := re.fullmatch(r"v(\d+)\.json", p.name)))
    return [_read(d / f"v{n}.json") for n in nums]


def load(root, ident, n) -> dict:
    v = _read(_dir(root, ident) / f"v{int(n)}.json")
    if v is None:
        raise StoreRefusal(f"{ident} has no version {n}")
    return v


def draft(root, ident) -> "dict | None":
    return _read(_dir(root, ident) / "draft.json")


def _identity(root, ident) -> dict:
    s = _read(_dir(root, ident) / "strategy.json")
    if s is None:
        raise StoreRefusal(f"no strategy {ident!r}")
    return s


def create(root, *, ident: str, name: str, rules: dict, now: str) -> dict:
    """A new strategy, its first rules as a draft: saving it writes its version 1."""
    d = _dir(root, ident)
    if ident in RESERVED:
        raise StoreRefusal(f"{ident!r} is reserved: it names a page or a route")
    if (d / "strategy.json").exists():
        raise StoreRefusal(f"strategy {ident!r} already exists")
    if not isinstance(name, str) or not name.strip():
        raise StoreRefusal("a strategy needs a name")
    first = dict(doc.rules(rules) if "selection" in rules else rules, schema=doc.SCHEMA, id=ident,
                 name=name.strip(), version=1, from_version=None, created_at=now, rules_text="")
    errors = doc.validate(first, editable=True)
    if errors:
        raise StoreRefusal("; ".join(errors))
    _write(d / "strategy.json", {"id": ident, "name": name.strip(), "created_at": now}, new=True)
    _write(d / "draft.json", first)
    return first


def edit(root, ident, *, rules: dict, rules_text: str = "", now: str) -> dict:
    """The strategy's one draft, from its latest version (or its draft), with these rules."""
    ident_doc = _identity(root, ident)
    vs = versions(root, ident)
    base = vs[-1]["version"] if vs else None
    n = (base or 0) + 1
    d = dict(doc.rules(rules), schema=doc.SCHEMA, id=ident, name=ident_doc["name"], version=n,
             from_version=base, created_at=now, rules_text=rules_text)
    #: AN OLD « 6 PLANS » NEVER RE-APPLIES (Vincent, 2026-10-08): a draft never carries the cap
    d["risk"] = {k: v for k, v in d["risk"].items() if k != "plans_per_detection"}
    errors = doc.validate(d, editable=True)
    if errors:
        raise StoreRefusal("; ".join(errors))
    #: ONE STEP BACK (usability mandate §2.3): the draft as it was, or none
    _write(_dir(root, ident) / "draft.prev.json", {"draft": draft(root, ident)})
    _write(_dir(root, ident) / "draft.json", d)
    return d


def can_undo(root, ident) -> bool:
    return (_dir(root, ident) / "draft.prev.json").exists()


def undo(root, ident) -> "dict | None":
    """The draft before the last edit, back (None: there was no draft); refused when nothing
    is kept — one step only."""
    prev = _read(_dir(root, ident) / "draft.prev.json")
    if prev is None:
        raise StoreRefusal("nothing to undo")
    if prev["draft"] is None:
        (_dir(root, ident) / "draft.json").unlink(missing_ok=True)
    else:
        _write(_dir(root, ident) / "draft.json", prev["draft"])
    (_dir(root, ident) / "draft.prev.json").unlink()
    return prev["draft"]


def discard(root, ident) -> None:
    for name in ("draft.json", "draft.prev.json"):
        path = _dir(root, ident) / name
        if path.exists():
            path.unlink()


def save(root, ident, *, now: str) -> dict:
    """The version holding the draft's rules: its base version when nothing changed (no new
    version), else the next one. The draft is removed either way."""
    d = draft(root, ident)
    if d is None:
        raise StoreRefusal(f"{ident} has no draft to save")
    vs = versions(root, ident)
    if vs and doc.fingerprint(vs[-1]) == doc.fingerprint(d):
        discard(root, ident)
        return vs[-1]
    n = (vs[-1]["version"] + 1) if vs else 1
    v = dict(d, version=n, from_version=vs[-1]["version"] if vs else None, created_at=now)
    doc.check(v, editable=True)
    _write(_dir(root, ident) / f"v{n}.json", dict(v, sha256=doc.fingerprint(v)), new=True)
    discard(root, ident)
    return load(root, ident, n)


# -- the last preview, attached to what it simulated (Strategy Builder v2 mandate §2.3) ---------

def record_preview(root, ident, snapshot: dict) -> None:
    """Keep the last preview with what it simulated: the document's fingerprint, whether it
    was the draft or a version, its sample, its instants and its result."""
    _write(_dir(root, ident) / "preview.json", snapshot)


def preview_state(root, ident) -> dict:
    """{"preview": the last one or None, "fresh": bool, "stale": why it is outdated or None}:
    outdated once the draft changed, once a version was saved after it (never shown as that
    version's result), once a draft was started after a version's preview."""
    snap = _read(_dir(root, ident) / "preview.json")
    if snap is None:
        return {"preview": None, "fresh": False, "stale": None}
    d, vs = draft(root, ident), versions(root, ident)
    latest = vs[-1]["version"] if vs else None
    if snap["on"] == "draft":
        why = (None if d is not None and doc.fingerprint(d) == snap["fingerprint"] else
               "the settings changed after this simulation" if d is not None else
               f"the draft was saved or discarded after it; v{latest} was never simulated as such")
    else:
        n = int(snap["on"].lstrip("v"))
        why = ("the draft changed after this simulation of v{n}".format(n=n) if d is not None else
               None if latest == n else f"v{latest} was saved after it")
    return {"preview": snap, "fresh": why is None, "stale": why}


# -- archive and restore (Strategy Builder v3 mandate §8.1) -----------------------------------

def archive(root, ident, *, now: str) -> dict:
    """Out of the list, never erased: its versions, its preview, its pages and the origin of
    its plans stay. The strategy in service is never archived directly."""
    if ident in RUNNING:
        raise StoreRefusal("the strategy in service cannot be archived: deactivating it is a separate decision")
    s = _identity(root, ident)
    _write(_dir(root, ident) / "strategy.json", dict(s, archived_at=now))
    return dict(s, archived_at=now)


def restore(root, ident) -> dict:
    s = {k: v for k, v in _identity(root, ident).items() if k != "archived_at"}
    _write(_dir(root, ident) / "strategy.json", s)
    return s


def archived(root, ident) -> bool:
    return "archived_at" in _identity(root, ident)
