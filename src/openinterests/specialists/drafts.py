"""DRAFT FAMILIES — written in a conversation, kept in the agent store, run
only inside the sandbox (mandate MVP 2 T3 §3.3, §3.5, §5, §8).

Layout, under the agent store's root, outside Git and outside any import
path:

    <agent_id>/draft.json                identity: name, origin, created_at
    <agent_id>/drafts/note-v<n>.json     the thesis note and its oracle scenes, hashed
    <agent_id>/drafts/family-v<n>.py     the draft's source
    <agent_id>/drafts/family-v<n>.json   its source hash, bound to note v<n>
    <agent_id>/drafts/conformance-v<n>-<k>.json   attempt k, its verdicts
    <agent_id>/passes/pass-*.json        replay passes, as for any agent
    <agent_id>/drafts/saved-v<n>.json    "Draft saved · not watching"

ORDER, ENFORCED HERE
--------------------
The note — its values and its oracle scenes with their expected answers —
is written and hashed BEFORE any family source: a source is refused without
its note, and a conformance run is refused unless the scenes still hash to
what was recorded. A draft that has not passed conformance is never
replayed nor previewed. Three failed conformance attempts end the version.

A draft is NEVER a family of the product: the registry read by the pilot
and the approval service (`families.FAMILIES`) is Git's alone, a draft has
no store version so it cannot be activated, and its code is never imported
by this process — only its answers, as data, come back from the sandbox.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from . import replay, sandbox, store

DRAFTS = "drafts"
MAX_ATTEMPTS = 3
#: The note's fixed headings (mandate T3 §8), and the method as a rule in
#: plain words (if / then / silent when) the admin reads before building (§9).
NOTE_HEADINGS = ("rule", "phenomenon", "where_observed", "what_data_do_not_prove",
                 "liquidity_and_costs", "thesis", "invalidation_before_entry",
                 "invalidation_after_entry", "freshness", "cadence", "place_in_catalogue")
ORIGINS = ("idea", "sheet")
EXPLORATORY = "exploratory · same data as the search"
#: The product modules a draft runs with, copied into each workspace.
SANDBOX_MODULES = ("__init__.py", "specialists/__init__.py", "specialists/availability.py",
                   "specialists/family.py", "specialists/replay.py", "specialists/preview.py",
                   "research/__init__.py", "research/paper/__init__.py",
                   "simulation/__init__.py", "simulation/engine.py", "research/paper/model.py",
                   "research/exp1/__init__.py", "research/exp1/engine.py")
_PACKAGE = Path(__file__).resolve().parents[1]
_HARNESS = Path(__file__).resolve().parent / "draft_harness.py"


class DraftRefused(Exception):
    """A step refused, with its plain reason."""


def _sha(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"))
                          .encode()).hexdigest()


def _dir(root, agent_id) -> Path:
    return Path(root) / agent_id / DRAFTS


def identity(root, agent_id) -> dict:
    chemin = Path(root) / agent_id / "draft.json"
    if not chemin.exists():
        raise DraftRefused(f"no draft {agent_id!r}")
    return json.loads(chemin.read_text())


def create(root, *, agent_id, name, origin, now) -> dict:
    if origin not in ORIGINS:
        raise DraftRefused(f"origin is one of {ORIGINS}")
    if not re.match(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$", agent_id or "") or \
            not 3 <= len(agent_id) <= 32 or agent_id in store.RESERVED:
        raise DraftRefused("a draft id is 3 to 32 lowercase letters, digits and single hyphens")
    base = Path(root) / agent_id
    if (base / "draft.json").exists() or (base / "agent.json").exists():
        raise DraftRefused(f"{agent_id!r} already exists")
    ident = {"agent_id": agent_id, "name": name.strip(), "origin": origin,
             "created_at": int(now), "kind": "draft"}
    store._write(base / "draft.json", ident, new=True)
    return ident


def _check_scene(sc) -> list:
    refus = []
    for cle in ("name", "decision_ts", "candles", "expect"):
        if cle not in sc:
            refus.append(f"scene {sc.get('name', '?')}: {cle} missing")
    attendu = sc.get("expect", {})
    if attendu.get("status") == "setup" and attendu.get("side") not in (1, -1):
        refus.append(f"scene {sc.get('name')}: a card scene states its side, 1 or -1")
    if attendu.get("status") == "silent" and not attendu.get("why"):
        refus.append(f"scene {sc.get('name')}: a silence scene states its reason")
    if attendu.get("status") not in ("setup", "silent"):
        refus.append(f"scene {sc.get('name')}: expected status is setup or silent")
    return refus


def write_note(root, agent_id, *, note: dict, values: dict, scenes: list, now) -> dict:
    """The thesis note of the next version, with its values and its oracle
    scenes, hashed — before any source of that version exists."""
    identity(root, agent_id)
    manque = [h for h in NOTE_HEADINGS if not str(note.get(h, "")).strip()]
    if manque:
        raise DraftRefused(f"the note lacks: {', '.join(manque)}")
    statuts = {sc.get("expect", {}).get("status") for sc in scenes}
    if not {"setup", "silent"} <= statuts or len(scenes) > 3:
        raise DraftRefused("two or three oracle scenes: one card, one silence, "
                           "optionally one at the availability boundary")
    refus = [r for sc in scenes for r in _check_scene(sc)]
    if refus:
        raise DraftRefused("; ".join(refus))
    dossier = _dir(root, agent_id)
    n = 1 + len(list(dossier.glob("note-v*.json"))) if dossier.exists() else 1
    corps = {"version": n, "note": note, "values": {k: str(v) for k, v in values.items()},
             "scenes": scenes, "scenes_sha256": _sha(scenes), "written_at": int(now)}
    corps["sha256"] = _sha(corps)
    store._write(dossier / f"note-v{n}.json", corps, new=True)
    return corps


def note(root, agent_id, n) -> dict:
    chemin = _dir(root, agent_id) / f"note-v{n}.json"
    if not chemin.exists():
        raise DraftRefused(f"no note v{n}: the note and its scenes come before the code")
    corps = json.loads(chemin.read_text())
    sans = {k: v for k, v in corps.items() if k != "sha256"}
    if _sha(sans) != corps["sha256"] or _sha(corps["scenes"]) != corps["scenes_sha256"]:
        raise DraftRefused(f"note v{n} or its scenes changed after they were hashed")
    return corps


def write_family(root, agent_id, n, source: str, *, now) -> dict:
    """The draft's source for version n, bound to note n. Never rewritten."""
    lue = note(root, agent_id, n)
    dossier = _dir(root, agent_id)
    if (dossier / f"family-v{n}.py").exists():
        raise DraftRefused(f"family v{n} is already written; a change is a new version")
    if not isinstance(source, str) or not source.strip():
        raise DraftRefused("an empty source")
    meta = {"version": n, "source_sha256": hashlib.sha256(source.encode()).hexdigest(),
            "note_sha256": lue["sha256"], "written_at": int(now)}
    (dossier / f"family-v{n}.py").write_text(source)
    store._write(dossier / f"family-v{n}.json", meta, new=True)
    return meta


def source(root, agent_id, n) -> str:
    dossier = _dir(root, agent_id)
    chemin = dossier / f"family-v{n}.py"
    if not chemin.exists():
        raise DraftRefused(f"no family v{n}")
    texte = chemin.read_text()
    meta = json.loads((dossier / f"family-v{n}.json").read_text())
    if hashlib.sha256(texte.encode()).hexdigest() != meta["source_sha256"]:
        raise DraftRefused(f"family v{n} changed after it was written")
    return texte


def _files(src: str, job: dict) -> dict:
    fichiers = {f"openinterests/{m}": (_PACKAGE / m).read_bytes() for m in SANDBOX_MODULES}
    fichiers.update({"main.py": _HARNESS.read_bytes(), "draft_family.py": src,
                     "job.json": json.dumps(job, default=str)})
    return fichiers


def execute(src: str, job: dict, *, runner=None) -> dict:
    """One operation of the harness on a draft's source, inside the sandbox.
    A refusal of the boundary (a ceiling, too much output) is a refusal."""
    resultat = (runner or sandbox.run)(_files(src, job))
    if not resultat.ok:
        raise DraftRefused(f"sandbox limit · {resultat.reason}")
    return resultat.output


def attempts(root, agent_id, n) -> list:
    dossier = _dir(root, agent_id)
    return [json.loads(p.read_text()) for p in
            sorted(dossier.glob(f"conformance-v{n}-*.json"),
                   key=lambda p: int(p.stem.rsplit("-", 1)[1]))]


def check_conformance(root, agent_id, n, *, now, runner=None) -> dict:
    """The draft against its oracle scenes. Refused without hashed scenes,
    and after three failed attempts."""
    lue = note(root, agent_id, n)
    faits = attempts(root, agent_id, n)
    if any(a["ok"] for a in faits):
        return next(a for a in faits if a["ok"])
    if len(faits) >= MAX_ATTEMPTS:
        raise DraftRefused(f"conformance failed {MAX_ATTEMPTS} times on v{n}")
    sortie = execute(source(root, agent_id, n),
                     {"op": "conformance", "values": lue["values"], "scenes": lue["scenes"]},
                     runner=runner)
    essai = {"version": n, "attempt": len(faits) + 1, "at": int(now),
             "scenes_sha256": lue["scenes_sha256"],
             "ok": bool(sortie.get("ok")) and "error" not in sortie, **sortie}
    store._write(_dir(root, agent_id) / f"conformance-v{n}-{essai['attempt']}.json",
                 essai, new=True)
    return essai


def conforming(root, agent_id, n) -> dict:
    """The passed conformance of version n, or a refusal: a non-conforming
    draft is never replayed nor previewed."""
    ok = [a for a in attempts(root, agent_id, n) if a["ok"]]
    if not ok:
        raise DraftRefused(f"v{n} has not passed conformance")
    return ok[0]


def run_replay(root, agent_id, versions, *, inputs, now, runner=None) -> dict:
    """One pass over conforming versions, in one sandbox run, stored like any
    pass; a draft born from a sheet carries the exploratory label."""
    ident = identity(root, agent_id)
    blocs_entree = []
    for n in versions:
        conforming(root, agent_id, n)
        blocs_entree.append({"version": n, "values": note(root, agent_id, n)["values"]})
    srcs = {n: source(root, agent_id, n) for n in versions}
    blocs = []
    for n in versions:
        #: ONE RUN PER VERSION: each version is its own code.
        sortie = execute(srcs[n], {"op": "replay", "inputs": inputs,
                                   "versions": [b for b in blocs_entree if b["version"] == n]},
                         runner=runner)
        if "error" in sortie:
            raise DraftRefused(f"v{n} failed during the replay · {sortie['error']}")
        (bloc,) = sortie["blocks"]
        meta = json.loads((_dir(root, agent_id) / f"family-v{n}.json").read_text())
        blocs.append({**bloc, "source_sha256": meta["source_sha256"],
                      "note_sha256": meta["note_sha256"], "params": blocs_entree[versions.index(n)]["values"]})
    closes = [c[0] for c in inputs["closed"]]
    passe = {"agent_id": agent_id, "created_at": int(now), "draft": True,
             "inputs_sha256": replay.keep_inputs(root, agent_id, inputs),
             "window": [min(closes), max(closes) + replay.HOUR],
             "candles": len(closes), "funding_hours": len(inputs["funding"]),
             "assumptions": replay.ASSUMPTIONS, "code_revision": replay.code_revision(),
             "label": EXPLORATORY if ident["origin"] == "sheet" else None,
             "blocks": blocs}
    dossier = replay.passes_dir(root, agent_id)
    pass_id, k = f"pass-{int(now)}", 1
    while (dossier / f"{pass_id}.json").exists():
        k += 1
        pass_id = f"pass-{int(now)}-{k}"
    passe["pass_id"] = pass_id
    store._write(dossier / f"{pass_id}.json", passe, new=True)
    return passe


def preview(root, agent_id, n, *, inputs, T=None, now=None, withhold=(), runner=None) -> dict:
    """At T: the draft's own verdict (`preview_at`); without T: the census
    of the recent window, as the admin preview. Conforming drafts only."""
    conforming(root, agent_id, n)
    job = {"values": note(root, agent_id, n)["values"], "inputs": inputs,
           "withhold": list(withhold)}
    job.update({"op": "preview_at", "T": T} if T is not None else {"op": "census", "now": now})
    sortie = execute(source(root, agent_id, n), job, runner=runner)
    if "error" in sortie:
        raise DraftRefused(f"v{n} failed during the preview · {sortie['error']}")
    return sortie


def save(root, agent_id, n, *, now) -> dict:
    """`Draft saved · not watching`: the version and its hashes, nothing
    else. It activates nothing and enters no registry."""
    conforming(root, agent_id, n)
    meta = json.loads((_dir(root, agent_id) / f"family-v{n}.json").read_text())
    corps = {"version": n, "source_sha256": meta["source_sha256"],
             "note_sha256": meta["note_sha256"], "saved_at": int(now),
             "state": "Draft saved · not watching"}
    store._write(_dir(root, agent_id) / f"saved-v{n}.json", corps, new=True)
    return corps
