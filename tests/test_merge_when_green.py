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
  run\ list*) echo "$(cat "$HEAD")" ;;
  "pr checks 7") printf 'tests\tpass\njourneys\tpass\n' ;;
  "pr merge 7 --merge") exit 0 ;;
  *) exit 0 ;;
esac
"""


def _run(tmp_path, refuse=False):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "gh").write_text(STUB)
    (bin_ / "gh").chmod(0o755)
    (bin_ / "sleep").write_text("#!/bin/sh\nexit 0\n")
    (bin_ / "sleep").chmod(0o755)
    head, log = tmp_path / "head", tmp_path / "log"
    head.write_text("aaaa\n")
    env = dict(os.environ, PATH=f"{bin_}:{os.environ['PATH']}", HEAD=str(head), LOG=str(log),
               REFUSE="1" if refuse else "")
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
