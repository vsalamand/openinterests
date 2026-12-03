"""THE CI ON DEMAND, ONCE PER HEAD THAT COUNTS (CI budget, lot 2, CADRAGE-r3 §2.5; Vincent's GO, 2026-11-26): the first
cost left was the number of runs — 2.36 heads tested per PR, 25 % of the PRs' minutes on heads that were only updates
from main. Asking for the CI and allowing the merge are two things:
- ASKING: the state « ready » is the request — `tests.yml` keeps the one trigger `ready_for_review`. A draft pays
  nothing; a push on a ready PR runs nothing and leaves the required check `tests` ABSENT on its new head (the ruleset
  refuses the merge). No other event (a label set or removed) runs or skips a job: no « skipped » check exists that a
  required check would take for green. `scripts/ci_ask.sh <n>` asks for the head once — none when a run of that SHA
  exists, queued, running or finished;
- ALLOWING: `scripts/merge_when_green.sh` reads the PR's state itself (a draft, `stop`, `checkpoint`: refused —
  tests/test_merge_when_green.py) and asks on the final head it merges.
Read from the workflow and run on a stub GitHub, so that neither can drift."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / ".github" / "workflows" / "tests.yml"
ASK = ROOT / "scripts" / "ci_ask.sh"


def _wf():
    y = yaml.safe_load(WF.read_text())
    return y, y[True]                                   # PyYAML reads the key `on` as True


def test_a_push_alone_runs_no_suite_and_leaves_the_required_check_absent():
    _y, on = _wf()
    assert on["pull_request"]["types"] == ["ready_for_review"]
    assert set(on) == {"pull_request", "workflow_dispatch"}


def test_no_label_event_runs_or_skips_a_job():
    """Security review of acb2acdd: a skipped job satisfies a required check. No label event runs anything, and the
    required job `tests` has no condition and no step gating on a draft or a label: it runs whole when asked."""
    y, on = _wf()
    assert not {"labeled", "unlabeled", "synchronize", "converted_to_draft"} & set(on["pull_request"]["types"])
    tests = y["jobs"]["tests"]
    #: THE REQUIRED CHECK ALWAYS RUNS (lot 2 of discovery 79: it gathers the parts' verdicts): `always()`, never a
    #: condition that could leave it skipped — read green — on a label, a draft or a cancelled run
    assert tests["if"] == "${{ always() }}"
    for job in y["jobs"].values():
        for step in job["steps"]:
            cond = str(step.get("if", ""))
            assert "labels" not in cond and ".draft" not in cond, cond
    assert y["jobs"]["journeys"]["if"] == ("${{ always() && (needs.select.outputs.journeys != 'NONE' || "
                                           "needs.select.outputs.browser != 'NONE' || "
                                           "needs.select.outputs.render != 'NONE') }}")


STUB = r"""#!/usr/bin/env bash
echo "$*" >> "$LOG"
case "$*" in
  "pr view 7 --json headRefOid -q .headRefOid") cat "$HEAD" ;;
  "pr view 7 --json isDraft -q .isDraft") cat "$DRAFT" ;;
  run\ list*--commit*) [ -n "$UNREAD" ] && exit 1
                       if [ -n "$DISPATCH_ONLY" ] && [[ "$*" != *"--event pull_request"* ]]; then
                         echo '[{"databaseId": 99, "status": "completed", "event": "workflow_dispatch"}]'; exit 0
                       fi
                       h=$(cat "$HEAD"); if [ -f "$RUNS/$h" ]; then cat "$RUNS/$h"; else echo '[]'; fi ;;
  "pr ready 7 --undo") echo true > "$DRAFT" ;;
  "pr ready 7") echo false > "$DRAFT"; h=$(cat "$HEAD")
                [ -n "$DELAYED" ] || echo '[{"databaseId": 1, "status": "queued", "event": "pull_request"}]' > "$RUNS/$h" ;;
  *) exit 0 ;;
esac
"""


def _ask(tmp_path, head="a" * 40, draft="false", unread=False, delayed=False, dispatch_only=False):
    bin_ = tmp_path / "bin"
    bin_.mkdir(exist_ok=True)
    (bin_ / "gh").write_text(STUB)
    (bin_ / "gh").chmod(0o755)
    (tmp_path / "runs").mkdir(exist_ok=True)
    (tmp_path / "head").write_text(head + "\n")
    if not (tmp_path / "draft").exists():
        (tmp_path / "draft").write_text(draft + "\n")
    log = tmp_path / "log"
    env = dict(os.environ, PATH=f"{bin_}:{os.environ['PATH']}", LOG=str(log), HEAD=str(tmp_path / "head"),
               DRAFT=str(tmp_path / "draft"), RUNS=str(tmp_path / "runs"), UNREAD="1" if unread else "",
               DELAYED="1" if delayed else "", DISPATCH_ONLY="1" if dispatch_only else "",
               OI_CI_ASKED=str(tmp_path / "asked"))
    done = subprocess.run(["bash", str(ASK), "7"], env=env, capture_output=True, text=True, timeout=30)
    calls = log.read_text().splitlines() if log.exists() else []
    log.unlink(missing_ok=True)
    return done, calls


def test_a_request_is_bound_to_its_head_and_never_doubled(tmp_path):
    a, b = "a" * 40, "b" * 40
    #: a ready PR, no run on its head: made a draft then ready again — one run asked on that head
    done, calls = _ask(tmp_path, head=a)
    assert done.returncode == 0 and calls[-2:] == ["pr ready 7 --undo", "pr ready 7"], calls
    assert f"tests asked on {a[:8]}" in done.stdout
    #: the same SHA asked twice: one run
    done, calls = _ask(tmp_path, head=a)
    assert done.returncode == 0 and not [c for c in calls if c.startswith("pr ready")] and "already" in done.stdout
    #: A red, B pushed: a new request, one run on B
    (tmp_path / "runs" / a).write_text('[{"databaseId": 1, "status": "completed", "conclusion": "failure"}]')
    done, calls = _ask(tmp_path, head=b)
    assert calls[-1] == "pr ready 7" and json.loads((tmp_path / "runs" / b).read_text())[0]["status"] == "queued"
    #: a draft asked: made ready, no draft round trip needed
    draft = tmp_path / "d"
    draft.mkdir()
    done, calls = _ask(draft, head=a, draft="true")
    assert [c for c in calls if c.startswith("pr ready")] == ["pr ready 7"], calls
    #: the runs not read: nothing asked, never taken for « none »
    unread = tmp_path / "u"
    unread.mkdir()
    done, calls = _ask(unread, head=a, unread=True)
    assert done.returncode == 1 and not [c for c in calls if c.startswith("pr ready")]


def test_the_merge_script_asks_on_the_final_head():
    merge = (ROOT / "scripts" / "merge_when_green.sh").read_text()
    assert 'ci_ask.sh" "$PR"' in merge
    assert merge.index('ci_ask.sh" "$PR"') < merge.index('until [ "$(newest | cut -d\' \' -f1)" = completed ]')


def test_diagnostic_dispatch_cannot_deduplicate_the_pr_request(tmp_path):
    done, calls = _ask(tmp_path, dispatch_only=True)
    assert done.returncode == 0 and calls[-2:] == ["pr ready 7 --undo", "pr ready 7"], calls


def test_a_request_is_reserved_until_its_run_is_seen(tmp_path):
    """Codex adversarial review of 255a8a47 (medium): between reading « no run » and the run becoming visible, a second
    request (another caller, or the same one again) asked twice. A reservation per SHA, created atomically before the
    request, holds while its run is not yet seen."""
    a = "a" * 40
    done, calls = _ask(tmp_path, head=a, delayed=True)
    assert done.returncode == 0 and calls[-1] == "pr ready 7"
    done, calls = _ask(tmp_path, head=a, delayed=True)
    assert done.returncode == 0 and not [c for c in calls if c.startswith("pr ready")], calls
    assert "already asked" in done.stdout
