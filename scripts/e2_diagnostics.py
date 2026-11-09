#!/usr/bin/env python3
"""Run the three E2 diagnostic controls and publish their stress reports.

    PYTHONPATH=src python3 scripts/e2_diagnostics.py [H1 H2 HR1]

Plan: `docs/history/machine/E2-DIAGNOSTIC-MANIFEST.md`, committed before the first
run. This script only wires the adapter to the battery and writes the
report; it decides nothing.

WHAT THE VERDICT IN THESE REPORTS MEANS — AND DOES NOT
------------------------------------------------------
`KILL`/`PASS` here is a DIAGNOSTIC OBSERVATION of how the battery behaves
on three hypotheses that are already dead by their own frozen readouts. It
triggers no registry transition, moves no throttle, validates nothing about
E1, and adjusts no threshold. A KILL does not prove the battery works —
tuning it to kill known deaths would be overfitting on three points, which
`MACHINE-V2.md` §7.4 forbids outright. A PASS is not a battery failure and
not a rehabilitation: S2 is KILL-ONLY, so on a burnt window not killing is
an absence of objection (§S2.1, §6.4).

The `windows_read` field is emitted by the adapter as PROOF of what was
actually resolved — not a copy of what the manifest declared.
"""
from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from openinterests.research.machine import exp1_adapter as A   # noqa: E402
from openinterests.research.machine import stress              # noqa: E402

OUT = REPO / "docs" / "history" / "machine" / "e2"

#: The E1 thresholds, hashed in the manifest §6. Passed as
#: `expect_thresholds_sha`, so the battery refuses if a threshold moved.
THRESHOLDS_SHA = \
    "a49130ee1688e22054ea6f50339c29fdec0b98317304964faf2e364b98ce82d3"


def run_one(control: str) -> dict:
    measure = A.Exp1Measure(control)
    candidate = A.candidate_for(control)
    report = stress.run_battery(
        candidate, measure, expect_thresholds_sha=THRESHOLDS_SHA,
        diagnostics=True)
    bounds = measure.verify_bounds()
    report["e2"] = {
        "control": control,
        "program": A.CONTROLS[control]["program"],
        "status": "VALID",
        "nature": ("diagnostic rétrospectif du COMPORTEMENT DE LA BATTERIE ; "
                   "ni un T0, ni un gel, ni une preuve sur l'hypothèse. "
                   "Placebo et témoins choisis en 2026-09, jamais "
                   "pré-enregistrés au T0 historique"),
        "manifest": "docs/history/machine/E2-DIAGNOSTIC-MANIFEST.md",
        # PROOF, emitted by the adapter — not the manifest's declaration.
        "windows_requested": [list(w) for w in measure.windows_read],
        "allowed_window": list(A.CONTROLS[control]["window"]),
        # THE ACCESS PROOF: timestamps of the bars the resolvers really
        # indexed, not the windows that were asked for. The previous
        # version derived `holdout2_never_read` from the request it
        # claimed to prove, and it was false.
        # ENDPOINTS ONLY — the entry/exit bars the resolvers indexed. It is
        # NOT the whole-path proof, and is named so it cannot be mistaken
        # for one again.
        "resolver_endpoint_min_ts": measure.access_min_ts,
        "resolver_endpoint_max_ts": measure.access_max_ts,
        "resolver_endpoint_max_iso": (datetime.datetime.fromtimestamp(
            measure.access_max_ts, datetime.timezone.utc).isoformat()
            if measure.access_max_ts else None),
        # THE WHOLE-PATH PROOF: every series handed to ANY consumer — span
        # building, membership, features, resolution — was truncated before
        # use, and re-verified here to contain no bar at or past its bound.
        "series_bound_proof": bounds,
        "series_bound_covers_all_consumers": True,
        "holdout2_not_touched_by_this_run": (
            bounds["max_bound"] is not None
            and bounds["max_bound"] <= A.HOLDOUT2[0]),
        "boundary_policy": ("séries tronquées à t < window[1] AVANT les "
                            "résolveurs (manifeste §8.2) — borne "
                            "structurelle ; une position encore ouverte à "
                            "la borne se clôt à la dernière barre "
                            "intra-fenêtre (biais de censure déclaré)"),
        "bootstrap_L": A.CONTROLS[control]["L"],
        "generated_at": datetime.datetime.now(
            datetime.timezone.utc).replace(microsecond=0).isoformat(),
    }
    return report


#: Fields that describe the ARTEFACT, never the measurement. Excluded from
#: `measurement_sha256` so that annotating a report INVALID leaves its
#: fingerprint untouched: the measurement is what it was, the annotation is
#: metadata about it. The first version hashed them in, so adding a status
#: and a cause silently broke the hash the report itself announced.
_NON_MEASUREMENT = ("generated_at", "status", "invalid_cause",
                    "superseded_by", "announced_sha256_before_correction")


def content_sha(report: dict) -> str:
    """`measurement_sha256` — the hash of the MEASUREMENT.

    Excludes the wall clock and the annotation fields. `generated_at` was
    hashed in at first, so two identical runs produced two different
    hashes while every measured value matched — the hash could not witness
    reproducibility, its only purpose.
    """
    payload = {k: v for k, v in report.items()
               if k not in ("measurement_sha256", "report_sha256")}
    payload["e2"] = {k: v for k, v in payload.get("e2", {}).items()
                     if k not in _NON_MEASUREMENT}
    return stress.report_sha256(payload)


def _serialize(report: dict) -> str:
    return json.dumps(report, indent=1, sort_keys=True,
                      ensure_ascii=False) + "\n"


def verify(report: dict, where: str) -> str:
    """RECOMPUTE the fingerprint and refuse if the declared one is wrong.

    Comparing the DECLARED hashes — which is what publish/invalidate used
    to do — lets a tampered file through: its content changed, its stored
    hash did not, and the comparison never looked at the content. The
    fingerprint is only worth something if it is recomputed at every gate
    it guards.
    """
    declared = report.get("measurement_sha256")
    actual = content_sha(report)
    if declared != actual:
        raise SystemExit(
            f"EMPREINTE FAUSSE dans {where} : le rapport annonce "
            f"{str(declared)[:16]}… mais son contenu vaut {actual[:16]}… — "
            "artefact altéré ou empreinte périmée, refus")
    return actual


def invalidate(path: Path, cause: str, superseded_by: str) -> Path:
    """Move a published report aside as `-INVALID-<n>.json`, annotated.

    The existing artefact is VERIFIED first: invalidating a file whose
    fingerprint no longer matches its content would archive something
    nobody can vouch for. Its `measurement_sha256` is then recomputed —
    the annotation fields are excluded from the hash, so the value is
    unchanged by construction, and the test says so. Never overwrites an
    existing INVALID slot: it walks to the next free index, so no failed
    run can be buried by another.
    """
    report = json.loads(path.read_text(encoding="utf-8"))
    verify(report, path.name)
    report.setdefault("e2", {})
    report["e2"]["status"] = "INVALID"
    report["e2"]["invalid_cause"] = cause
    report["e2"]["superseded_by"] = superseded_by
    report["measurement_sha256"] = content_sha(report)
    n = 1
    while (path.parent / f"{path.stem}-INVALID-{n}.json").exists():
        n += 1
    dest = path.parent / f"{path.stem}-INVALID-{n}.json"
    dest.write_text(_serialize(report), encoding="utf-8")
    path.unlink()
    return dest


def publish(path: Path, report: dict) -> None:
    """Write a report. Byte-identical republish is a no-op; ANY difference
    on a published path is refused.

    Three holes are closed here. The incoming report is verified, so a
    wrong declared fingerprint cannot be published. The existing one is
    verified too, so a tampered artefact is not silently replaced under a
    matching stored hash. And the comparison is BYTE-WISE rather than on
    the measurement hash: the hash deliberately excludes annotations, so
    two different files can share one — and a republish of the same
    measurement would then erase an INVALID annotation without noticing.
    """
    verify(report, "le rapport entrant")
    payload = _serialize(report)
    if path.exists():
        existing_text = path.read_text(encoding="utf-8")
        verify(json.loads(existing_text), path.name)
        if existing_text == payload:
            return                              # idempotent, aucun octet
        raise SystemExit(
            f"REFUS d'écraser {path.name} : un artefact DIFFÉRENT y est "
            "déjà publié (même mesure ou non — la comparaison est faite "
            "sur les octets, parce que l'empreinte exclut volontairement "
            "les annotations et qu'une republication effacerait un "
            "INVALID sans le voir). Invalider d'abord (invalidate()), "
            "pour que l'ancien run soit conservé avec sa cause.")
    path.write_text(payload, encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("controls", nargs="*", default=["H1", "H2", "HR1"])
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    for control in (a.controls or ["H1", "H2", "HR1"]):
        report = run_one(control)
        report["measurement_sha256"] = content_sha(report)
        path = OUT / f"STRESS-REPORT-{control}.json"
        publish(path, report)
        print(f"{control}: verdict={report['verdict']} "
              f"kills={report['kills']} "
              f"sha={report['measurement_sha256'][:16]} "
              f"-> {path.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
