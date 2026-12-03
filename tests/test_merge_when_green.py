"""A BRANCH BEHIND MAIN IS NEVER JUDGED (Vincent, 2026-11-18: « tjs la même erreur avec les merges ratés sur des branches
pas à jour […] Il suffit de vérifier avant de lancer le merge »). `scripts/merge_when_green.sh` decides from git's own
comparison (`behind_by`), not from `mergeStateStatus`, which GitHub reports UNKNOWN for a while after another merge.
A stub `gh` plays GitHub: it records each call."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1] / "scripts"


def _repo(base: Path, pr_says_on_main: "str | None" = None) -> Path:
    """The merge script in a repository of its own, whose origin/main holds the scripts as this checkout has them —
    the script judges a PR's reserved paths with `scripts/pr_says.py` AS ON origin/main (security review of this lot),
    so the tests give it a main to read. `pr_says_on_main`: main's copy, when it differs from the checkout's."""
    import shutil
    repo, origin = base / "repo", base / "origin.git"
    (repo / "scripts").mkdir(parents=True)
    for f in SOURCE.iterdir():
        if f.is_file():
            shutil.copy2(f, repo / "scripts" / f.name)
    shutil.copytree(SOURCE.parent / ".github" / "workflows", repo / ".github" / "workflows")
    if pr_says_on_main is not None:
        (repo / "scripts" / "pr_says.py").write_text(pr_says_on_main)
    q = dict(capture_output=True, check=True)
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], **q)
    subprocess.run(["git", "-C", str(origin), "config", "uploadpack.allowAnySHA1InWant", "true"], **q)   # as GitHub
    for argv in (["init", "-q", "-b", "main"], ["add", "-A"],
                 ["-c", "user.email=t@l", "-c", "user.name=t", "-c", "commit.gpgsign=false", "commit", "-qm", "main"],
                 ["remote", "add", "origin", str(origin)], ["push", "-q", "origin", "main"], ["fetch", "-q", "origin"]):
        subprocess.run(["git", "-C", str(repo), *argv], **q)
    return repo


_BUILT = {}


def _script() -> Path:
    import tempfile
    if "repo" not in _BUILT:
        import atexit
        import shutil
        base = Path(tempfile.mkdtemp(prefix="oi-merge-"))
        atexit.register(shutil.rmtree, base, True)
        _BUILT["repo"] = _repo(base)
    return _BUILT["repo"] / "scripts" / "merge_when_green.sh"


SCRIPT = SOURCE / "merge_when_green.sh"

STUB = r"""#!/usr/bin/env bash
echo "$*" >> "$LOG"
case "$*" in
  "pr view 7 --json state -q .state") echo OPEN ;;
  "pr view 7 --json headRefName -q .headRefName") echo "${BRANCH:-feature}" ;;
  "pr view 7 --json isDraft,labels") n=$(cat "$STATED" 2>/dev/null || echo 0); echo $((n + 1)) > "$STATED"
             if [ -n "$HEAD_MOVES" ] && [ "$n" -ge 1 ] && [ ! -f "$HEAD_MOVES.done" ]; then
               echo cccc > "$HEAD"; : > "$HEAD_MOVES.done"; fi
             [ -n "$STATE_UNREAD" ] && exit 1
             if [ -n "$STATE_LATE" ] && [ "$n" -ge 1 ]; then echo "$STATE_LATE"
             else echo "$STATE"; fi ;;
  "pr view 7 --json files") if [ -n "$FILES" ]; then printf '{"files": [{"path": "%s"}]}' "$FILES"
                            else echo '{"files": [{"path": "scripts/dora_week.py"}, {"path": "docs/PILOTAGE.md"}]}'; fi ;;
  pr\ list*) n=$(cat "$LISTED" 2>/dev/null || echo 0); echo $((n + 1)) > "$LISTED"
             [ -n "$UNLISTED" ] && exit 1
             if [ -n "$OPEN_LATE" ] && [ "$n" -ge 1 ]; then cat "$OPEN_LATE"; elif [ -n "$OPEN" ]; then cat "$OPEN"
             else echo '[]'; fi ;;
  "pr view 7 --json baseRefName -q .baseRefName") echo main ;;
  "pr view 7 --json baseRefOid -q .baseRefOid") echo "$BASE_SHA" ;;
  "pr view 7 --json headRefOid -q .headRefOid") cat "$HEAD" ;;
  "pr view 7 --json mergeStateStatus -q .mergeStateStatus") echo UNKNOWN ;;
  api*pulls/7/files*tojson*) [ -n "$FILES_UNREAD" ] && exit 1
                             if [ -n "$FILES_JSON" ]; then printf '%s\n' "$FILES_JSON"; else
                               printf '%s\n' "${FILES_LATE:-${FILES:-scripts/dora_week.py
docs/PILOTAGE.md}}" | while IFS= read -r f; do
                                 printf '{"filename": "%s", "status": "modified", "patch": ""}\n' "$f"; done; fi ;;
  api*pulls/7/commits*) [ -n "$COMMITS_UNREAD" ] && exit 1
                        printf '%s\n' "${COMMITS:-A change}" ;;
  api*pulls/7/files*) n=$(cat "$FILED" 2>/dev/null || echo 0); echo $((n + 1)) > "$FILED"
                      [ -n "$FILES_UNREAD" ] && exit 1
                      if [ -n "$FILES_LATE" ] && [ "$n" -ge 1 ]; then printf '%s\n' "$FILES_LATE"
                      elif [ -n "$FILES" ]; then printf '%s\n' "$FILES"
                      else printf 'scripts/dora_week.py\ndocs/PILOTAGE.md\n'; fi ;;
  api*compare*) if [ -z "$BASE_SHA" ] && [ "$(cat "$HEAD")" = "${HEAD0:-aaaa}" ]; then echo 3; else echo 0; fi ;;
  "pr update-branch 7") if [ -n "$REFUSE" ]; then echo "conflict" >&2; exit 1; fi; echo "${NEW_HEAD:-bbbb}" > "$HEAD" ;;
  run\ list*browser-nightly*) if [ -n "$NIGHT_RED" ]; then
                                 printf '[{"databaseId": 9, "status": "completed", "conclusion": "failure", "displayTitle": "browser-nightly %s", "headSha": "%s", "headBranch": "main", "event": "schedule", "createdAt": "%s", "startedAt": "%s"}]' "$NIGHT_SHA" "$NIGHT_SHA" "$NIGHT_AT" "$NIGHT_AT"
                               else
                                 printf '[{"databaseId": 8, "status": "completed", "conclusion": "success", "displayTitle": "browser-nightly %s", "headSha": "%s", "headBranch": "main", "event": "schedule", "createdAt": "%s", "startedAt": "%s"}]' "$NIGHT_SHA" "$NIGHT_SHA" "$NIGHT_AT" "$NIGHT_AT"
                               fi ;;
  run\ view\ 9*) echo '{"jobs": [{"name": "fast", "conclusion": "success"}, {"name": "browser", "conclusion": "failure"}, {"name": "heavy", "conclusion": "success"}]}' ;;
  run\ list*--commit*\ -q\ *) if [ -n "$DISPATCH_ONLY" ] && [[ "$*" != *"--event pull_request"* ]]; then echo "completed 99"
                             elif [ -n "$NEVER_RUNS" ] || { [ -n "$NO_RUN" ] && [ ! -f "$ASKED" ]; }; then echo "null null"
                             else echo "completed 1"; fi ;;
  run\ list*--commit*) if [ -n "$DISPATCH_ONLY" ] && [[ "$*" != *"--event pull_request"* ]]; then
                         echo '[{"databaseId": 99, "status": "completed", "event": "workflow_dispatch"}]'
                       elif [ -n "$NO_RUN" ] && [ ! -f "$ASKED" ]; then echo '[]'
                       else echo '[{"databaseId": 1, "status": "completed", "conclusion": "success"}]'; fi ;;
  run\ list*) if [ -n "$NO_RUN" ] && [ ! -f "$ASKED" ]; then echo "null null"   # as gh's jq says « none »
              else echo "completed 1"; fi ;;
  "pr view 7 --json isDraft -q .isDraft") echo false ;;
  "pr ready 7") : > "$ASKED" ;;
  "pr checks 7") printf "tests\t${TESTS:-pass}\njourneys\t${JOURNEYS:-pass}\n" ;;
  "pr view 7 --json body -q .body") if [ -n "$UNSAID" ]; then echo "**Result.** a change without its proof said"
                                    else printf '%s\n' "$SAID_BODY"; fi ;;
  "pr diff 7 --name-only") if [ -n "$FILES_LATE" ]; then printf '%s\n' "$FILES_LATE"
                           elif [ -n "$FILES" ]; then printf '%s\n' "$FILES"
                           else printf 'scripts/dora_week.py\ndocs/PILOTAGE.md\n'; fi ;;
  pr\ merge\ 7\ --merge\ --match-head-commit\ *) for a; do last=$a; done; [ "$last" = "$(cat "$HEAD")" ] || exit 1 ;;
  *) exit 0 ;;
esac
"""


#: A DESCRIPTION THAT SAYS WHAT A SCRIPT'S CHANGE NEEDS (`scripts/pr_says.py`): its three points and its review
SAID_BODY = ("**Result.** The merge script waits for its window.\n\n**Risk.** No capital; the merge script.\n\n"
             "**Proof.** Its tests fail without the change.\n\n**Review.** Codex code review on the head, exit 0.\n")


def _night(red=False) -> dict:
    """The proof of main as the stub lists it: green (or red), started an hour ago."""
    import datetime as dt
    at = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"NIGHT_RED": "1" if red else "", "NIGHT_AT": at, "NIGHT_SHA": "c" * 40}


def _run(tmp_path, refuse=False, unsaid=False, tests="pass", args=(), branch="feature", open_=None, late=None,
         unlisted=False, night_red=False, state=None, state_late=None, state_unread=False, no_run=False,
         head_moves=False, never_runs=False, files="", files_late="", script=None, files_unread=False,
         head0="aaaa", new_head=None, said_body=SAID_BODY, commits="", files_json="", commits_unread=False,
         base_sha="", journeys="pass", dispatch_only=False):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "gh").write_text(STUB)
    (bin_ / "gh").chmod(0o755)
    (bin_ / "sleep").write_text("#!/bin/sh\nexit 0\n")
    (bin_ / "sleep").chmod(0o755)
    head, log = tmp_path / "head", tmp_path / "log"
    head.write_text(head0 + "\n")
    env = dict(os.environ, PATH=f"{bin_}:{os.environ['PATH']}", HEAD=str(head), LOG=str(log),
               REFUSE="1" if refuse else "", UNSAID="1" if unsaid else "", COMMITS=commits, FILES_JSON=files_json,
               COMMITS_UNREAD="1" if commits_unread else "", TESTS=tests, OI_MERGE_LOCK=str(tmp_path / "merge.lock"), RUNS="1", OI_ACTIONS_CACHE=str(tmp_path / "actions.json"),
               CREATED="2026-11-19T14:00:00Z", MERGED="2026-11-19T14:10:00Z", BRANCH=branch,
               LISTED=str(tmp_path / "listed"), UNLISTED="1" if unlisted else "", SAID_BODY=said_body,
               OPEN=_open(tmp_path / "open.json", open_), OPEN_LATE=_open(tmp_path / "late.json", late),
               STATED=str(tmp_path / "stated"), STATE=state or _state(), STATE_LATE=state_late or "",
               STATE_UNREAD="1" if state_unread else "", NO_RUN="1" if no_run else "", ASKED=str(tmp_path / "asked"), OI_CI_ASKED=str(tmp_path / "reserved"),
               NEW_HEAD=new_head or ("b" * 40 if no_run or never_runs else "bbbb"),
               HEAD_MOVES=str(tmp_path / "moves") if head_moves else "", NEVER_RUNS="1" if never_runs else "",
               FILES=files, FILES_LATE=files_late, FILED=str(tmp_path / "filed"),
               FILES_UNREAD="1" if files_unread else "", HEAD0=head0, BASE_SHA=base_sha, JOURNEYS=journeys,
               DISPATCH_ONLY="1" if dispatch_only else "", **_night(night_red))
    done = subprocess.run(["bash", str(script or _script()), "7", "3", *args], env=env, capture_output=True, text=True,
                          timeout=60)
    return done, _calls(log)


def _calls(log) -> list:
    """The calls to the stub, each merge read as `pr merge 7 --merge` (its pinned head: `_merges`)."""
    raw = log.read_text().splitlines() if log.exists() else []
    return ["pr merge 7 --merge" if c.startswith("pr merge 7 --merge") else c for c in raw]


def _merges(tmp_path) -> list:
    return [c for c in (tmp_path / "log").read_text().splitlines() if c.startswith("pr merge 7")]


def _open(path, prs) -> str:
    """The open PRs `gh pr list` gives, as GitHub's JSON — '' for none given (the stub then says `[]`)."""
    if prs is None:
        return ""
    path.write_text(json.dumps(prs))
    return str(path)


def _pr(number, *, tests=None, files=("src/x.py",), draft=False, labels=(), branch="fix/other"):
    """Another open PR: its newest `tests` check on its head (`tests`; None: still running), an older failed one
    before it, its files."""
    checks = [{"__typename": "CheckRun", "name": "tests", "conclusion": "FAILURE", "startedAt": "2026-11-25T10:00:00Z"}]
    checks.append({"__typename": "CheckRun", "name": "tests", "conclusion": tests or "",
                   "startedAt": "2026-11-25T11:00:00Z"})
    return {"number": number, "isDraft": draft, "labels": [{"name": n} for n in labels], "headRefName": branch,
            "files": [{"path": f} for f in files], "statusCheckRollup": checks}


def test_a_branch_behind_is_updated_even_when_github_says_unknown(tmp_path):
    done, calls = _run(tmp_path)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "pr update-branch 7" in calls
    assert calls.index("pr update-branch 7") < calls.index("pr merge 7 --merge")
    assert "merged at bbbb" in done.stdout


def test_a_refused_update_stops_before_any_judgement_or_merge(tmp_path):
    done, calls = _run(tmp_path, refuse=True)
    assert done.returncode == 1
    assert "update was refused" in done.stdout
    assert not any(c.startswith(("pr merge", "run rerun", "pr checks")) for c in calls)


def test_a_pr_whose_description_does_not_say_what_was_checked_is_never_merged(tmp_path):
    """Vincent, 2026-11-21: « déclencher les règles automatiquement » — `scripts/pr_says.py` judged here on the
    description and the files of the head about to merge (CADRAGE-r3 §2.3: no billed job), or no merge, whatever
    `tests` and `journeys` say; what is missing is said."""
    done, calls = _run(tmp_path, unsaid=True)
    assert done.returncode == 1 and "does not say what was checked" in done.stdout, done.stdout
    assert "**Risk.**" in done.stdout and "**Review.**" in done.stdout
    assert "pr merge 7 --merge" not in calls
    assert calls.index("pr diff 7 --name-only") > calls.index("pr checks 7")      # the head judged, after its CI


def test_a_fix_is_merged_only_when_its_description_says_its_cause(tmp_path):
    """Vincent, 2026-11-28 (« Il faut aussi automatiser ces réflexes dans le process »): a PR from a `fix/` branch, or a
    lot merging one, says what was read to establish its cause — judged here with its lineage, read from GitHub."""
    done, calls = _run(tmp_path, branch="fix/binance-451")
    assert done.returncode == 1 and "**Cause.**" in done.stdout and "pr merge 7 --merge" not in calls, done.stdout
    assert any("pulls/7/commits --paginate" in c for c in calls)


def test_a_lot_merging_a_fix_branch_says_its_cause_and_then_merges(tmp_path):
    lot = dict(branch="integration/lot", commits="Merge remote-tracking branch 'origin/fix/flux' into integration/lot")
    (tmp_path / "a").mkdir()
    done, _ = _run(tmp_path / "a", **lot)
    assert done.returncode == 1 and "**Cause.**" in done.stdout, done.stdout
    body = SAID_BODY + ("\n**Cause.** Read twice from the VPS with curl -v: 451 from its US address only, 200 from "
                        "data-api.binance.vision.\n")
    (tmp_path / "b").mkdir()
    done, calls = _run(tmp_path / "b", said_body=body, **lot)
    assert done.returncode == 0 and "pr merge 7 --merge" in calls, done.stdout


def test_a_new_source_is_merged_only_when_its_description_cites_its_framing(tmp_path):
    added = json.dumps({"filename": "scripts/machine/flows_collect.py", "status": "added", "patch": ""})
    done, calls = _run(tmp_path, files="scripts/machine/flows_collect.py", files_json=added)
    assert done.returncode == 1 and "**Framing.**" in done.stdout and "pr merge 7 --merge" not in calls, done.stdout


@pytest.mark.parametrize("unread", ["commits_unread", "files_unread"])
def test_a_lineage_or_files_that_cannot_be_read_refuse(tmp_path, unread):
    done, calls = _run(tmp_path, **{unread: True})
    assert done.returncode == 1 and "could not be read" in done.stdout and "pr merge 7 --merge" not in calls


def _run_lock(tmp_path, *, holder_pid=None, runs="1", created="2026-11-19T14:00:00Z", merged="2026-11-19T14:20:00Z"):
    """The same stub GitHub, with a merge window and the lead-time read (Vincent, 2026-11-19: « il faut faire quelque
    chose pour éviter ces dérives […] C'est important »)."""
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    stub = STUB.replace('  run\\ list*) if',
                        '  *"-q length"*) echo "$RUNS" ;;\n  run\\ list*) if', 1).replace('  "pr checks 7")',
                        '  *createdAt*) printf \'%s %s 40 10\\n\' "$CREATED" "$MERGED" ;;\n  "pr checks 7")', 1)
    assert stub.count("-q length") == 1 and stub.count("*createdAt*") == 1
    (bin_ / "gh").write_text(stub)
    (bin_ / "gh").chmod(0o755)
    (bin_ / "sleep").write_text("#!/bin/sh\nexit 0\n")
    (bin_ / "sleep").chmod(0o755)
    head, log, lock = tmp_path / "head", tmp_path / "log", tmp_path / "merge.lock"
    head.write_text("bbbb\n")
    if holder_pid is not None:
        lock.mkdir()
        (lock / "holder").write_text(f"{holder_pid} 99\n")
    env = dict(os.environ, PATH=f"{bin_}:{os.environ['PATH']}", HEAD=str(head), LOG=str(log), REFUSE="",
               OI_MERGE_LOCK=str(lock), OI_MERGE_LOCK_WAIT="3", OI_ACTIONS_CACHE=str(tmp_path / "actions.json"), RUNS=runs, CREATED=created, MERGED=merged,
               SAID_BODY=SAID_BODY, STATE=_state(), STATED=str(tmp_path / "stated"), **_night())
    done = subprocess.run(["bash", str(_script()), "7", "3"], env=env, capture_output=True, text=True, timeout=60)
    return done, _calls(log), lock


def test_one_merge_window_a_live_holder_keeps_another_merge_waiting(tmp_path):
    holder = subprocess.Popen(["/bin/sleep", "30"])
    try:
        done, calls, lock = _run_lock(tmp_path, holder_pid=holder.pid)
    finally:
        holder.kill()
    assert done.returncode == 1
    assert "merge window held by PR #99" in done.stdout
    assert not any(c.startswith("pr merge") for c in calls)
    assert lock.exists()                                        # the holder's window is never taken from it


def test_a_window_left_by_a_dead_holder_is_taken_and_freed_after_the_merge(tmp_path):
    done, calls, lock = _run_lock(tmp_path, holder_pid=999999)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "pr merge 7 --merge" in calls
    assert not lock.exists()


def test_each_merge_says_its_lead_time_and_ci_runs(tmp_path):
    done, _calls, _lock = _run_lock(tmp_path)
    assert "PR #7: lead 20 min from opened to merged, 1 tests run(s), +40/-10" in done.stdout
    assert "DRIFT" not in done.stdout


def test_a_small_fix_past_45_minutes_or_3_ci_runs_is_flagged(tmp_path):
    done, _calls, _lock = _run_lock(tmp_path, runs="3", merged="2026-11-19T15:45:00Z")
    assert "DRIFT: PR #7 took 105 min and 3 tests runs for +40/-10" in done.stdout



def test_a_suite_still_running_is_awaited_never_judged(tmp_path):
    """#1483 (2026-11-21): the newest run read was the gate's refusal while the full suite had just started — « tests
    pending » is awaited, the round starts again; never « tests failed »."""
    done, calls = _run(tmp_path, tests="pending")
    assert "tests failed" not in done.stdout and "a suite still running" in done.stdout, done.stdout
    assert "pr merge 7 --merge" not in calls


# -- one lot, one merge (rule #1482; Vincent, 2026-11-25) ------------------------------------------------------------------

def test_a_pr_is_never_merged_alone_while_another_is_green(tmp_path):
    """« Nous avons à plusieurs reprises ancré les bons process pour rester agiles. Et régulièrement on perd tous ce que
    nous avions amélioré » (Vincent, 2026-11-25): another PR green on its head is the same lot — one integration, one
    CI, one merge. Refused before the merge window is even taken, the other PR named, the way said."""
    done, calls = _run(tmp_path, open_=[_pr(7, tests="SUCCESS"), _pr(8, tests="SUCCESS")])
    assert done.returncode == 1, done.stdout
    assert "not merged alone" in done.stdout and "#8 (fix/other: CI green)" in done.stdout
    assert ("build one integration branch (integration/<lot>) merging them all: one CI, one merge (rule #1482)"
            in done.stdout)
    assert "#7 " not in done.stdout                                    # never itself
    assert not any(c.startswith(("pr merge", "pr update-branch", "run list")) for c in calls)
    assert not (tmp_path / "merge.lock").exists()


def test_a_pr_sharing_a_file_is_ready_even_while_its_ci_runs(tmp_path):
    done, calls = _run(tmp_path, open_=[_pr(9, tests=None, files=("docs/PILOTAGE.md", "src/y.py"))])
    assert done.returncode == 1 and "#9 (fix/other: shares docs/PILOTAGE.md)" in done.stdout, done.stdout
    assert "pr merge 7 --merge" not in calls


@pytest.mark.parametrize("other", (
    _pr(10, tests="FAILURE"),                                         # red, other files: not ready
    _pr(11, tests=None),                                              # running, other files: not ready
    _pr(12, tests="SUCCESS", draft=True),                             # a draft
    _pr(13, tests="SUCCESS", labels=("stop",)),                       # held by `stop`
    _pr(14, tests="SUCCESS", files=("docs/PILOTAGE.md",), labels=("checkpoint",)),
), ids=("red", "running", "draft", "stop", "checkpoint"))
def test_a_pr_that_could_not_merge_now_on_other_files_never_holds_one_back(tmp_path, other):
    done, calls = _run(tmp_path, open_=[other])
    assert done.returncode == 0 and "merged at bbbb" in done.stdout, done.stdout
    assert "pr merge 7 --merge" in calls


def test_the_newest_tests_check_of_the_head_decides_green(tmp_path):
    """A head re-run: its older `tests` run failed, its newest passed — green; listed newest first, the same."""
    other = _pr(15, tests="SUCCESS")
    other["statusCheckRollup"].reverse()
    done, _calls = _run(tmp_path, open_=[other])
    assert done.returncode == 1 and "#15 (fix/other: CI green)" in done.stdout, done.stdout


def test_an_integration_pr_merges_with_its_parts_still_open(tmp_path):
    done, calls = _run(tmp_path, branch="integration/beta-closure", open_=[_pr(8, tests="SUCCESS")])
    assert done.returncode == 0 and "pr merge 7 --merge" in calls, done.stdout


def test_alone_merges_in_a_true_emergency_and_says_why(tmp_path):
    done, calls = _run(tmp_path, args=("--alone", "Mainnet close refused, hotfix"), open_=[_pr(8, tests="SUCCESS")])
    assert done.returncode == 0 and "pr merge 7 --merge" in calls, done.stdout
    assert "PR #7: merged ALONE on purpose — reason: Mainnet close refused, hotfix" in done.stdout
    assert "PR #7: merged alone — reason: Mainnet close refused, hotfix" in done.stdout   # its report, after the merge


def test_alone_without_a_reason_is_refused(tmp_path):
    done, calls = _run(tmp_path, args=("--alone",))
    assert done.returncode == 2 and "--alone needs its reason" in done.stdout
    assert calls == []


def test_open_prs_that_cannot_be_read_refuse_the_merge(tmp_path):
    """An absence is proven, never inferred from a failure: `gh pr list` failed — not « no other PR »."""
    done, calls = _run(tmp_path, unlisted=True)
    assert done.returncode == 1 and "could not be read" in done.stdout, done.stdout
    assert "pr merge 7 --merge" not in calls


def test_another_pr_turned_ready_while_this_one_waited_is_seen_before_the_merge(tmp_path):
    done, calls = _run(tmp_path, open_=[], late=[_pr(16, tests="SUCCESS")])
    assert done.returncode == 1 and "#16 (fix/other: CI green)" in done.stdout, done.stdout
    assert "pr checks 7" in calls and "pr merge 7 --merge" not in calls


def test_main_red_stops_the_merge_line_unless_the_pr_repairs_it(tmp_path):
    """CADRAGE-r3 §2.6: the last proof of main red — no merge, the red job said, the two ways out said, zero minute;
    `--repairs-night "<reason>"` lets the PR that repairs it through, its reason said."""
    done, calls = _run(tmp_path, night_red=True)
    assert done.returncode == 1 and "main has no fresh green proof" in done.stdout, done.stdout
    assert "browser=failure" in done.stdout and "gh workflow run browser-nightly.yml --ref main" in done.stdout
    assert not any(c.startswith(("pr merge", "pr ready", "pr checks")) for c in calls)
    (tmp_path / "log").unlink()
    fixed = tmp_path / "again"
    fixed.mkdir()
    done, calls = _run(fixed, night_red=True, args=("--repairs-night", "the red browser test fixed here"))
    assert done.returncode == 0 and "pr merge 7 --merge" in calls, done.stdout
    assert "repairs the night — reason: the red browser test fixed here" in done.stdout


@pytest.mark.parametrize("extra, mode_change, targeted", [
    ("", False, True),
    ("src/openinterests/orders/relay.py", False, False),
    ("docs/unclassified.md", False, False),
    ("", True, False),
])
def test_pilot_uses_the_git_diff_even_when_the_pr_claims_the_fast_lane(tmp_path, extra, mode_change, targeted):
    repo = _repo(tmp_path)

    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()

    def commit():
        git("add", "-A")
        git("-c", "user.email=t@l", "-c", "user.name=t", "-c", "commit.gpgsign=false", "commit", "-qm", "fixture")
        return git("rev-parse", "HEAD")

    asset = "web/landing/assets/share.png"
    image = repo / asset
    image.parent.mkdir(parents=True)
    image.write_bytes(b"old")
    base = commit()
    image.write_bytes(b"new")
    if extra:
        (repo / extra).parent.mkdir(parents=True)
        (repo / extra).write_text("extra change")
    if mode_change:
        image.chmod(0o755)
    head = commit()

    # The GitHub stub reports only the image in its separate review/description files.
    # A label and the incomplete list are irrelevant to the proof exemption.
    body = SAID_BODY + "\n**Journeys.** None for a public preview image.\n\n"
    body += "**UX review.** revue-produit-ux 4/5, image checked at both widths.\n\n"
    body += "**Marketing review.** Independent product and marketing references, both 4/5; findings resolved."
    done, calls = _run(tmp_path, files=asset, base_sha=base, head0=head, script=repo / "scripts/merge_when_green.sh",
                       state=_state(labels=("targeted",)), night_red=True, said_body=body, journeys="skipping")
    if targeted:
        assert done.returncode == 0 and "lane=targeted" in done.stdout and not any("browser-nightly" in c for c in calls), done
        assert "pr checks 7" in calls and _merges(tmp_path) == [f"pr merge 7 --merge --match-head-commit {head}"]
    else:
        assert done.returncode == 1 and "no fresh green proof" in done.stdout and "lane=full" in done.stderr, done
        assert "pr checks 7" not in calls and not _merges(tmp_path)


def test_red_journeys_stop_without_a_rerun(tmp_path):
    done, calls = _run(tmp_path, journeys="fail")
    assert done.returncode == 1 and "journeys failed" in done.stdout, done
    assert not any(c.startswith(("run rerun", "pr merge")) for c in calls)


def _state(draft=False, labels=()):
    return json.dumps({"isDraft": draft, "labels": [{"name": n} for n in labels]})


@pytest.mark.parametrize("case", ["draft", "stop", "checkpoint", "stop set while its CI ran", "state unread"])
def test_a_stopped_checkpoint_or_draft_pr_is_never_merged_whatever_its_ci(tmp_path, case):
    """CADRAGE-r3 §2.5 (Codex framing review r3, constat 2): asking for the CI and allowing the merge are two things —
    the script reads the PR's state itself, at the start and just before `gh pr merge`, and refuses a draft, `stop` or
    `checkpoint` (skill `livraison`, §5) whatever its CI says; never a red check doing it for it."""
    kw = {"draft": dict(state=_state(draft=True)), "stop": dict(state=_state(labels=("stop",))),
          "checkpoint": dict(state=_state(labels=("checkpoint", "ux"))),
          "stop set while its CI ran": dict(state_late=_state(labels=("stop",))),
          "state unread": dict(state_unread=True)}[case]
    done, calls = _run(tmp_path, **kw)
    assert done.returncode == 1 and "not merged" in done.stdout, done.stdout
    assert "pr merge 7 --merge" not in calls
    if case == "stop set while its CI ran":
        assert "pr checks 7" in calls and "PR #7: stop — not merged" in done.stdout
    elif case != "state unread":
        assert not any(c.startswith(("pr checks", "pr update-branch")) for c in calls)    # refused at once


def test_stop_removed_the_green_ci_of_this_head_still_counts(tmp_path):
    """`stop` removed after a green CI: merged on that CI, never a suite replayed for it."""
    done, calls = _run(tmp_path, state=_state(labels=("ux",)))
    assert done.returncode == 0 and "pr merge 7 --merge" in calls, done.stdout
    assert not [c for c in calls if c.startswith(("run rerun", "workflow run"))]


def test_a_head_without_its_run_is_asked_once_then_judged(tmp_path):
    """CADRAGE-r3 §2.5 (lot 2): a push runs nothing — the final head (here updated from main) has no run of `tests.yml`;
    the script asks for it once (`ci_ask.sh`: draft then ready), waits for it, and merges on it."""
    done, calls = _run(tmp_path, no_run=True)
    assert done.returncode == 0 and "merged at bbbbbbbb" in done.stdout, done.stdout + done.stderr
    assert calls.count("pr ready 7") == 1 and "pr ready 7 --undo" in calls
    assert calls.index("pr ready 7") < calls.index("pr merge 7 --merge")


def test_a_diagnostic_dispatch_is_neither_a_merge_verdict_nor_a_pr_request(tmp_path):
    done, calls = _run(tmp_path, no_run=True, dispatch_only=True)
    assert done.returncode == 0 and calls.index("pr ready 7") < calls.index("pr checks 7"), done
    reads = [c for c in calls if c.startswith("run list") and "--commit" in c]
    assert len(reads) >= 2 and all("--event pull_request" in c for c in reads)


def test_the_merge_is_pinned_to_the_head_whose_description_and_checks_were_judged(tmp_path):
    """Codex adversarial review of b1f2abc4 (high): a push after the description was judged changed the head, and
    `gh pr merge` took whatever head was there. Pinned (`--match-head-commit`): GitHub refuses another head, and the
    round starts again on the new one — its CI, its description, its state judged again."""
    done, calls = _run(tmp_path, head_moves=True)
    assert done.returncode == 0 and "merged at cccc" in done.stdout, done.stdout
    merges = _merges(tmp_path)
    assert merges == ["pr merge 7 --merge --match-head-commit bbbb", "pr merge 7 --merge --match-head-commit cccc"]
    assert calls.count("pr diff 7 --name-only") == 2                   # the description judged again for the new head


def test_a_run_never_appearing_after_its_request_is_refused_not_awaited_for_ever(tmp_path):
    """Codex adversarial review of b1f2abc4 (medium): the wait and the request now read one identity (the head's SHA,
    whatever its branch); a run that never appears is refused within a bound, the merge window freed."""
    done, calls = _run(tmp_path, never_runs=True)
    assert done.returncode == 1 and "no run of tests.yml appeared" in done.stdout, done.stdout
    assert "pr merge 7 --merge" not in calls and not (tmp_path / "merge.lock").exists()
    assert [c for c in calls if c.startswith("run list") and "--commit" in c and " -q " in c]


@pytest.mark.parametrize("path", ["docs/CONTRAT-CAPITAL.md", "tests/fixtures/manual/web/VALIDATED.json",
                                  "tests/test_ux_coverage.py", "deploy/mainnet.env"])
def test_a_pr_touching_vincent_s_column_is_held_at_once_whatever_its_ci(tmp_path, path):
    """Vincent's « Ok » of 2026-11-27 (reviews/73 §4: « son accord seulement pour ce qui ne se défait pas »): the
    contract, the references he validated, a secret — held before any CI is asked or awaited, the paths said."""
    done, calls = _run(tmp_path, files=path)
    assert done.returncode == 1 and "not merged" in done.stdout and path in done.stdout, done.stdout
    assert "pr merge 7 --merge" not in calls
    assert not any(c.startswith(("pr checks", "pr update-branch", "pr ready")) for c in calls)


def test_a_reserved_path_arriving_with_the_final_head_is_held_before_the_merge(tmp_path):
    """Judged again on the files of the head about to merge: one pushed late is seen."""
    done, calls = _run(tmp_path, files_late="src/x.py\ndocs/CONTRAT-CAPITAL.md")
    assert done.returncode == 1 and "docs/CONTRAT-CAPITAL.md" in done.stdout, done.stdout
    assert "pr merge 7 --merge" not in calls and "pr checks 7" in calls


def test_his_words_release_it_and_are_said(tmp_path):
    repo = _repo(tmp_path / "gate")
    first, second = _heads(repo, "src/other.py")
    done, calls = _run(tmp_path, files="docs/CONTRAT-CAPITAL.md", head0=first, new_head=second,
                       args=("--ratified", "« ok go R8 »", "--ratified-head", first),
                       script=repo / "scripts" / "merge_when_green.sh")
    assert done.returncode == 0 and "pr merge 7 --merge" in calls, done.stdout
    assert "ratified by Vincent — his words: « ok go R8 »" in done.stdout
    assert "merged on Vincent's words: « ok go R8 »" in done.stdout


def test_his_words_without_the_head_he_saw_are_refused(tmp_path):
    """Second adversarial pass: the head his words cover is his, never the PR's head when the script starts."""
    done, calls = _run(tmp_path, files="docs/CONTRAT-CAPITAL.md", args=("--ratified", "« ok go »"))
    assert done.returncode == 2 and "--ratified-head" in done.stdout and "pr merge 7 --merge" not in calls


def test_ratified_without_his_words_is_refused(tmp_path):
    done, calls = _run(tmp_path, args=("--ratified",))
    assert done.returncode == 2 and "pr merge 7 --merge" not in calls


@pytest.mark.parametrize("path", ["CLAUDE.md", ".github/workflows/tests.yml", "deploy/update.sh",
                                  ".claude/skills/checkpoint/SKILL.md", "scripts/dora_week.py"])
def test_the_left_column_merges_on_its_proof_alone(tmp_path, path):
    """What a revert undoes — workflows, CLAUDE.md, skills, deploy scripts — no longer waits for a ratification."""
    done, calls = _run(tmp_path, files=path)
    assert done.returncode == 0 and "pr merge 7 --merge" in calls, done.stdout


@pytest.mark.parametrize("path", ["scripts/pr_says.py", "scripts/merge_when_green.sh", ".claude/settings.json",
                                  "tests/test_harness_rules.py", "scripts/local_tests_guard.py"])
def test_a_pr_changing_the_guardrails_is_held_for_vincent(tmp_path, path):
    """Security review of this lot: a PR relaxing the gate — the reserved list, the merge script, the deny rules, the
    hooks — would otherwise merge on the gate it relaxed."""
    done, calls = _run(tmp_path, files=path)
    assert done.returncode == 1 and path in done.stdout and "pr merge 7 --merge" not in calls, done.stdout


def test_the_reserved_list_read_is_main_s_never_the_checkout_s(tmp_path):
    """The checkout running the script carries a pr_says.py whose reserved list is empty (a relaxed gate, not yet on
    main): the contract is still held, by main's list."""
    repo = _repo(tmp_path / "gate")
    relaxed = (repo / "scripts" / "pr_says.py").read_text().replace(
        "def reserved(changed: list, root=Path(__file__).resolve().parents[1]) -> list:",
        "def reserved(changed: list, root=Path(__file__).resolve().parents[1]) -> list:\n    return []", 1)
    assert "    return []" in relaxed
    (repo / "scripts" / "pr_says.py").write_text(relaxed)
    done, calls = _run(tmp_path, files="docs/CONTRAT-CAPITAL.md", script=repo / "scripts" / "merge_when_green.sh")
    assert done.returncode == 1 and "docs/CONTRAT-CAPITAL.md" in done.stdout and "pr merge 7 --merge" not in calls


def test_a_failing_fetch_of_main_refuses_even_with_a_remote_tracking_ref_present(tmp_path):
    """Second security review of this lot: a stale `origin/main` is never trusted — main is fetched by its ref, and a
    fetch that fails refuses (fail closed), before any GitHub call."""
    repo = _repo(tmp_path / "gate")
    subprocess.run(["git", "-C", str(repo), "remote", "set-url", "origin", str(tmp_path / "nowhere.git")], check=True)
    assert subprocess.run(["git", "-C", str(repo), "rev-parse", "-q", "--verify", "origin/main"],
                          capture_output=True).returncode == 0          # the remote-tracking ref is still there
    done, calls = _run(tmp_path, script=repo / "scripts" / "merge_when_green.sh")
    assert done.returncode == 1 and "main could not be fetched" in done.stdout and calls == [], done.stdout


def test_a_branch_modified_script_is_never_the_one_that_judges(tmp_path):
    """Second security review of this lot: the checkout's merge script, changed to merge anything, runs main's copy."""
    repo = _repo(tmp_path / "gate")
    script = repo / "scripts" / "merge_when_green.sh"
    text = script.read_text()
    assert text.count("\nheld_or_refused\n") == 1
    script.write_text(text.replace("\nheld_or_refused\n", "\necho BRANCH-COPY-JUDGED; exit 0\n", 1))
    done, calls = _run(tmp_path, files="docs/CONTRAT-CAPITAL.md", script=script)
    assert "BRANCH-COPY-JUDGED" not in done.stdout and done.returncode == 1 and "docs/CONTRAT-CAPITAL.md" in done.stdout


def test_the_files_judged_are_every_file_with_the_old_path_of_each_rename(tmp_path):
    """Adversarial pass on this script: `gh pr diff --name-only` and `gh pr view --json files` give a rename's new path
    only, the latter 100 files at most — moving the contract out of `docs/` passed. The list read is GitHub's files of
    the PR, paginated, each rename's previous path with it."""
    done, calls = _run(tmp_path, files="docs/history/old-contract.md\ndocs/CONTRAT-CAPITAL.md")
    assert done.returncode == 1 and "docs/CONTRAT-CAPITAL.md" in done.stdout
    asked = [c for c in calls if "pulls/7/files" in c]
    assert asked and all("--paginate" in c and "previous_filename" in c for c in asked)


def test_files_that_cannot_be_read_refuse(tmp_path):
    done, calls = _run(tmp_path, files_unread=True)
    assert done.returncode == 1 and "its files could not be read" in done.stdout and "pr merge 7 --merge" not in calls


def test_his_words_cover_the_reserved_paths_seen_when_he_gave_them_never_one_added_later(tmp_path):
    """Adversarial pass on this script: ratified for a reference, a later push adding the contract is held again."""
    done, calls = _run(tmp_path, files="tests/fixtures/ux/SURFACES.json",
                       files_late="tests/fixtures/ux/SURFACES.json\ndocs/CONTRAT-CAPITAL.md",
                       args=("--ratified", "« je valide »", "--ratified-head", "a" * 40))
    assert done.returncode == 1 and "after his words were given" in done.stdout and "docs/CONTRAT-CAPITAL.md" in done.stdout
    assert "pr merge 7 --merge" not in calls


def test_the_validated_folders_read_are_main_s_never_the_checkout_s(tmp_path):
    """Adversarial pass on this script: a clone not up to date lacks a folder validated since; main's VALIDATED.json
    are extracted with main's script, and a picture of that folder is held."""
    repo = _repo(tmp_path / "gate")
    folder = repo / "tests" / "fixtures" / "fresh" / "web"
    folder.mkdir(parents=True)
    (folder / "VALIDATED.json").write_text("{}")
    q = dict(capture_output=True, check=True)
    for argv in (["add", "-A"], ["-c", "user.email=t@l", "-c", "user.name=t", "-c", "commit.gpgsign=false", "commit", "-qm",
                                 "a folder validated"], ["push", "-q", "origin", "main"], ["reset", "-q", "--hard", "HEAD~1"]):
        subprocess.run(["git", "-C", str(repo), *argv], **q)
    assert not folder.exists()                                     # this clone does not have it
    done, calls = _run(tmp_path, files="tests/fixtures/fresh/web/page.html",
                       script=repo / "scripts" / "merge_when_green.sh")
    assert done.returncode == 1 and "tests/fixtures/fresh/web/page.html" in done.stdout, done.stdout


def test_main_is_fetched_into_a_ref_of_its_own_and_the_ref_removed(tmp_path):
    """Adversarial pass on this script: FETCH_HEAD is shared by every fetch of the worktree; the run's own ref is used,
    then deleted."""
    repo = _repo(tmp_path / "gate")
    done, _ = _run(tmp_path, script=repo / "scripts" / "merge_when_green.sh")
    assert done.returncode == 0, done.stdout
    refs = subprocess.run(["git", "-C", str(repo), "for-each-ref", "refs/oi-merge/"], capture_output=True, text=True).stdout
    assert refs == ""
    assert "refs/oi-merge/main-$$" in (SOURCE / "merge_when_green.sh").read_text()


def _heads(repo: Path, change: str) -> tuple:
    """Two commits of a PR branch on the test origin: the head he ratified, then one changing `change`."""
    q = dict(capture_output=True, check=True, text=True)
    git = ["git", "-C", str(repo), "-c", "user.email=t@l", "-c", "user.name=t", "-c", "commit.gpgsign=false"]
    subprocess.run(git + ["checkout", "-q", "-b", "pr"], **q)
    (repo / "docs").mkdir(exist_ok=True)
    (repo / "docs" / "CONTRAT-CAPITAL.md").write_text("R7\n")
    subprocess.run(git + ["add", "-A"], **q); subprocess.run(git + ["commit", "-qm", "ratified"], **q)
    first = subprocess.run(git + ["rev-parse", "HEAD"], **q).stdout.strip()
    (repo / change).parent.mkdir(parents=True, exist_ok=True)
    (repo / change).write_text("changed after his words\n")
    subprocess.run(git + ["add", "-A"], **q); subprocess.run(git + ["commit", "-qm", "later"], **q)
    second = subprocess.run(git + ["rev-parse", "HEAD"], **q).stdout.strip()
    subprocess.run(git + ["push", "-q", "origin", "pr"], **q)
    subprocess.run(git + ["checkout", "-q", "main"], **q)
    subprocess.run(git + ["branch", "-qD", "pr"], **q)
    subprocess.run(git + ["update-ref", "-d", "refs/remotes/origin/pr"], **q)      # only a fetch by SHA finds them
    return first, second


@pytest.mark.parametrize("change,merged", [("docs/CONTRAT-CAPITAL.md", False), ("src/other.py", True)])
def test_his_words_cover_the_head_he_saw_a_held_path_changed_since_is_held(tmp_path, change, merged):
    """Fresh-context review, then the third security review (GitHub's compare stops at 300 files): ratified on one head,
    the branch moves; both heads are fetched by SHA and diffed here — the contract changed between them is held again,
    another file is not."""
    repo = _repo(tmp_path / "gate")
    first, second = _heads(repo, change)
    done, calls = _run(tmp_path, files="docs/CONTRAT-CAPITAL.md", args=("--ratified", "« ok go »", "--ratified-head", first),
                       head0=first, new_head=second, script=repo / "scripts" / "merge_when_green.sh")
    assert ("pr merge 7 --merge" in calls) is merged, done.stdout
    if not merged:
        assert "after his words were given" in done.stdout and "docs/CONTRAT-CAPITAL.md" in done.stdout


def test_heads_that_cannot_be_fetched_refuse_a_ratified_merge(tmp_path):
    repo = _repo(tmp_path / "gate")
    done, calls = _run(tmp_path, files="docs/CONTRAT-CAPITAL.md", args=("--ratified", "« ok go »", "--ratified-head", "c" * 40),
                       head0="a" * 40, new_head="b" * 40, script=repo / "scripts" / "merge_when_green.sh")
    assert done.returncode == 1 and "could not be read" in done.stdout and "pr merge 7 --merge" not in calls


def test_a_held_path_with_an_unusual_name_changed_since_his_head_is_held(tmp_path):
    """Fourth security review: git quotes a non-ASCII path (`"tests/fixtures/ux/\\303\\251cran.html"`) and the exact
    match missed it; the diff is read NUL-separated, unquoted."""
    name = "tests/fixtures/ux/écran du jour.html"
    repo = _repo(tmp_path / "gate")
    first, second = _heads(repo, name)
    done, calls = _run(tmp_path, files=name, head0=first, new_head=second,
                       args=("--ratified", "« ok go »", "--ratified-head", first),
                       script=repo / "scripts" / "merge_when_green.sh")
    assert done.returncode == 1 and "after his words were given" in done.stdout and name in done.stdout, done.stdout
    assert "pr merge 7 --merge" not in calls
