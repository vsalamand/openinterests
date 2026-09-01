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
        "windows_read": [list(w) for w in measure.windows_read],
        "allowed_window": list(A.CONTROLS[control]["window"]),
        "holdout2_never_read": all(
            not (w[0] < A.HOLDOUT2[1] and A.HOLDOUT2[0] < w[1])
            for w in measure.windows_read),
        "bootstrap_L": A.CONTROLS[control]["L"],
        "generated_at": datetime.datetime.now(
            datetime.timezone.utc).replace(microsecond=0).isoformat(),
    }
    return report


def content_sha(report: dict) -> str:
    """Hash of the MEASUREMENT, not of the moment it was written.

    `generated_at` is wall-clock: including it made every re-run produce a
    different hash while every measured value was identical, so the hash
    could not witness reproducibility — the one thing it is for. It is
    excluded here, and a test re-runs a control to prove the value is
    stable.
    """
    payload = {k: v for k, v in report.items() if k != "report_sha256"}
    payload["e2"] = {k: v for k, v in payload["e2"].items()
                     if k != "generated_at"}
    return stress.report_sha256(payload)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("controls", nargs="*", default=["H1", "H2", "HR1"])
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    for control in (a.controls or ["H1", "H2", "HR1"]):
        report = run_one(control)
        report["report_sha256"] = content_sha(report)
        path = OUT / f"STRESS-REPORT-{control}.json"
        path.write_text(
            json.dumps(report, indent=1, sort_keys=True, ensure_ascii=False)
            + "\n", encoding="utf-8")
        print(f"{control}: verdict={report['verdict']} "
              f"kills={report['kills']} sha={report['report_sha256'][:16]} "
              f"-> {path.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
