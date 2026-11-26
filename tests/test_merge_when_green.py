"""A BRANCH BEHIND MAIN IS NEVER JUDGED (Vincent, 2026-11-18: « tjs la même erreur avec les merges ratés sur des branches
pas à jour […] Il suffit de vérifier avant de lancer le merge »). `scripts/merge_when_green.sh` decides from git's own
comparison (`behind_by`), not from `mergeStateStatus`, which GitHub reports UNKNOWN for a while after another merge.
A stub `gh` plays GitHub: it records each call."""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "merge_when_green.sh"

STUB = r"""#!/usr/bin/env bash
echo "$*" >> "$LOG"
case "$*" in
  "pr view 7 --json state -q .state") echo OPEN ;;
  "pr view 7 --json headRefName -q .headRefName") echo "${BRANCH:-feature}" ;;
  "pr view 7 --json files") if [ -n "$FILES" ]; then cat "$FILES"
                            else echo '{"files": [{"path": "scripts/x.sh"}, {"path": "docs/PILOTAGE.md"}]}'; fi ;;
  api\ --paginate\ repos/*/pulls/7/files*) if [ -n "$FILELIST" ]; then cat "$FILELIST"
                                           else printf 'F\tscripts/x.sh\nF\tdocs/PILOTAGE.md\n'; fi ;;
  "pr view 7 --json changedFiles -q .changedFiles") if [ -n "$FILELIST" ]; then grep -c . "$FILELIST"; else echo 2; fi ;;
  pr\ list*) n=$(cat "$LISTED" 2>/dev/null || echo 0); echo $((n + 1)) > "$LISTED"
             [ -n "$UNLISTED" ] && exit 1
             if [ -n "$OPEN_LATE" ] && [ "$n" -ge 1 ]; then cat "$OPEN_LATE"; elif [ -n "$OPEN" ]; then cat "$OPEN"
             else echo '[]'; fi ;;
  "pr view 7 --json baseRefName -q .baseRefName") echo main ;;
  "pr view 7 --json headRefOid -q .headRefOid") cat "$HEAD" ;;
  "pr view 7 --json mergeStateStatus -q .mergeStateStatus") echo UNKNOWN ;;
  api*compare*) if [ "$(cat "$HEAD")" = aaaa ]; then echo 3; else echo 0; fi ;;
  "pr update-branch 7") if [ -n "$REFUSE" ]; then echo "conflict" >&2; exit 1; fi; echo bbbb > "$HEAD" ;;
  run\ list*) echo "completed 1" ;;
  "pr checks 7") printf "tests\t${TESTS:-pass}\njourneys\tpass\n"; [ -n "$UNSAID" ] || printf 'says\tpass\n' ;;
  "pr merge 7 --merge") exit 0 ;;
  *) exit 0 ;;
esac
"""


def _run(tmp_path, refuse=False, unsaid=False, tests="pass", args=(), branch="feature", open_=None, late=None,
         unlisted=False, files=None, transcript=None, head_sha=None):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "gh").write_text(STUB)
    (bin_ / "gh").chmod(0o755)
    (bin_ / "sleep").write_text("#!/bin/sh\nexit 0\n")
    (bin_ / "sleep").chmod(0o755)
    head, log = tmp_path / "head", tmp_path / "log"
    head.write_text("aaaa\n")
    env = dict(os.environ, PATH=f"{bin_}:{os.environ['PATH']}", HEAD=str(head), LOG=str(log),
               REFUSE="1" if refuse else "", UNSAID="1" if unsaid else "", TESTS=tests, OI_MERGE_LOCK=str(tmp_path / "merge.lock"), RUNS="1", OI_ACTIONS_CACHE=str(tmp_path / "actions.json"),
               CREATED="2026-11-19T14:00:00Z", MERGED="2026-11-19T14:10:00Z", BRANCH=branch,
               LISTED=str(tmp_path / "listed"), UNLISTED="1" if unlisted else "",
               OPEN=_open(tmp_path / "open.json", open_), OPEN_LATE=_open(tmp_path / "late.json", late),
               FILES=_files(tmp_path / "files.json", files), FILELIST=_filelist(tmp_path / "files.txt", files),
               OI_MERGE_SESSION=str(tmp_path / "merge-session.json"), OI_MERGE_TEST="1",
               OI_MERGE_TRANSCRIPT=transcript or "")
    if head_sha:
        head.write_text(head_sha + "\n")
    done = subprocess.run(["bash", str(SCRIPT), "7", "3", *args], env=env, capture_output=True, text=True, timeout=60)
    #: THE MERGE NAMES ITS HEAD (`--match-head-commit`): calls are compared without it
    calls = [re.sub(r" --match-head-commit \S+", "", c) for c in (log.read_text().splitlines() if log.exists() else [])]
    return done, calls


def _files(path, paths) -> str:
    """The files `gh pr view 7 --json files` gives — '' for the stub's own (no merge exclusion)."""
    if paths is None:
        return ""
    path.write_text(json.dumps({"files": [{"path": p} for p in paths]}))
    return str(path)


def _filelist(path, paths) -> str:
    """The same files, as the paginated API lists them (`merge_ratified.py`)."""
    if paths is None:
        return ""
    path.write_text("".join(f"F\t{p}\n" for p in paths))
    return str(path)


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
    """Vincent, 2026-11-21: « déclencher les règles automatiquement » — the `says` check (`scripts/pr_says.py`) green,
    or no merge, whatever `tests` and `journeys` say."""
    done, calls = _run(tmp_path, unsaid=True)
    assert done.returncode == 1 and "does not say what was checked" in done.stdout
    assert "pr merge 7 --merge" not in calls


def _run_lock(tmp_path, *, holder_pid=None, runs="1", created="2026-11-19T14:00:00Z", merged="2026-11-19T14:20:00Z"):
    """The same stub GitHub, with a merge window and the lead-time read (Vincent, 2026-11-19: « il faut faire quelque
    chose pour éviter ces dérives […] C'est important »)."""
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    stub = STUB.replace('  run\\ list*) echo "completed 1" ;;',
                        '  *"-q length"*) echo "$RUNS" ;;\n  run\\ list*) echo "completed 1" ;;\n'
                        '  *createdAt*) printf \'%s %s 40 10\\n\' "$CREATED" "$MERGED" ;;')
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
               OI_MERGE_LOCK=str(lock), OI_MERGE_LOCK_WAIT="3", OI_ACTIONS_CACHE=str(tmp_path / "actions.json"), RUNS=runs, CREATED=created, MERGED=merged)
    done = subprocess.run(["bash", str(SCRIPT), "7", "3"], env=env, capture_output=True, text=True, timeout=60)
    calls = [re.sub(r" --match-head-commit \S+", "", c) for c in (log.read_text().splitlines() if log.exists() else [])]
    return done, calls, lock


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


# -- a merge exclusion only on Vincent's own ratification, checked by the script (security reviews, 2026-11-26) ---------

def _transcript(path, *typed) -> str:
    path.write_text("\n".join(json.dumps({"type": "user", "message": {"role": "user", "content": t}}) for t in typed)
                    + "\n")
    return str(path)


HEAD = "abcdef1" + "0" * 33


@pytest.mark.parametrize("args", [(), ("--alone", "urgence")])
@pytest.mark.parametrize("said", [None, ("ok", "go", "Je ratifie #8 à abcdef1", "Je ratifie #7 à 1234abc")])
def test_a_merge_exclusion_without_vincent_s_ratification_is_never_merged(tmp_path, args, said):
    """`--alone` never skips it; no transcript, or one without « Je ratifie #7 » of this head, refuses before any merge."""
    transcript = _transcript(tmp_path / "t.jsonl", *said) if said else None
    done, calls = _run(tmp_path, args=args, files=["CLAUDE.md"], transcript=transcript, head_sha=HEAD)
    assert done.returncode == 1 and "exclusion de fusion" in done.stdout, done.stdout
    assert "pr merge 7 --merge" not in calls


def test_a_merge_exclusion_ratified_by_vincent_merges_judged_again_on_the_head_merged(tmp_path):
    """Codex, 2dccd609: judged once before the wait, a commit pushed meanwhile went unseen — judged again on the final
    head, which the merge names (`--match-head-commit`)."""
    done, calls = _run(tmp_path, files=["CLAUDE.md"], transcript=_transcript(tmp_path / "t.jsonl", "Je ratifie #7 à abcdef1"),
                       head_sha=HEAD)
    assert done.returncode == 0 and "pr merge 7 --merge" in calls, done.stdout
    listed = [i for i, c in enumerate(calls) if c.startswith("api --paginate") and "/pulls/7/files" in c]
    assert listed[0] < calls.index("pr checks 7") < listed[-1] < calls.index("pr merge 7 --merge")
    raw = (tmp_path / "log").read_text()
    assert f"pr merge 7 --merge --match-head-commit {HEAD}" in raw


