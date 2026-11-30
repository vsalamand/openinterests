"""THE RULES AND PARAMETERS OF A TRADING SYSTEM, ONE FILE PER VERSION (lot C2, framing
`openinterests-reviews/77-trade-like-a-machine/v2/17-checkpoint-final.md` §5 and Annexe C):

    ideas/systems/<system_id>/v<n>.json     a version: its rules, its parameters, its sha256

The strategy store's shape (`ideas/strategies/store.py`: id, version, sha256), nothing generic: the engine reads its
numbers from this file and never from its code. A RELEASED VERSION IS IMMUTABLE: changing a value — any value, a note
included — makes the next version file, `v<n+1>.json`, with its own pin below. A version file whose content no longer
hashes to its pin is refused at load, so a rewritten file never runs silently.

THE FINGERPRINT is the strategy store's canonical form (`strategies.document.fingerprint`: sorted keys, no spaces,
UTF-8) over the whole file but its own `sha256` field.

Each parameter is `{"value": ..., "origin": ...}` under the section of `03-specifications-des-moteurs.md` that names
it (`conventions`, `M1` to `M9`); `origin` is the specification's mark ([S n] the source, [A] its adaptation), and a
`note` says what the specification leaves open.

This module reads files only: it imports no order, account or execution module.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

DIR = Path(__file__).with_name("systems")
SCHEMA = "system-rules/1"

#: THE RELEASED VERSIONS, PINNED BY THEIR SHA256: a version is added here once, never changed — a new value is a new
#: version (17-checkpoint-final.md, O31: « toute modification fait une nouvelle version »)
PINNED = {
    "rdt-swing": {1: "de3edc3aeecb0d7315cff734108402bede3e06e2f9b7d51174302148f424934a"},
    #: Break / Bounce (`ideas/hypotheses.py`; openinterests-reviews 81, SPEC-HYPOTHESES.md and O56-O58.md)
    "break-bounce": {1: "b198c9fd101d748264126a0b100d437e2cdc4e88e559706d0f48d341ad1a4bd1"},
}

_ID = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")          # the strategy store's id (`store._ID`)


class RulesRefusal(Exception):
    """A version that cannot be read as released: absent, unpinned, or rewritten."""


def fingerprint(doc: dict) -> str:
    """sha256 of the version in a canonical form, its own `sha256` field aside."""
    body = {k: v for k, v in doc.items() if k != "sha256"}
    canon = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(canon.encode()).hexdigest()


def versions(system_id: str, *, where: Path = DIR) -> list:
    """The version numbers of the system's files, in order."""
    d = _dir(system_id, where)
    return sorted(int(m.group(1)) for p in d.glob("v*.json") if (m := re.fullmatch(r"v(\d+)\.json", p.name)))


def load(system_id: str, version: int, *, where: Path = DIR) -> dict:
    """The version as released: refused when its file is absent, names another system or version, is not pinned, or
    no longer hashes to its pin."""
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        raise RulesRefusal("a version is a number from 1")
    path = _dir(system_id, where) / f"v{version}.json"
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise RulesRefusal(f"{system_id} has no version {version}") from None
    if not isinstance(doc, dict) or (doc.get("schema"), doc.get("id"), doc.get("version")) != (SCHEMA, system_id,
                                                                                               version):
        raise RulesRefusal(f"{path.name} is not {system_id} version {version}")
    pin = PINNED.get(system_id, {}).get(version)
    if pin is None:
        raise RulesRefusal(f"{system_id} v{version} is not pinned: a version runs only once released")
    got = fingerprint(doc)
    if got != pin or doc.get("sha256") != pin:
        raise RulesRefusal(f"{system_id} v{version} was rewritten (sha256 {got}, pinned {pin}): "
                           "a released version is immutable — a new value makes a new version")
    return doc


def latest(system_id: str, *, where: Path = DIR) -> dict:
    """The system's last released version."""
    vs = versions(system_id, where=where)
    if not vs:
        raise RulesRefusal(f"{system_id} has no version")
    return load(system_id, vs[-1], where=where)


def valid_id(system_id) -> bool:
    return isinstance(system_id, str) and bool(_ID.match(system_id)) and 3 <= len(system_id) <= 40


def _dir(system_id, where) -> Path:
    if not valid_id(system_id):
        raise RulesRefusal("a system id is 3 to 40 lowercase letters, digits and single hyphens")
    return Path(where) / system_id
