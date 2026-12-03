#!/usr/bin/env python3
"""THE WHOLE PROOF OF ONE COMMIT, BEFORE IT IS INSTALLED ON MAINNET (CI budget, CADRAGE-r3 §2.1). Ordinary PRs use local validation.
This on-demand proof plays the whole tree. A commit is PROVEN when one finished run of the
`browser-nightly` workflow, on `main` (its definition), is TITLED with THIS exact SHA and every one of its jobs is a
success — the jobs read from the workflow file itself, never copied here (today: the whole fast suite and the SDK form
contract, `fast`; every browser test, `browser`; every heavy test, `heavy`).

    python3 scripts/full_suite_green.py <sha>                   exit 0: PROVEN; 1: not proven (said why); 2: GitHub not read
    python3 scripts/full_suite_green.py <sha> --record [DIR]     the same, and the record written to DIR/<sha>.json
                                                                  (default ~/.cache/openinterests/proofs) once proven
    gh workflow run browser-nightly.yml --ref main -f sha=<sha>   to prove the exact merged commit

The record is what the Mainnet machine reads before installing (deploy/mainnet-env.sh, `proof_holds`): the commit, the
run, its jobs and the time of the reading. A run titled for another commit never counts, nor a run still going, nor one
a job of which was skipped or cancelled, nor a run on another branch. GitHub not read is never an absence nor a proof."""
from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = "vsalamand/openinterests"
WORKFLOW = "browser-nightly.yml"
FLOW = Path(__file__).resolve().parents[1] / ".github" / "workflows" / WORKFLOW
RECORDS = Path.home() / ".cache" / "openinterests" / "proofs"
FULL_SHA = re.compile(r"^[0-9a-f]{40}$")


def needed(flow: Path = FLOW) -> list:
    """The jobs the proof requires: every job of the workflow, by the name GitHub gives it (its `name:`, else its key)."""
    text = flow.read_text(encoding="utf-8")
    jobs, current = [], None
    for line in text.split("\n"):
        m = re.match(r"^  ([A-Za-z0-9_-]+):\s*$", line)
        if line.startswith("jobs:"):
            current = "jobs"
            continue
        if current == "jobs":
            if line and not line.startswith(" ") and not line.startswith("#"):
                break
            if m:
                jobs.append([m.group(1), m.group(1), []])
            n = re.match(r"^    name:\s*(.+?)\s*$", line)
            if n and jobs:
                jobs[-1][1] = n.group(1).strip("\"'")
            #: A LANE SPREAD OVER SEVERAL MACHINES (discovery 79, 2026-11-30): one job per value of its `matrix.shard`,
            #: each required under the name GitHub gives it — `browser (1)`, `browser (2)`, …
            s = re.match(r"^        shard:\s*\[(.+)\]\s*$", line)
            if s and jobs:
                jobs[-1][2] = [x.strip() for x in s.group(1).split(",") if x.strip()]
    if not jobs:
        raise RuntimeError(f"no job read in {flow}")
    return [f"{name} ({s})" for _key, name, shards in jobs for s in shards] + [name for _k, name, sh in jobs if not sh]


def title_sha(run: dict) -> str:
    """The commit a run proves: the last word of its title (`browser-nightly <sha>`)."""
    words = (run.get("displayTitle") or "").split()
    return words[-1] if words else ""


def runs_listed() -> list:
    got = subprocess.run(["gh", "run", "list", "--repo", REPO, "--workflow", WORKFLOW, "--branch", "main", "--limit", "100",
                          "--json", "databaseId,status,conclusion,displayTitle,headBranch,headSha,event,createdAt,startedAt"],
                         capture_output=True, text=True)
    if got.returncode != 0:
        raise RuntimeError(got.stderr.strip()[:200] or f"gh exited {got.returncode}")
    return json.loads(got.stdout or "[]")


def jobs(run_id: int) -> dict:
    got = subprocess.run(["gh", "run", "view", str(run_id), "--repo", REPO, "--json", "jobs"], capture_output=True, text=True)
    if got.returncode != 0:
        raise RuntimeError(got.stderr.strip()[:200] or f"gh exited {got.returncode}")
    return {j["name"]: j.get("conclusion") for j in json.loads(got.stdout).get("jobs", [])}


def proven(sha: str, *, runs=None, jobs_of=None) -> tuple:
    """`(True, why)` when proven, else `(False, why)` — `proof` without its record."""
    return proof(sha, runs=runs, jobs_of=jobs_of)[:2]


def proof(sha: str, *, runs=None, jobs_of=None) -> tuple:
    """`(True, why, record)` when one finished run on main titled `sha` has every needed job a success; else
    `(False, why, None)`. Raises RuntimeError when GitHub is not read."""
    runs, jobs_of = runs or runs_listed, jobs_of or jobs
    need, seen = needed(), []
    for r in runs():
        if title_sha(r) != sha or r.get("headBranch") != "main":
            continue
        if r.get("status") != "completed":
            seen.append(f"run {r['databaseId']} still {r.get('status')}")
            continue
        if r.get("conclusion") != "success":
            seen.append(f"run {r['databaseId']}: conclusion {r.get('conclusion')}")
            continue
        js = jobs_of(r["databaseId"])
        #: THE JOBS THE WORKFLOW NAMES, AND EVERY JOB THE RUN RETURNED (Codex code review of 255a8a47: a job of main's
        #: workflow absent from the checkout reading it was ignored)
        missing = [n for n in need if js.get(n) != "success"] + sorted(n for n, c in js.items()
                                                                        if n not in need and c != "success")
        if not missing:
            record = {"commit": sha, "run": r["databaseId"], "workflow": WORKFLOW, "jobs": dict(sorted(js.items())),
                      "read_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
            return True, f"run {r['databaseId']}: {', '.join(need)} green on {sha[:8]}", record
        seen.append(f"run {r['databaseId']}: not green — " + ", ".join(f"{n}={js.get(n)}" for n in missing))
    return False, "; ".join(seen) or (f"no browser-nightly run on main titled {sha[:8]} — "
                                       f"`gh workflow run {WORKFLOW} --ref main -f sha={sha}`"), None


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    record_to = None
    if "--record" in argv:
        i = argv.index("--record")
        nxt = argv[i + 1:i + 2]
        record_to = Path(nxt[0]) if nxt and not FULL_SHA.match(nxt[0]) else RECORDS
        del argv[i:i + (2 if nxt and not FULL_SHA.match(nxt[0]) else 1)]
    if len(argv) != 1 or not FULL_SHA.match(argv[0]):
        print(__doc__)
        return 2
    sha = argv[0]
    try:
        ok, why, record = proof(sha)
    except (RuntimeError, OSError, ValueError) as exc:
        print(f"full suite not read: {exc}")
        return 2
    print(("PROVEN: " if ok else "NOT PROVEN: ") + why)
    if ok and record_to is not None:
        record_to.mkdir(parents=True, exist_ok=True)
        out = record_to / f"{sha}.json"
        out.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
        print(f"record: {out} — put it on the machine as /etc/openinterests-mainnet/proofs/{sha}.json")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
