#!/usr/bin/env python3
"""ONE DELIVERY CHAIN FOR A CANDIDATE, TIMED, FROM THE MERGE TO THE PRODUCT SERVED (discovery 79, 2026-11-30; the lighter
circuit Vincent ratified on 2026-12-15: « Oui, OK, je vais y aller. Tu peux tout mettre en place maintenant. »).

    python3 scripts/deliver.py <pr> --review "<receipt>" [--reviewer <who>] [merge options…]   compose the proof, merge,
                                                                                               then the lane below
    python3 scripts/deliver.py <pr> --proof <file> [merge options…]     the same with a proof file written by hand
    python3 scripts/deliver.py --sha <sha>                              a commit of main already merged
    [--served-commit <sha>]                                             the commit Mainnet serves, when no log says it
    python3 scripts/deliver.py --served <sha>                           mark a delivery served by hand
    python3 scripts/deliver.py --resume                                 continue the delivery left pending; none: read
                                                                       the daily full proof for the fast releases

1. merge — the proof file COMPOSED HERE (head and base read from GitHub and origin/main, the local receipt of the head's
   tree read with `local_tests.receipt_of`, the review's receipt given by `--review`, which names the head and the base
   it read: refused when they are not these), then
   `scripts/merge_when_green.sh <pr> --proof <file>` (main's copy and the reviewed pair);
2. the lane, CHOSEN BY THE FILES, never by judgement: the diff from the commit Mainnet serves (the newest delivery log
   marked `served`, or `--served-commit`) against the capital paths (deploy/capital-paths.txt, as the SERVED commit lists
   them, the list `deploy/mainnet-env.sh` reads):
   - FAST (no capital path): the local record (the merge commit, its tree, the local receipt of that tree read, never
     written, made against a base the commit contains and having run a test file unless the diff is documents only);
     installed at once, then marked « proof due » (`proof_due`): no proof dispatched per delivery (Vincent, 2026-12-17,
     « oui si c'est la reco »: the Actions minutes at 2 to 3 times the budget). The DAILY full proof of main's head
     (`browser-nightly.yml`'s schedule, 03:00 UTC) covers every fast release served since the last proven one; read by
     `--resume` and before each delivery (`settle`): a green full proof of a commit containing them proves them; a
     concluded red one (the first answer for its commit), on a product test, puts the last proven release back
     (`mainnet-swap.sh <sha> --rollback`, `rollback`, as before) and the chain says which tests;
   - CAPITAL (a path the list names, a file added under src/, the last fast delivery rolled back with no full proof
     green since, or the served commit, its list or the diff unknown): the full proof first, green, then the
     installation — as before. A file that only imports the capital is not listed: it takes the fast lane, the risk
     Vincent accepted on 2026-12-15 (« Non, je préfère que ça couvre plus de choses, l'avoir rapide. J'accepte le risque. »).
   ONE DELIVERY AT A TIME, DURABLE (review 1 of the circuit, 2026-12-15): ~/.cache/openinterests/deliveries/PENDING.json
   (sha, previous, lane, state) is written before anything is installed and removed once the fast release is served
   (its proof then due at the daily run), the capital one installed, or a release rolled back. While it exists a new
   delivery is refused and `--resume` continues: a release whose swap was never read DONE is read on the machine, never
   guessed; only a concluded run that is not a success is a red. A new delivery is refused too while a red full proof
   covers a fast release still served (`--resume` puts the last proven release back first). The capital lane's proof
   plays the quarantine too (`quarantine=play`). A rollback that
   fails leaves it `rollback_failed`, said at each session start and in the day's digest.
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
#: THE DELIVERY UNDER WAY, AND THE LAST FAST DELIVERY ROLLED BACK (files of LOGS, never delivery logs)
PENDING_NAME, ROLLED_BACK_NAME = "PENDING.json", "ROLLED_BACK.json"
#: THE REVIEW'S RECEIPT NAMES THE HEAD AND THE BASE IT READ
REVIEWED = {k: re.compile(rf"\b{k}\b[\s:=]+([0-9a-f]{{8,40}})\b", re.I) for k in ("head", "base")}


class Held(RuntimeError):
    """A Mainnet command the guard would ask Vincent for: never run here."""


class Unread(Exception):
    """The proof's run not read (never appeared, or unread too many times in a row): no verdict, the delivery stays
    pending and `--resume` reads it again — never taken for a red, never for a green."""


def pending_path() -> Path:
    return LOGS / PENDING_NAME


def pending():
    """The delivery left pending, or None. An unreadable file is pending too (its text kept)."""
    try:
        text = pending_path().read_text()
    except FileNotFoundError:
        return None
    try:
        got = json.loads(text)
        return got if isinstance(got, dict) else {"unread": text[:200]}
    except ValueError:
        return {"unread": text[:200]}


def hold(sha: str, previous, lane: str) -> bool:
    """PENDING.json created, never overwritten (O_EXCL: two deliveries started together, one alone holds it)."""
    import os
    LOGS.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(pending_path(), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    except FileExistsError:
        return False
    with os.fdopen(fd, "w") as f:
        f.write(json.dumps({"sha": sha, "previous": previous, "lane": lane, "state": "installing", "since": now()},
                           indent=2, sort_keys=True) + "\n")
    return True


def set_pending(**fields) -> None:
    got = pending() or {}
    got.update(fields)
    pending_path().write_text(json.dumps(got, indent=2, sort_keys=True) + "\n")


def release_pending() -> None:
    pending_path().unlink(missing_ok=True)


def rolled_back():
    """The last fast delivery rolled back, while no full proof has been green since; None otherwise."""
    try:
        got = json.loads((LOGS / ROLLED_BACK_NAME).read_text())
    except FileNotFoundError:
        return None
    except ValueError:
        return {"sha": "?", "at": "?"}
    return got if isinstance(got, dict) else {"sha": "?", "at": "?"}


def git(*args) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True).stdout


def served_commit(given=None):
    """The commit Mainnet serves: `given`, else the newest delivery log marked `served`."""
    if given:
        return given
    best = None
    for p in LOGS.glob("*.json"):
        if p.name in (PENDING_NAME, ROLLED_BACK_NAME):
            continue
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
    back = rolled_back()
    if back:
        return None, (f"the fast delivery of {str(back.get('sha'))[:8]} was rolled back ({back.get('at')}): the capital "
                      "lane until a full proof is green")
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


def _script(name: str):
    import importlib
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    return importlib.import_module(name)


def _local_tests():
    return _script("local_tests")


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
    #: THE RELEASES `--resume` COULD PUT BACK WHILE THIS ONE IS SERVED (incident of 2026-12-21, Mainnet's disk full of
    #: releases): the machine keeps them beside the one served and the one before (`mainnet-env.sh`, `prune_releases`)
    record["keep"] = rollback_keeps(sha)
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
    #: THE REVIEW BOUND TO WHAT IT READ (review 1 of the circuit, 2026-12-15): its receipt names the head and the base
    for name, sha in (("head", head), ("base", base)):
        m = REVIEWED[name].search(review)
        if not m:
            raise RuntimeError(f"the review's receipt names no {name} (`{name} <sha>`, 8 hex at least): say which "
                               f"{name} the reviewer read")
        if not sha.startswith(m.group(1).lower()):
            raise RuntimeError(f"the review read the {name} {m.group(1)}, the {name} is now {sha[:12]}: review the "
                               "delta, then give its receipt")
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
    #: READ AT ONCE, THEN EVERY POLL: a run already concluded (the daily one, read by `settle`) is read without a wait
    first = True
    while True:
        if not first:
            time.sleep(POLL)
        first = False
        try:
            view = json.loads(gh("run", "view", str(run_id), "--repo", REPO, "--json", "status,conclusion,jobs"))
            unread = 0
        except (RuntimeError, ValueError) as exc:
            unread += 1
            if unread >= UNREAD:
                raise Unread(f"run {run_id} unread {UNREAD} times in a row ({exc}): "
                             "`python3 scripts/deliver.py --resume` reads it again, never relaunch it")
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


def dispatch_args(sha: str, play: bool) -> list:
    """`gh workflow run …` for the full proof of `sha`; `play`: every test, the quarantine ignored (`quarantine=play`,
    the workflow's OI_QUARANTINE) — the capital lane's proof, and the one that clears a rollback's marks."""
    return ["workflow", "run", "browser-nightly.yml", "--repo", REPO, "--ref", "main", "-f", f"sha={sha}"] + (
        ["-f", "quarantine=play"] if play else [])


def prove(sha: str, log: dict, save, play: bool = False) -> None:
    """The full proof dispatched, or, resumed, the run already dispatched read again; followed to its end, recorded.
    Only a concluded run says red (RuntimeError, from `watch`); a dispatch that fails, a run never found or unread, a
    record refused after a success: `Unread`, the delivery stays pending (review 2 of the circuit, 2026-12-15)."""
    run_id = log.get("proof_run")
    if run_id is None and log.get("proof_dispatched"):
        run_id = find_run(sha, log["proof_dispatched"])
    if run_id is None:
        log["proof_dispatched"], log["proof_played"] = now(), play
        save()
        try:
            gh(*dispatch_args(sha, play))
        except RuntimeError as exc:
            raise Unread(f"the full proof was not dispatched ({exc}): `python3 scripts/deliver.py --resume` "
                         "dispatches it again") from exc
        for _ in range(60):
            time.sleep(5)
            run_id = find_run(sha, log["proof_dispatched"])
            if run_id is not None:
                break
    if run_id is None:
        raise Unread("the proof's run never appeared: `python3 scripts/deliver.py --resume` looks for it again")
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
        log["proof"] = "unrecorded"
        save()
        raise Unread(f"run {run_id} concluded success but its record was refused (above): read it; "
                     "`python3 scripts/deliver.py --resume` reads it again")
    if log.get("proof_played"):
        #: THE RECORD SAYS EVERY TEST WAS PLAYED: the one that clears the machine's mark of a rollback (`check`)
        record = PROOFS / f"{sha}.json"
        got_record = json.loads(record.read_text())
        got_record["quarantine"] = "played"
        record.write_text(json.dumps(got_record, indent=2, sort_keys=True) + "\n")
    log["proof"], log["recorded"] = "green", now()
    save()


def find_run(sha: str, since: str):
    try:
        runs = json.loads(gh("run", "list", "--repo", REPO, "--workflow", "browser-nightly.yml", "--limit", "10",
                             "--json", "databaseId,displayTitle,createdAt"))
    except (RuntimeError, ValueError):
        return None
    mine = [r for r in runs if str(r.get("displayTitle", "")).endswith(sha) and str(r.get("createdAt", "")) >= since]
    return mine[0]["databaseId"] if mine else None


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


def swap_command(sha: str, stamp: str, rollback: bool = False) -> str:
    """`--rollback`: the swap writes the mark of the rollback on the machine first (`mainnet-env.sh rolled-back`), and no
    local record holds there until a full proof is green on the release served."""
    return (f'ssh -F {SSH} mnew "systemd-run --unit=oi-swap-{stamp} '
            f'--property=StandardOutput=file:/root/oi-swap-{stamp}.log '
            f'--property=StandardError=file:/root/oi-swap-{stamp}.log bash /root/openinterests/deploy/mainnet-swap.sh {sha}'
            f'{" --rollback" if rollback else ""}"')


def swap_reading(stamp: str) -> str:
    #: NOT ANCHORED: the swap's later lines open on the time (`12:00:00 STOP: …`)
    return (f"ssh -F {SSH} mnew \"systemctl is-active oi-swap-{stamp}; grep -E 'DONE:|STOP:' "
            f"/root/oi-swap-{stamp}.log | tail -n 1\"")


INSPECT = f'ssh -F {SSH} mnew "bash /root/openinterests/deploy/mainnet-env.sh inspect"'
#: WHAT THE MACHINE SERVES, READ (`current`'s release): never guessed from what this side last read
SERVED_READ = f'ssh -F {SSH} mnew "readlink /srv/openinterests-mainnet/current"'


def served_on_machine():
    """The release `current` names on Mainnet, or None when unread. A command the guard holds stops (Held)."""
    try:
        got = mainnet(SERVED_READ).strip().rstrip("/").rsplit("/", 1)[-1]
    except (RuntimeError, subprocess.TimeoutExpired) as exc:
        if isinstance(exc, Held):
            raise
        return None
    return got if SHA.match(got) else None


#: MAINNET OPEN AND UP, READ IN ONE COMMAND (incident of 2026-12-17, 13:17 UTC: the swap left the three services at
#: their start limit and trading closed, and `--resume` said « never installed; nothing to undo »): the switch's
#: presence (never its content) and each service's state
LEFT_UNITS = ("approval", "strategy-editor", "dashboard", "signer")
OPEN_READ = (f'ssh -F {SSH} mnew "test -e /etc/openinterests-mainnet/trading.env && echo open || echo closed; '
             f'systemctl is-active {" ".join(f"openinterests-mainnet-{u}.service" for u in LEFT_UNITS)} || true"')


def machine_left() -> str:
    """'' when Mainnet is read open with each service active; else what is wrong, in words. Unread is never '' (Held
    stops)."""
    try:
        lines = mainnet(OPEN_READ).split()
    except (RuntimeError, subprocess.TimeoutExpired) as exc:
        if isinstance(exc, Held):
            raise
        return f"Mainnet unread ({exc})"
    if len(lines) != 1 + len(LEFT_UNITS):
        return f"Mainnet read, its answer not understood ({' '.join(lines)[:200]})"
    wrong = [] if lines[0] == "open" else ["trading closed (no trading.env)"]
    wrong += [f"openinterests-mainnet-{u}.service {st}" for u, st in zip(LEFT_UNITS, lines[1:]) if st != "active"]
    return "; ".join(wrong)


LEFT_CLOSED_NAME = "LEFT_CLOSED.json"


def left_closed(sha: str, previous: str) -> bool:
    """MAINNET READ CLOSED OR A SERVICE DOWN AFTER A SWAP: said loudly and written to LEFT_CLOSED.json, which the session
    start says until a `--resume` reads Mainnet open and up (then removed). The delivery itself is never held for it:
    trading closed by Vincent's own decision must not stop every merge (review of the delta, 2026-12-17). True when so."""
    left = machine_left()
    marker = LOGS / LEFT_CLOSED_NAME
    if not left:
        marker.unlink(missing_ok=True)
        return False
    marker.write_text(json.dumps({"sha": sha, "previous": previous, "why": left, "at": now()}, indent=2,
                                 sort_keys=True) + "\n")
    print(f"deliver: MAINNET LEFT CLOSED OR A SERVICE DOWN, read at the delivery of {sha[:8]} ({str(previous)[:8]} "
          f"before): {left}. Read it (`mainnet-env.sh inspect`). Unless Vincent closed trading himself, say it to him: "
          "restarting the services or putting the switch back is his click. `python3 scripts/deliver.py --resume` "
          "reads it again")
    return True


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


SWAP_DONE, SWAP_STOP = re.compile(r"(^|\s)DONE:", re.M), re.compile(r"(^|\s)STOP:", re.M)


def swap(sha: str, rollback: bool = False) -> None:
    """THE SWAP, DETACHED ON THE MACHINE (a dropped session never stops it half-way), its log read until DONE or STOP."""
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S")
    mainnet(swap_command(sha, stamp, rollback))
    reading, ended = swap_reading(stamp), time.time() + SWAP_LIMIT
    while time.time() < ended:
        time.sleep(SWAP_POLL)
        #: ITS STDOUT ALONE (review 1 of the circuit, 2026-12-15: a failed reading's error carries the command, whose
        #: text names DONE: — it was read DONE). An ssh failure is read again at the next poll; Held and a timeout stop
        try:
            said = mainnet(reading)
        except Held:
            raise
        except RuntimeError as exc:
            print(f"deliver: the swap's log unread ({str(exc)[-200:]}), read again in {SWAP_POLL} s", flush=True)
            continue
        if SWAP_DONE.search(said):
            return
        if SWAP_STOP.search(said) or not re.search(r"\b(active|activating)\b", said):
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
    #: SERVED AT DONE (review 1 of the circuit, 2026-12-15): the mark never waits for a reading that may fail
    log["installed"] = now()
    mark_served(sha, log, save)
    set_pending(state="installed")
    try:
        print(mainnet(INSPECT).strip()[-1500:])
    except (RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"deliver: inspect unread after the swap ({str(exc)[-300:]}): read it by hand; the chain goes on")
    print(f"deliver: {sha[:8]} served on Mainnet (swap DONE)")


def rollback(previous: str, sha: str, log: dict, save) -> None:
    """THE SERVED RELEASE PUT BACK after a red product test of the fast lane: `previous`, the last release whose full
    proof is green, kept on the machine and marked « served here », swapped in; this delivery's log loses its mark, and
    so does every fast release awaiting its proof served after `previous` (the daily proof, 2026-12-17); the previous
    one gets it again. Failed: PENDING.json says `rollback_failed` (each session start and the day's digest say it) and
    the chain stops. Done: the next delivery takes the capital lane until a full proof is green (ROLLED_BACK.json)."""
    set_pending(state="rolling_back")
    try:
        swap(previous, rollback=True)
    except BaseException as exc:
        #: A ROLLBACK ALREADY DONE (a resumed one, review 2 of the circuit): the swap stops on « already served » while
        #: the machine serves the release put back — done, not failed
        on = None
        if "already served" in str(exc):
            try:
                on = served_on_machine()
            except Held:
                on = None
        if on != previous:
            set_pending(state="rollback_failed", why=str(exc)[-300:], at=now())
            raise
        print(f"deliver: {previous[:8]} is already served on Mainnet: the rollback was done")
        #: SERVED, BUT ITS REOPEN MAY HAVE FAILED (adversarial review of the delta, 2026-12-17): Mainnet read, said
        left_closed(previous, sha)
    log.pop("served", None)
    log.pop("proof_due", None)
    log["rolled_back"] = now()
    save()
    #: EVERY OTHER FAST RELEASE AWAITING ITS PROOF, SERVED AFTER THE ONE PUT BACK: undone with it
    for other, got in unproven():
        if other != sha and not ancestor(other, previous):
            got.pop("served", None)
            got.pop("proof_due", None)
            got["rolled_back"] = now()
            write_log(other, got)
    prev = LOGS / f"{previous}.json"
    try:
        old = json.loads(prev.read_text())
    except (OSError, ValueError):
        old = {"commit": previous}
    old["served"] = now()
    prev.write_text(json.dumps(old, indent=2, sort_keys=True) + "\n")
    (LOGS / ROLLED_BACK_NAME).write_text(json.dumps({"sha": sha, "previous": previous, "at": now()}) + "\n")
    release_pending()
    print(f"deliver: {previous[:8]} served again; {sha[:8]} rolled back; the next delivery takes the capital lane")


def _still_pending() -> str:
    held = pending()
    return ("" if held is None else f"\ndeliver: still pending ({held.get('state')}): "
            "`python3 scripts/deliver.py --resume` continues; nothing else is delivered meanwhile")


def _option(argv: list, name: str):
    """The value of `name` in `argv`, removed from it; None when absent."""
    if name not in argv:
        return None
    i = argv.index(name)
    value = argv[i + 1] if i + 1 < len(argv) else ""
    del argv[i:i + 2]
    return value


def after_install(sha: str, served: str, log: dict, save) -> int:
    """THE FAST LANE AFTER ITS INSTALLATION (Vincent, 2026-12-17, « oui si c'est la reco »): no full proof dispatched;
    the release is marked « proof due » and PENDING.json released, so the next delivery is not held all day. The daily
    full proof of main's head proves it, or puts the last proven release back (`settle`)."""
    log["proof_due"] = "daily"
    save()
    release_pending()
    print(f"deliver: {sha[:8]} served; its full proof is due at the daily run on main's head (browser-nightly.yml, "
          "03:00 UTC), which covers every fast delivery since the last proven one: "
          "`python3 scripts/deliver.py --resume` reads it")
    return 0


# -- the daily full proof of the fast lane (Vincent, 2026-12-17) -------------------------------------------------------

def delivery_logs():
    """`[(sha, log)]`: every delivery log of LOGS (PENDING.json and ROLLED_BACK.json are not delivery logs)."""
    out = []
    for p in LOGS.glob("*.json"):
        if p.name in (PENDING_NAME, ROLLED_BACK_NAME) or not SHA.match(p.stem):
            continue
        try:
            log = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(log, dict):
            out.append((p.stem, log))
    return out


def write_log(sha: str, log: dict) -> None:
    log.pop("commit", None)
    (LOGS / f"{sha}.json").write_text(json.dumps({"commit": sha, **log}, indent=2, sort_keys=True) + "\n")


def ancestor(a: str, b: str) -> bool:
    """`a` is `b` or an ancestor of it; unknown (an object missing here), False."""
    return subprocess.run(["git", "-C", str(ROOT), "merge-base", "--is-ancestor", a, b],
                          capture_output=True).returncode == 0


def depth(sha: str) -> int:
    """How many commits `sha` holds: a descendant always holds more than its ancestors. Unread, 0."""
    try:
        return int(git("rev-list", "--count", sha).strip())
    except (subprocess.CalledProcessError, ValueError):
        return 0


def unproven() -> list:
    """THE FAST RELEASES SERVED AWAITING THE DAILY FULL PROOF, `[(sha, log)]`, the oldest first."""
    got = [(sha, log) for sha, log in delivery_logs() if log.get("proof_due") and not log.get("rolled_back")]
    return sorted(got, key=lambda x: depth(x[0]))


def last_proven(served: str):
    """THE RELEASE A RED DAILY PROOF PUTS BACK: the newest release once installed (or read served), its full proof green
    or kept on a red of the delivery's own tooling, never rolled back, that `served` contains. None: none read."""
    best = None
    for sha, log in delivery_logs():
        if sha == served or log.get("rolled_back") or log.get("proof_due"):
            continue
        if not (log.get("proof") == "green" or log.get("kept")) or not (log.get("installed") or log.get("served")):
            continue
        if ancestor(sha, served) and (best is None or depth(sha) > best[0]):
            best = (depth(sha), sha)
    return best[1] if best else None


def rollback_keeps(sha: str) -> list:
    """WHAT `--resume` COULD PUT BACK WHILE `sha` IS SERVED, the oldest first (adversarial review of #1805, C3): the last
    proven release it contains, and, while a full proof that has not answered runs on a commit containing releases
    awaiting their proof, the newest of them — green, it becomes the last proven, two or more installations back.
    The runs unread: every release awaiting its proof that `sha` contains (any of them may be proven meanwhile)."""
    keep = [s for s in (last_proven(sha),) if s]
    waiting = [u for u, _ in unproven() if u != sha and ancestor(u, sha)]
    try:
        going = [_title_sha(r) for r in proof_runs() if r.get("status") != "completed" and _title_sha(r)]
        named = [max((u for u in waiting if ancestor(u, c)), key=depth, default=None) for c in going]
    except Unread:
        named = waiting
    for u in sorted({u for u in named if u}, key=depth):
        if u not in keep:
            keep.append(u)
    return keep


def proof_runs() -> list:
    """The full proofs on main (`browser-nightly.yml`), whatever started them. Unread: `Unread`, never an absence."""
    try:
        got = json.loads(gh("run", "list", "--repo", REPO, "--workflow", "browser-nightly.yml", "--branch", "main",
                            "--limit", "100", "--json",
                            "databaseId,status,conclusion,displayTitle,headBranch,createdAt,event"))
    except (RuntimeError, ValueError) as exc:
        raise Unread(f"the full proofs on main unread ({exc}): `python3 scripts/deliver.py --resume` reads them "
                     "again") from exc
    if not isinstance(got, list):
        raise Unread("the full proofs on main unread (not a list)")
    return got


def _title_sha(run: dict) -> str:
    words = str(run.get("displayTitle") or "").split()
    return words[-1] if words and SHA.match(words[-1]) else ""


#: A LANE'S TESTS, by its step's name, as the proof's refusal and its daily gate read them (browser-nightly.yml)
LANE_TESTS = ("Every browser test", "The whole fast suite", "Every heavy test", "Verify the SDK form contract")


def answered_red(run_id) -> bool:
    """THE RUN ANSWERED RED, read as the proof's refusal and its daily gate read it (reviews of #1737): a lane's tests
    failed, or `verify` refused after every lane's tests ran green. A run lost, cancelled or refused before its tests (a
    runner lost, a relaunch refused, the spending limit) answered nothing: the next daily run proves its head again.
    Unread: `Unread`, never an absence."""
    try:
        jobs = json.loads(gh("run", "view", str(run_id), "--repo", REPO, "--json", "jobs")).get("jobs") or []
        steps = [(j.get("name"), s) for j in jobs for s in j.get("steps") or []]
        lanes = {j.get("name") for j in jobs} - {"due", "plan", "verify"}
    except (RuntimeError, ValueError, AttributeError, TypeError) as exc:
        raise Unread(f"run {run_id} unread ({exc}): `python3 scripts/deliver.py --resume` reads it again") from exc

    def step(s, opening, conclusion):
        return str(s.get("name") or "").startswith(opening) and s.get("conclusion") == conclusion
    played = bool(lanes) and all(any(n == lane and step(s, LANE_TESTS, "success") for n, s in steps) for lane in lanes)
    return any(step(s, LANE_TESTS, "failure") for _, s in steps) or (
        played and any(step(s, "Every required test played", "failure") for _, s in steps))


#: A CAPITAL DELIVERY'S OWN RED IS LEFT THIS LONG TO ITS REPAIR (`own_red`), in hours
OWN_RED_H = 24


def own_red(run: dict) -> bool:
    """A CAPITAL DELIVERY'S OWN RED, STOPPED BEFORE ITS INSTALLATION, FOR A DAY: its log says the capital lane, never
    installed nor served, and names this very run (`proof_run`). From 2026-12-16 to 22 the five roll backs were all of
    this kind: seven fast releases taken back for the fault of a capital delivery merged above them, that Mainnet never
    served. Its repair's green proof proves them; OWN_RED_H after the run started, it counts as any red. A day from the
    run, never the daily run's hour: GitHub starts that one minutes to hours late, and it proves nothing again on a head
    already answered (adversarial review, 2026-12-23). The accepted limit: a fast release truly at fault may stay served
    that day. Any other run, a commit without its log, an instant unread: counted at once."""
    log = dict(delivery_logs()).get(_title_sha(run)) or {}
    if (log.get("path") != "capital" or log.get("installed") or log.get("served") or run.get("databaseId") is None
            or log.get("proof_run") != run.get("databaseId")):
        return False
    try:
        at, seen = (dt.datetime.strptime(str(x), "%Y-%m-%dT%H:%M:%SZ") for x in (run.get("createdAt"), now()))
    except ValueError:
        return False
    return seen - at < dt.timedelta(hours=OWN_RED_H)


def fetch_main() -> None:
    """Main fetched before any ancestry is read (adversarial review of #1737): a run's commit missing here would read
    as containing nothing. Unfetched: `Unread`."""
    try:
        subprocess.run(["git", "-C", str(ROOT), "fetch", "-q", "origin", "main"], check=True, capture_output=True,
                       timeout=180)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as exc:
        raise Unread(f"main unfetched ({exc}): `python3 scripts/deliver.py --resume` reads it again") from exc


def _mark_proven(waiting: list, commit: str, by: dict) -> list:
    """Each release of `waiting` that `commit` contains marked proven; the others returned."""
    left = []
    for sha, log in waiting:
        if ancestor(sha, commit):
            log.pop("proof_due", None)
            log.update({"proof": "green", "proven_by": by, "recorded": now()})
            write_log(sha, log)
            print(f"deliver: {sha[:8]} proven by the full proof of {commit[:8]} ({by.get('run', 'a delivery log')})")
        else:
            left.append((sha, log))
    return left


def settle(act: bool) -> tuple:
    """THE FAST RELEASES AWAITING THEIR PROOF, READ AGAINST THE FULL PROOFS (the daily run of main's head above all):
    `(state, said)`, state among `none` (nothing awaits), `proven` (every one proven), `waiting` (no verdict yet), `red`.

    1. A green full proof of a commit that contains a release proves it: a delivery log marked green (the capital lane's,
       a release proven already), then the runs on GitHub, each judged by `full_suite_green.proof` (every job a success:
       a scheduled run that skipped its jobs, its head already answered, is never one).
    2. Else the first answer for a commit that contains one of them, red (`answered_red`: a lane's tests failed, or
       `verify` refused after every lane played; a run ended `failure` or `cancelled`): read job by job (`watch`); red on
       the delivery's own tooling only (`keep_release`), they are kept; else, with `act`, the last proven release is put
       back (`rollback`, PENDING.json held while it runs) and the next delivery takes the capital lane; without `act`,
       only said. A run lost, cancelled or refused before its tests answered nothing, as the daily gate reads it: the
       next daily run proves the head again. Any red full proof of a commit containing a release unproven counts; a
       capital delivery's own, stopped before its installation, only a day after it started (`own_red`)."""
    waiting = unproven()
    if not waiting:
        return "none", ""
    fetch_main()
    greens = [(sha, log) for sha, log in delivery_logs() if log.get("proof") == "green" and not log.get("proof_due")
              and not log.get("rolled_back")]
    for sha, _log in sorted(greens, key=lambda x: depth(x[0]), reverse=True):
        if depth(sha) < depth(waiting[0][0]):
            break                                       # older than every release awaiting: contains none of them
        waiting = _mark_proven(waiting, sha, {"commit": sha})
        if not waiting:
            return "proven", "deliver: every fast release served is proven"
    runs = [r for r in proof_runs() if r.get("headBranch") == "main" and _title_sha(r)]
    fsg = _script("full_suite_green")
    covering = sorted({_title_sha(r) for r in runs if r.get("status") == "completed"
                       and r.get("conclusion") == "success" and any(ancestor(u, _title_sha(r)) for u, _ in waiting)},
                      key=depth, reverse=True)
    for commit in covering:
        try:
            ok, why, record = fsg.proof(commit, runs=lambda: runs)
        except (RuntimeError, OSError, ValueError) as exc:
            raise Unread(f"the full proof of {commit[:8]} unread ({exc})") from exc
        if ok:
            waiting = _mark_proven(waiting, commit, {"commit": commit, "run": record.get("run")})
            break
    if not waiting:
        return "proven", "deliver: every fast release served is proven"
    #: THE FIRST RED ANSWER OF EACH COMMIT CONTAINING ONE OF THEM: a run that answered nothing is passed over
    reds, answered = [], set()
    for r in sorted(runs, key=lambda r: r.get("databaseId") or 0):
        c = _title_sha(r)
        if (c in answered or r.get("status") != "completed" or r.get("conclusion") not in ("failure", "cancelled")
                or not any(ancestor(u, c) for u, _ in waiting) or own_red(r)):
            continue
        if answered_red(r.get("databaseId")):
            answered.add(c)
            reds.append(r)
    shas = ", ".join(u[:8] for u, _ in waiting)
    if not reds:
        going = [r for r in runs if r.get("status") != "completed" and any(ancestor(u, _title_sha(r)) for u, _ in waiting)]
        return "waiting", (f"deliver: {len(waiting)} fast release(s) served await the daily full proof ({shas})"
                           + (f"; run {going[0].get('databaseId')} on {_title_sha(going[0])[:8]} still going" if going
                              else ""))
    red = reds[0]
    commit, run_id = _title_sha(red), red.get("databaseId")
    seen = {}
    try:
        watch(run_id, seen, lambda: None)
    except Unread:
        raise
    except RuntimeError as exc:
        print(f"deliver: {exc}")
    if seen.get("proof_conclusion") not in ("failure", "cancelled"):
        raise Unread(f"run {run_id} on {commit[:8]} listed red, read {seen.get('proof_conclusion')}: no verdict; "
                     "`python3 scripts/deliver.py --resume` reads it again")
    covered = [(u, log) for u, log in waiting if ancestor(u, commit)]
    if keep_release(seen):
        for u, log in covered:
            log.pop("proof_due", None)
            log.update({"proof": "red", "kept": now(), "proof_run": run_id})
            write_log(u, log)
        print(f"deliver: run {run_id} on {commit[:8]} red on the delivery's own tests only: "
              f"{', '.join(u[:8] for u, _ in covered)} stay served; fix them in a new commit")
        return settle(act)
    said = (f"deliver: the full proof of {commit[:8]} is RED (run {run_id}) on a product test, and it contains "
            f"{len(covered)} fast release(s) served unproven ({', '.join(u[:8] for u, _ in covered)})")
    if not act:
        return "red", said + ": `python3 scripts/deliver.py --resume` puts the last proven release back"
    served = served_commit()
    if served not in {u for u, _ in waiting}:
        raise RuntimeError(f"{said}, but Mainnet is read serving {str(served)[:8]}, not one of them: read it "
                           "(`mainnet-env.sh inspect`)")
    target = last_proven(served)
    if target is None:
        raise RuntimeError(f"{said}, but no release with a green full proof is read before {served[:8]} in "
                           f"{LOGS}: read Mainnet (`mainnet-env.sh inspect`)")
    if not hold(served, target, "fast"):
        raise RuntimeError(f"{said}; a delivery is pending ({pending_path()}): `python3 scripts/deliver.py --resume`")
    log = dict(waiting)[served]
    log.pop("proof_due", None)
    log.update({k: v for k, v in seen.items() if k.startswith("proof_")})
    log.update({"proof": "red", "proof_run": run_id, "proof_red_commit": commit})

    def save():
        write_log(served, log)
    save()
    print(f"{said}: the last proven release, {target[:8]}, is put back")
    rollback(target, served, log, save)
    return "red", f"{said}: {target[:8]} put back; the next delivery takes the capital lane"


def resume() -> int:
    """THE DELIVERY LEFT PENDING CONTINUED (review 1 of the circuit, 2026-12-15): a rollback that failed is tried again;
    a capital delivery has nothing to undo; a fast one never swapped is let go; one whose swap was never read DONE is
    read on the machine — the release before served, it is let go; itself served, its proof due; anything else
    stops, still pending —; one served has its proof marked due at the daily run, and is released. NO DELIVERY PENDING
    (the daily proof, 2026-12-17): the fast releases awaiting their proof are read against the full proofs (`settle`),
    proven, kept, or the last proven release put back."""
    #: MAINNET READ CLOSED OR A SERVICE DOWN EARLIER: read again first, said again or let go (2026-12-17)
    try:
        was = json.loads((LOGS / LEFT_CLOSED_NAME).read_text())
    except (OSError, ValueError):
        was = None
    if isinstance(was, dict):
        left_closed(str(was.get("sha")), str(was.get("previous")))
    held = pending()
    if held is None:
        #: NO DELIVERY UNDER WAY: THE FAST RELEASES AWAITING THEIR PROOF READ AGAINST THE DAILY RUN (2026-12-17)
        state, said = settle(act=True)
        print(said or "deliver: no delivery pending, no fast release awaiting its full proof")
        return 1 if state == "red" else 0
    sha, previous, lane, state = held.get("sha"), held.get("previous"), held.get("lane"), held.get("state")
    if not (SHA.match(str(sha)) and SHA.match(str(previous or "")) or lane == "capital" and SHA.match(str(sha))):
        print(f"deliver: {pending_path()} unread ({held}): read Mainnet (`mainnet-env.sh inspect`), then remove it by hand")
        return 2
    path = LOGS / f"{sha}.json"
    try:
        log = json.loads(path.read_text())
    except (OSError, ValueError):
        log = {"commit": sha}
    log.pop("commit", None)

    def save():
        path.write_text(json.dumps({"commit": sha, **log}, indent=2, sort_keys=True) + "\n")
    print(f"deliver: resuming {sha[:8]} ({lane} lane, {state}), served before: {str(previous)[:8]}")
    if state in ("rollback_failed", "rolling_back"):
        rollback(previous, sha, log, save)
        return 1
    if lane == "capital":
        left = left_closed(sha, previous)
        release_pending()
        print(f"deliver: a capital delivery, {'served' if log.get('served') else 'not read served'}: "
              + ("Mainnet left closed or a service down (above)" if left else "no rollback on this lane")
              + " — read Mainnet (`mainnet-env.sh inspect`) and deliver again if it is not served")
        return 1 if left else 0
    if not log.get("install_started"):
        release_pending()
        print(f"deliver: {sha[:8]} was never swapped: nothing to undo; deliver it again")
        return 0
    if not log.get("served"):
        #: THE SWAP NEVER READ DONE: what the machine serves decides, never a guess (review 2 of the circuit, 2026-12-15)
        on = served_on_machine()
        if on == previous:
            log["install_refused"] = now()
            save()
            left = left_closed(sha, previous)
            release_pending()
            print(f"deliver: Mainnet serves {previous[:8]}: {sha[:8]} was never installed; "
                  + ("Mainnet left closed or a service down (above)" if left else "nothing to undo"))
            return 1
        if on != sha:
            print(f"deliver: Mainnet serves {on[:8] if on else 'a release not read'}, neither {sha[:8]} nor "
                  f"{previous[:8]}: read it (`mainnet-env.sh inspect`); still pending")
            return 1
        mark_served(sha, log, save)
        set_pending(state="proving")
        print(f"deliver: Mainnet serves {sha[:8]}: its proof now")
        #: SERVED, BUT THE SWAP MAY HAVE STOPPED BEFORE OR DURING ITS REOPEN (review of the delta, 2026-12-17)
        if left_closed(sha, previous):
            after_install(sha, previous, log, save)
            return 1
    return after_install(sha, previous, log, save)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    LOGS.mkdir(parents=True, exist_ok=True)
    if argv == ["--resume"]:
        try:
            return resume()
        except Held as exc:
            print(f"deliver: stopped, nothing more run — {exc}")
            return 1
        except (Unread, RuntimeError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            print(f"deliver: stopped — {exc}\ndeliver: still pending: `python3 scripts/deliver.py --resume` again")
            return 1
    held = pending()
    if held is not None and argv[:1] != ["--served"]:
        print(f"deliver: a delivery is pending ({pending_path()}: {json.dumps(held, sort_keys=True)}): nothing else is "
              "delivered before `python3 scripts/deliver.py --resume` ends it")
        return 2
    if argv and (argv[0] == "--sha" or argv[0].isdigit()):
        #: NOTHING DELIVERED ON A RED FULL PROOF THAT CONTAINS A FAST RELEASE STILL SERVED (the daily proof, 2026-12-17):
        #: `--resume` puts the last proven release back first; greens read here prove what they cover
        try:
            state, said = settle(act=False)
        except (Unread, RuntimeError, subprocess.CalledProcessError) as exc:
            print(f"deliver: the fast releases awaiting their full proof are not read ({exc}): nothing delivered")
            return 2
        if said:
            print(said)
        if state == "red":
            print("deliver: nothing delivered before `python3 scripts/deliver.py --resume` ends it")
            return 2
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
        lane = "fast" if hits == [] else "capital"
        if lane == "fast":
            record_local(sha, served, log, save)
        #: ONE DELIVERY AT A TIME (review 1 of the circuit, 2026-12-15), held until it is proven, kept or rolled back
        if not hold(sha, served, lane):
            print(f"deliver: a delivery is pending ({pending_path()}): `python3 scripts/deliver.py --resume` first")
            return 2
        log["path"] = lane
        save()
        if lane == "fast":
            #: THE FAST LANE: installed on its local record, its full proof due at the daily run (`settle`)
            install(sha, bundle(sha), log, save)
            if after_install(sha, served, log, save):
                return 1
        else:
            #: THE CAPITAL LANE: the full proof green before anything is installed
            print("deliver: the full proof (browser-nightly.yml) is required before Mainnet: dispatched now")
            try:
                prove(sha, log, save, play=True)        # every test, the quarantine ignored (review 2 of the circuit)
            except BaseException:
                release_pending()                       # nothing installed: nothing to undo
                raise
            install(sha, bundle(sha), log, save)
            #: THE CAPITAL LANE A ROLLBACK IMPOSED, ENDED: its full proof green, every test played, and installed
            (LOGS / ROLLED_BACK_NAME).unlink(missing_ok=True)
            release_pending()
    except Held as exc:
        log["held"] = str(exc)
        save()
        print(f"deliver: stopped, nothing more run — {exc}" + _still_pending())
        return 1
    except (Unread, RuntimeError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        print(f"deliver: stopped — {exc}" + _still_pending())
        return 1
    print(f"deliver: {sha[:8]} delivered; timings in {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
