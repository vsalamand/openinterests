#!/usr/bin/env python3
"""THE WHOLE PROOF OF ONE COMMIT, BEFORE IT IS INSTALLED ON MAINNET (Codex framing review of the CI budget, 2026-11-26:
« la suite complète avant Mainnet n'a pas de chemin de preuve complet »). A PR pays only the tests its change concerns;
the night plays the rest on main. A commit may go to Mainnet only when one `browser-nightly` run on THAT commit has all
its jobs green: the whole fast suite and the SDK form contract (`fast`), every browser test (`browser`), every heavy test
(`heavy`).

    python3 scripts/full_suite_green.py <sha>        exit 0: proven; 1: not proven (said why); 2: cannot read GitHub
    gh workflow run browser-nightly.yml --ref main   to prove main's head now rather than tonight

A run on another commit never counts, nor a run still going, nor one a job of which was skipped or cancelled."""
from __future__ import annotations

import json
import subprocess
import sys

REPO = "vsalamand/openinterests"
NEEDED = ("fast", "browser", "heavy")


def runs_on(sha: str) -> list:
    got = subprocess.run(["gh", "run", "list", "--repo", REPO, "--workflow", "browser-nightly.yml", "--commit", sha,
                          "--limit", "20", "--json", "databaseId,status,conclusion,headSha"], capture_output=True, text=True)
    if got.returncode != 0:
        raise RuntimeError(got.stderr.strip()[:200])
    return [r for r in json.loads(got.stdout or "[]") if r.get("headSha") == sha]


def jobs(run_id: int) -> dict:
    got = subprocess.run(["gh", "run", "view", str(run_id), "--repo", REPO, "--json", "jobs"], capture_output=True, text=True)
    if got.returncode != 0:
        raise RuntimeError(got.stderr.strip()[:200])
    return {j["name"]: j.get("conclusion") for j in json.loads(got.stdout).get("jobs", [])}


def proven(sha: str, *, runs=runs_on, jobs_of=jobs) -> tuple:
    """`(True, why)` when one finished nightly run on `sha` has every needed job a success; else `(False, why)`."""
    seen = []
    for r in runs(sha):
        if r.get("status") != "completed":
            seen.append(f"run {r['databaseId']} still {r.get('status')}")
            continue
        js = jobs_of(r["databaseId"])
        missing = [n for n in NEEDED if js.get(n) != "success"]
        if not missing:
            return True, f"run {r['databaseId']}: {', '.join(NEEDED)} green on {sha[:8]}"
        seen.append(f"run {r['databaseId']}: not green — " + ", ".join(f"{n}={js.get(n)}" for n in missing))
    return False, "; ".join(seen) or f"no browser-nightly run on {sha[:8]} — `gh workflow run browser-nightly.yml --ref main`"


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1 or len(argv[0]) < 7:
        print(__doc__)
        return 2
    try:
        ok, why = proven(argv[0])
    except RuntimeError as exc:
        print(f"full suite not read: {exc}")
        return 2
    print(("PROVEN: " if ok else "NOT PROVEN: ") + why)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
