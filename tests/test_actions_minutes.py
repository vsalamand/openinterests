"""GITHUB ACTIONS SPENDING, MEASURED AND SAID (Vincent, 2026-11-21): each job billed as GitHub bills it, the month's
minutes, the last five days' pace and the projection said at each session's start."""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import actions_minutes as A  # noqa: E402


def test_a_job_is_billed_its_minutes_rounded_up_and_an_unfinished_one_nothing():
    assert A.billed({"started_at": "2026-11-21T10:00:00Z", "completed_at": "2026-11-21T10:00:03Z"}) == 1
    assert A.billed({"started_at": "2026-11-21T10:00:00Z", "completed_at": "2026-11-21T10:13:01Z"}) == 14
    assert A.billed({"started_at": "2026-11-21T10:00:00Z", "completed_at": None}) == 0


def test_the_month_its_pace_and_projection_and_the_warning_above_the_included():
    runs = {str(k): {"created_at": f"2026-11-{d:02d}T10:00:00Z", "jobs": [{"min": 100}]}
            for k, d in enumerate(range(1, 21))}
    s = A.summary(runs, today=dt.date(2026, 11, 21))
    assert s["mtd"] == 2000 and s["pace"] == 100 and s["projected"] == 2000 + 100 * 10
    assert "ABOVE" not in A.line(s)
    runs["x"] = {"created_at": "2026-11-20T11:00:00Z", "jobs": [{"min": 5000}]}
    s = A.summary(runs, today=dt.date(2026, 11, 21))
    assert s["projected"] > A.INCLUDED and "ABOVE the 3,000 included" in A.line(s)
    assert round(s["cost_mtd"], 2) == round((s["mtd"] - 3000) * 0.006, 2)


def test_a_pr_s_minutes_are_its_branch_s_runs():
    runs = {"1": {"head_branch": "a", "jobs": [{"min": 3}, {"min": 4}]}, "2": {"head_branch": "b", "jobs": [{"min": 9}]}}
    assert A.pr_minutes("a", runs) == 7
