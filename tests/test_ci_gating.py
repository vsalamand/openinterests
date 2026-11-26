"""ONE SUITE PER HEAD THAT WILL MERGE (GitHub Actions spending, Vincent 2026-11-21: « moins de validations complètes
répétées sur les changements liés […] Conserve les vérifications de sûreté avant fusion »): a draft PR, or one carrying
`stop` while it waits for Vincent, pays no suite — its check fails in seconds; `stop` removed or the PR ready, the whole suite and the journeys run
on its head, as before. Read from
the workflow itself, so that the gate cannot drift."""
from __future__ import annotations

from pathlib import Path

import yaml

WF = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "tests.yml"
GATE = ("github.event_name == 'pull_request' && (github.event.pull_request.draft || "
        "contains(github.event.pull_request.labels.*.name, 'stop'))")


def _wf():
    y = yaml.safe_load(WF.read_text())
    return y, y[True]                                   # PyYAML reads the key `on` as True


def test_a_pr_runs_when_opened_pushed_made_ready_or_freed_of_stop_and_fails_when_stopped_again():
    """Codex on bbdedf6a: `stop` set or the PR made a draft again turns its check red and stops a suite under way."""
    _y, on = _wf()
    assert on["pull_request"]["types"] == ["opened", "synchronize", "reopened", "ready_for_review", "converted_to_draft",
                                           "labeled", "unlabeled"]
    assert "workflow_dispatch" in on


def test_both_suites_fail_at_once_on_a_draft_or_a_stop_pr_never_skip():
    """Security review of acb2acdd: a skipped job satisfies a required check — the gate is a first step that FAILS, so
    the check is red, never taken for green; the jobs themselves always run."""
    y, _on = _wf()
    for job in ("tests", "journeys"):
        j = y["jobs"][job]
        #: `tests`, the required check, is never skipped; `journeys` is skipped only on the budget's written condition
        #: (nothing concerned, or economy on a PR outside orders, accounts, execution) — after `tests`, green
        #: (budget, 2026-11-26: tests/test_ci_budget.py)
        if job == "tests":
            assert "if" not in j, job
        else:
            assert j["needs"] == "tests" and j["if"].startswith(
                "(needs.tests.outputs.journeys != 'NONE' || needs.tests.outputs.browser != 'NONE')"), job
        first = j["steps"][0]
        assert " ".join(first["if"].split()) == GATE and "exit 1" in first["run"], job
