#!/usr/bin/env python3
"""RUN the S2 crash-test on the frozen §5bis re-instantiation M1-C1-V2.

    PYTHONPATH=src python3 scripts/s2_crashtest_m1c1_v2.py --run

WHAT THIS PRODUCES, AND WHAT IT CANNOT PRODUCE
-----------------------------------------------
`docs/programs/M1/M1-C1-V2-STRESS-REPORT.json` (§S2.9), hashed. Its verdict
is KILL or PASS, and PASS is **the absence of objection**, never evidence
for the candidate: the rules were fitted on these very windows during the
legacy stage E, so surviving proves nothing and dying informs (§S2.1,
§6.4). Nothing in this script can produce a number that argues FOR the
candidate, and the report says so in its own text.

THE ORDER OF OPERATIONS IS THE PROTOCOL
----------------------------------------
1. the bundle must hash to its frozen identity (§1.1) — otherwise the
   thing about to be stressed is not the thing that was frozen;
2. the thresholds handed to the battery must hash to the value written at
   T0 (§S2.6) — `run_battery` refuses otherwise, and that refusal is what
   stops a threshold moving between the freeze and the run;
3. the witnesses must reproduce the legacy exploration's published
   Calmar_robuste (`m1_adapter.assert_parity`) — a witness rebuilt from
   prose and unchecked is one K-S2b would decide on blind;
4. only then does the battery run.

The registry line is appended AFTER the report is written and hashed, and
it carries the verdict either way. A KILL is recorded exactly as loudly as
a PASS: a run whose bad outcome could go unwritten is not a gate.

§S2.10, and it is not an abstraction here: a KILL kills the candidate, and
the programme returns to S1 only if its trial budget is not exhausted.
M1-C1-V2 is the SECOND and LAST freeze of M1's S1 budget (§5bis.9), so a
KILL at this crash-test **kills the M1 PROGRAMME**.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "scripts"))

from openinterests.research import prereg                       # noqa: E402
from openinterests.research.machine import m1_adapter as A      # noqa: E402
from openinterests.research.machine import registry as R        # noqa: E402
from openinterests.research.machine import stress               # noqa: E402

import freeze_m1c1_v2 as FZ                                     # noqa: E402

BUNDLE = REPO / "docs" / "programs" / "M1" / "M1-C1-V2-BUNDLE.json"
REPORT = REPO / "docs" / "programs" / "M1" / "M1-C1-V2-STRESS-REPORT.json"
PREREG = REPO / "docs" / "PREREGISTRATIONS.jsonl"
NAME = "M1-C1-V2"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", action="store_true", required=True)
    ap.add_argument("--ts", default=None, help="readout timestamp (ISO Z)")
    a = ap.parse_args(argv)

    if FZ.main(["--check"]) != 0:
        raise SystemExit(
            "le bundle ne hashe plus à son identité — ce qui serait stressé "
            "n'est pas ce qui a été gelé (§1.1)")
    bundle = json.loads(BUNDLE.read_text(encoding="utf-8"))
    gates = bundle["gates"]["S2"]

    measure = A.M1Measure()
    print("1/3 parité des témoins contre l'exploration legacy…", flush=True)
    parity = A.assert_parity(measure)
    for arm, row in parity["arms"].items():
        print(f"    {arm:18s} publié {row['published']:>8} "
              f"mesuré {row['measured']:.5f}  n={row['n_trades']}")

    print("2/3 batterie S2 (K-S2a..e + diagnostics non tueurs)…", flush=True)
    t0 = time.time()
    report = stress.run_battery(
        A.candidate_for(NAME, bundle["sha_bundle"]),
        measure,
        expect_thresholds_sha=gates["thresholds_sha"],
        thresholds=gates["thresholds"],
        diagnostics=True)
    elapsed = time.time() - t0

    # The provenance the report needs to be worth anything later: what was
    # frozen, what was actually indexed, and how the witnesses earned the
    # right to be witnesses. Recorded BEFORE the hash, so the hash covers
    # them.
    report["parity"] = parity
    report["access_proof"] = measure.verify_bounds()
    report["migration"] = {"derived_from": bundle["derived_from"],
                           "clause": "docs/MACHINE-V2.md R3 §5bis"}
    report["elapsed_seconds"] = round(elapsed, 1)
    sha = stress.report_sha256(report)
    report["sha256"] = sha
    REPORT.write_text(json.dumps(report, indent=2, sort_keys=True,
                                 ensure_ascii=False) + "\n",
                      encoding="utf-8")

    verdict = report["verdict"]
    print(f"3/3 VERDICT : {verdict}"
          + (f" — kills : {', '.join(report['kills'])}"
             if report["kills"] else " (aucune objection déclenchée)"))
    for kid, res in sorted(report["checks"].items()):
        print(f"    {kid} {'KILL' if res['triggered'] else 'ok  '} "
              f"— {res['rule'][:74]}")
    print(f"    rapport {REPORT.relative_to(REPO)}  sha256 {sha[:16]}  "
          f"({elapsed:.0f}s)")

    ts = a.ts or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    commit = FZ.head_commit()
    killed = verdict == "KILL"
    prereg.register(
        PREREG, name=f"machine-v2-M1C1V2-stress-readout",
        kind="stress_readout", ts=ts, fixed_by=commit,
        hypothesis=(
            f"Readout du crash-test S2 de {NAME} (sha_bundle "
            f"{bundle['sha_bundle']}), batterie KILL-ONLY sur la fenêtre "
            f"d'exploration legacy {list(A.WINDOW)}. Verdict : {verdict}"
            + (f" (kills : {', '.join(report['kills'])})" if killed else "")
            + f". Rapport hashé sha256 {sha}. PASS n'est PAS un argument de "
            "promotion : le candidat a été ajusté sur ces fenêtres, y "
            "survivre ne prouve rien (§S2.1, §6.4) ; seul le post-T0 promeut."),
        threshold=gates["thresholds"],
        population=(f"fenêtre d'exploration legacy {list(A.WINDOW)} "
                    "uniquement ; univers PIT top-25 ∩ 20 symboles Binance"),
        exclusions=("Holdout-2 (scellé) ; [T0 legacy, T0 migré) — forward "
                    "scellé du legacy (§5bis.7) ; toute donnée post-T0 ; "
                    "toute retouche du candidat (= candidat neuf, §1.1)"),
        metric=("Calmar_robuste (déf. M1 §4.3) pour K-S2b/K-S2c ; R_an pour "
                f"K-S2a/K-S2d/K-S2e ; bootstrap stationnaire L={A.L_BLOCK}, "
                "1000 réplications, fill pessimiste"))

    R.append({
        "ts": ts, "program": "M1", "candidate": NAME,
        "stage": "S_KILLED" if killed else "S_STRESSED",
        "event": "kill" if killed else "stage_enter",
        "commit": commit, "sha_bundle": bundle["sha_bundle"],
        "capital_engaged_usd": 0, "capital_max_loss_usd": 0,
        "outcomes": "visible", "derived_from": bundle["derived_from"],
        "status": "KILLED" if killed else "STRESSED",
        "next_gate": (
            "aucun — candidat mort au crash-test S2 ; §5bis.9 : ce gel "
            "était le 2e et DERNIER du budget S1 de M1, donc §S2.10 tue le "
            "PROGRAMME M1 (le legacy M1-C1 continue intact sous son "
            "protocole propre, §5bis.12)"
            if killed else
            "S3 shadow technique : 14 j de parité consécutifs ET >= 5 "
            "signaux bout-en-bout ET >= 7 j propres après le dernier fix "
            "d'infra ET préconditions V5.2 §12.1 (7 j testnet, pre-live "
            "gate haché). Performance paper SCELLÉE. Puis GO Vincent"),
        # For a PASS, the earliest S3 gate is 14 days from the shadow
        # start, and the shadow cannot start before this readout. The
        # legacy shadow's accumulated parity days are NOT counted — the
        # conservative reading declared in the bundle (§3: a loosening
        # would need a written justification, and none is claimed).
        "next_gate_earliest": (
            ts[:10] if killed else
            time.strftime("%Y-%m-%d", time.gmtime(
                time.mktime(time.strptime(ts, "%Y-%m-%dT%H:%M:%SZ"))
                - time.timezone + 14 * 86400))),
        "owner_action": None,
        "note": (f"rapport de stress sha256 {sha[:16]} ; PASS = absence "
                 "d'objection sur fenêtres brûlées, jamais une preuve "
                 "(§S2.1)")})
    return 1 if killed else 0


if __name__ == "__main__":
    raise SystemExit(main())
