"""THE OBSERVED RECORDS (swing product mandate, lot 3, « État observé »): what an observed version produced at
each 4h close — its plans, one per signal, and why a market it selected gave none — under
`<root>/observed-records/<strategy>.jsonl`, append-only. A folder the order path never reads
(tests/test_strategies_observed_engine): an observation is no recommendation, so no card, no intention, no
Markets row and no order. Written by the engine's script from its pass, read by the Builder's page."""
from __future__ import annotations

import json
from pathlib import Path

DIR = "observed-records"
SCHEMA = "strategy-observation/1"
#: a plan as the Builder's page lists it: the recommendation's own fields, never its risk or its events
PLAN_FIELDS = ("id", "instrument", "direction", "entry", "stop", "target", "valid_until", "verdicts")


def _path(root, ident: str) -> Path:
    return Path(root) / DIR / f"{ident}.jsonl"


def _lines(root, ident: str) -> list:
    p = _path(root, ident)
    out = []
    for x in (p.read_text().splitlines() if p.exists() else []):
        try:
            out.append(json.loads(x))
        except ValueError:
            continue
    return out


def write(root, passed: dict) -> int:
    """`passed` is the engine's pass for its observed versions, {strategy: {close, at, version, sha256, plans,
    not_issued}}: each plan new to its signal appended, and a market's « not issued » only when its reason
    changed. Returns how many plans were new."""
    new = 0
    for ident, p in sorted(passed.items()):
        old = _lines(root, ident)
        known = {r["id"] for r in old if r.get("kind") == "plan"}
        last = {}
        for r in old:
            last[r["instrument"]] = r
        head = {"schema": SCHEMA, "strategy": ident, "version": p["version"], "sha256": p["sha256"],
                "close": p["close"], "at": p["at"]}
        out = []
        for r in p["plans"]:
            if r["id"] in known:
                continue
            known.add(r["id"])
            out.append(dict(head, kind="plan", **{k: r[k] for k in PLAN_FIELDS}))
            new += 1
        for coin, why in sorted(p["not_issued"].items()):
            was = last.get(coin)
            if was is None or was.get("kind") != "not_issued" or was.get("why") != why:
                out.append(dict(head, kind="not_issued", instrument=coin, why=why))
        if out:
            _path(root, ident).parent.mkdir(parents=True, exist_ok=True)
            with _path(root, ident).open("a") as f:
                f.writelines(json.dumps(x, sort_keys=True) + "\n" for x in out)
    return new


def read(root, ident: str, since: "str | None" = None) -> list:
    """The records of `ident`, newest pass first and its plans before its « not issued »; since an instant (its
    observation's start), when given."""
    got = [r for r in _lines(root, ident) if since is None or r.get("at", "") >= since]
    return sorted(got, key=lambda r: (r.get("at", ""), r.get("kind") == "plan"), reverse=True)
