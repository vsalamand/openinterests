#!/usr/bin/env python3
"""Merge a locally proven and independently reviewed pair of GitHub commits.

NO MERGE WITHOUT A GREEN RECEIPT OF THE HEAD'S EXACT TREE ON THE REVIEWED BASE (adversarial review of the plan of
2026-12-06, M2; Vincent: « Je veux surtout que cela soit appliqué automatiquement »): the merge is the one barrier every
harness meets — `git push --no-verify`, a clone without `core.hooksPath`, Codex or a human shell all end here. The
proof's `local` section is what its author says; the receipt `scripts/local_tests.py` wrote on this machine, the merge
machine, under the name of `tree(head)`, is what ran: it must be there, readable by main's own reader
(`local_tests.receipt_of`, extracted beside this guard), and made against the reviewed base."""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import local_tests
import pr_says

#: WHERE `scripts/local_tests.py` LEAVES ITS RECEIPTS on this machine: one per tree green under its selection
STAMPS = local_tests.STAMPS

REPO = "vsalamand/openinterests"
BASE = "main"
LOCK = Path.home() / ".cache" / "openinterests" / "merge-main.lock"
SHA = re.compile(r"[0-9a-f]{40}\Z")
#: A FOLDER OF openinterests-reviews: « 89-livraison-continue », read in its clone on this machine
FRAMING = re.compile(r"\d{2,3}-[a-z0-9-]+\Z")
REVIEWS = Path.home() / ".cache" / "openinterests" / "reviews-repo"


def framed(folder, words) -> bool:
    """The folder exists in the reviews' clone and one of its `.md` files QUOTES `words` whole, between French
    guillemets (« <words> », spaces inside the guillemets tolerated), the content compared exactly: a bare « ok » or
    « go » never passes for being a part of « book » or « GO » (the second review of a4446d29). `words` may be given
    with or without its guillemets."""
    said = (words or "").strip()
    if said.startswith("«") and said.endswith("»"):
        said = said[1:-1].strip()
    d = REVIEWS / folder
    if not said or not d.is_dir():
        return False
    for p in d.rglob("*.md"):
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if any(q.strip() == said for q in QUOTED.findall(text)):
            return True
    return False


#: A QUOTATION BETWEEN FRENCH GUILLEMETS, its content without a guillemet
QUOTED = re.compile(r"«([^«»]*)»")
HELD = {"stop", "checkpoint"}
TARGET_FENCE = "Merge App target fence"


class Refused(Exception):
    pass


def require(condition, reason):
    if not condition:
        raise Refused(reason)


def run(*args, **kwargs):
    result = subprocess.run(args, check=True, stdout=subprocess.PIPE, timeout=90, **kwargs)
    return result.stdout


def api(path, *args, **kwargs):
    return json.loads(run("gh", "api", f"repos/{REPO}/{path}", *args, **kwargs))


def triaged(review):
    """AFTER TWO PASSES, THE BUILDER'S TRIAGE STANDS FOR THE APPROVAL (Vincent, 2026-12-07: « Ok », on the review budget
    of `scripts/review_budget.py` refusing a third pass while this guard asked an approval of the head): verdict
    `triaged`, `passes` two or more, and `triage` naming each finding of the last pass with its outcome, `fixed` with
    the test that proves it, or `limit` with the line said in the PR."""
    rows = review.get("triage")
    return (review.get("verdict") == "triaged" and type(review.get("passes")) is int and review["passes"] >= 2 and
            isinstance(rows, list) and bool(rows) and
            all(isinstance(r, dict) and str(r.get("finding") or "").strip() and
                (r.get("outcome") == "fixed" and str(r.get("test") or "").strip() or
                 r.get("outcome") == "limit" and str(r.get("line") or "").strip()) for r in rows))


def load_proof(path, pr):
    proof = json.loads(path.read_text())
    require(proof["repository"] == REPO and type(proof["pr"]) is int and proof["pr"] == pr,
            "proof belongs to another PR")
    head, base = proof["head"], proof["base"]
    require(SHA.fullmatch(head) and SHA.fullmatch(base), "proof requires full head and base SHAs")
    local, review = proof["local"], proof["review"]
    for evidence in (local, review):
        require((evidence["head"], evidence["base"]) == (head, base),
                "local proof and independent review must each name the same head and base")
    require(local["verdict"] == "pass" and isinstance(local["commands"], list) and local["commands"] and
            all(isinstance(command, str) and command.strip() for command in local["commands"]) and
            local["receipt"].strip(), "targeted local proof is missing")
    require(review["verdict"] == "approve" or triaged(review), "independent approval is missing")
    require(review["receipt"].strip() and
            review["reviewer"].strip() and proof["builder"].strip() and
            review["reviewer"].strip() != proof["builder"].strip() and
            review["receipt"].strip() != local["receipt"].strip(), "independent approval is missing")
    return head, base


def policy(app_id):
    """Check current effective rules using the administrator's read credential."""
    settings = json.loads(run("gh", "api", f"repos/{REPO}"))
    require(settings["default_branch"] == BASE and settings["allow_merge_commit"] is True and
            settings["allow_auto_merge"] is False, "repository merge options drifted")
    rules = api(f"rules/branches/{BASE}")
    kinds = {rule["type"] for rule in rules}
    require({"update", "pull_request", "deletion", "non_fast_forward"} <= kinds and
            not kinds & {"required_status_checks", "merge_queue"},
            "effective main protections do not match the reviewed local merge policy")
    for rule_id in {rule["ruleset_id"] for rule in rules}:
        ruleset = api(f"rulesets/{rule_id}")
        require(ruleset["enforcement"] == "active", "main ruleset is not active")
        guard_types = {rule["type"] for rule in ruleset["rules"]}
        require("bypass_actors" in ruleset, "ruleset bypass list is not readable")
        if "update" in guard_types:
            require(guard_types == {"update"} and ruleset["bypass_actors"] == [
                {"actor_id": app_id, "actor_type": "Integration", "bypass_mode": "pull_request"}
            ], "main updates must be reserved to the designated App through PRs")
        elif guard_types & {"pull_request", "deletion", "non_fast_forward"}:
            require(not ruleset["bypass_actors"], "ordinary main protections must apply to every actor")
    # GitHub's merge API does not pin the target ref. An edit that retargets
    # the PR after the last read must also fail at GitHub.
    fences = [rule["id"] for page in api("rulesets?includes_parents=true&per_page=100", "--paginate", "--slurp")
              for rule in page if rule["name"] == TARGET_FENCE and rule["enforcement"] == "active"]
    require(len(fences) == 1, "the merge App target fence is missing or ambiguous")
    fence = api(f"rulesets/{fences[0]}")
    require(fence["target"] == "branch" and fence["enforcement"] == "active" and
            fence["conditions"] == {"ref_name": {"include": ["~ALL"], "exclude": ["refs/heads/main"]}} and
            {rule["type"] for rule in fence["rules"]} == {"update"} and
            all(actor["actor_type"] != "Integration" or actor["actor_id"] != app_id
                for actor in fence["bypass_actors"]), "the merge App must be unable to update other branches")


def main_sha():
    return api(f"git/ref/heads/{BASE}")["object"]["sha"]


def pull(pr, head, base):
    data = api(f"pulls/{pr}")
    target = data["base"]
    require(target["ref"] == BASE and target["repo"]["full_name"] == REPO, "PR does not target main")
    require((data["head"]["sha"], target["sha"], main_sha()) == (head, base, base),
            "reviewed head or base changed")
    require(data["state"] == "open" and data["draft"] is False and
            not HELD & {label["name"] for label in data["labels"]}, "PR is closed, a draft or held")
    return data


#: THE HEAD'S OWN OBJECTS, NEVER A REPLACEMENT (adversarial review of #1640, F1): `refs/replace/` lives in the clone's
#: common directory, so a `git replace <head> <tested>` in any worktree would lend the head another commit's tree and diff
#: NOR A GRAFT (adversarial review of #1640 on 96b45ce7, R-A): `.git/info/grafts` could give the head its base for parent
GIT = ("env", "GIT_GRAFT_FILE=/dev/null", "git", "-c", "advice.graftFileDeprecated=false", "--no-replace-objects")


def changed_paths(repo_dir, head, base):
    git = (*GIT, "-C", str(repo_dir))
    run(*git, "fetch", "--quiet", "--no-tags", "origin", head)
    require(subprocess.run([*git, "merge-base", "--is-ancestor", base, head]).returncode == 0,
            "reviewed head does not contain its reviewed base")
    # Treat a rename as a delete and an add, including names with non-ASCII bytes.
    paths = run(*git, "diff", "--no-renames", "--name-only", "-z", base, head).decode().split("\0")[:-1]
    require(paths and all("\n" not in path and "\r" not in path for path in paths), "unsupported PR file list")
    return paths


def tree_of(repo_dir, head):
    """The git tree of `head`: the name of its receipt."""
    tree = run(*GIT, "-C", str(repo_dir), "rev-parse", "--verify", f"{head}^{{tree}}").decode().strip()
    require(SHA.fullmatch(tree), f"the tree of {head} could not be read")
    return tree


def present(repo_dir, head, paths):
    """The `paths` the head's own tree holds (a deleted one is absent), read without graft nor replacement."""
    if not paths:
        return set()
    out = run(*GIT, "-C", str(repo_dir), "ls-tree", "-r", "-z", "--name-only", head, "--", *paths)
    return {p for p in out.decode().split("\0") if p}


def tested(repo_dir, head, base, paths=()):
    """The receipt of `tree(head)`, green against `base`, proving what each of `paths` (read here) requires by its class
    (`local_tests.classify`, the rule `local_tests.py` applied): refused otherwise, with the command that writes it."""
    tree = tree_of(repo_dir, head)
    receipt, why = local_tests.receipt_of(tree, STAMPS)
    run_it = (f"check out {head[:12]} with origin/main at {base[:12]} (`git fetch origin`), then run "
              "`python3 scripts/local_tests.py`: it reuses what earlier receipts prove")
    require(receipt is not None, f"no green receipt of the head's tree {tree[:12]} on this machine ({why}): {run_it}")
    require(receipt["base"] == base, f"the receipt of the head's tree {tree[:12]} was made against base "
                                     f"{str(receipt['base'])[:12]}, not the reviewed base {base[:12]}: {run_it}")
    held = present(repo_dir, head, list(paths))
    classes = {p: local_tests.classify(p, p in held) for p in paths}
    tied = [p for p, c in classes.items() if c == "tested"]
    require(receipt["files"] or not tied, f"the receipt of the head's tree {tree[:12]} proves 0 test, and the PR "
                                          f"changes {', '.join(tied[:3])}: {run_it}")
    #: A FILE THAT GOES TO MAINNET: a test aimed at it, run green in this receipt (never any test of the PR)
    targets, files = receipt.get("targets") or {}, set(receipt["files"])
    for p in (p for p, c in classes.items() if c == "risky"):
        aimed = targets.get(p) if isinstance(targets, dict) else None
        require(isinstance(aimed, list) and aimed and set(aimed) <= files,
                f"no test aimed at {p} in the receipt of the head's tree {tree[:12]}: it goes to Mainnet; a test whose "
                f"code names it, then {run_it}")
    checked = receipt.get("syntax") or []
    for p in (p for p, c in classes.items() if c == "syntax"):
        require(isinstance(checked, list) and p in checked,
                f"the syntax of {p} is not in the receipt of the head's tree {tree[:12]}: {run_it}")
    return receipt


#: HIS WORDS HOLD FOR THE REQUEST UNTIL IT IS DELIVERED (Vincent, 2026-12-17: « putin mais j'ai dit OUI déjà mille fois.
#: Il faut que je le dise en chinois pour que tu gères de bout en bout ? »): the head he ratified is this head, or an
#: earlier commit of this same pull request (an ancestor of the head, never of the base), the later commits being main
#: merged in and the reviewed fixes, which the review receipt of the head covers
def holds(ratified_head, head, base, root) -> bool:
    if not ratified_head:
        return False
    if ratified_head == head:
        return True
    def ancestor(a, b):
        return subprocess.run(["git", "-C", str(root), "merge-base", "--is-ancestor", a, b],
                              capture_output=True).returncode == 0
    return ancestor(ratified_head, head) and not ancestor(ratified_head, base)


def check_description(pr, data, paths, args, head, root, base=None):
    with tempfile.TemporaryDirectory(prefix="oi-pr-") as directory:
        evidence = Path(directory)
        paths_file = evidence / "paths"
        paths_file.write_text("\n".join(paths) + "\n")
        allowed = subprocess.run(["python3", str(root / "scripts/pr_says.py"), "--reserved",
                                  str(paths_file), "--root", str(root)], capture_output=True, text=True)
        framing = []
        if allowed.returncode:
            require(allowed.returncode == 1 and allowed.stdout.strip(), "reserved paths could not be judged")
            hard = subprocess.run(["python3", str(root / "scripts/pr_says.py"), "--strict",
                                   str(paths_file), "--root", str(root)], capture_output=True, text=True)
            require(hard.returncode in (0, 1), "reserved paths could not be judged")
            if hard.returncode:
                #: THE GUARDRAILS AND THE CAPITAL: HIS WORDS ON THIS HEAD (the reviews of 0951b4c4 on framing 89: a
                #: framing's words must never relax the gate that judges them)
                require(args.ratified and holds(args.ratified_head, head, base, root),
                        f"Vincent's ratification on this head or an earlier one of this PR is required (`--ratified \"<his words>\" "
                        f"--ratified-head {head}`) for:\n{hard.stdout}")
                print(f"PR #{pr}: ratified by Vincent on the head {args.ratified_head[:12]}: {args.ratified}\n"
                      f"{allowed.stdout}",
                      flush=True)
            else:
                #: THE REFERENCES HE VALIDATED: HIS WORDS ON A FRAMING, NOT ON A HEAD (framing 89-livraison-continue,
                #: Vincent 2026-12-08: « Je veux juste qu'on valide le cadrage et les maquettes ensemble, puis que tu
                #: livres de bout en bout sans interruption »): his words, written in a `.md` of the folder of
                #: openinterests-reviews they validate, and that folder cited by the PR (« **Framing.** »)
                require(args.ratified and args.framing,
                        "Vincent's words on the framing of this work are required (`--ratified \"<his words>\" "
                        f"--framing <NN-folder of openinterests-reviews>`, cited by the PR's **Framing.**) for:\n"
                        f"{allowed.stdout}")
                require(framed(args.framing, args.ratified),
                        f"{REVIEWS / args.framing} is absent, or none of its .md files holds the words "
                        f"« {args.ratified.strip()} » as written: his words are recorded in the framing first")
                print(f"PR #{pr}: ratified by Vincent on the framing {args.framing}: {args.ratified}\n"
                      f"{allowed.stdout}", flush=True)
            if args.framing:
                framing = ["--framing", args.framing]

        files = [file for page in api(f"pulls/{pr}/files?per_page=100", "--paginate", "--slurp") for file in page]
        api_paths = {path for file in files for path in (file["filename"], file.get("previous_filename")) if path}
        require(len(files) == data["changed_files"] and set(paths) == api_paths, "PR file list is incomplete or changed")
        #: RESULT, RISK, PROOF, WHATEVER THEIR WORDS (lighter circuit, Vincent 2026-12-15)
        body = evidence / "body"
        body.write_text(data["body"] or "")
        subprocess.run(["python3", str(root / "scripts/pr_says.py"), str(body), str(paths_file), *framing], check=True)


def check_batch(pr, branch, paths, alone):
    if alone or branch.startswith("integration/"):
        return
    for page in api(f"pulls?state=open&base={BASE}&per_page=100", "--paginate", "--slurp"):
        for other in page:
            if other["number"] == pr or other["draft"] or HELD & {label["name"] for label in other["labels"]}:
                continue
            pr_number = other["number"]
            files = [file for page in api(f"pulls/{pr_number}/files?per_page=100", "--paginate", "--slurp")
                     for file in page]
            require(len(files) < 3000, f"PR #{pr_number} file list could be truncated")
            other_paths = {path for file in files for path in (file["filename"], file.get("previous_filename")) if path}
            require(not set(paths) & other_paths, f"PR #{pr_number} shares files. Use an integration PR or --alone.")


def checked_merge(pr, head, base, token, lock):
    # Keep an in-flight record even if this process or the transport fails.
    # Only a confirmed result, or the coordinator's reconciliation, clears it.
    lock.write(json.dumps({"pr": pr, "head": head, "base": base}) + "\n")
    lock.flush()
    os.fsync(lock.fileno())
    env = dict(os.environ, GH_TOKEN=token)
    result = api(f"pulls/{pr}/merge", "--method", "PUT", "-f", f"sha={head}", "-f", "merge_method=merge",
                 env=env, pass_fds=(lock.fileno(),))
    require(result["merged"] is True and SHA.fullmatch(result["sha"]), "GitHub did not confirm the merge")
    merged = result["sha"]
    parents = api(f"git/commits/{merged}")["parents"]
    require([parent["sha"] for parent in parents] == [base, head] and main_sha() == merged,
            "merged commit or main differs from the reviewed pair")
    lock.seek(0)
    lock.truncate()
    lock.flush()
    os.fsync(lock.fileno())
    print(f"PR #{pr}: merged {head} onto {base} as {merged}")


def main(argv, *, root, repo_dir, guard_sha):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pr", type=int)
    parser.add_argument("--proof", type=Path, required=True)
    parser.add_argument("--alone")
    parser.add_argument("--ratified")
    #: THE FOLDER OF openinterests-reviews HIS WORDS VALIDATE (framing 89-livraison-continue)
    parser.add_argument("--framing")
    #: THE HEAD HIS WORDS RATIFY, for the guardrails and the capital (`pr_says.py --strict`)
    parser.add_argument("--ratified-head")
    parser.add_argument("--check-only", action="store_true", help="verify without writing to GitHub")
    args = parser.parse_args(argv)
    try:
        head, base = load_proof(args.proof, args.pr)
        require(guard_sha == base, "main's guard and the reviewed base differ")
        require(args.alone is None or args.alone.strip(), "an emergency override requires a reason")
        require(args.ratified is None or args.ratified.strip(), "Vincent's words cannot be empty")
        require(args.ratified_head is None or (args.ratified and holds(args.ratified_head, head, base, root)),
                "Vincent's words must name the reviewed head or an earlier one of this PR")
        require(args.framing is None or FRAMING.fullmatch(args.framing),
                "--framing names a folder of openinterests-reviews, `NN-name` (89-livraison-continue)")
        app_id = int(os.environ["OI_MERGE_APP_ID"])
        token = os.environ.pop("OI_MERGE_APP_TOKEN", "")
        require(app_id > 0 and (args.check_only or token), "designated App ID and installation token are required")
        os.umask(0o077)
        LOCK.parent.mkdir(parents=True, exist_ok=True)
        with LOCK.open("a+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            lock.seek(0)
            require(not lock.read().strip(), "previous merge outcome requires reconciliation")
            policy(app_id)
            data = pull(args.pr, head, base)
            paths = changed_paths(repo_dir, head, base)
            receipt = tested(repo_dir, head, base, paths)
            print(f"PR #{args.pr}: receipt of tree {receipt['tree'][:12]} on base {base[:12]}: "
                  f"{len(receipt['files'])} test file(s) green ({receipt.get('ended', 'end not recorded')})", flush=True)
            check_description(args.pr, data, paths, args, head, root, base)
            check_batch(args.pr, data["head"]["ref"], paths, args.alone)
            policy(app_id)
            require(pull(args.pr, head, base)["body"] == data["body"], "PR description changed")
            if args.alone:
                print(f"PR #{args.pr}: merging alone, reason: {args.alone}")
            if args.check_only:
                print(f"PR #{args.pr}: checked {head} against {base}")
            else:
                checked_merge(args.pr, head, base, token, lock)
    except (Refused, KeyError, ValueError, TypeError, AttributeError, OSError, subprocess.SubprocessError) as error:
        print(f"Merge stopped: {error}")
        return 1
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 3 or not SHA.fullmatch(sys.argv[2]):
        raise SystemExit("Run this guard through merge_when_green.sh")
    # The launcher provides this prefix. Only the remaining arguments come
    # from the caller. The judge lives beside this archived script.
    raise SystemExit(main(sys.argv[3:], root=Path(__file__).resolve().parents[1],
                          repo_dir=Path(sys.argv[1]), guard_sha=sys.argv[2]))
