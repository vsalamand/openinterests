"""THE DAY'S DIGEST (`scripts/daily_digest.py`; Vincent's « Ok » of 2026-11-27 on reviews/73, item 6): what merged
without asking, its Result line, its billed minutes — read at each session's start, never a scheduler."""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import daily_digest as D  # noqa: E402

DAY = dt.date(2026, 11, 26)
PRS = [{"number": 1547, "headRefName": "integration/ci-budget", "mergedAt": "2026-11-26T21:04:00Z",
        "body": "**Result.** The CI runs once per head that counts.\n\n**Risk.** No capital."},
       {"number": 1548, "headRefName": "fix/x", "mergedAt": "2026-11-26T22:00:00Z", "body": "no labels here"},
       {"number": 1549, "headRefName": "fix/y", "mergedAt": "2026-11-27T08:00:00Z", "body": "**Result.** Today's."}]
RUNS = {"1": {"head_branch": "integration/ci-budget", "jobs": [{"min": 7}, {"min": 5}]},
        "2": {"head_branch": "fix/y", "jobs": [{"min": 2}]}}


class Got:
    def __init__(self, out="", code=0):
        self.stdout, self.stderr, self.returncode = out, "boom", code


def test_each_merge_of_the_day_says_why_and_what_it_billed():
    out = D.digest(PRS, RUNS, [DAY])
    assert "Merged on 2026-11-26 (UTC): 2" in out
    assert "#1547 — The CI runs once per head that counts. — 12 min billed" in out
    assert "#1548 — (no Result line) — minutes not counted yet" in out
    assert "Actions: 12 min billed by these PRs, 1 not counted yet" in out and "#1549" not in out


def test_a_day_without_merges_says_nothing_merged():
    assert D.digest([], {}, [DAY]) == "Merged on 2026-11-26 (UTC): nothing"


def test_a_long_result_is_cut_and_marked():
    assert D.result("**Result.** " + "x" * 400).endswith("…") and len(D.result("**Result.** " + "x" * 400)) == D.WIDTH


def test_the_session_hears_yesterday_and_today(monkeypatch):
    calls = []

    def run(cmd, **kw):
        calls.append(cmd)
        return Got(json.dumps(PRS))
    monkeypatch.setattr(D.actions_minutes, "_load", lambda _c: {"runs": RUNS})
    out = D.said(dt.date(2026, 11, 27), run)
    assert "Merged on 2026-11-26" in out and "Merged on 2026-11-27 (UTC): 1" in out and "#1549 — Today's." in out
    assert "merged:>=2026-11-26" in calls[0]


def test_a_red_weekly_full_proof_is_said_at_the_session_s_start(monkeypatch):
    """Framing 89-livraison-continue (Vincent, 2026-12-08): the weekly net on main blocks nothing; a red is said in the
    day's summary; a green or a running one says nothing."""
    monkeypatch.setattr(D.actions_minutes, "_load", lambda _c: {"runs": RUNS})

    def answering(weekly):
        def run(cmd, **kw):
            return Got(json.dumps(weekly if "schedule" in cmd else PRS))
        return run
    red = [{"databaseId": 501, "status": "completed", "conclusion": "failure", "headSha": "ab" * 20,
            "createdAt": "2026-12-07T03:00:00Z"}]
    out = D.said(dt.date(2026, 11, 27), answering(red))
    assert "Weekly full proof RED" in out and "run 501 on abababab" in out and "gh run view 501 --log-failed" in out
    for calm in ([dict(red[0], conclusion="success")], [dict(red[0], status="in_progress", conclusion="")], []):
        assert "Weekly full proof" not in D.said(dt.date(2026, 11, 27), answering(calm))


def test_github_unread_is_said_never_an_empty_day(monkeypatch, capsys):
    monkeypatch.setattr(D.subprocess, "run", lambda *a, **k: Got("", 1))
    assert D.main(["--day", "2026-11-26"]) == 2 and "could not be read" in capsys.readouterr().out
