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


def test_head_minutes_keep_all_attempts_on_that_head_of_the_tests_workflow():
    runs = {
        "1": {"head_branch": "a", "head_sha": "x", "name": "tests", "jobs": [{"min": 3}, {"min": 4}]},
        "2": {"head_branch": "a", "head_sha": "y", "name": "tests", "jobs": [{"min": 9}]},
        "3": {"head_branch": "a", "head_sha": "x", "name": "qa", "jobs": [{"min": 2}]},
    }
    assert A.pr_minutes("a", runs, head="x") == 7
    assert A.pr_minutes("a", runs) == 18


def test_a_rerun_is_read_again_and_an_unread_run_holds_the_cursor(tmp_path, monkeypatch):
    """Codex on d8784c95: a re-run keeps its id and adds jobs — read again when its attempt is newer; a run not read
    is kept as such, and the next call starts from it, never past it."""
    cache = tmp_path / "jobs.json"
    calls = []
    listing = [{"id": 1, "name": "tests", "event": "pull_request", "head_branch": "a", "head_sha": "x",
                "created_at": "2026-11-10T10:00:00Z", "status": "completed", "run_attempt": 1},
               {"id": 2, "name": "tests", "event": "pull_request", "head_branch": "a", "head_sha": "y",
                "created_at": "2026-11-12T10:00:00Z", "status": "completed", "run_attempt": 1}]
    job = {"name": "tests", "conclusion": "success", "started_at": "2026-11-10T10:00:00Z", "completed_at": "2026-11-10T10:05:00Z"}
    fail = {2}

    def gh(path, q, timeout=30):
        calls.append(path)
        if "/jobs" in path:
            rid = int(path.split("/runs/")[1].split("/")[0])
            if rid in fail:
                raise RuntimeError("not read")
            return [job] * (2 if listing[0]["run_attempt"] == 2 and rid == 1 else 1)
        return listing
    monkeypatch.setattr(A, "_gh", gh)
    runs, complete = A.collect(cache, budget_s=30, short=True)
    assert not complete and runs["1"]["done"] and not runs["2"]["done"]
    calls.clear()
    fail.clear()
    listing[0]["run_attempt"] = 2                                  # run 1 re-run: one more job
    runs, complete = A.collect(cache, budget_s=30, short=True)
    assert complete and "created=>=2026-11-12" in calls[0]        # from the run not read, never past it
    assert sum(j["min"] for j in runs["1"]["jobs"]) == 10 and runs["2"]["done"]


# -- CADRAGE-r3 §2.4: re-runs read again, the right month, an incomplete reading said so ----------------------------------

def _github(listing: list, jobs: dict, calls: list, fail=()):
    """GitHub as `gh api --paginate` answers: the runs list HONOURS its date filter (`created=>=<day>`, Codex's objection to
    the former double), each run's jobs by attempt (`filter=all`)."""
    import re

    def gh(path, q, timeout=30):
        calls.append(path)
        if "/jobs" in path:
            rid = int(path.split("/runs/")[1].split("/")[0])
            if rid in fail:
                raise RuntimeError("HTTP 502")
            return jobs[rid]
        day = re.search(r"created=>=(\d{4}-\d{2}-\d{2})", path).group(1)
        return [r for r in listing if r["created_at"][:10] >= day]
    return gh


def _listed(rid, created, attempt=1, updated=None):
    return {"id": rid, "name": "tests", "event": "pull_request", "head_branch": "a", "head_sha": "x",
            "created_at": created, "status": "completed", "run_attempt": attempt, "updated_at": updated or created}


def _job(start, minutes):
    import datetime as d
    s = d.datetime.fromisoformat(start.replace("Z", "+00:00"))
    return {"name": "tests", "conclusion": "success", "started_at": start,
            "completed_at": (s + d.timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")}


def test_an_old_run_re_run_is_read_again(tmp_path, monkeypatch):
    """A run of 20 days ago re-run today keeps its id: the full reading lists the runs of the last 35 days (a run can be
    re-run for 30) and reads again any whose attempt or update changed — never from a cursor past it."""
    cache, calls = tmp_path / "jobs.json", []
    listing = [_listed(1, "2026-11-06T10:00:00Z"), _listed(2, "2026-11-25T10:00:00Z")]
    jobs = {1: [_job("2026-11-06T10:00:00Z", 5)], 2: [_job("2026-11-25T10:00:00Z", 3)]}
    monkeypatch.setattr(A, "_gh", _github(listing, jobs, calls))
    today = dt.date(2026, 11, 26)
    runs, complete = A.collect(cache, budget_s=30, today=today)
    assert complete and sum(j["min"] for j in runs["1"]["jobs"]) == 5
    listing[0].update(run_attempt=2, updated_at="2026-11-26T09:00:00Z")
    jobs[1] = jobs[1] + [_job("2026-11-26T09:00:00Z", 7)]
    calls.clear()
    runs, complete = A.collect(cache, budget_s=30, today=today)
    assert complete and "created=>=2026-10-01" in calls[0]          # 31 days before November
    assert sum(j["min"] for j in runs["1"]["jobs"]) == 12
    assert not [c for c in calls if "/runs/2/jobs" in c]                         # unchanged: not read again


def test_a_re_run_is_billed_to_the_month_it_ran(tmp_path, monkeypatch):
    """A run created on 31 October, re-run on 2 November: its new attempt's minutes are November's (each job by its
    `started_at`, attempt by attempt), its first attempt's October's."""
    cache, calls = tmp_path / "jobs.json", []
    listing = [_listed(1, "2026-10-31T23:00:00Z", attempt=2, updated="2026-11-02T08:30:00Z")]
    jobs = {1: [_job("2026-10-31T23:00:00Z", 10), _job("2026-11-02T08:00:00Z", 20)]}
    monkeypatch.setattr(A, "_gh", _github(listing, jobs, calls))
    runs, complete = A.collect(cache, budget_s=30, today=dt.date(2026, 11, 3))
    assert complete
    assert A.summary(runs, today=dt.date(2026, 11, 3))["mtd"] == 20
    assert A.summary(runs, today=dt.date(2026, 10, 31))["mtd"] == 10


def test_an_incomplete_reading_is_indeterminate(tmp_path, monkeypatch, capsys):
    """A run whose jobs were not read: neither « within » nor « over » — INDETERMINATE, and `budget` exits 2."""
    cache, calls = tmp_path / "jobs.json", []
    listing = [_listed(1, "2026-11-25T10:00:00Z"), _listed(2, "2026-11-25T11:00:00Z")]
    jobs = {1: [_job("2026-11-25T10:00:00Z", 5)], 2: [_job("2026-11-25T11:00:00Z", 5)]}
    monkeypatch.setattr(A, "_gh", _github(listing, jobs, calls, fail={2}))
    monkeypatch.setattr(A, "CACHE", cache)
    assert A.main(["budget"]) == 2
    said = capsys.readouterr().out
    assert "INDETERMINATE" in said and "within" not in said and "OVER BUDGET" not in said


def test_the_short_reading_says_it_is_approximate(tmp_path, monkeypatch, capsys):
    cache, calls = tmp_path / "jobs.json", []
    listing = [_listed(1, "2026-11-25T10:00:00Z")]
    monkeypatch.setattr(A, "_gh", _github(listing, {1: [_job("2026-11-25T10:00:00Z", 5)]}, calls))
    monkeypatch.setattr(A, "CACHE", cache)
    assert A.main(["said"]) == 0 and "≈" in capsys.readouterr().out


def test_the_bill_without_its_scope_is_said_never_a_failure(monkeypatch, capsys):
    """The token of this Mac lacks the `user` scope (« This API operation needs the "user" scope »): said, exit 0."""
    import subprocess as sp

    def run(cmd, **k):
        return sp.CompletedProcess(cmd, 1, stdout="", stderr='gh: This API operation needs the "user" scope. (HTTP 403)')
    monkeypatch.setattr(A.subprocess, "run", run)
    monkeypatch.setattr(A, "collect", lambda **k: ({}, True))
    assert A.main(["bill"]) == 0
    said = capsys.readouterr().out
    assert "user" in said and "scope" in said and "not read" in said


def test_the_bill_compared_says_the_counter_unreliable_beyond_five_percent(monkeypatch, capsys):
    import json
    import subprocess as sp
    items = {"usageItems": [{"date": "2026-11-02T00:00:00Z", "product": "actions", "sku": "Actions Linux",
                             "quantity": 1000, "unitType": "minutes", "repositoryName": "vsalamand/openinterests"},
                            {"date": "2026-11-02T00:00:00Z", "product": "actions", "sku": "Actions storage",
                             "quantity": 3, "unitType": "GigabyteHours", "repositoryName": "vsalamand/openinterests"}]}
    monkeypatch.setattr(A.subprocess, "run", lambda cmd, **k: sp.CompletedProcess(cmd, 0, stdout=json.dumps(items), stderr=""))
    runs = {"1": {"created_at": "2026-11-02T10:00:00Z", "jobs": [{"min": 990, "started_at": "2026-11-02T10:00:00Z"}]}}
    monkeypatch.setattr(A, "collect", lambda **k: (runs, True))
    monkeypatch.setattr(A, "_today", lambda: dt.date(2026, 11, 26))
    assert A.main(["bill"]) == 0 and "1,000 billed" in capsys.readouterr().out
    runs["1"]["jobs"][0]["min"] = 800
    assert A.main(["bill"]) == 1 and "NOT RELIABLE" in capsys.readouterr().out


def test_the_reading_covers_every_re_run_billed_to_the_month_measured(tmp_path, monkeypatch):
    """Codex code review of 09f88092 (P2): on 26 December, a run created on 5 November and re-run on 1 December (within
    its 30 days) fell outside a 35-day window — its December minutes unread, the reading said complete. The listing goes
    back at least 31 days before the month measured begins."""
    cache, calls = tmp_path / "jobs.json", []
    listing = [_listed(1, "2026-11-05T10:00:00Z", attempt=2, updated="2026-12-01T09:30:00Z")]
    jobs = {1: [_job("2026-11-05T10:00:00Z", 4), _job("2026-12-01T09:00:00Z", 9)]}
    monkeypatch.setattr(A, "_gh", _github(listing, jobs, calls))
    runs, complete = A.collect(cache, budget_s=30, today=dt.date(2026, 12, 26))
    assert complete and "created=>=2026-10-31" in calls[0]
    assert A.summary(runs, today=dt.date(2026, 12, 26))["mtd"] == 9
