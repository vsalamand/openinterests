"""ONE CONVERSATION OF THE ASSISTANT — its transcript, its ledger, its budgets
(mandate MVP 2 T3 §2, §3.6–3.7, §7, §11).

Kept in the agent store, outside Git:

    _sessions/active.json            the one open conversation, if any
    _sessions/<sid>/session.json     entry, mandate, state, the draft it built
    _sessions/<sid>/transcript.jsonl every turn, append-only: the only memory
    _sessions/<sid>/ledger.jsonl     what was examined: extraction, computations
    _sessions/<sid>/extracts.json    the mandate's data, hashed per series
    _sessions/<sid>/usage.json       tokens and cost, examine calls, CPU spent
    _sessions/<sid>/sheets.json      hypothesis sheets, or "nothing founded"

One conversation at a time. Budgets: twelve `examine` calls and 180 s of
CPU per session, the per-run ceilings of the sandbox, and a hard cap of
25 $ on the session's model calls, counted from the API's usage fields.
"""
from __future__ import annotations

import json
import secrets
import time
from decimal import Decimal
from pathlib import Path

from . import perimeter, sandbox, store

SESSIONS = "_sessions"
ENTRIES = {"idea": "I have an idea", "leads": "Propose me leads"}
EXAMINE_MAX = 12
CPU_BUDGET_S = 180
COST_CAP_USD = Decimal("25")
#: Declared prices of the model, per million tokens (Claude Opus 5, the
#: platform's pricing page, read 2026-09-28): the cap counts with them.
PRICES = {"input": Decimal("5"), "output": Decimal("25"),
          "cache_write": Decimal("6.25"), "cache_read": Decimal("0.5")}
SHEET_PARTS = ("observation", "mechanism", "limits", "invalidation", "data")


class SessionRefused(Exception):
    """A step the session refuses, with its plain reason."""


def _base(root) -> Path:
    return Path(root) / SESSIONS


def _dir(root, sid) -> Path:
    return _base(root) / sid


def _read(chemin: Path, defaut=None):
    return json.loads(chemin.read_text()) if chemin.exists() else defaut


def active(root) -> "dict | None":
    lu = _read(_base(root) / "active.json")
    if not lu:
        return None
    s = load(root, lu["sid"])
    return s if s["state"] == "open" else None


def start(root, *, entry: str, text: str, now, mandate=None) -> dict:
    """A new conversation; refused while another one is open."""
    if entry not in ENTRIES:
        raise SessionRefused(f"an entry is one of {sorted(ENTRIES)}")
    if active(root):
        raise SessionRefused("another conversation is open; close it first")
    coins = perimeter.check_mandate((mandate or {}).get("instruments", ["BTC"]))
    sid = time.strftime("%Y%m%d-%H%M%S", time.gmtime(now)) + "-" + secrets.token_hex(2)
    corps = {"sid": sid, "entry": entry, "entry_label": ENTRIES[entry], "started_at": int(now),
             "mandate": {**(mandate or {}), "instruments": coins}, "state": "open",
             "draft": None}
    store._write(_dir(root, sid) / "session.json", corps, new=True)
    store._write(_dir(root, sid) / "usage.json",
                 {"cost_usd": "0", "input": 0, "output": 0, "cache_write": 0,
                  "cache_read": 0, "examine_calls": 0, "cpu_s": 0.0})
    store._write(_base(root) / "active.json", {"sid": sid})
    #: THE ENTRY IS NAMED AT THE TOP OF THE TRANSCRIPT, then the admin's words.
    say(root, sid, "state", f"{ENTRIES[entry]}", now=now)
    say(root, sid, "admin", text, now=now)
    return corps


def load(root, sid) -> dict:
    lu = _read(_dir(root, sid) / "session.json")
    if lu is None:
        raise SessionRefused(f"no conversation {sid!r}")
    return lu


def update(root, sid, **champs) -> dict:
    corps = {**load(root, sid), **champs}
    store._write(_dir(root, sid) / "session.json", corps)
    return corps


def close(root, sid, *, now, why="closed") -> dict:
    corps = update(root, sid, state="closed", closed_at=int(now), closed_why=why)
    lu = _read(_base(root) / "active.json")
    if lu and lu.get("sid") == sid:
        (_base(root) / "active.json").unlink()
    return corps


def say(root, sid, role: str, content, *, now, **extra) -> dict:
    """One line of the transcript, appended; never rewritten."""
    ligne = {"at": int(now), "role": role, "content": content, **extra}
    chemin = _dir(root, sid) / "transcript.jsonl"
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with open(chemin, "a") as f:
        f.write(json.dumps(ligne, ensure_ascii=False, default=str) + "\n")
    return ligne


def transcript(root, sid) -> list:
    chemin = _dir(root, sid) / "transcript.jsonl"
    if not chemin.exists():
        return []
    return [json.loads(l) for l in chemin.read_text().splitlines() if l.strip()]


def usage(root, sid) -> dict:
    return _read(_dir(root, sid) / "usage.json")


def count_tokens(root, sid, u) -> dict:
    """Add one model response's usage; returns the running totals. The cap
    is judged by the caller BEFORE the next call."""
    t = usage(root, sid)
    for cle, champ in (("input", "input_tokens"), ("output", "output_tokens"),
                       ("cache_write", "cache_creation_input_tokens"),
                       ("cache_read", "cache_read_input_tokens")):
        t[cle] += int(getattr(u, champ, 0) or 0)
    cout = sum(Decimal(t[k]) * PRICES[k] for k in PRICES) / Decimal(1_000_000)
    t["cost_usd"] = str(cout.quantize(Decimal("0.0001")))
    store._write(_dir(root, sid) / "usage.json", t)
    return t


def over_cap(root, sid) -> bool:
    return Decimal(usage(root, sid)["cost_usd"]) >= COST_CAP_USD


# -- the data of the mandate and the ledger of what was examined -------------

def ledger(root, sid) -> list:
    chemin = _dir(root, sid) / "ledger.jsonl"
    if not chemin.exists():
        return []
    return [json.loads(l) for l in chemin.read_text().splitlines() if l.strip()]


def _note(root, sid, entree: dict) -> dict:
    with open(_dir(root, sid) / "ledger.jsonl", "a") as f:
        f.write(json.dumps(entree, ensure_ascii=False, default=str) + "\n")
    return entree


def extracts(root, sid) -> "dict | None":
    return _read(_dir(root, sid) / "extracts.json")


def extract(root, sid, market_for, *, now, with_archive=True) -> dict:
    """The mandate's data, read once per session and recorded in the ledger
    with each series' window and hash."""
    deja = extracts(root, sid)
    if deja is not None:
        return deja
    s = load(root, sid)
    lu = perimeter.extract(market_for, s["mandate"]["instruments"], int(now),
                           with_archive=with_archive)
    store._write(_dir(root, sid) / "extracts.json", lu)
    _note(root, sid, {"id": "X1", "at": int(now), "kind": "extraction",
                      "series": {c: {n: {k: v[k] for k in ("first", "last", "sha256")}
                                     | {"rows": len(v["rows"])} for n, v in ser.items()}
                                 for c, ser in lu.items()}})
    return lu


def examine(root, sid, *, question: str, code: str, series: dict, now, runner=None) -> dict:
    """One computation on the mandate's extracts, in the sandbox, recorded.
    Refused past twelve calls or 180 s of CPU; an instrument or a series
    outside the mandate fails for absence of data."""
    t = usage(root, sid)
    if t["examine_calls"] >= EXAMINE_MAX:
        raise SessionRefused(f"budget exhausted · {EXAMINE_MAX} computations already made")
    if t["cpu_s"] >= CPU_BUDGET_S:
        raise SessionRefused(f"budget exhausted · {CPU_BUDGET_S} s of computation spent")
    donnees = extracts(root, sid)
    if donnees is None:
        raise SessionRefused("the mandate's data is not extracted yet")
    fichiers = perimeter.files_for(donnees, series)
    entrees = {nom: donnees[nom.split("/")[1]][nom.split("/")[2][:-5]]["sha256"]
               for nom in fichiers}
    fichiers["main.py"] = code
    r = (runner or sandbox.run)(fichiers)
    cpu = r.cpu_s if r.cpu_s is not None else r.wall_s
    t = usage(root, sid)
    t["examine_calls"] += 1
    t["cpu_s"] = round(t["cpu_s"] + (cpu or 0), 3)
    store._write(_dir(root, sid) / "usage.json", t)
    ident = f"E{t['examine_calls']}"
    return _note(root, sid, {"id": ident, "at": int(now), "kind": "computation",
                             "question": question, "code": code, "inputs": entrees,
                             "ok": r.ok, "output": r.output if r.ok else None,
                             "reason": r.reason, "cpu_s": cpu, "wall_s": r.wall_s})


# -- the answer of a research: sheets, or nothing founded --------------------

def save_sheets(root, sid, answer: dict, *, now) -> dict:
    """Two to four sheets, each figure citing the ledger computation that
    produced it; or "nothing founded" citing the ledger. Refused otherwise."""
    connus = {e["id"] for e in ledger(root, sid) if e.get("kind") == "computation" and e["ok"]}
    if answer.get("nothing_founded"):
        cites = set(answer.get("ledger", []))
        if not cites or not cites <= connus:
            raise SessionRefused("\"nothing founded\" cites the computations it rests on")
        corps = {"at": int(now), "nothing_founded": True, "ledger": sorted(cites),
                 "why": answer.get("why", "")}
    else:
        fiches = answer.get("sheets") or []
        if not 2 <= len(fiches) <= 4:
            raise SessionRefused("two to four sheets, or nothing founded")
        refus = []
        for k, f in enumerate(fiches, 1):
            manque = [p for p in SHEET_PARTS if not f.get(p)]
            if manque:
                refus.append(f"sheet {k}: missing {', '.join(manque)}")
            chiffres = f.get("figures") or []
            if not chiffres:
                refus.append(f"sheet {k}: an observation without figures")
            for c in chiffres:
                if c.get("ledger") not in connus:
                    refus.append(f"sheet {k}: the figure {c.get('value')!r} cites no "
                                 f"computation of the ledger")
        if refus:
            raise SessionRefused("; ".join(refus))
        corps = {"at": int(now), "nothing_founded": False, "sheets": fiches}
    store._write(_dir(root, sid) / "sheets.json", corps)
    return corps


def sheets(root, sid) -> "dict | None":
    return _read(_dir(root, sid) / "sheets.json")
