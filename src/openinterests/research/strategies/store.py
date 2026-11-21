"""THE STRATEGY STORE (mandate §4): versions and drafts as files, under the editor's root
(`<OI_MOMENTUM_DIR>/strategies/`), the specialists store's mechanics
(`openinterests.specialists.store`):

    <id>/strategy.json   identity: id, name, created_at
    <id>/v<n>.json       a version, immutable: the document and its rules' sha256
    <id>/draft.json      one per strategy, rewritten on each edit, removed on save

A VERSION IS NEVER REWRITTEN: saving a draft writes the next version, and saving one
whose rules are its base version's writes none. Momentum's versions are exported from
the code once (`seed`). Which version RUNS is the engine's, never the store's: today
the activation register's (`running`, activation mandate §2.1).
"""
from __future__ import annotations

import json
import os
import functools
import re
from pathlib import Path

from . import document as doc
from . import momentum

ROOT_NAME = "strategies"
REGISTER = "activations.jsonl"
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


#: The generic draft page (watchlist/edit/) and the editor's routes (/api/strategies/<verb>)
#: « manual » names the manual trades' proposals (`recommendations_telegram.MANUAL_KEY`): no strategy takes it
#: « archived » and « counts » name the library's Archived page and the picker's counts (Strategies, lot 4); « library »
#: the library's address (Strategies › Ideas mandate §2)
RESERVED = frozenset({"edit", "new", "preview", "levels", "manual", "archived", "counts", "page", "library"})


def _dir(root, ident: str) -> Path:
    if not isinstance(ident, str) or not _ID.match(ident) or not 3 <= len(ident) <= 40:
        raise StoreRefusal("a strategy id is 3 to 40 lowercase letters, digits and single hyphens")
    return Path(root) / ROOT_NAME / ident


SEEDED = ".seeded"


def seed(root) -> list:
    """Momentum's versions exported from the code. THE STORE IS SEEDED ONCE (activation mandate
    §2.1b): after its first initialisation, recorded, a strategy archived or removed is never
    written back — Momentum's identity is never recreated; a version the code adds is exported
    only into Momentum's identity still present and not archived."""
    base = Path(root) / ROOT_NAME
    d = _dir(root, momentum.ID)
    first = not (base / SEEDED).exists()
    if first and not (d / "strategy.json").exists():
        _write(d / "strategy.json", {"id": momentum.ID, "name": momentum.NAME,
                                     "created_at": momentum.DATES[1]}, new=True)
    written = []
    if (d / "strategy.json").exists() and "archived_at" not in (_read(d / "strategy.json") or {}):
        for v in momentum.versions():
            path = d / f"v{v['version']}.json"
            if not path.exists():
                _write(path, dict(v, sha256=doc.fingerprint(v)), new=True)
                written.append(v["version"])
    if first:
        base.mkdir(parents=True, exist_ok=True)
        (base / SEEDED).write_text("the store's first initialisation; never seeded again\n")
    return written


def strategies(root) -> list:
    from openinterests.research.momentum_breakout import idea_list
    return idea_list.identities(root)


def own_names(root, but: "str | None" = None) -> set:
    """THE NAMES OF THE ACCOUNT ASKING'S STRATEGIES, casefolded, `but` one's aside (plan A6, lot 3; Vincent, 2026-11-17:
    no name unique across the library, the wallet names the author): one name, one strategy — among its own only, so
    that a name another account took is never refused, nor its strategy said to exist."""
    from openinterests.research.momentum_breakout import idea_list
    return {s["name"].casefold() for s in strategies(root) if s["id"] != but and idea_list.owns(root, s)}


def new_id(root, name: str) -> str:
    """A NEW STRATEGY'S ID, THE SERVER'S (plan A6, lot 3): its name's short form and ten random characters — never one
    the page derives, so that no id another account took is ever refused, nor its strategy said to exist."""
    import secrets
    import string
    slug = re.sub(r"[^a-z0-9]+", "-", str(name).lower()).strip("-")[:29].strip("-")
    slug = slug if slug[:1].isalpha() else f"s-{slug}"[:29].rstrip("-")    # cut, then no hyphen left at its end
    while True:
        got = f"{slug}-{''.join(secrets.choice(string.ascii_lowercase + string.digits) for _ in range(10))}"
        if not (Path(root) / ROOT_NAME / got).exists():
            return got


def simple(root, ident) -> bool:
    """A SIMPLE STRATEGY (Trade Ideas mandate §2): its latest version's — or its draft's — plan is a simple one. The
    Playbook and the Builder of today do not show it; the four parts' Builder does (lot F)."""
    from .configuration import is_simple
    vs = versions(root, ident)
    d = vs[-1] if vs else draft(root, ident)
    return bool(d) and is_simple((d.get("result") or {}).get("composition"))


def versions(root, ident) -> list:
    d = _dir(root, ident)
    nums = sorted(int(m.group(1)) for p in d.glob("v*.json") if (m := re.fullmatch(r"v(\d+)\.json", p.name)))
    return [_read(d / f"v{n}.json") for n in nums]


def load(root, ident, n) -> dict:
    v = _read(_dir(root, ident) / f"v{int(n)}.json")
    if v is None:
        raise StoreRefusal(f"{ident} has no version {n}")
    return v


def owner_asks(root) -> bool:
    """THE ACCOUNT ASKING IS THE OPERATOR (plan A6, lot 1), whose strategies are the `"user"` ones — read as the
    account's part reads it (`idea_list.owner_asks`)."""
    from openinterests.research.momentum_breakout import idea_list
    return idea_list.owner_asks(root)


#: THE ACT A REFUSED WRITE NAMES (« only its owner can archive it »)
_ACTS = {"archive": "archive", "restore": "restore", "delete": "delete", "rename": "rename", "activate": "change",
         "deactivate": "change", "observe": "change", "unobserve": "change"}


def _owners(write):
    """A WRITE OF A STRATEGY IS ITS OWNER'S ALONE (plan A6, lot 1: `owns`, strategy by strategy). Another account is told
    so of a public strategy (every saved one is, amendment 3.3); any other — never saved, archived, none — is not found,
    as a strategy that does not exist, unless the operator asks of one that does not (its own reason then, as today)."""
    @functools.wraps(write)
    def guarded(root, ident, *a, **kw):
        _dir(root, ident)
        here = (Path(root) / ROOT_NAME / ident / "strategy.json").exists()
        if not (owns(root, ident) if here else owner_asks(root)):
            from openinterests.research.momentum_breakout import idea_list
            if here and ident in idea_list.public(root):
                raise StoreRefusal(f"only its owner can {_ACTS.get(write.__name__, 'edit')} it: duplicate it to make "
                                   "your own")
            raise StoreRefusal("not found")
        return write(root, ident, *a, **kw)
    return guarded


def draft(root, ident) -> "dict | None":
    """THE STRATEGY'S ONE DRAFT — its owner's work: none for another account (`owns`)."""
    path = _dir(root, ident) / "draft.json"
    return _read(path) if path.exists() and owns(root, ident) else None


def _identity(root, ident) -> dict:
    s = _read(_dir(root, ident) / "strategy.json")
    if s is None:
        raise StoreRefusal(f"no strategy {ident!r}")
    return s


def create(root, *, ident: str, name: str, rules: dict, now: str) -> dict:
    """A new strategy, its first rules as a draft: saving it writes its version 1; its owner, the account that made it
    (plan A6, lot 1: `"user"` for the operator, else its address) — nobody asking creates nothing."""
    from openinterests.research.momentum_breakout import idea_list
    owner = idea_list.maker(root)
    if owner is None:
        raise StoreRefusal("not found")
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
    _write(d / "strategy.json", {"id": ident, "name": name.strip(), "created_at": now, "owner": owner}, new=True)
    _write(d / "draft.json", first)
    return first


@_owners
def edit(root, ident, *, rules: dict, rules_text: str = "", now: str, dry: bool = False) -> dict:
    """The strategy's one draft, from its latest version (or its draft), with these rules; `dry`, checked the same way
    and written nowhere (Playbook v15 review: a dry run refuses what its edit would refuse)."""
    ident_doc = _identity(root, ident)
    vs = versions(root, ident)
    base = vs[-1]["version"] if vs else None
    n = (base or 0) + 1
    d = dict(doc.rules(rules), schema=doc.SCHEMA, id=ident, name=ident_doc["name"], version=n,
             from_version=base, created_at=now, rules_text=rules_text)
    #: AN OLD « 6 PLANS » NEVER RE-APPLIES (Vincent, 2026-10-08): a draft never carries the cap
    if "risk" in d:                                     # a simple strategy has none (Trade Ideas mandate §8)
        d["risk"] = {k: v for k, v in d["risk"].items() if k != "plans_per_detection"}
    errors = doc.validate(d, editable=True)
    if errors:
        raise StoreRefusal("; ".join(errors))
    if not dry:
        _write(_dir(root, ident) / "draft.json", d)
    return d


def name(root, ident) -> str:
    """The strategy's name now — its identity's, which a rename changes; its versions keep theirs."""
    return _identity(root, ident)["name"]


@_owners
def rename(root, ident, new: str) -> dict:
    """A NEW NAME (Vincent, 2026-10-10): the identity and the draft take it, the id stays —
    its pages, its register and its records keep their address; saved versions are not rewritten."""
    if not isinstance(new, str) or not new.strip():
        raise StoreRefusal("a strategy needs a name")
    if len(new.strip()) > 60:
        raise StoreRefusal("60 characters at most")
    #: ONE NAME, ONE STRATEGY (Builder lot A, 2026-11-01), AMONG ITS OWNER'S (plan A6, lot 3)
    if new.strip().casefold() in own_names(root, but=ident):
        raise StoreRefusal(f"another strategy is already named {new.strip()!r}")
    s = _identity(root, ident)
    s["name"] = new.strip()
    _write(_dir(root, ident) / "strategy.json", s)
    d = draft(root, ident)
    if d is not None:
        d["name"] = new.strip()
        _write(_dir(root, ident) / "draft.json", d)
    return s


@_owners
def discard(root, ident) -> None:
    for name in ("draft.json", "draft.prev.json"):           # draft.prev.json: a former Undo's, removed
        path = _dir(root, ident) / name
        if path.exists():
            path.unlink()


#: A CRITERION THAT READS ONE SIDE ONLY (the Builder's tags, `builder_page.dirOf`)
_SIDE_OF = {"m.structure_abc": "long", "4h.structure_abc": "long", "m.breakout_high": "long", "m.breakdown_low": "short",
            "m.structure_abc_short": "short"}                 # 4h.structure_abc: Momentum's own (review of #889)


def contradiction(d: dict) -> "str | None":
    """A plan whose side is not the one its conditions read (Vincent, 2026-10-12: Ttttt, a bearish divergence
    with a Long plan) — « Divergence is Short, the plan Long » — or None."""
    from . import composition, sweep, words
    comp = composition.read(d)
    if comp is None:
        return None
    for c in d["selection"]["criteria"]:
        if c.get("enabled") is False:
            continue
        side = ({"bearish": "short", "bullish": "long"}.get(c.get("comparison")) if c["element"] == "divergence"
                else sweep.SIDE.get(c.get("comparison")) if c["element"] == "level.condition"
                else _SIDE_OF.get(c["element"]))
        if side and side != comp["direction"]:
            name = (c["comparison"].replace("_", " ").capitalize() if c["element"] == "level.condition"
                    else (words.LABELS.get(c["element"]) or (c["element"],))[0])
            return f"{name} is {side.capitalize()}, the plan {comp['direction'].capitalize()}"
    return None


@_owners
def save(root, ident, *, now: str) -> dict:
    """The version holding the draft's rules: its base version when nothing changed (no new
    version), else the next one. The draft is removed either way."""
    d = draft(root, ident)
    if d is None:
        raise StoreRefusal(f"{ident} has no draft to save")
    why = contradiction(d)
    if why:
        raise StoreRefusal(why)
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

@_owners
def record_preview(root, ident, snapshot: dict) -> None:
    """Keep the last preview with what it simulated: the document's fingerprint, whether it
    was the draft or a version, its sample, its instants and its result."""
    _write(_dir(root, ident) / "preview.json", snapshot)


@_owners
def preview_state(root, ident) -> dict:
    """{"preview": the last one or None, "fresh": bool, "stale": why it is outdated or None}:
    outdated once the draft changed, once a version was saved after it with other rules, once a
    draft was started after a version's preview. A draft's preview saved as it ran stays fresh: the
    version holds the very rules it simulated (consolidated review of the Playbook v15, 2026-10-27)."""
    snap = _read(_dir(root, ident) / "preview.json")
    if snap is None:
        return {"preview": None, "fresh": False, "stale": None}
    d, vs = draft(root, ident), versions(root, ident)
    latest = vs[-1]["version"] if vs else None
    if snap["on"] == "draft":
        same = (d if d is not None else vs[-1] if vs else None)
        why = (None if same is not None and doc.fingerprint(same) == snap["fingerprint"] else
               "the settings changed after this simulation" if d is not None else
               f"the draft was saved or discarded after it; v{latest} was never simulated as such")
    else:
        n = int(snap["on"].lstrip("v"))
        why = ("the draft changed after this simulation of v{n}".format(n=n) if d is not None else
               None if latest == n else f"v{latest} was saved after it")
    return {"preview": snap, "fresh": why is None, "stale": why}


# -- archive and restore (Strategy Builder v3 mandate §8.1) -----------------------------------

@_owners
def archive(root, ident, *, now: str) -> dict:
    """Out of the library AND out of service (Strategies, lot 4: « It stops producing ideas »), never erased: its
    versions, its preview, its pages and the origin of its plans stay. Its owner's act alone. A strategy in service is
    taken out of it first, by the archive itself (its register says so); one active in the former sense, whose
    proposals reach orders, is still refused — deactivated first. No order and no position is read or touched."""
    _owned(root, ident, "archive")
    if ident in running(root):
        raise StoreRefusal("an active strategy cannot be archived: deactivate it first")
    if ident in observed(root):
        unobserve(root, ident, now=now, via="archive")
    s = _identity(root, ident)
    _write(_dir(root, ident) / "strategy.json", dict(s, archived_at=now))
    return dict(s, archived_at=now)


@_owners
def restore(root, ident) -> dict:
    s = {k: v for k, v in _identity(root, ident).items() if k != "archived_at"}
    _write(_dir(root, ident) / "strategy.json", s)
    return s


def archived(root, ident) -> bool:
    return "archived_at" in _identity(root, ident)


# -- ownership, following, history, deletion (Strategies, lot 4; Vincent, 2026-11-13) ---------------------------------
#: THE OWNER OF A STRATEGY IS ALWAYS A USER (Vincent, 2026-11-13: « une stratégie doit OBLIGATOIREMENT appartenir à un
#: user, donc moi par défaut »): the starting strategies are the user's, as any strategy the user makes. The product has one
#: user today: ownership is a field, and the viewer is always `USER`; another user's strategy offers Follow and Duplicate
from openinterests.research.momentum_breakout.idea_list import USER  # noqa: E402 — one source (plan A3, lot 1)
FOLLOWING = "following.json"


def _following_path(root) -> Path:
    """THE STRATEGIES THE ACCOUNT FOLLOWS, under its address (plan A2, lot L2): the account the request names."""
    from openinterests.account.files import mine
    return mine(root) / ROOT_NAME / FOLLOWING


def owner(root, ident) -> str:
    """The identity's owner: `USER` for the operator's — one written before the field too —, else an address."""
    from openinterests.research.momentum_breakout import idea_list
    return idea_list.owner_of(_identity(root, ident))


def owns(root, ident) -> bool:
    """THE ACCOUNT ASKING OWNS IT (plan A6, lot 1; `idea_list.owns`): the operator its `"user"` strategies, any other
    account those naming its address."""
    from openinterests.research.momentum_breakout import idea_list
    return idea_list.owns(root, _identity(root, ident))


def _owned(root, ident, act: str) -> None:
    if not owns(root, ident):
        raise StoreRefusal(f"only its owner can {act} it: duplicate it to make your own")


def following(root) -> set:
    """THE STRATEGIES THE USER FOLLOWS: in Portfolio › Playbook, their ideas notified. Before the first follow, those in
    service then — the Playbook's « Active » of before, whose ideas were notified —, so that nothing changes unasked;
    read as the account's part reads it (`idea_list.following`)."""
    from openinterests.research.momentum_breakout import idea_list
    return idea_list.following(root)


def chosen(root) -> "set | None":
    """THE STRATEGIES FOLLOWED ONCE THE USER HAS CHOSEN (a Follow or an Unfollow written), else None: the notifier's
    recommendation lists before any choice go as they went, nothing changed unasked."""
    got = _read(_following_path(root))
    return set(got["following"]) if got is not None else None


def _following_write(root, ids: set, now: str) -> None:
    _write(_following_path(root), {"following": sorted(ids), "at": now})


def follow(root, ident, *, now: str) -> set:
    """Follow a public strategy, anyone's, or one's own (plan A4, lot 1): any other answered as one that does not
    exist. Never its service, its ideas, an order or a position."""
    from openinterests.research.momentum_breakout import idea_list
    if ident not in idea_list.allowed(root):
        raise StoreRefusal(f"no strategy {ident!r}")
    if archived(root, ident):                           # one's own: its reason, which tells its owner nothing new
        raise StoreRefusal("an archived strategy cannot be followed: restore it first")
    _following_write(root, following(root) | {ident}, now)
    return following(root)


def unfollow(root, ident, *, now: str) -> set:
    """Out of the Playbook and the notifications only: the strategy stays in service, its ideas in Markets. Out of the
    account's list whatever it names — one followed, then archived or deleted by its owner, included —, nothing looked
    up: answered the same (plan A4, lot 1)."""
    if ident in (chosen(root) or following(root)):
        _following_write(root, following(root) - {ident}, now)
    return following(root)


def why_not_deleted(root, ident, history: dict) -> "str | None":
    """Why it cannot be deleted — « 12 ideas » —, or None: its owner's act, and only without history (`history`, its
    ideas and trades, read by the caller — `library.history`: the ideas' book is never read on the order path)."""
    if not owns(root, ident):
        return "only its owner can delete it"
    if ident in running(root):
        return "active: deactivate it first"
    said = [f"{n} {w}{'' if n == 1 else 's'}" for w, n in (("idea", history["ideas"]), ("trade", history["trades"])) if n]
    if not said and history.get("produced"):
        said = ["it has produced ideas"]
    if not said and "produced" in history and history["produced"] is None:
        said = ["its history is not read"]
    return " · ".join(said) or None


@_owners
def delete(root, ident, *, now: str, history: dict) -> dict:
    """A STRATEGY WITHOUT HISTORY REMOVED (no idea, no trade): out of service and unfollowed, its folder moved aside
    (`.deleted/<id>.<instant>`), never erased. No order and no position is read or touched."""
    why = why_not_deleted(root, ident, history)
    if why:
        raise StoreRefusal(f"it cannot be deleted: {why}")
    if ident in observed(root):
        unobserve(root, ident, now=now, via="delete")
    if ident in following(root):
        unfollow(root, ident, now=now)
    aside = Path(root) / ROOT_NAME / ".deleted" / f"{ident}.{re.sub(r'[^0-9]', '', now)}"
    aside.parent.mkdir(parents=True, exist_ok=True)
    os.replace(_dir(root, ident), aside)
    return {"id": ident, "deleted_at": now}


def copy_name(root, ident) -> str:
    """« <name> (copy) », or the next free one (« (copy 2) »): ONE NAME, ONE STRATEGY — among the account's own."""
    base = name(root, ident)
    taken = own_names(root)
    got, k = f"{base} (copy)", 2
    while got.casefold() in taken:
        got, k = f"{base} (copy {k})", k + 1
    return got


# -- the activation register (activation mandate §2.1) ------------------------------------------

def _register_path(root) -> Path:
    from openinterests.research import activations
    return Path(root) / activations.PATH


def register(root) -> list:
    """Every activation and deactivation, oldest first."""
    from openinterests.research import activations
    return activations.entries(root)


def running(root) -> dict:
    """{strategy: active version}, replayed from the register; an empty register, nothing in service."""
    from openinterests.research import activations
    return activations.running(root)


#: THE ENGINE PASSES AT THE 4H CLOSE (§2.2): a version needing a faster clock is refused
FAST = {"15m", "1h", "1H"}


def cadence(d: dict) -> "str | None":
    """Why the engine cannot judge this version on time, or None."""
    from . import composition
    from .document import last_closed
    #: A VERSION ON ITS UNITS' CLOSES is judged by the hourly engine (timeframe mandate, lot 5) once complete
    if last_closed(d):
        from .configuration import incomplete
        return incomplete(d)
    for c in d["selection"]["criteria"]:
        if c.get("enabled") is False:
            continue
        p = c.get("params") or {}
        if c["element"] == "level.condition" and p.get("candle") in FAST:
            #: a sweep is read at the 4h close only: 4H and Daily (Vincent, 2026-10-12)
            what = "a sweep" if c.get("comparison") in ("swept_above", "swept_below") else "a level"
            return f"{what} on the 1H candle needs a clock faster than the 4h close"
        if p.get("window") in FAST or (c["element"] == "divergence" and p.get("timeframe") in FAST):
            return f"a criterion on {p.get('window') or p.get('timeframe')} needs a clock faster than the 4h close"
    comp = composition.read(d)
    if comp and comp["entry"].get("kind") == "signal_candle" and comp["entry"].get("timeframe") in FAST:
        return "a signal candle on 1h needs a clock faster than the 4h close"
    return None


def _append(root, entry: dict) -> None:
    """THE ORDER PATH'S REGISTER HOLDS THE OPERATOR'S STRATEGIES ONLY (plan A6, lot 8): another account's is observed
    apart (`observations.jsonl`), never put in service here — whatever the caller. Taking one OUT stays written here (a
    line the register holds from before, removable by its owner): a removal never puts anything in service."""
    if entry.get("event") in ("activate", "observe") and owner(root, entry["strategy"]) != USER:
        raise StoreRefusal("only the operator's strategies are written to the activation register")
    p = _register_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as f:
        f.write(json.dumps(entry, sort_keys=True) + "\n")


def _checked(root, ident, act: str) -> dict:
    """The latest saved version, if the engine can judge it: saved, not archived, a plan, no contradiction,
    the 4h clock."""
    from . import composition
    if archived(root, ident):
        raise StoreRefusal(f"an archived strategy cannot be {act}: restore it first")
    vs = versions(root, ident)
    if not vs:
        raise StoreRefusal(f"Save first: only a saved version can be {act}")
    v = vs[-1]
    if composition.read(v) is None:
        raise StoreRefusal("this strategy builds no plan: there is nothing to recommend")
    why = contradiction(v) or cadence(v)
    if why:
        raise StoreRefusal(why)
    return v


@_owners
def activate(root, ident, *, now: str, via: str = "builder") -> dict:
    """Vincent's act, from the Builder: the latest saved version and its fingerprint."""
    v = _checked(root, ident, "activated")
    from .configuration import is_simple
    if is_simple((v.get("result") or {}).get("composition")):
        #: A SIMPLE STRATEGY IS ACTIVE BY ITS IDEAS (Trade Ideas mandate §6.3): observed, never a proposal or an order
        raise StoreRefusal("a simple strategy gives ideas, never proposals: it is switched on as observed")
    from . import after_fill
    why = after_fill.at_activation(v)
    if why:
        raise StoreRefusal(why)
    #: THE DIRECTION INVARIANT, SYMMETRIC (execution mandate §2): while the order circuit is open, a
    #: strategy of a direction it cannot confirm is not activated
    from openinterests.research import activations
    d = activations.direction_of(v)
    if d is not None and d not in activations.DIRECTIONS and _circuit_open(root, now):
        raise StoreRefusal(f"the order circuit is open and confirms {' and '.join(activations.DIRECTIONS)} "
                           f"orders only: a {d} strategy is activated once it is closed or confirms {d}")
    entry = {"strategy": ident, "version": v["version"], "sha256": doc.fingerprint(v), "event": "activate",
             "by": "Vincent", "via": via, "at": now}
    _append(root, entry)
    return entry


def apply(root, ident, *, now: str, via: str = "builder") -> dict:
    """APPLY (Vincent, 2026-10-12): an active strategy's latest saved version put in service in one act — the
    register's activation of that version, with every check of `activate`."""
    live = running(root).get(ident)
    if live is None:
        raise StoreRefusal("this strategy is not active")
    vs = versions(root, ident)
    if not vs or vs[-1]["version"] == live:
        raise StoreRefusal("the version in service is the latest saved")
    return activate(root, ident, now=now, via=via)


def _circuit_open(root, now: str) -> bool:
    """The Testnet circuit as the trader states it, fresh at the act's instant — the state file only."""
    from datetime import datetime
    from openinterests.research.momentum_breakout import trader
    at_ms = int(datetime.fromisoformat(now.replace("Z", "+00:00")).timestamp() * 1000)
    state = trader.read_state(root, at_ms)
    return bool(state and state.get("open"))


def states(root) -> dict:
    """{strategy: "active" | "observed"}, replayed from the register; a strategy absent is inactive."""
    from openinterests.research import activations
    return activations.states(root)


# -- the observations of the accounts' strategies, apart from the order path (plan A6, lot 8) -------------------------
#: ANOTHER ACCOUNT'S STRATEGY IS OBSERVED HERE, never in the register: read by the ideas' judge and the pages
#: (`observed`), NEVER by `running`, `not_in_service` nor `undeclared` — what the trader reads
OBSERVATIONS = "observations.jsonl"


def _observations_path(root) -> Path:
    return Path(root) / ROOT_NAME / OBSERVATIONS


def observation_entries(root) -> list:
    """The accounts' observations, oldest first; a line unreadable is said and skipped — never the judge stopped,
    never the order path touched."""
    import logging
    p, out = _observations_path(root), []
    try:
        lines = p.read_text().splitlines() if p.exists() else []
    except (OSError, UnicodeDecodeError):
        logging.getLogger(__name__).error("%s: unreadable, no account's strategy observed", p)
        return out
    for n, line in enumerate(lines, 1):
        try:
            e = json.loads(line) if line.strip() else None
            if e is not None:
                out.append({"strategy": str(e["strategy"]), "event": str(e["event"]), "version": int(e["version"]),
                            "at": e.get("at")})
        except (ValueError, KeyError, TypeError, AttributeError):
            logging.getLogger(__name__).error("%s: line %d unreadable, skipped", p, n)
    return out


def _observations(root) -> dict:
    """{strategy: (version, since)} of the accounts' observations, replayed — only of a strategy of another account
    than the operator's, its version there (Codex adversarial review of 47fd7087): a line naming the operator's, or one
    that does not exist, is never judged nor taken for the register's state."""
    from openinterests.research.momentum_breakout import idea_list
    out, owners = {}, {s["id"]: idea_list.owner_of(s) for s in idea_list.identities(root)}
    for e in observation_entries(root):
        if e["event"] == "observe":
            out[e["strategy"]] = (e["version"], e["at"])
        elif e["event"] == "unobserve":
            out.pop(e["strategy"], None)
    return {k: v for k, v in out.items() if owners.get(k, USER) != USER
            and (Path(root) / ROOT_NAME / k / f"v{v[0]}.json").exists()}


def observed(root) -> dict:
    """{strategy: observed version}: the operator's, replayed from the register, and the accounts' (`OBSERVATIONS`) —
    what the ideas' judge and the pages read; the order path reads the register alone (`activations`)."""
    from openinterests.research import activations
    return {**{k: v for k, (v, _) in _observations(root).items()}, **activations.observed(root)}


def observation(root, ident) -> "dict | None":
    """{version, since} of the observation of `ident` under way — the register's or the accounts' —, or None."""
    from openinterests.research import activations
    got = activations.observation(root, ident)
    if got is None and ident in _observations(root):
        v, at = _observations(root)[ident]
        got = {"version": v, "since": at}
    return got


def _observe_entry(root, entry: dict) -> None:
    """The operator's in the register (`_append`), another account's in `OBSERVATIONS` — but the end of an observation
    the register holds, ended there."""
    from openinterests.research import activations
    if owner(root, entry["strategy"]) == USER or (entry["event"] == "unobserve"
                                                    and entry["strategy"] in activations.observed(root)):
        return _append(root, entry)
    p = _observations_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as f:
        f.write(json.dumps(entry, sort_keys=True) + "\n")


@_owners
def observe(root, ident, *, now: str, via: str = "builder") -> dict:
    """OBSERVE (swing product mandate, lot 3): Vincent's act, from the Builder — an inactive strategy's latest
    saved version judged at each close with the active ones, its records apart, never a recommendation."""
    if ident in running(root):
        raise StoreRefusal("an active strategy is not observed: deactivate it first")
    if ident in observed(root):
        raise StoreRefusal("this strategy is already observed")
    v = _checked(root, ident, "observed")
    entry = {"strategy": ident, "version": v["version"], "sha256": doc.fingerprint(v), "event": "observe",
             "by": "Vincent" if owner(root, ident) == USER else owner(root, ident), "via": via, "at": now}
    _observe_entry(root, entry)
    return entry


@_owners
def unobserve(root, ident, *, now: str, via: str = "builder") -> dict:
    if ident not in observed(root):
        raise StoreRefusal("this strategy is not observed")
    entry = {"strategy": ident, "version": observed(root)[ident], "event": "unobserve",
             "by": "Vincent" if owner(root, ident) == USER else owner(root, ident), "via": via, "at": now}
    _observe_entry(root, entry)
    return entry


@_owners
def deactivate(root, ident, *, now: str, via: str = "builder") -> dict:
    if ident not in running(root):
        raise StoreRefusal("this strategy is not active")
    entry = {"strategy": ident, "version": running(root)[ident], "event": "deactivate", "by": "Vincent", "via": via, "at": now}
    _append(root, entry)
    return entry
