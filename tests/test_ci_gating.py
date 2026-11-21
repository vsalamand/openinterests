"""ONE SUITE PER HEAD THAT WILL MERGE (GitHub Actions spending, Vincent 2026-11-21: « moins de validations complètes
répétées sur les changements liés […] Conserve les vérifications de sûreté avant fusion »): a draft PR, or one carrying
`stop` while it waits for Vincent, pays no suite; `stop` removed or the PR ready, the whole suite and the journeys run
on its head, as before — and `merge_when_green.sh` never merges a skipped `tests` (test_merge_when_green.py). Read from
the workflow itself, so that the gate cannot drift."""
from __future__ import annotations

from pathlib import Path

import yaml

WF = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "tests.yml"
GATE = ("github.event_name != 'pull_request' || (!github.event.pull_request.draft && "
        "!contains(github.event.pull_request.labels.*.name, 'stop') && "
        "(github.event.action != 'unlabeled' || github.event.label.name == 'stop'))")


def _wf():
    y = yaml.safe_load(WF.read_text())
    return y, y[True]                                   # PyYAML reads the key `on` as True


def test_a_pr_runs_when_opened_pushed_made_ready_or_freed_of_stop():
    _y, on = _wf()
    assert on["pull_request"]["types"] == ["opened", "synchronize", "reopened", "ready_for_review", "unlabeled"]
    assert "workflow_dispatch" in on


def test_both_suites_skip_a_draft_and_a_stop_pr_and_nothing_else():
    y, _on = _wf()
    for job in ("tests", "journeys"):
        assert " ".join(y["jobs"][job]["if"].split()) == GATE, job


def test_a_label_other_than_stop_never_cancels_a_suite_under_way():
    y, _on = _wf()
    group = y["concurrency"]["group"]
    assert "github.event.action == 'unlabeled' && github.event.label.name != 'stop'" in group and "run_id" in group
    assert y["concurrency"]["cancel-in-progress"] is True
