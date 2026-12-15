#!/usr/bin/env python3
"""ONE DELIVERY CHAIN FOR A CANDIDATE, TIMED, FROM THE MERGE TO THE PRODUCT SERVED (discovery 79, 2026-11-30; the lighter
circuit Vincent ratified on 2026-12-15: « Oui, OK, je vais y aller. Tu peux tout mettre en place maintenant. »).

    python3 scripts/deliver.py <pr> --review "<receipt>" [--reviewer <who>] [merge options…]   compose the proof, merge,
                                                                                               then the lane below
    python3 scripts/deliver.py <pr> --proof <file> [merge options…]     the same with a proof file written by hand
    python3 scripts/deliver.py --sha <sha>                              a commit of main already merged
    [--served-commit <sha>]                                             the commit Mainnet serves, when no log says it
    python3 scripts/deliver.py --served <sha>                           mark a delivery served by hand

1. merge — the proof file COMPOSED HERE (head and base read from GitHub and origin/main, the local receipt of the head's
   tree read with `local_tests.receipt_of`, the review's receipt given by `--review`), then
   `scripts/merge_when_green.sh <pr> --proof <file>` (main's copy and the reviewed pair);
2. the lane, CHOSEN BY THE FILES, never by judgement: the diff from the commit Mainnet serves (the newest delivery log
   marked `served`, or `--served-commit`) against the capital paths (deploy/capital-paths.txt, as the SERVED commit lists
   them, the list `deploy/mainnet-env.sh` reads):
   - FAST (no capital path): the local record (the merge commit, its tree, the local receipt of that tree read, never
     written, made against a base the commit contains and having run a test file unless the diff is documents only);
     installed at once; then the full proof (`browser-nightly.yml`), followed job by job; red on a product test, the
     served release is put back (`mainnet-swap.sh <previous served sha>`) and the chain says which tests;
   - CAPITAL (a capital path, or the served commit, its list or the diff unknown): the full proof first, green, then the
     installation — as before.
   A commit not on origin/main is refused before anything (`--sha`).
3. the Mainnet gestures, RUN HERE ONE BY ONE, each judged first by `scripts/mainnet_guard.py` in this process (its
   `reason`, the classifier of the Bash hook): a command it would ask Vincent for stops the chain, never run — so the
   escape #1573 closed (a wrapper hiding ssh from the guard) stays closed. The record and the bundle deposited, the
   clone fast-forwarded, the swap run detached and its log read to DONE or STOP, `mainnet-env.sh inspect` read.

Every phase is timed in ~/.cache/openinterests/deliveries/<sha>.json: the PR's first commit, its opening, the merge, the
proof's dispatch and end, the record, the installation, the product served — the measure of the delivery's lead time
(target: 20 min from the request to the product served on the fast lane, read in DORA weekly). A phase that fails stops
the chain and says which; nothing is retried here (a red is read, never re-run)."""
from __future__ import annotations

import datetime as dt
import fnmatch
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path.home() / ".cache" / "openinterests"
PROOFS, LOGS = CACHE / "proofs", CACHE / "deliveries"
#: THE PROOF FILES OF THE MERGES, COMPOSED HERE
MERGE_PROOFS = CACHE / "merge-proofs"
#: THE LOCAL RECEIPTS, READ ONLY: `scripts/local_tests.py` alone writes there
STAMPS = CACHE / "local-green"
REPO = "vsalamand/openinterests"
SSH = "~/.cache/openinterests/mainnet-gestes/acces/ssh_config"
#: THE CAPITAL PATHS, read from the served commit (the same file and rule as deploy/mainnet-env.sh, `local_holds`)
CAPITAL_LIST = "deploy/capital-paths.txt"
SHA = re.compile(r"[0-9a-f]{40}\Z")
#: HOW OFTEN THE SWAP'S LOG IS READ (seconds), and for how long at most
SWAP_POLL, SWAP_LIMIT = 15, 20 * 60


class Held(RuntimeError):
    """A Mainnet command the guard would ask Vincent for: never run here."""


def git(*args) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True).stdout


def served_commit(given=None):
    """The commit Mainnet serves: `given`, else the newest delivery log marked `served`."""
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


def in_capital(path: str, entries: list) -> bool:
    """The rule of `inside_list` in deploy/mainnet-env.sh: a line ending in `/` is a folder, `*` a pattern crossing `/`
    (fnmatch's, as a shell's `case`), any other line one file."""
    return any(fnmatch.fnmatchcase(path, e + "*" if e.endswith("/") else e) for e in entries)


def needs_full(served, sha) -> tuple:
    """`(paths, why)`: the paths of the diff `served`..`sha` the served commit lists as capital: `[]` none (the fast
    lane); `None` when it cannot be told (no served commit, `sha` not descending from it, no list, a diff unread): the
    full proof first then, never a guess."""
    if not served:
        return None, "no commit read served on Mainnet (no delivery log marked `served`, no --served-commit)"
    if subprocess.run(["git", "-C", str(ROOT), "merge-base", "--is-ancestor", served, sha],
                      capture_output=True).returncode:
        return None, f"{sha[:8]} does not descend from the served {served[:8]}"
    try:
        listed = git("show", f"{served}:{CAPITAL_LIST}")
    except subprocess.CalledProcessError:
        return None, f"the served commit {served[:8]} lists no capital path ({CAPITAL_LIST})"
    entries = [e.strip() for e in listed.splitlines() if e.strip() and not e.strip().startswith("#")]
    if not entries:
        return None, f"the served commit {served[:8]} lists no capital path ({CAPITAL_LIST})"
    try:
        changed = git("-c", "core.quotepath=off", "diff", "--no-renames", "--name-only", served, sha).splitlines()
    except subprocess.CalledProcessError:
        return None, f"the diff {served[:8]}..{sha[:8]} is unread"
    try:
        added = git("-c", "core.quotepath=off", "diff", "--no-renames", "--diff-filter=A", "--name-only", served, sha,
                    "--", "src/").splitlines()
    except subprocess.CalledProcessError:
        return None, f"the files added in {served[:8]}..{sha[:8]} are unread"
    #: A FILE ADDED UNDER src/ IS CAPITAL TOO: a new module no line lists yet (security review of the circuit, 2026-12-15)
    hits = [p for p in changed if p and (in_capital(p, entries) or p in added)]
    if hits:
        return hits, (f"the diff from the served {served[:8]} changes capital paths ({CAPITAL_LIST}, or added under src/): "
                      f"{', '.join(hits[:5])}")
    return [], f"the diff from the served {served[:8]} changes no capital path ({len(changed)} path(s))"


def documents_only(changed) -> bool:
    """A DELIVERY OF DOCUMENTS ONLY, whose local receipt may have run no test file (the second adverse review of
    a4446d29): every path a Markdown file, or under `docs/` outside `docs/strategies/` (its configs are read by
    `scripts/machine/seed_strategy_drafts.py`). Any other diff keeps the demand of at least one test file."""
    paths = [p for p in changed if p]
    return bool(paths) and all(p.endswith(".md") or (p.startswith("docs/") and not p.startswith("docs/strategies/"))
                               for p in paths)


def _local_tests():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import local_tests
    return local_tests


def record_local(sha: str, served: str, log: dict, save) -> None:
    """THE LOCAL RECORD Mainnet accepts for a diff without a capital path (`local_holds`): the commit, its tree, and the
    local receipt of that tree, read here, never written (`scripts/local_tests.py` alone writes them)."""
    local_tests = _local_tests()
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


def compose_proof(pr: int, review: str, reviewer: str) -> Path:
    """THE PROOF FILE OF A MERGE, COMPOSED (lighter circuit, 2026-12-15: it was written by hand at each merge): the PR's
    head as GitHub has it, origin/main for its base, the local receipt of the head's tree read with the merge guard's
    own reader, and the independent review's receipt as given. The merge guard judges it as before."""
    head = gh("pr", "view", str(pr), "--repo", REPO, "--json", "headRefOid", "--jq", ".headRefOid").strip()
    if not SHA.match(head):
        raise RuntimeError(f"the head of PR #{pr} is not read ({head!r})")
    subprocess.run(["git", "-C", str(ROOT), "fetch", "-q", "origin", "main", head], check=True)
    base = git("rev-parse", "origin/main").strip()
    tree = git("rev-parse", "--verify", f"{head}^{{tree}}").strip()
    receipt, why = _local_tests().receipt_of(tree, STAMPS)
    if receipt is None:
        raise RuntimeError(f"no local receipt of the head's tree {tree[:12]} ({why}): check out {head[:12]} with "
                           "origin/main merged, run `python3 scripts/local_tests.py`")
    pair = {"head": head, "base": base}
    proof = {"repository": REPO, "pr": pr, **pair, "builder": "builder session",
             "local": {**pair, "verdict": "pass", "commands": ["python3 scripts/local_tests.py"],
                       "receipt": f"local-green/{tree}: {len(receipt['files'])} test file(s) green on base "
                                  f"{str(receipt.get('base'))[:12]}, ended {receipt.get('ended')}"},
             "review": {**pair, "verdict": "approve", "reviewer": reviewer, "receipt": review}}
    MERGE_PROOFS.mkdir(parents=True, exist_ok=True)
    out = MERGE_PROOFS / f"{pr}-{head[:12]}.json"
    out.write_text(json.dumps(proof, indent=2) + "\n")
    print(f"deliver: proof of PR #{pr} composed: {out}")
    return out


def pr_times(pr: int) -> dict:
    """The PR's first commit, its opening, its head branch and its merge commit."""
    info = json.loads(gh("pr", "view", str(pr), "--repo", REPO, "--json", "commits,createdAt,headRefName,mergeCommit"))
    first = min((c.get("authoredDate") or c.get("committedDate") for c in info["commits"]), default=None)
    return {"first_commit": first, "pr_opened": info["createdAt"], "branch": info["headRefName"],
            "merge_commit": (info.get("mergeCommit") or {}).get("oid")}


#: HOW MANY FAILURES OF A JOB ARE PRINTED (all are kept in the delivery log)
PRINTED = 20
#: HOW OFTEN THE PROOF'S JOBS ARE READ (seconds), and how many readings in a row may fail before the chain stops
POLL, UNREAD = 30, 5
#: A JOB THAT ANSWERED RED: the proof is lost; the job is said at once, the run followed to its end
RED = {"failure", "timed_out", "startup_failure"}
#: A LINE OF A JOB'S LOG, ITS TIME STAMP LEFT OUT
STAMP = re.compile(r"^\d{4}-\d\d-\d\dT[\d:.]+Z ?")


def failures(text: str, limit: "int | None" = None) -> list:
    """The failing tests a job's log names: pytest's short summary (`FAILED`/`ERROR` lines, `-rfE`), else each failure's
    section (its name, its `tests/…:line`, its first `E` line); then the workflow's own errors and pytest's count. The
    whole list (security review of the circuit, 2026-12-15: the rollback reads every failing file); `limit` cuts it,
    for a print only, its cut said by a line « ... and N more »."""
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
    if limit is not None and len(out) > limit:
        out = out[:limit] + [f"... and {len(out) - limit} more"]
    out += [x.split("::error::", 1)[-1] if "::error::" in x else x[len("##[error]"):]
            for x in lines if x.startswith(("##[error]", "::error::"))][:5]
    out += [x for x in lines if re.match(r"\d+ (failed|error)", x) and " in " in x][-1:]
    return out


def watch(run_id: int, log: dict, save) -> None:
    """THE RUN FOLLOWED JOB BY JOB TO ITS END: each job printed with its failures as soon as it is red, so the fix
    starts at once, and the run never cancelled, so one proof says every red part (Vincent, 2026-12-08: delivery speed
    first). Red at its end: the jobs green, red and unfinished kept in the delivery log, and the chain stopped
    (RuntimeError)."""
    unread, said, raw = 0, {}, {}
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
            raw[j["name"]] = verbatim(text)
            print(f"deliver: {j['name']} red (the run goes on to say every red part)", flush=True)
            shown = said[j["name"]]
            for x in shown[:PRINTED] + ([f"... and {len(shown) - PRINTED} more"] if len(shown) > PRINTED else []):
                print(f"  {x}", flush=True)
        if view.get("status") == "completed":
            #: WHAT THE ROLLBACK READS (`keep_release`): the run's conclusion, each job's, the red jobs' lines verbatim
            log.update({"proof_conclusion": view.get("conclusion"), "proof_raw": raw, "proof_conclusions": {
                j.get("name"): (j.get("conclusion") if j.get("status") == "completed" else j.get("status"))
                for j in jobs}})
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


#: A FAILING TEST AS PYTEST'S SHORT SUMMARY NAMES IT, AND NOTHING ELSE: anchored, its file before `::`
STRICT_FAILED = re.compile(r"^(FAILED|ERROR) (tests/[^\s:]+)::")
#: THE ONE ERROR LINE OF THE RUNNER A RED PYTEST STEP LEAVES
RUNNER_RED = "##[error]Process completed with exit code 1."


def verbatim(text: str) -> dict:
    """A red job's log as the rollback reads it: every `FAILED`/`ERROR` line and every error annotation, whole and in
    order, the time stamp alone removed. Never cut."""
    lines = [STAMP.sub("", x) for x in text.splitlines()]
    return {"failed": [x for x in lines if x.startswith(("FAILED", "ERROR"))],
            "errors": [x for x in lines if x.startswith(("##[error]", "::error::"))]}


#: THE TESTS OF THE DELIVERY'S OWN TOOLING, a fixed list (security review of the circuit, 2026-12-15): tooling that runs
#: on the Mac and never on Mainnet, none of it a capital path (tests/test_deliver.py holds it). A red made of these
#: alone leaves the new release served; any other red puts the release served before back
#: (their stems only: a test file's name written whole here would tie it to every test importing this script)
DELIVERY_TESTS = frozenset(f"tests/test_{stem}.py" for stem in (
    "harness_rules", "pr_says", "merge_when_green", "local_tests", "local_tests_guard", "session_rules",
    "daily_digest", "presentation_check", "proof_dispatch_guard", "review_budget", "auto_mode", "ci_relaunch"))


def keep_release(log: dict) -> bool:
    """THE NEW RELEASE STAYS SERVED AFTER A RED FULL PROOF ONLY WHEN EVERYTHING SAYS THE RED IS THE DELIVERY TOOLING'S
    (security review of the circuit, 2026-12-15, third finding on this decision: an allowlist, never a list of the cases
    that roll back): the run concluded `failure`; each job concluded `success` or `failure`, none unfinished, cancelled
    or skipped; each failed job's log read, its lines whole, at least one `FAILED`/`ERROR` line, every one of them
    parsed by `STRICT_FAILED` and naming a file of `DELIVERY_TESTS`, and no error annotation but the runner's own.
    Anything else — a line unparsed, an `::error::`, a job or a datum missing — puts the release served before back."""
    try:
        if log.get("proof_conclusion") != "failure":
            return False
        jobs, raw = log["proof_conclusions"], log["proof_raw"]
        if not jobs or any(c not in ("success", "failure") for c in jobs.values()):
            return False
        failed = [name for name, c in jobs.items() if c == "failure"]
        if not failed:
            return False
        for name in failed:
            got = raw[name]
            lines, errors = got["failed"], got["errors"]
            if not lines or any(e != RUNNER_RED for e in errors):
                return False
            for x in lines:
                m = STRICT_FAILED.match(x)
                if not m or m.group(2) not in DELIVERY_TESTS:
                    return False
        return True
    except (KeyError, TypeError, AttributeError):
        return False


def bundle(sha: str) -> Path:  # named oi-<sha>.bundle: uploaded into /root/ under that name
    """A bundle from the newest commit READ SERVED here (its delivery log) that `sha` contains — the machine has it —,
    else from 200 commits back. Never a commit only proven (install of ff84a4a1, 2026-11-30)."""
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


def gestures(sha: str, packed: Path) -> list:
    """The deposit of the record and the bundle, and the clone's fast-forward: each a command of its own."""
    return [
        f"scp -q -F {SSH} {PROOFS}/{sha}.json mnew:/etc/openinterests-mainnet/proofs/{sha}.json",
        f"scp -q -F {SSH} {packed} mnew:/root/",
        f'ssh -F {SSH} mnew "git -C /root/openinterests fetch -q /root/oi-{sha}.bundle '
        f'refs/heads/oi-deliver:refs/deploy/oi-deliver && git -C /root/openinterests merge --ff-only -q {sha} && '
        f'git -C /root/openinterests rev-parse --short=8 HEAD"']


def swap_command(sha: str, stamp: str) -> str:
    return (f'ssh -F {SSH} mnew "systemd-run --unit=oi-swap-{stamp} '
            f'--property=StandardOutput=file:/root/oi-swap-{stamp}.log '
            f'--property=StandardError=file:/root/oi-swap-{stamp}.log bash /root/openinterests/deploy/mainnet-swap.sh {sha}"')


def swap_reading(stamp: str) -> str:
    #: NOT ANCHORED: the swap's later lines open on the time (`12:00:00 STOP: …`)
    return (f"ssh -F {SSH} mnew \"systemctl is-active oi-swap-{stamp}; grep -E 'DONE:|STOP:' "
            f"/root/oi-swap-{stamp}.log | tail -n 1\"")


INSPECT = f'ssh -F {SSH} mnew "bash /root/openinterests/deploy/mainnet-env.sh inspect"'


def mainnet(command: str, timeout: int = 300) -> str:
    """ONE MAINNET COMMAND, JUDGED FIRST BY THE GUARD IN THIS PROCESS (`mainnet_guard.reason`, the Bash hook's own
    classifier): a command it would ask Vincent for is never run (`Held`); any other runs, visibly, and a failure stops
    the chain."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import mainnet_guard
    try:
        said = mainnet_guard.reason(command)
    except Exception as exc:                            # noqa: BLE001 — fails closed, as the hook does
        said = f"the Mainnet guard could not judge this command ({type(exc).__name__})"
    if said:
        raise Held(f"the Mainnet guard asks Vincent for `{command}`: {said} — not run")
    print(f"deliver: $ {command}", flush=True)
    got = subprocess.run(["bash", "-c", command], capture_output=True, text=True, timeout=timeout)
    if got.returncode:
        raise RuntimeError(f"`{command}` failed ({got.returncode}): {(got.stderr or got.stdout).strip()[-400:]}")
    return got.stdout


def swap(sha: str) -> None:
    """THE SWAP, DETACHED ON THE MACHINE (a dropped session never stops it half-way), its log read until DONE or STOP."""
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S")
    mainnet(swap_command(sha, stamp))
    reading, ended = swap_reading(stamp), time.time() + SWAP_LIMIT
    while time.time() < ended:
        time.sleep(SWAP_POLL)
        try:
            said = mainnet(reading)
        except RuntimeError as exc:                     # grep finds no line yet, or the unit is gone: read the text
            said = str(exc)
        if "DONE" in said:
            return
        if "STOP" in said or not re.search(r"\b(active|activating)\b", said):
            raise RuntimeError(f"the swap to {sha[:8]} ended without DONE: read /root/oi-swap-{stamp}.log ({said.strip()})")
    raise RuntimeError(f"the swap to {sha[:8]} is not DONE after {SWAP_LIMIT // 60} min: read /root/oi-swap-{stamp}.log")


def mark_served(sha: str, log: dict, save) -> None:
    log["served"] = now()
    save()


def install(sha: str, packed: Path, log: dict, save) -> None:
    """The record and the bundle deposited, the clone fast-forwarded, the swap read to DONE, Mainnet inspected."""
    for command in gestures(sha, packed):
        mainnet(command)
    log["install_started"] = now()
    save()
    swap(sha)
    print(mainnet(INSPECT).strip()[-1500:])
    log["installed"] = now()
    mark_served(sha, log, save)
    print(f"deliver: {sha[:8]} served on Mainnet (swap DONE, inspect read)")


def rollback(previous: str, sha: str, log: dict, save) -> None:
    """THE SERVED RELEASE PUT BACK after a red product test of the fast lane: the release served before, kept on the
    machine and marked « served here », swapped in; this delivery's log loses its mark, the previous one gets it again."""
    swap(previous)
    log.pop("served", None)
    log["rolled_back"] = now()
    save()
    prev = LOGS / f"{previous}.json"
    try:
        old = json.loads(prev.read_text())
    except (OSError, ValueError):
        old = {"commit": previous}
    old["served"] = now()
    prev.write_text(json.dumps(old, indent=2, sort_keys=True) + "\n")
    print(f"deliver: {previous[:8]} served again; {sha[:8]} rolled back")


def _option(argv: list, name: str):
    """The value of `name` in `argv`, removed from it; None when absent."""
    if name not in argv:
        return None
    i = argv.index(name)
    value = argv[i + 1] if i + 1 < len(argv) else ""
    del argv[i:i + 2]
    return value


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    LOGS.mkdir(parents=True, exist_ok=True)
    given = _option(argv, "--served-commit")
    if given is not None and not SHA.match(given):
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
        review, reviewer = _option(argv, "--review"), _option(argv, "--reviewer")
        if "--proof" not in argv:
            if not (review or "").strip():
                print("deliver: the review's receipt is required (`--review \"<reviewer, head, outcome>\"`), or `--proof`")
                return 2
            try:
                argv += ["--proof", str(compose_proof(pr, review.strip(), (reviewer or "").strip()
                                                      or "relecteur (Opus, fresh context)"))]
            except (RuntimeError, subprocess.CalledProcessError) as exc:
                print(f"deliver: the proof is not composed — {exc}")
                return 1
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
        hits, why = needs_full(served, sha)
        log["served_from"], log["capital_paths"] = served, hits
        print(f"deliver: {why}")
        if hits == []:
            #: THE FAST LANE: installed on its local record, the full proof after, the served release put back on red
            log["path"] = "fast"
            record_local(sha, served, log, save)
            install(sha, bundle(sha), log, save)
            print("deliver: the full proof (browser-nightly.yml) runs now, after the installation")
            try:
                prove(sha, log, save)
            except RuntimeError as exc:
                if keep_release(log):
                    print(f"deliver: {exc}\ndeliver: red on the delivery's own tests only: {sha[:8]} stays served; "
                          "fix them in a new commit")
                    return 1
                print(f"deliver: {exc}\ndeliver: red on a product test: the release served before, {served[:8]}, is "
                      "put back")
                rollback(served, sha, log, save)
                return 1
        else:
            #: THE CAPITAL LANE: the full proof green before anything is installed
            log["path"] = "capital"
            print("deliver: the full proof (browser-nightly.yml) is required before Mainnet: dispatched now")
            prove(sha, log, save)
            install(sha, bundle(sha), log, save)
    except Held as exc:
        log["held"] = str(exc)
        save()
        print(f"deliver: stopped, nothing more run — {exc}")
        return 1
    except (RuntimeError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        print(f"deliver: stopped — {exc}")
        return 1
    print(f"deliver: {sha[:8]} delivered; timings in {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
