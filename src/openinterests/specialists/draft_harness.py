"""THE HARNESS — the program a draft family runs under, inside the sandbox.

Copied into the run's workspace as `main.py`, beside a minimal copy of the
product's own modules (availability, family, replay, preview, the outcome
engine), the draft's source `draft_family.py` and `job.json`. It never runs
in the product's process: `drafts.py` sends it through `sandbox.run`.

It answers one operation and prints one JSON object:

- `conformance`: the draft's declaration checked against the family
  contract, then its verdict on each oracle scene through the availability
  filter, compared with the answer written before the code existed.
- `replay`: `replay.run_version`, the same loop as for a Git family.
- `preview_at`: the family's own verdict at T, a series possibly withheld.
- `census`: the admin preview's census over the recent window.

Every setup it returns carries the draft's own card texts — `describe` and
`reading` — as data, so the product renders a card without ever loading the
draft's code.
"""
from __future__ import annotations

import importlib.util
import json
import sys
import traceback
from decimal import Decimal

sys.path.insert(0, ".")

#: What a draft must declare to be a family (the contract of mandate T2 §3,
#: minus what only a Git family has: its recorded examples and dossiers).
MEMBERS = ("FAMILY", "VERSION", "NAME", "JOB", "PARAMS", "check", "evaluate",
           "SILENCES", "MISSING", "EXITS", "describe", "reading", "DECISION_H",
           "EXIT_TEXTS", "rule_text", "SERIES", "zone_exit_reason")
EXIT_KEYS = {"stop", "target", "rule_exit", "time_stop"}


def _load():
    spec = importlib.util.spec_from_file_location("draft_family", "draft_family.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def declaration(m, values) -> dict:
    manque = [x for x in MEMBERS if not hasattr(m, x)]
    if manque:
        return {"ok": False, "refusals": [f"missing: {', '.join(manque)}"]}
    refus = []
    if m.DECISION_H not in (1, 4):
        refus.append("DECISION_H must be 1 or 4")
    if set(m.EXIT_TEXTS) != EXIT_KEYS or set(m.EXITS) != EXIT_KEYS:
        refus.append("EXITS and EXIT_TEXTS must name stop, target, rule_exit, time_stop")
    if set(m.EXITS.values()) != {"fixed"}:
        refus.append("every exit must be fixed")
    if "candles" not in m.SERIES or not set(m.SERIES) <= {"candles", "funding"}:
        refus.append("SERIES must declare candles, and may declare funding")
    if "approval_window_min" not in {p.name for p in m.PARAMS}:
        refus.append("a parameter approval_window_min is required")
    refus += [f"parameter values: {r}" for r in m.check(values)]
    return {"ok": not refus, "refusals": refus, "name": m.NAME, "job": m.JOB,
            "family": m.FAMILY, "version": m.VERSION, "decision_h": m.DECISION_H,
            "series": m.SERIES, "silences": m.SILENCES, "exit_texts": m.EXIT_TEXTS,
            "params": [p.__dict__ for p in m.PARAMS],
            "rule": [] if refus else list(m.rule_text(values))}


def _texts(m, verdict):
    """The draft's card texts for a setup, as data."""
    if verdict.get("status") == "setup":
        from openinterests.research.paper.model import fmt_int, local_time
        verdict["card"] = {"facts": list(m.describe(verdict["facts"], verdict["side"],
                                                    price=fmt_int, clock=local_time)),
                           "reading": m.reading(verdict["side"])}
    return verdict


def _candles(rows):
    bougies, volumes = {}, {}
    for t, o, h, l, c, v in rows:
        bougies[t] = tuple(Decimal(x) for x in (o, h, l, c))
        volumes[t] = Decimal(v)
    return bougies, volumes


def _same(actual, expected) -> bool:
    """A level matches when it rounds to the scene's own precision."""
    attendu = Decimal(str(expected))
    return Decimal(str(actual)).quantize(attendu) == attendu


def conformance(m, job) -> dict:
    from openinterests.specialists.availability import decide
    decl = declaration(m, job["values"])
    if not decl["ok"]:
        return {"ok": False, "declaration": decl, "scenes": []}
    scenes = []
    for sc in job["scenes"]:
        taux = {h: r for h, r in sc["funding"]} if "funding" in sc else None
        verdict = decide(m, sc["decision_ts"], *_candles(sc["candles"]), job["values"], taux)
        attendu, ecarts = sc["expect"], []
        if verdict.get("status") != attendu["status"]:
            ecarts.append(f"status {verdict.get('status')} instead of {attendu['status']}")
        elif attendu["status"] == "silent" and verdict.get("why") != attendu["why"]:
            ecarts.append(f"silent for {verdict.get('why')} instead of {attendu['why']}")
        elif attendu["status"] == "setup":
            if verdict["side"] != attendu["side"]:
                ecarts.append(f"side {verdict['side']} instead of {attendu['side']}")
            for cle, valeur in attendu.get("levels", {}).items():
                if not _same(verdict["plan"][cle], valeur):
                    ecarts.append(f"{cle} {verdict['plan'][cle]} instead of {valeur}")
        scenes.append({"name": sc["name"], "ok": not ecarts, "differences": ecarts,
                       "verdict": _texts(m, verdict)})
    return {"ok": all(s["ok"] for s in scenes), "declaration": decl, "scenes": scenes}


def main() -> int:
    job = json.load(open("job.json"))
    try:
        #: PROVENANCE: the product's modules are the copies in this
        #: workspace, never a package installed elsewhere on the host.
        import os
        import openinterests
        if os.path.dirname(os.path.dirname(os.path.abspath(openinterests.__file__))) != os.getcwd():
            raise RuntimeError(f"openinterests imported from {openinterests.__file__}")
        m = _load()
        if job["op"] == "conformance":
            sortie = conformance(m, job)
        elif job["op"] == "replay":
            from openinterests.specialists.replay import run_version
            sortie = {"blocks": []}
            for v in job["versions"]:
                bloc = run_version(m, v["values"], job["inputs"])
                for trade in bloc["list"]:
                    trade["card"] = _texts(m, {"status": "setup", "side": trade["side"],
                                               "facts": trade["facts"]})["card"]
                sortie["blocks"].append({"version": v["version"], **bloc})
        elif job["op"] == "preview_at":
            from openinterests.specialists.preview import preview_at
            sortie = _texts(m, preview_at(m, job["values"], job["inputs"], job["T"],
                                          withhold=tuple(job.get("withhold", ()))))
        elif job["op"] == "census":
            from openinterests.specialists import preview
            bougies, volumes = _candles(job["inputs"]["closed"])
            taux = (None if "funding" in job.get("withhold", ())
                    else {h: r for h, r in job["inputs"].get("funding", [])})
            sortie = preview.census(m, bougies, volumes, job["values"], job["now"], funding=taux)
            for cle in ("now", "latest_setup"):
                if sortie.get(cle):
                    _texts(m, sortie[cle]["verdict"])
        else:
            sortie = {"error": f"unknown operation {job['op']!r}"}
    except Exception as exc:                                # noqa: BLE001
        #: THE DRAFT'S OWN FAILURE is an answer, named, never a crash of the
        #: product: its last lines of traceback, nothing else.
        trace = traceback.format_exc().strip().splitlines()[-6:]
        sortie = {"error": f"{type(exc).__name__}: {exc}", "trace": trace}
    print(json.dumps(sortie, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
