"""THE ORDINARY SUITE RUNS ON EVERY PULL REQUEST, WHATEVER ITS BASE (Vincent, 2026-10-15).

A stacked PR — one whose base is another feature branch — used to get no CI at all: the trigger
named `main` only, so a whole stack could be built on code no test had judged."""
from __future__ import annotations

from pathlib import Path

import yaml

WORKFLOW = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "tests.yml"


def _triggers() -> dict:
    doc = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    # YAML 1.1 reads the bare key `on` as the boolean True
    return doc.get("on", doc.get(True))


def test_every_pull_request_triggers_the_suite_whatever_its_base():
    pr = _triggers()["pull_request"]
    assert not (pr or {}).get("branches"), "the suite must run on PRs into any branch, not main only"
    assert not (pr or {}).get("branches-ignore"), "no base branch may be excluded"


def test_a_bare_push_still_triggers_nothing_and_the_manual_run_stays():
    on = _triggers()
    assert "push" not in on, "pushing secures, it does not test (docs/LIVRAISON.md)"
    assert "workflow_dispatch" in on


def test_the_lane_is_decided_against_the_pull_requests_own_base():
    # a stacked PR is diffed against the branch it targets, not against main
    assert "BASE=\"${{ github.event.pull_request.base.sha }}\"" in WORKFLOW.read_text(encoding="utf-8")

# stacked-PR CI proof (throwaway branch, closed unmerged)
