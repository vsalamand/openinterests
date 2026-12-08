#!/usr/bin/env python3
"""ONE DELIVERY CHAIN FOR A CANDIDATE, TIMED (discovery 79, 2026-11-30; Vincent: « une preuve complète déclenchée au
bon moment et un seul enchaînement de livraison pour le candidat »).

    python3 scripts/deliver.py <pr> --proof <file> [merge options…]   merge, prove, record, then the Mainnet gestures
    python3 scripts/deliver.py --sha <sha>                              prove and record a commit of main already merged
    [--served-commit <sha>]                                             the commit Mainnet serves, when no log says it

1. merge — `scripts/merge_when_green.sh <pr> --proof <file>` (main's copy and the reviewed pair);
2. prove, BY THE RISK (framing 89-livraison-continue, Vincent 2026-12-08: « je ne veux pas qu'on fasse des preuves
   complètes à chaque fois »): the diff from the commit Mainnet serves (the newest delivery log marked `served`, or
   `--served-commit`) against the paths without capital (deploy/local-proof-paths.txt, as the SERVED commit lists them,
   the list `deploy/mainnet-env.sh` reads):
   - every path listed, the commit descending from the served one: a LOCAL record, the merge commit, its tree, the
     local receipt of that tree read (never written) under ~/.cache/openinterests/local-green/, made against a base the
     commit contains and having run at least one test file; without it the chain stops and says how to make it;
   - any path not listed (a new file included), or the served commit or its list unknown: `browser-nightly.yml`
     dispatched on the merge commit at once, never by hand later, and FOLLOWED JOB BY JOB (Vincent, 2026-12-08: « On
     laisse pas courir 70 minutes si, tout de suite, on se rend compte que ça va pas »; run 48053423402, three parts red
     in their first five minutes): each job red is printed at once with its failing tests and their `E` lines, so
     the fix starts before the run ends; the run, about 11 minutes, is never cancelled, so one proof says every red
     part (Vincent, later the same day: delivery speed first; 9193d13e's cancelled parts hid failures one more proof
     found); the delivery log keeps the jobs green, red and unfinished (`watch`);
   A commit not on origin/main is refused before anything (`--sha`).
3. record: the local record, or `scripts/full_suite_green.py <sha> --record`; a git bundle from the last commit served;
4. the Mainnet gestures, PRINTED EXACT, never run here: each one run as its own visible command, judged by
   `scripts/mainnet_guard.py` (a wrapper hiding ssh is the escape #1573 closed — changing that is Vincent's).

Every phase is timed in ~/.cache/openinterests/deliveries/<sha>.json: the PR's first commit, its opening, its first CI
result, the merge, the proof's dispatch and end, the record — the measure of the delivery's lead time, before and after.
A phase that fails stops the chain and says which; nothing is retried here (a red is read, never re-run)."""
from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path.home() / ".cache" / "openinterests"
PROOFS, LOGS = CACHE / "proofs", CACHE / "deliveries"
#: THE LOCAL RECEIPTS, READ ONLY: `scripts/local_tests.py` alone writes there
STAMPS = CACHE / "local-green"
REPO = "vsalamand/openinterests"
SSH = "~/.cache/openinterests/mainnet-gestes/acces/ssh_config"
#: THE PATHS WITHOUT CAPITAL, read from the served commit (the same file and rule as deploy/mainnet-env.sh, `local_holds`)
LOCAL_LIST = "deploy/local-proof-paths.txt"
SHA = re.compile(r"[0-9a-f]{40}\Z")


def git(*args) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True).stdout


def served_commit(given=None):
    """The commit Mainnet serves: `given`, else the newest delivery log marked `served` (`deliver.py --served`)."""
    if given:
        return given
    best = None
    for p in LOGS.glob("*.json"):
        try:
            log = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(log, dict) and log.get("served"):
            sha = log.get("commit") or p.stem
            if SHA.match(str(sha)) and (best is None or str(log["served"]) > best[0]):
                best = (str(log["served"]), sha)
    return best[1] if best else None


def without_capital(path: str, entries: list) -> bool:
    """The rule of `outside_list` in deploy/mainnet-env.sh: a line ending in `/` is a folder, `*` a pattern crossing
    `/` (fnmatch's, as a shell's `case`), any other line one file."""
    import fnmatch
    return any(fnmatch.fnmatchcase(path, e + "*" if e.endswith("/") else e) for e in entries)


def needs_full(served, sha) -> tuple:
    """`(paths, why)`: the paths of the diff `served`..`sha` the served commit does not list without capital: `[]` none
    (the local record holds); `None` when it cannot be told (no served commit, `sha` not descending from it, no list, a
    diff unread): the full proof then, never a guess."""
    if not served:
        return None, "no commit read served on Mainnet (no delivery log marked `served`, no --served-commit)"
    if subprocess.run(["git", "-C", str(ROOT), "merge-base", "--is-ancestor", served, sha],
                      capture_output=True).returncode:
        return None, f"{sha[:8]} does not descend from the served {served[:8]}"
    try:
        listed = git("show", f"{served}:{LOCAL_LIST}")
    except subprocess.CalledProcessError:
        return None, f"the served commit {served[:8]} lists no path without capital ({LOCAL_LIST})"
    try:
        changed = git("-c", "core.quotepath=off", "diff", "--no-renames", "--name-only", served, sha).splitlines()
    except subprocess.CalledProcessError:
        return None, f"the diff {served[:8]}..{sha[:8]} is unread"
    entries = [e.strip() for e in listed.splitlines() if e.strip() and not e.strip().startswith("#")]
    outside = [p for p in changed if p and not without_capital(p, entries)]
    if outside:
        return outside, (f"the diff from the served {served[:8]} changes paths not listed without capital "
                         f"({LOCAL_LIST}): {', '.join(outside[:5])}")
    return [], f"the diff from the served {served[:8]} changes only paths without capital ({len(changed)} path(s))"


def documents_only(changed) -> bool:
    """A DELIVERY OF DOCUMENTS ONLY, whose local receipt may have run no test file (the second adverse review of
    a4446d29): every path a Markdown file, or under `docs/` outside `docs/strategies/` (its configs are read by
    `scripts/machine/seed_strategy_drafts.py`). Any other diff keeps the demand of at least one test file."""
    paths = [p for p in changed if p]
    return bool(paths) and all(p.endswith(".md") or (p.startswith("docs/") and not p.startswith("docs/strategies/"))
                               for p in paths)


def record_local(sha: str, served: str, log: dict, save) -> None:
    """THE LOCAL RECORD Mainnet accepts for a diff without capital (`local_holds`): the commit, its tree, and the local
    receipt of that tree, read here, never written (`scripts/local_tests.py` alone writes them)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import local_tests
    tree = git("rev-parse", "--verify", f"{sha}^{{tree}}").strip()
    #: THE READER THE MERGE GUARD USES (`local_tests.receipt_of`), and what it holds: a receipt made against a base this
    #: commit contains, that ran at least one test file unless the diff is documents only (the reviews of 0951b4c4)
    receipt, why = local_tests.receipt_of(tree, STAMPS)
    changed = git("-c", "core.quotepath=off", "diff", "--no-renames", "--name-only", served, sha).splitlines()
    if receipt is not None and not receipt["files"] and not documents_only(changed):
        receipt, why = None, "it ran no test file, and the diff is not documents only"
    if receipt is not None and not (SHA.match(str(receipt.get("base"))) and subprocess.run(
            ["git", "-C", str(ROOT), "merge-base", "--is-ancestor", receipt["base"], sha],
            capture_output=True).returncode == 0):
        receipt, why = None, f"its base {str(receipt.get('base'))[:12]} is not an ancestor of {sha[:8]}"
    if receipt is None:
        raise RuntimeError(f"no usable local receipt of the tree {tree[:12]} of {sha[:8]} ({why}): check out "
                           f"{sha[:12]}, run `python3 scripts/local_tests.py`, then `python3 scripts/deliver.py --sha {sha}`")
    record = {"commit": sha, "workflow": "local", "tree": tree, "served_from": served, "read_at": now(),
              "receipt": {"base": receipt.get("base"), "ended": receipt.get("ended"), "files": len(receipt["files"])}}
    PROOFS.mkdir(parents=True, exist_ok=True)
    (PROOFS / f"{sha}.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    log["proof"], log["recorded"] = "local", now()
    save()
    print(f"record: {PROOFS / f'{sha}.json'}: local, tree {tree[:12]}, receipt of {len(receipt['files'])} test file(s)")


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


#: HOW OFTEN THE PROOF'S JOBS ARE READ (seconds), and how many readings in a row may fail before the chain stops
POLL, UNREAD = 30, 5
#: A JOB THAT ANSWERED RED: the proof is lost; the job is said at once, the run followed to its end
RED = {"failure", "timed_out", "startup_failure"}
#: A LINE OF A JOB'S LOG, ITS TIME STAMP LEFT OUT
STAMP = re.compile(r"^\d{4}-\d\d-\d\dT[\d:.]+Z ?")


def failures(text: str, limit: int = 20) -> list:
    """The failing tests a job's log names: pytest's short summary (`FAILED`/`ERROR` lines, `-rfE`), else each failure's
    section (its name, its `tests/…:line`, its first `E` line); then the workflow's own errors and pytest's count."""
    lines = [STAMP.sub("", x) for x in text.splitlines()]
    out = []
    for x in lines:
        m = re.match(r"(FAILED|ERROR) (tests/\S+)(?: - (.*))?$", x)
        if m:
            out.append(f"{m.group(1)} {m.group(2)}" + (f": {m.group(3)[:200]}" if m.group(3) else ""))
    if not out:
        sections = []
        for x in lines:
            h = re.match(r"_{3,} (.+?) _{3,}$", x)
            if h:
                sections.append([h.group(1), "", ""])
            elif sections and not sections[-1][1] and re.match(r"tests/\S+\.py:\d+", x):
                sections[-1][1] = x.split(" ")[0].rstrip(":")
            elif sections and x.startswith("E ") and (not sections[-1][2] or sections[-1][2].endswith(":")):
                #: THE FIRST `E` LINE, and the next when it only opens a message (`SystemExit: ANCRES PÉRIMÉES :`)
                sections[-1][2] = (sections[-1][2] + " " + x[1:].strip()).strip()[:200]
        out = [f"FAILED {name}" + (f" ({where})" if where else "") + (f": {e}" if e else "")
               for name, where, e in sections]
    out = out[:limit] + ([f"... and {len(out) - limit} more"] if len(out) > limit else [])
    out += [x.split("::error::", 1)[-1] if "::error::" in x else x[len("##[error]"):]
            for x in lines if x.startswith(("##[error]", "::error::"))][:5]
    out += [x for x in lines if re.match(r"\d+ (failed|error)", x) and " in " in x][-1:]
    return out


def watch(run_id: int, log: dict, save) -> None:
    """THE RUN FOLLOWED JOB BY JOB TO ITS END: each job printed with its failures as soon as it is red, so the fix
    starts at once, and the run never cancelled, so one proof says every red part (Vincent, 2026-12-08: delivery speed
    first; cancelled at its first red, 9193d13e hid browser (2) to (4), found by one more proof). Red at its end: the
    jobs green, red and unfinished kept in the delivery log, and the chain stopped (RuntimeError)."""
    unread, said = 0, {}
    while True:
        time.sleep(POLL)
        try:
            view = json.loads(gh("run", "view", str(run_id), "--repo", REPO, "--json", "status,conclusion,jobs"))
            unread = 0
        except (RuntimeError, ValueError) as exc:
            unread += 1
            if unread >= UNREAD:
                raise RuntimeError(f"run {run_id} unread {UNREAD} times in a row ({exc}): read it, never relaunch it")
            continue
        jobs = view.get("jobs") or []
        red = [j for j in jobs if j.get("conclusion") in RED]
        for j in red:
            if j["name"] in said:
                continue
            try:
                text = gh("api", f"repos/{REPO}/actions/jobs/{j.get('databaseId')}/logs")
            except RuntimeError:
                text = ""
            said[j["name"]] = failures(text) or [f"its log unread: `gh run view {run_id} --log-failed`"]
            print(f"deliver: {j['name']} red (the run goes on to say every red part)", flush=True)
            for x in said[j["name"]]:
                print(f"  {x}", flush=True)
        if view.get("status") == "completed" and said:
            log.update({"proof": "red", "proof_finished": now(), "proof_failures": said, "proof_jobs": {
                "green": sorted(j["name"] for j in jobs if j.get("conclusion") == "success"),
                "red": sorted(said),
                "unfinished": sorted(j["name"] for j in jobs if j.get("status") != "completed")}})
            save()
            raise RuntimeError(f"not proven: run {run_id} red: {', '.join(sorted(said))}. "
                               f"Fix them all in one new commit of main, whose proof plays again")
        if view.get("status") == "completed":
            if view.get("conclusion") == "success":
                return
            log.update({"proof": "red", "proof_finished": now(), "proof_jobs": {
                "green": sorted(j["name"] for j in jobs if j.get("conclusion") == "success"), "red": [],
                "unfinished": sorted(j["name"] for j in jobs if j.get("conclusion") != "success")}})
            save()
            raise RuntimeError(f"not proven: run {run_id} ended {view.get('conclusion')} with no job red: read it")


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
    print(f"deliver: run {run_id} followed job by job to its end, each red part said at once")
    watch(run_id, log, save)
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
    given = None
    if "--served-commit" in argv:
        i = argv.index("--served-commit")
        given = argv[i + 1] if i + 1 < len(argv) else ""
        del argv[i:i + 2]
        if not SHA.match(given):
            print("deliver: --served-commit takes a full commit SHA")
            return 2
    if argv[:1] == ["--served"] and len(argv) == 2:
        f = LOGS / f"{argv[1]}.json"
        log = json.loads(f.read_text())
        log["served"] = now()
        f.write_text(json.dumps(log, indent=2, sort_keys=True) + "\n")
        print(json.dumps(log, indent=2, sort_keys=True))
        return 0
    if argv[:1] == ["--sha"] and len(argv) == 2:
        sha, log = argv[1], {"started": now()}
        #: A COMMIT OF MAIN ONLY (the reviews of 0951b4c4): read against origin/main fetched now
        subprocess.run(["git", "-C", str(ROOT), "fetch", "-q", "origin", "main"])
        if not SHA.match(sha) or subprocess.run(["git", "-C", str(ROOT), "merge-base", "--is-ancestor", sha,
                                                 "origin/main"], capture_output=True).returncode:
            print(f"deliver: {sha} is not a commit of origin/main: nothing recorded, nothing dispatched")
            return 2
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
        subprocess.run(["git", "-C", str(ROOT), "fetch", "-q", "origin", "main"], check=True)
        served = served_commit(given)
        outside, why = needs_full(served, sha)
        log["served_from"], log["outside_local_list"] = served, outside
        print(f"deliver: {why}")
        if outside == []:
            log["path"] = "local"
            record_local(sha, served, log, save)
        else:
            log["path"] = "full"
            print("deliver: the full proof (browser-nightly.yml) is required: dispatched now")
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
