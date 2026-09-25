"""THE AGENT STORE — specialists as files on the VPS, one file per version.

Git holds the families; this store holds the agents built from them. The
admin tool writes it, the pilot reads it. Layout under the root
(`OI_AGENTS_DIR`, outside any git tree):

    active.json                    which agent version the pilot follows
    <agent_id>/agent.json          identity: id, name, family
    <agent_id>/v<n>.json           a version: family, universe, parameters
    <agent_id>/v<n>.dossier.json   its backtest summary, bound to its sha

A VERSION IS NEVER REWRITTEN. Changing a parameter or the universe writes
the next version; saving identical settings returns the version that holds
them. A dossier names the sha of the version it describes, so a summary
typed for one set of parameters can never vouch for another, and a version
without a bound dossier cannot be activated. Every recommendation carries
the agent id and the version number: that is what keeps its meaning.

Contract: `docs/machine/MVP2-SPECIALIST-CONTRACT.md` §6, §7.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

from . import families
from .family import DOSSIER_LABELS, TYPED, canonical

ACTIVE = "active.json"
#: THE PILOT READS BTC ONLY IN THIS TRANCHE (contract §2, §11): any other
#: instrument is refused here, where the admin chooses it, not discovered
#: later by a pilot that cannot read it.
SUPPORTED_COINS = ("BTC",)
_ID = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")
RESERVED = ("ema", "demo", "paper")

FILL_SETTINGS = ("next tick after close", "at the close itself")
#: The backtest summary, typed once per version (contract §7). No threshold:
#: presence is the condition, the numbers are read by a human.
DOSSIER = {"symbol": "text", "period": "text", "commission": "text",
           "slippage": "text", "fill_setting": "choice", "trades": "int",
           "hit_rate_pct": "number", "avg_r": "number", "worst_streak": "int",
           "script_fingerprint": "text"}


class StoreRefusal(Exception):
    """An admin operation refused before anything is written."""


def _sha(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


def _write(path: Path, obj, *, new: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if new and path.exists():
        raise StoreRefusal(f"{path.name} already exists — a version is never rewritten")
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=1))
    os.replace(tmp, path)


def _read(path: Path):
    return json.loads(path.read_text()) if path.exists() else None


def _check_settings(family: str, universe, params) -> tuple:
    try:
        module = families.get(family)
    except KeyError as exc:
        raise StoreRefusal(str(exc)) from None
    if not isinstance(universe, (list, tuple)) or not universe:
        raise StoreRefusal("the universe names no instrument")
    hors = sorted(set(universe) - set(SUPPORTED_COINS))
    if hors:
        raise StoreRefusal(f"{hors} not supported yet — this tranche follows "
                           f"{list(SUPPORTED_COINS)} only")
    refus = module.check(params)
    if refus:
        raise StoreRefusal("; ".join(refus))
    return module, sorted(set(universe)), canonical(params)


def version_sha(version: dict) -> str:
    return _sha({k: version[k] for k in ("agent_id", "version", "family",
                                         "family_version", "universe", "params")})


def versions(root, agent_id) -> list:
    dossier = Path(root) / agent_id
    nums = sorted(int(m.group(1)) for p in dossier.glob("v*.json")
                  if (m := re.fullmatch(r"v(\d+)\.json", p.name)))
    return [_read(dossier / f"v{n}.json") for n in nums]


def load(root, agent_id, n) -> dict:
    v = _read(Path(root) / agent_id / f"v{int(n)}.json")
    if v is None:
        raise StoreRefusal(f"{agent_id} has no version {n}")
    return v


def agent(root, agent_id) -> dict:
    a = _read(Path(root) / agent_id / "agent.json")
    if a is None:
        raise StoreRefusal(f"no agent {agent_id!r}")
    return a


def agents(root) -> list:
    base = Path(root)
    if not base.exists():
        return []
    return [_read(p) for p in sorted(base.glob("*/agent.json"))]


def _new_version(root, ident, n, module, universe, params, now) -> dict:
    v = {"agent_id": ident["agent_id"], "version": n, "family": module.FAMILY,
         "family_version": module.VERSION, "universe": universe,
         "params": params, "created_at": int(now)}
    v["sha"] = version_sha(v)
    _write(Path(root) / ident["agent_id"] / f"v{n}.json", v, new=True)
    return v


def create(root, *, agent_id, name, family, universe, params, now) -> dict:
    """A new agent and its version 1. Refused, with nothing written, on a bad
    id, an unknown family, an unsupported instrument or refused parameters."""
    if not isinstance(agent_id, str) or not _ID.match(agent_id) or not 3 <= len(agent_id) <= 32:
        raise StoreRefusal("an agent id is 3 to 32 lowercase letters, digits and "
                           "single hyphens, starting with a letter")
    if agent_id in RESERVED:
        raise StoreRefusal(f"{agent_id!r} is reserved")
    if not isinstance(name, str) or not name.strip():
        raise StoreRefusal("an agent needs a name")
    if (Path(root) / agent_id / "agent.json").exists():
        raise StoreRefusal(f"agent {agent_id!r} already exists")
    module, universe, params = _check_settings(family, universe, params)
    ident = {"agent_id": agent_id, "name": name.strip(), "family": module.FAMILY,
             "created_at": int(now)}
    _write(Path(root) / agent_id / "agent.json", ident, new=True)
    return _new_version(root, ident, 1, module, universe, params, now)


def save(root, agent_id, *, universe, params, now) -> dict:
    """The version that holds these settings: the latest one if nothing
    changed, else a new one. Never a rewrite."""
    ident = agent(root, agent_id)
    module, universe, params = _check_settings(ident["family"], universe, params)
    existantes = versions(root, agent_id)
    derniere = existantes[-1]
    if (derniere["universe"], derniere["params"], derniere["family_version"]) == (
            universe, params, module.VERSION):
        return derniere
    return _new_version(root, ident, derniere["version"] + 1, module, universe,
                        params, now)


def _check_dossier(fields) -> dict:
    if not isinstance(fields, dict):
        raise StoreRefusal("the dossier is not a mapping")
    refus = [f"{k}: not a dossier field" for k in sorted(set(fields) - set(DOSSIER))]
    refus += [f"{k}: missing" for k in DOSSIER if str(fields.get(k, "")).strip() == ""]
    propre = {}
    for k, genre in DOSSIER.items():
        valeur = str(fields.get(k, "")).strip()
        if not valeur:
            continue
        if genre == "choice" and valeur not in FILL_SETTINGS:
            refus.append(f"{k}: one of {list(FILL_SETTINGS)}")
        elif genre == "int" and not valeur.isdigit():
            refus.append(f"{k}: a whole number")
        elif genre == "number" and not re.fullmatch(r"-?\d+(\.\d+)?", valeur):
            refus.append(f"{k}: a number")
        propre[k] = valeur
    if refus:
        raise StoreRefusal("; ".join(refus))
    return propre


def set_dossier(root, agent_id, n, fields, *, now, kind=TYPED) -> dict:
    """The dossier of version `n`, bound to that version's sha: a typed
    backtest summary, or (`kind="replay"`) a reference to a completed pass."""
    v = load(root, agent_id, n)
    if kind not in DOSSIER_LABELS:
        raise StoreRefusal(f"{kind!r} is not a dossier kind")
    propres = _check_dossier(fields) if kind == TYPED else dict(fields)
    d = {"agent_id": agent_id, "version": v["version"], "version_sha": v["sha"],
         "kind": kind, "fields": propres, "recorded_at": int(now)}
    _write(Path(root) / agent_id / f"v{v['version']}.dossier.json", d)
    return d


def dossier(root, agent_id, n) -> "dict | None":
    """The dossier of version `n`, or `None` when absent or not bound to it."""
    v = load(root, agent_id, n)
    d = _read(Path(root) / agent_id / f"v{v['version']}.dossier.json")
    if not (d and d.get("version_sha") == v["sha"] == version_sha(v)):
        return None
    #: A dossier written before the kinds existed is a typed summary.
    d = {**d, "kind": d.get("kind", TYPED)}
    if d["kind"] != TYPED:
        #: A REPLAY DOSSIER names a completed pass that includes THIS version
        #: (addendum 1 §2): a missing pass, or one without a block at this
        #: fingerprint, is no dossier.
        passe = _read(Path(root) / agent_id / "passes" / f"{d['fields'].get('pass', '')}.json")
        if not passe or not any(b.get("sha") == v["sha"] for b in passe.get("blocks", [])):
            return None
    return d


def activation_refusal(root, agent_id, n) -> "str | None":
    try:
        v = load(root, agent_id, n)
        module = families.get(v["family"])
    except (StoreRefusal, KeyError) as exc:
        return str(exc)
    if v["sha"] != version_sha(v):
        return f"{agent_id} v{n} does not match its own sha — the file changed"
    if module.VERSION != v["family_version"]:
        return (f"{agent_id} v{n} was built on {v['family']} v{v['family_version']}, "
                f"the code is v{module.VERSION}: save a new version")
    pourquoi = families.activation_refusal(module)
    if pourquoi:
        return pourquoi
    d = dossier(root, agent_id, n)
    if d is None:
        return (f"{agent_id} v{n} has no backtest summary bound to it — fill the "
                f"dossier of this version first")
    #: ADDENDUM 1 §3: a dossier of a kind the family accepts for activation.
    if d["kind"] not in module.DOSSIER_KINDS:
        return (f"{v['family']} accepts {list(module.DOSSIER_KINDS)} dossiers for "
                f"activation, not a {d['kind']!r} one")
    return None


def activate(root, agent_id, n, *, now) -> dict:
    """The version the pilot follows from its next cycle. Any other agent
    stops proposing: one active specialist in this tranche."""
    pourquoi = activation_refusal(root, agent_id, n)
    if pourquoi:
        raise StoreRefusal(pourquoi)
    etat = {"agent_id": agent_id, "version": int(n), "status": "active",
            "at": int(now)}
    _write(Path(root) / ACTIVE, etat)
    return etat


def suspend(root, *, now) -> "dict | None":
    etat = _read(Path(root) / ACTIVE)
    if not etat or etat["status"] != "active":
        return etat
    etat = {**etat, "status": "suspended", "at": int(now)}
    _write(Path(root) / ACTIVE, etat)
    return etat


def followed_version(root, agent_id, n, *, status) -> dict:
    """The identity of ANY version, under the status the caller names —
    the demonstration of a draft included."""
    v = load(root, agent_id, n)
    ident = agent(root, agent_id)
    return {"kind": "agent", "strategy": v["agent_id"], "version": v["version"],
            "display": ident["name"], "family": v["family"],
            "family_version": v["family_version"], "universe": v["universe"],
            "params": v["params"], "version_sha": v["sha"], "status": status}


def request_demo(paper_dir, agent_id, n, *, t_signal=None, scenario=None) -> Path:
    """The admin's demonstration request, read by the demonstration pilot at
    its next run: this version's latest setup, or the one at `t_signal`."""
    chemin = Path(paper_dir) / "demo" / "request.json"
    _write(chemin, {"agent_id": agent_id, "version": int(n),
                    "t_signal": None if t_signal is None else int(t_signal),
                    "scenario": scenario})
    return chemin


def followed(root) -> "dict | None":
    """What the pilot follows: `None` when no agent was ever activated, else
    the active (or suspended) version's identity, as a journal line holds it."""
    etat = _read(Path(root) / ACTIVE)
    if not etat:
        return None
    return followed_version(root, etat["agent_id"], etat["version"],
                            status=etat["status"])
