"""A BRANCH BEHIND MAIN IS NEVER JUDGED (Vincent, 2026-11-18: « tjs la même erreur avec les merges ratés sur des branches
pas à jour […] Il suffit de vérifier avant de lancer le merge »). `scripts/merge_when_green.sh` decides from git's own
comparison (`behind_by`), not from `mergeStateStatus`, which GitHub reports UNKNOWN for a while after another merge.
A stub `gh` plays GitHub: it records each call."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "merge_when_green.sh"

STUB = r"""#!/usr/bin/env bash
echo "$*" >> "$LOG"
case "$*" in
  "pr view 7 --json state -q .state") echo OPEN ;;
  "pr view 7 --json headRefName -q .headRefName") echo feature ;;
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


def _run(tmp_path, refuse=False, unsaid=False, tests="pass"):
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
               CREATED="2026-11-19T14:00:00Z", MERGED="2026-11-19T14:10:00Z")
    done = subprocess.run(["bash", str(SCRIPT), "7", "3"], env=env, capture_output=True, text=True, timeout=60)
    return done, log.read_text().splitlines()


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
    return done, log.read_text().splitlines() if log.exists() else [], lock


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
