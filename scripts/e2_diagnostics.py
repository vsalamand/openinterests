#!/usr/bin/env python3
"""Run the three E2 diagnostic controls and publish their stress reports.

    PYTHONPATH=src python3 scripts/e2_diagnostics.py [H1 H2 HR1]

Plan: `docs/machine/E2-DIAGNOSTIC-MANIFEST.md`, committed before the first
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

OUT = REPO / "docs" / "machine" / "e2"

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
    report["e2"] = {
        "control": control,
        "program": A.CONTROLS[control]["program"],
        "status": "VALID",
        "nature": ("diagnostic rétrospectif du COMPORTEMENT DE LA BATTERIE ; "
                   "ni un T0, ni un gel, ni une preuve sur l'hypothèse. "
                   "Placebo et témoins choisis en 2026-09, jamais "
                   "pré-enregistrés au T0 historique"),
        "manifest": "docs/machine/E2-DIAGNOSTIC-MANIFEST.md",
        # PROOF, emitted by the adapter — not the manifest's declaration.
        "windows_requested": [list(w) for w in measure.windows_read],
        "allowed_window": list(A.CONTROLS[control]["window"]),
        # THE ACCESS PROOF: timestamps of the bars the resolvers really
        # indexed, not the windows that were asked for. The previous
        # version derived `holdout2_never_read` from the request it
        # claimed to prove, and it was false.
        "access_min_ts": measure.access_min_ts,
        "access_max_ts": measure.access_max_ts,
        "access_max_iso": (datetime.datetime.fromtimestamp(
            measure.access_max_ts, datetime.timezone.utc).isoformat()
            if measure.access_max_ts else None),
        "access_within_allowed_window": (
            measure.access_max_ts is not None
            and measure.access_max_ts < A.CONTROLS[control]["window"][1]),
        "holdout2_never_touched": (
            measure.access_max_ts is not None
            and measure.access_max_ts < A.HOLDOUT2[0]),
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


def invalidate(path: Path, cause: str, superseded_by: str) -> Path:
    """Move a published report aside as `-INVALID-<n>.json`, annotated.

    Its `measurement_sha256` is carried over UNCHANGED — annotating does
    not re-measure anything. Never overwrites an existing INVALID slot: it
    walks to the next free index, so no failed run can be buried by
    another.
    """
    report = json.loads(path.read_text(encoding="utf-8"))
    report.setdefault("e2", {})
    report["e2"]["status"] = "INVALID"
    report["e2"]["invalid_cause"] = cause
    report["e2"]["superseded_by"] = superseded_by
    n = 1
    while (path.parent / f"{path.stem}-INVALID-{n}.json").exists():
        n += 1
    dest = path.parent / f"{path.stem}-INVALID-{n}.json"
    dest.write_text(json.dumps(report, indent=1, sort_keys=True,
                               ensure_ascii=False) + "\n", encoding="utf-8")
    path.unlink()
    return dest


def publish(path: Path, report: dict) -> None:
    """Write a report, REFUSING to overwrite a different measurement.

    `write_text` used to clobber whatever was there, so a re-run could
    bury a published run while the manifest required keeping it. A
    succession goes through `invalidate()` first.
    """
    if path.exists():
        old = json.loads(path.read_text(encoding="utf-8"))
        if old.get("measurement_sha256") != report["measurement_sha256"]:
            raise SystemExit(
                f"REFUS d'écraser {path.name} : une mesure DIFFÉRENTE y est "
                f"déjà publiée ({old.get('measurement_sha256', '?')[:16]}… "
                f"vs {report['measurement_sha256'][:16]}…). Invalider "
                "d'abord (invalidate()), pour que l'ancien run soit "
                "conservé avec sa cause.")
    path.write_text(
        json.dumps(report, indent=1, sort_keys=True, ensure_ascii=False)
        + "\n", encoding="utf-8")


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
