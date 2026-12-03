#!/usr/bin/env python3
"""ONE DELIVERY CHAIN FOR A CANDIDATE, TIMED (discovery 79, 2026-11-30; Vincent: « une preuve complète déclenchée au
bon moment et un seul enchaînement de livraison pour le candidat »).

    python3 scripts/deliver.py <pr> --proof <file> [merge options…]   merge, prove, record, then the Mainnet gestures
    python3 scripts/deliver.py --sha <sha>                              prove and record a commit of main already merged

1. merge — `scripts/merge_when_green.sh <pr> --proof <file>` (main's copy and the reviewed pair);
2. prove — the merge commit, `browser-nightly.yml` dispatched on it at once and awaited (`gh run watch`): the full proof
   of the exact commit Mainnet will serve, started the moment it exists, never by hand later;
3. record — `scripts/full_suite_green.py <sha> --record`, and a git bundle from the last commit proven here;
4. the Mainnet gestures, PRINTED EXACT, never run here: each one run as its own visible command, judged by
   `scripts/mainnet_guard.py` (a wrapper hiding ssh is the escape #1573 closed — changing that is Vincent's).

Every phase is timed in ~/.cache/openinterests/deliveries/<sha>.json: the PR's first commit, its opening, its first CI
result, the merge, the proof's dispatch and end, the record — the measure of the delivery's lead time, before and after.
A phase that fails stops the chain and says which; nothing is retried here (a red is read, never re-run)."""
from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path.home() / ".cache" / "openinterests"
PROOFS, LOGS = CACHE / "proofs", CACHE / "deliveries"
REPO = "vsalamand/openinterests"
SSH = "~/.cache/openinterests/mainnet-gestes/acces/ssh_config"


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def gh(*args) -> str:
    got = subprocess.run(["gh", *args], capture_output=True, text=True)
    if got.returncode:
        raise RuntimeError(f"gh {' '.join(args[:3])}: {got.stderr.strip()[:300]}")
    return got.stdout


def pr_times(pr: int) -> dict:
    """The PR's first commit, its opening, its head branch and the end of its first `tests.yml` run."""
    info = json.loads(gh("pr", "view", str(pr), "--repo", REPO, "--json", "commits,createdAt,headRefName,mergeCommit"))
    first = min((c.get("authoredDate") or c.get("committedDate") for c in info["commits"]), default=None)
    runs = json.loads(gh("run", "list", "--repo", REPO, "--workflow", "tests.yml", "--branch", info["headRefName"],
                         "--limit", "50", "--json", "status,conclusion,createdAt,updatedAt"))
    done = sorted((r for r in runs if r["status"] == "completed" and r["conclusion"] in ("success", "failure")),
                  key=lambda r: r["createdAt"])
    return {"first_commit": first, "pr_opened": info["createdAt"], "branch": info["headRefName"],
            "first_ci_result": done[0]["updatedAt"] if done else None,
            "first_ci_conclusion": done[0]["conclusion"] if done else None, "ci_runs": len(done),
            "merge_commit": (info.get("mergeCommit") or {}).get("oid")}


def prove(sha: str, log: dict, save) -> None:
    log["proof_dispatched"] = now()
    save()
    gh("workflow", "run", "browser-nightly.yml", "--repo", REPO, "--ref", "main", "-f", f"sha={sha}")
    run_id = None
    for _ in range(60):
        time.sleep(5)
        runs = json.loads(gh("run", "list", "--repo", REPO, "--workflow", "browser-nightly.yml", "--limit", "10",
                             "--json", "databaseId,displayTitle,createdAt"))
        mine = [r for r in runs if r["displayTitle"].endswith(sha) and r["createdAt"] >= log["proof_dispatched"]]
        if mine:
            run_id = mine[0]["databaseId"]
            break
    if run_id is None:
        raise RuntimeError("the proof's run never appeared")
    log["proof_run"] = run_id
    save()
    subprocess.run(["gh", "run", "watch", str(run_id), "--repo", REPO, "--interval", "30", "--exit-status"],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    log["proof_finished"] = now()
    save()
    got = subprocess.run([sys.executable, str(ROOT / "scripts" / "full_suite_green.py"), sha, "--record"],
                         capture_output=True, text=True)
    print(got.stdout.strip())
    if got.returncode:
        log["proof"] = "red"
        save()
        raise RuntimeError(f"not proven: run {run_id} — read its failures (`gh run view {run_id} --log-failed`)")
    log["proof"], log["recorded"] = "green", now()
    save()


def bundle(sha: str) -> Path:  # named oi-<sha>.bundle: uploaded into /root/ under that name
    """A bundle from the newest commit READ SERVED here (`--served`, its delivery log) that `sha` contains — the machine
    has it —, else from 200 commits back. Never a commit only proven (install of ff84a4a1, 2026-11-30: c70f1689, proven
    and never installed, was the base; the machine lacked it)."""
    def served(p):
        try:
            return bool(json.loads(p.read_text()).get("served"))
        except (OSError, ValueError):
            return False
    bases = sorted((p for p in LOGS.glob("*.json") if served(p)), key=lambda p: p.stat().st_mtime, reverse=True)
    base = next((p.stem for p in bases if p.stem != sha and subprocess.run(
        ["git", "-C", str(ROOT), "merge-base", "--is-ancestor", p.stem, sha], capture_output=True).returncode == 0),
        f"{sha}~200")
    subprocess.run(["git", "-C", str(ROOT), "fetch", "-q", "origin", "main"], check=True)
    subprocess.run(["git", "-C", str(ROOT), "branch", "-f", "oi-deliver", sha], check=True, capture_output=True)
    out = CACHE / f"oi-{sha}.bundle"
    subprocess.run(["git", "-C", str(ROOT), "bundle", "create", "-q", str(out), f"{base}..oi-deliver"], check=True)
    return out


def gestures(sha: str, packed: Path) -> str:
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S")
    return "\n".join([
        f"C={SSH}",
        f"scp -q -F $C {PROOFS}/{sha}.json mnew:/etc/openinterests-mainnet/proofs/{sha}.json && "
        f"scp -q -F $C {packed} mnew:/root/",
        f'ssh -F $C mnew "git -C /root/openinterests fetch -q /root/oi-{sha}.bundle '
        f'refs/heads/oi-deliver:refs/deploy/oi-deliver && git -C /root/openinterests merge --ff-only -q {sha} && '
        f'git -C /root/openinterests rev-parse --short=8 HEAD"',
        f'ssh -F $C mnew "systemd-run --unit=oi-swap-{stamp} --property=StandardOutput=file:/root/oi-swap-{stamp}.log '
        f'--property=StandardError=file:/root/oi-swap-{stamp}.log bash /root/openinterests/deploy/mainnet-swap.sh {sha}"',
        f"# then: its log read to DONE or STOP (/root/oi-swap-{stamp}.log; the swap checks the GO itself — the secrets "
        f"of /etc/openinterests-mainnet are never read from here); Mainnet's state and its incidents, in its own register "
        f"(a bare incident check reads Testnet's): "
        f'ssh -F $C mnew "bash /root/openinterests/deploy/mainnet-env.sh inspect"'
        f"; the served pages read — `python3 scripts/deliver.py --served {sha}` times the end"])


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    LOGS.mkdir(parents=True, exist_ok=True)
    if argv[:1] == ["--served"] and len(argv) == 2:
        f = LOGS / f"{argv[1]}.json"
        log = json.loads(f.read_text())
        log["served"] = now()
        f.write_text(json.dumps(log, indent=2, sort_keys=True) + "\n")
        print(json.dumps(log, indent=2, sort_keys=True))
        return 0
    if argv[:1] == ["--sha"] and len(argv) == 2:
        sha, log = argv[1], {"started": now()}
    elif argv and argv[0].isdigit():
        pr, log = int(argv[0]), {"started": now(), "pr": int(argv[0])}
        merged = subprocess.run(["bash", str(ROOT / "scripts" / "merge_when_green.sh"), *argv])
        if merged.returncode:
            print(f"deliver: PR #{pr} not merged — the chain stops (merge_when_green.sh said why)")
            return 1
        log.update(pr_times(pr))
        log["merged"] = now()
        sha = log["merge_commit"]
        if not sha:
            print("deliver: the merge commit is not read")
            return 2
    else:
        print(__doc__)
        return 2
    path = LOGS / f"{sha}.json"

    def save():
        path.write_text(json.dumps({"commit": sha, **log}, indent=2, sort_keys=True) + "\n")
    save()
    try:
        prove(sha, log, save)
        packed = bundle(sha)
    except (RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"deliver: stopped — {exc}")
        return 1
    print(f"deliver: {sha[:8]} proven and recorded; timings in {path}\nThe Mainnet gestures, each run visibly:\n")
    print(gestures(sha, packed))
    return 0


if __name__ == "__main__":
    sys.exit(main())
