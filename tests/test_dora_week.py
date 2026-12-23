"""DORA (skill `dora`): merge and service apart — the VPS repository's reflog dates each deployment and each roll
back; a figure not read is « unknown », never zero."""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import dora_week as dw  # noqa: E402

REFLOG = """HEAD@{2026-11-13T08:10:17+00:00} d609b8932beabdc97c74597c156e8ad5ebec59fa merge d609b8932beabdc97c74597c156e8ad5ebec59fa: Fast-forward
HEAD@{2026-11-12T21:09:57+00:00} 97366b4475324c251763cc4ba34db8244ff66026 merge 97366b4475324c251763cc4ba34db8244ff66026: Fast-forward
HEAD@{2026-11-12T20:00:00+00:00} 53664c5a4582e2ea12bf3c628bed5b4731dcb696 reset: moving to 53664c5a
HEAD@{2026-11-12T19:00:00+00:00} 0c6c776fe9633a950bb5c243a4e66694df647c4e checkout: moving from main to x"""


def test_the_reflog_gives_deployments_and_roll_backs_dated():
    got = dw.parse_reflog(REFLOG)
    assert [(t.isoformat(), k) for t, _s, k in got] == [("2026-11-12T20:00:00+00:00", "rollback"),
                                                       ("2026-11-12T21:09:57+00:00", "deploy"),
                                                       ("2026-11-13T08:10:17+00:00", "deploy")]


def test_a_merge_is_served_by_the_first_deployment_that_contains_it():
    deploys = dw.parse_reflog(REFLOG)
    merged = datetime(2026, 11, 12, 21, 0, tzinfo=timezone.utc)
    contains = lambda a, b: b.startswith("d609") and a == "m"                         # noqa: E731
    assert dw.served_at("m", merged, deploys, contains) == datetime(2026, 11, 13, 8, 10, 17, tzinfo=timezone.utc)
    assert dw.served_at("n", merged, deploys, contains) is None                      # merged, not yet served


def test_an_unread_vps_is_unknown_never_zero():
    assert dw.deployments(None) is None


def test_recovery_runs_from_the_failed_deployment_to_its_roll_back():
    """Codex's review of 87a10454 (P2): measured from the roll back to the next release, it said hours for five minutes."""
    log = """HEAD@{2026-11-12T12:00:00+00:00} 1111111111111111111111111111111111111111 merge 1111: Fast-forward
HEAD@{2026-11-12T10:05:00+00:00} 2222222222222222222222222222222222222222 reset: moving to 2222
HEAD@{2026-11-12T10:00:00+00:00} 3333333333333333333333333333333333333333 merge 3333: Fast-forward"""
    assert dw.recoveries(dw.parse_reflog(log)) == [5 * 60]
    assert dw.recoveries(dw.parse_reflog("HEAD@{2026-11-12T10:05:00+00:00} 2222222222222222222222222222222222222222 "
                                         "reset: moving to 2222")) == [None]


def test_a_repository_updated_is_never_called_served(monkeypatch):
    """Vincent's objection to #1299 (IMPORTANT): the fast-forward comes before the restarts and the checks — a repository
    advanced whose restart failed was counted as served. No kept proof of a successful deployment exists: the reflog is
    said as what it is, « VPS repository updated », and service stays unknown."""
    from datetime import timedelta
    advanced = dw.parse_reflog("HEAD@{2026-11-12T10:00:00+00:00} 3333333333333333333333333333333333333333 "
                               "merge 3333: Fast-forward")                      # its restart failed: nothing says so
    monkeypatch.setattr(dw, "gh", lambda *a: [] if a[:2] in (("pr", "list"), ("run", "list")) else {"commits": []})
    lines = dw.week(datetime(2026, 11, 13, tzinfo=timezone.utc), 7, advanced)
    text = " ".join(lines)
    import re
    assert re.search(r"service on Testnet:? (median|\d)", text) is None and "served" not in text
    assert "to service on Testnet: unknown" in text and "1 updates of the VPS repository" in text
    #: the limits of the title- and proof-based figures said with them
    assert "by PR titles" in text and "Deployment Rework Rate: unknown (no full proof" in text


def test_rework_is_the_mainnet_candidates_whose_full_proof_was_red(monkeypatch):
    """Framing 91, lot 3: the Rework Rate counted a second `tests.yml` run per PR; no workflow tests a PR since
    2026-12-06, so it said 0 % while 12 of the 32 full proofs of those days were red, each a new commit and a new proof.
    What runs now is counted: the full proofs `scripts/deliver.py` dispatched on a candidate in the week (named after
    its commit), red or cancelled against all; the weekly one on main and `tests.yml` are not read."""
    def proof(at, conclusion, title="browser-nightly " + "ab" * 20, event="workflow_dispatch"):
        return {"createdAt": at, "conclusion": conclusion, "status": "completed", "displayTitle": title, "event": event}
    runs = [proof("2026-12-09T12:00:00Z", "failure"), proof("2026-12-09T13:00:00Z", "success"),
            proof("2026-12-10T08:00:00Z", "cancelled"), proof("2026-12-10T09:00:00Z", "success"),
            proof("2026-12-08T03:00:00Z", "failure", event="schedule"),
            proof("2026-12-07T19:30:00Z", "startup_failure", title="browser-nightly"),
            proof("2026-12-01T10:00:00Z", "failure")]                       # before the week

    def gh(*a):
        if a[:2] == ("run", "list"):
            assert "browser-nightly.yml" in a and "tests.yml" not in a
            return runs
        return [] if a[:2] == ("pr", "list") else {"commits": []}
    monkeypatch.setattr(dw, "gh", gh)
    (line,) = [x for x in dw.week(datetime(2026, 12, 11, tzinfo=timezone.utc), 7, None) if "Rework" in x]
    assert line.startswith("Deployment Rework Rate: 50% (2 of 4 full proofs of a Mainnet candidate red")


def test_a_week_of_more_than_a_hundred_merges_is_counted_whole(monkeypatch):
    """The week of 2026-12-16 to 22: `gh pr list --limit 100` said 100 merges for 118. Each PR keeps its own commits."""
    def gh(*a):
        if a[:2] == ("run", "list"):
            return []
        if a[:2] == ("pr", "list"):
            return [{"number": n, "title": "x", "mergedAt": f"2026-12-20T12:{n % 60:02d}:00Z", "mergeCommit": None}
                    for n in range(118)][:int(a[a.index("--limit") + 1])]
        return {"commits": [{"committedDate": f"2026-12-20T11:{int(a[2]) % 60:02d}:00Z"}]}   # an hour before its own
    monkeypatch.setattr(dw, "gh", gh)
    lead, merges = dw.week(datetime(2026, 12, 23, tzinfo=timezone.utc), 7, None)[:2]
    assert "median 1.0 h, p90 1.0 h" in lead and "over 118 PRs" in lead and "118 merges on main" in merges


def test_mainnets_roll_backs_are_read_from_its_deliveries(tmp_path):
    """The week of 2026-12-16 to 22 read « no deployment rolled back » from Testnet's reflog: five were, on Mainnet."""
    import json
    since, until = (datetime(2026, 12, d, tzinfo=timezone.utc) for d in (16, 23))
    assert "unknown" in dw.mainnet(since, until, tmp_path)
    for n, (put, back) in enumerate([("2026-12-17T15:49:35Z", "2026-12-17T19:28:27Z"),
                                     ("2026-12-17T18:28:27Z", "2026-12-17T19:28:28Z"),
                                     ("2026-12-21T21:51:22Z", "2026-12-21T22:21:22Z"), ("2026-12-22T10:00:00Z", None),
                                     ("2026-12-10T10:00:00Z", "2026-12-10T11:00:00Z")]):
        (tmp_path / f"{n}.json").write_text(json.dumps({"installed": put, "rolled_back": back}))
    assert dw.mainnet(since, until, tmp_path) == ("Mainnet 2 roll backs, 3 releases taken back of 4 installed: "
                                                  "1.0 h, 30 min")
