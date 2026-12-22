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
MERGE = "cd" * 20
PRS = [{"number": 1547, "headRefName": "integration/ci-budget", "mergedAt": "2026-11-26T21:04:00Z",
        "body": "**Result.** The CI runs once per head that counts.\n\n**Risk.** No capital."},
       {"number": 1548, "headRefName": "fix/x", "mergedAt": "2026-11-26T22:00:00Z", "body": "no labels here",
        "mergeCommit": {"oid": MERGE}},
       {"number": 1550, "headRefName": "docs/z", "mergedAt": "2026-11-26T23:00:00Z", "body": "**Result.** A note."},
       {"number": 1549, "headRefName": "fix/y", "mergedAt": "2026-11-27T08:00:00Z", "body": "**Result.** Today's."}]


def _run(name, branch, at, *minutes, event="workflow_dispatch", done=True):
    return {"name": name, "head_branch": branch, "created_at": at, "event": event, "done": done,
            "jobs": [{"min": m, "started_at": at} for m in minutes]}


RUNS = {"1": _run("tests", "integration/ci-budget", "2026-11-26T10:00:00Z", 7, 5),
        "2": _run("tests", "fix/y", "2026-11-27T07:00:00Z", 2),
        #: THE FULL PROOF deliver.py DISPATCHES ON A MERGE COMMIT: on main, named after the commit it proves
        "3": _run(f"browser-nightly {MERGE}", "main", "2026-11-26T22:05:00Z", 40, 31),
        "4": _run("backup", "main", "2026-11-26T04:00:00Z", 3)}


class Got:
    def __init__(self, out="", code=0):
        self.stdout, self.stderr, self.returncode = out, "boom", code


def test_each_merge_of_the_day_says_why_and_what_it_billed():
    """Framing 91, lot 3: no workflow runs on a PR any more, so « minutes not counted yet » followed every PR while each
    delivery's full proof billed some 70 minutes on main. A PR says its branch's runs and the full proof of its merge
    commit; the day says every minute it billed, by workflow, from the counter's cache."""
    out = D.digest(PRS, RUNS, [DAY])
    assert "Merged on 2026-11-26 (UTC): 3" in out and "#1549" not in out
    assert "#1547 — The CI runs once per head that counts. — 12 min billed" in out
    assert "#1548 — (no Result line) — 71 min billed (its full proof)" in out
    assert "#1550 — A note.\n" in out + "\n" and "not counted" not in out
    assert ("  Actions on 2026-11-26: 86 min billed — browser-nightly 1 run 71 min, tests 1 run 12 min, "
            "backup 1 run 3 min") in out


def test_a_day_without_merges_says_nothing_merged():
    assert D.digest([], {}, [DAY]) == "Merged on 2026-11-26 (UTC): nothing\n  Actions on 2026-11-26: nothing billed"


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


def test_the_tests_in_quarantine_are_said_until_fixed(monkeypatch, tmp_path):
    """The lighter circuit (Vincent, 2026-12-15): a flaky test leaves every run, and the digest names it each session."""
    held = tmp_path / "quarantine.txt"
    held.write_text("# why\n2026-12-15 tests/test_a.py::test_b[stop-400]\n\n2026-11-01 tests/test_c.py::test_d\n")
    assert D.quarantine(held, dt.date(2026, 12, 20)) == (
        "Tests in quarantine, out of every run until fixed (1, tests/quarantine.txt): tests/test_a.py::test_b[stop-400]\n"
        "Quarantine over (14 days, or no date), played again: fix them or remove their line (1): tests/test_c.py::test_d")
    from tests import conftest
    assert conftest.quarantine_lines(held, dt.date(2026, 12, 20)) == (["tests/test_a.py::test_b[stop-400]"],
                                                                      ["tests/test_c.py::test_d"])
    held.write_text("# none\n")
    assert D.quarantine(held) == "" and D.quarantine(tmp_path / "absent") == ""
    monkeypatch.setattr(D.actions_minutes, "_load", lambda _c: {"runs": RUNS})
    monkeypatch.setattr(D, "daily", lambda run: "")
    out = D.said(dt.date(2026, 11, 27), lambda cmd, **kw: Got(json.dumps(PRS)))
    #: THE REAL FILE'S LINE NAMED (the drag test left it on 2026-12-20, the load budget's stays)
    assert "test_asset_page_load_budget.py" in out.splitlines()[-1]


def test_a_pending_delivery_and_a_failed_rollback_are_said_first(monkeypatch, tmp_path):
    """Review 1 of the circuit (2026-12-15): a fast-lane release left unproven, or red and not rolled back, is said at
    each session start, before the digest."""
    import json as j
    f = tmp_path / "PENDING.json"
    assert D.pending(f) == ""
    f.write_text(j.dumps({"sha": "a" * 40, "previous": "b" * 40, "lane": "fast", "state": "proving",
                          "since": "2026-12-15T10:00:00Z"}))
    assert D.pending(f).startswith("A delivery is pending: aaaaaaaa (fast lane, proving") and "--resume" in D.pending(f)
    f.write_text(j.dumps({"sha": "a" * 40, "previous": "b" * 40, "state": "rollback_failed", "why": "ssh down"}))
    assert D.pending(f).startswith("ROLLBACK FAILED: aaaaaaaa is still served") and "bbbbbbbb" in D.pending(f)
    f.write_text("{")
    assert "pending" in D.pending(f)
    monkeypatch.setattr(D, "PENDING", f)
    monkeypatch.setattr(D.actions_minutes, "_load", lambda _c: {"runs": RUNS})
    monkeypatch.setattr(D, "daily", lambda run: "")
    out = D.said(dt.date(2026, 11, 27), lambda cmd, **kw: Got(json.dumps(PRS)))
    assert out.splitlines()[0].startswith("A delivery is pending")


def test_a_red_weekly_full_proof_is_said_at_the_session_s_start(monkeypatch):
    """Framing 89-livraison-continue (Vincent, 2026-12-08): the weekly net on main blocks nothing; a red is said in the
    day's summary; a green or a running one says nothing."""
    monkeypatch.setattr(D.actions_minutes, "_load", lambda _c: {"runs": RUNS})

    def answering(weekly):
        def run(cmd, **kw):
            return Got(json.dumps(weekly if "browser-nightly.yml" in cmd else PRS))
        return run
    red = [{"databaseId": 501, "status": "completed", "conclusion": "failure", "headSha": "ab" * 20,
            "createdAt": "2026-12-07T03:00:00Z", "event": "schedule"}]
    out = D.said(dt.date(2026, 11, 27), answering(red))
    assert "Daily full proof RED" in out and "run 501 on abababab" in out and "gh run view 501 --log-failed" in out
    for calm in ([dict(red[0], conclusion="success")], [dict(red[0], status="in_progress", conclusion="")], []):
        assert "Daily full proof" not in D.said(dt.date(2026, 11, 27), answering(calm))


def test_a_red_weekly_proof_a_later_full_proof_passed_is_no_longer_said(monkeypatch, tmp_path):
    """Framing 91, lot 3: run 47008432729 (2026-12-03) was said red at every session's start after twenty green full
    proofs on main had played every test again. A full proof that passed after it on its commit or a descendant,
    whatever started it, supersedes it; a later red one does not. The delivery logs are the test's own: this Mac's
    (`proven_by` of a real delivery) silenced the red (2026-12-18)."""
    monkeypatch.setattr(D.actions_minutes, "_load", lambda _c: {"runs": RUNS})
    monkeypatch.setattr(D, "PENDING", tmp_path / "PENDING.json")
    red = {"databaseId": 47008432729, "status": "completed", "conclusion": "failure", "headSha": "07" * 20,
           "createdAt": "2026-12-03T01:04:10Z", "event": "schedule"}
    later = {"databaseId": 48527614650, "status": "completed", "conclusion": "success", "headSha": "46" * 20,
             "createdAt": "2026-12-10T10:41:00Z", "event": "workflow_dispatch"}

    def answering(runs):
        return lambda cmd, **kw: Got(json.dumps(runs if "browser-nightly.yml" in cmd else PRS))
    monkeypatch.setattr(D, "descends", lambda proven, red_sha: True)
    assert "Daily full proof" not in D.said(dt.date(2026, 12, 11), answering([later, red]))
    assert "run 47008432729" in D.said(dt.date(2026, 12, 11), answering([dict(later, conclusion="failure"), red]))


def test_a_red_weekly_proof_stays_said_until_its_commit_or_a_descendant_is_proven(monkeypatch, tmp_path):
    """Review of c0242f11: `deliver.py --sha` proves any commit of main, an older one included. A green proof silences
    the red only when the commit it proved (its title's) holds the red's commit. The delivery logs are the test's own."""
    monkeypatch.setattr(D.actions_minutes, "_load", lambda _c: {"runs": RUNS})
    monkeypatch.setattr(D, "PENDING", tmp_path / "PENDING.json")
    red = {"databaseId": 501, "status": "completed", "conclusion": "failure", "headSha": "07" * 20,
           "createdAt": "2026-12-07T03:00:00Z", "event": "schedule", "displayTitle": "browser-nightly"}
    older = {"databaseId": 502, "status": "completed", "conclusion": "success", "headSha": "99" * 20,
             "createdAt": "2026-12-08T10:00:00Z", "event": "workflow_dispatch",
             "displayTitle": "browser-nightly " + "05" * 20}
    asked = []
    monkeypatch.setattr(D, "descends", lambda proven, red_sha: asked.append((proven, red_sha)) or proven == "08" * 20)
    run = lambda runs: lambda cmd, **kw: Got(json.dumps(runs if "browser-nightly.yml" in cmd else PRS))  # noqa: E731
    assert "run 501" in D.said(dt.date(2026, 12, 11), run([older, red]))
    assert asked == [("05" * 20, "07" * 20)]
    newer = dict(older, displayTitle="browser-nightly " + "08" * 20)
    assert "Daily full proof" not in D.said(dt.date(2026, 12, 11), run([newer, red]))


def test_a_weekly_run_refused_as_a_duplicate_of_an_earlier_green_proof_is_not_said_red(monkeypatch):
    """Run 49356153760 (2026-12-14) ended in failure because it refused itself: run 49346486707 had already proved
    913f8bbe green, and a relaunch whose inputs did not change is refused. The digest said it RED. A green full proof
    of that exact commit, before or after it, answers it; an earlier green of another commit does not."""
    monkeypatch.setattr(D.actions_minutes, "_load", lambda _c: {"runs": RUNS})
    sha = "91" * 20
    refused = {"databaseId": 49356153760, "status": "completed", "conclusion": "failure", "headSha": sha,
               "createdAt": "2026-12-14T18:07:03Z", "event": "schedule", "displayTitle": "browser-nightly " + sha}
    earlier = {"databaseId": 49346486707, "status": "completed", "conclusion": "success", "headSha": sha,
               "createdAt": "2026-12-14T17:20:48Z", "event": "workflow_dispatch",
               "displayTitle": "browser-nightly " + sha}
    monkeypatch.setattr(D, "descends", lambda proven, red_sha: False)
    run = lambda runs: lambda cmd, **kw: Got(json.dumps(runs if "browser-nightly.yml" in cmd else PRS))  # noqa: E731
    assert "Daily full proof" not in D.said(dt.date(2026, 12, 15), run([refused, earlier]))
    other = dict(earlier, headSha="13" * 20, displayTitle="browser-nightly " + "13" * 20)
    assert "run 49356153760" in D.said(dt.date(2026, 12, 15), run([refused, other]))


def test_a_daily_run_that_skipped_an_answered_red_head_keeps_the_red_said(monkeypatch):
    """The daily proof (2026-12-17): a scheduled run whose head already has an answer skips its jobs and ends in
    success; the first answer for that commit decides, never the skip."""
    monkeypatch.setattr(D.actions_minutes, "_load", lambda _c: {"runs": RUNS})
    sha = "42" * 20
    red = {"databaseId": 700, "status": "completed", "conclusion": "failure", "headSha": sha,
           "createdAt": "2026-12-17T03:00:00Z", "event": "schedule", "displayTitle": "browser-nightly " + sha}
    skipped = dict(red, databaseId=701, conclusion="success", createdAt="2026-12-18T03:00:00Z")
    monkeypatch.setattr(D, "descends", lambda proven, red_sha: proven == red_sha)
    run = lambda runs: lambda cmd, **kw: Got(json.dumps(runs if "browser-nightly.yml" in cmd else PRS))  # noqa: E731
    out = D.said(dt.date(2026, 12, 18), run([skipped, red]))
    assert "Daily full proof RED" in out and "run 700 on 42424242" in out and "deliver.py --resume" in out
    green = dict(red, conclusion="success")
    assert "Daily full proof" not in D.said(dt.date(2026, 12, 18), run([skipped, green]))


def test_a_red_that_answered_nothing_is_no_longer_said_once_deliver_read_the_head_proven(tmp_path):
    """Correctness review of #1737, B: the daily run of a head failed before its tests (it answered nothing), the
    next day's proved it, and `deliver.py` marked the releases it contains `proven_by` that commit: the red is no
    longer said; a release proven by another commit leaves it said."""
    sha, other = "42" * 20, "43" * 20
    red = {"databaseId": 700, "status": "completed", "conclusion": "failure", "headSha": sha,
           "createdAt": "2026-12-17T03:00:00Z", "event": "schedule", "displayTitle": "browser-nightly " + sha}
    run = lambda cmd, **kw: Got(json.dumps([red]))  # noqa: E731
    (tmp_path / f"{'a' * 40}.json").write_text(json.dumps({"proof": "green", "proven_by": {"commit": other}}))
    assert "Daily full proof RED" in D.daily(run, logs=tmp_path)
    (tmp_path / f"{'b' * 40}.json").write_text(json.dumps({"proof": "green", "proven_by": {"commit": sha, "run": 9}}))
    import unittest.mock as m
    with m.patch.object(D, "descends", lambda c, r: c == r):
        assert D.daily(run, logs=tmp_path) == ""


def test_the_fast_releases_awaiting_the_daily_proof_and_a_rollback_are_said_first(monkeypatch, tmp_path):
    """The daily proof (2026-12-17): each session start says the fast releases served awaiting it, from the delivery
    logs alone, and a rollback still marked (the next delivery takes the capital lane)."""
    import json as j
    a, b, c = "a" * 40, "b" * 40, "c" * 40
    (tmp_path / f"{a}.json").write_text(j.dumps({"commit": a, "proof_due": "daily", "installed": "2026-12-17T09:00:00Z"}))
    (tmp_path / f"{b}.json").write_text(j.dumps({"commit": b, "proof_due": "daily", "installed": "2026-12-17T11:00:00Z"}))
    (tmp_path / f"{c}.json").write_text(j.dumps({"commit": c, "proof": "green", "installed": "2026-12-16T09:00:00Z"}))
    said = D.unproven(tmp_path)
    assert said.startswith("Fast releases served awaiting the daily full proof (2, the first installed 2026-12-17T09")
    assert "aaaaaaaa, bbbbbbbb" in said and "deliver.py --resume" in said
    assert D.rolled_back(tmp_path) == ""
    (tmp_path / "ROLLED_BACK.json").write_text(j.dumps({"sha": b, "previous": c, "at": "2026-12-18T03:40:00Z"}))
    assert "bbbbbbbb" in D.rolled_back(tmp_path) and "capital lane" in D.rolled_back(tmp_path)
    monkeypatch.setattr(D, "PENDING", tmp_path / "PENDING.json")
    monkeypatch.setattr(D.actions_minutes, "_load", lambda _c: {"runs": RUNS})
    monkeypatch.setattr(D, "daily", lambda run: "")
    out = D.said(dt.date(2026, 11, 27), lambda cmd, **kw: Got(json.dumps(PRS))).splitlines()
    assert out[0].startswith("Fast releases served awaiting") and out[1].startswith("A fast delivery was rolled back")
    assert D.unproven(tmp_path / "absent") == ""


def test_a_pr_counts_its_dispatched_proof_never_the_weekly_run_on_the_same_commit():
    """Review of c0242f11: the Monday run on main carries main's head too; it counts in the day, never for a PR."""
    runs = dict(RUNS, **{"5": _run(f"browser-nightly {MERGE}", "main", "2026-11-26T23:30:00Z", 60, event="schedule")})
    out = D.digest(PRS, runs, [DAY])
    assert "#1548 — (no Result line) — 71 min billed (its full proof)" in out
    assert "Actions on 2026-11-26: 146 min billed — browser-nightly 2 runs 131 min" in out


def test_runs_the_counter_has_not_read_yet_are_said_never_counted_as_nothing():
    """Review of c0242f11: the session's short read (12 s) keeps a run it could not read with no job; it is said."""
    runs = dict(RUNS, **{"6": _run("browser-nightly " + "ef" * 20, "main", "2026-11-26T23:50:00Z", done=False)})
    assert "Actions on 2026-11-26: 86 min billed, 1 run not read yet — browser-nightly" in D.digest(PRS, runs, [DAY])


def test_github_unread_is_said_never_an_empty_day(monkeypatch, capsys):
    monkeypatch.setattr(D.subprocess, "run", lambda *a, **k: Got("", 1))
    assert D.main(["--day", "2026-11-26"]) == 2 and "could not be read" in capsys.readouterr().out


def test_spotting_s_late_sends_and_drops_on_mainnet_are_said(tmp_path):
    """epic-spotting-notifications, AD-19: the runs read over SSH; a clean day says nothing, an unread machine says so."""
    close = 1_765_897_200_000  # 2026-12-16 15:00 UTC
    runs = [{"close_ms": close, "coins": ["SOL"], "sent": 3, "late_sends": [{"coin": "SOL", "kind": "reclaim", "t_ms": close + 13 * 60_000}],
             "dropped": [{"coin": "ETH", "kind": "break_hold", "reason": "late"}],
             "refused": [{"coin": "BTC", "kind": "funding_flip", "reason": "403"}]},
            {"close_ms": close + 3_600_000, "coins": ["SOL"], "sent": 1, "late_sends": [], "dropped": [], "refused": []}]
    asked = []

    def ssh(cmd, **kw):
        asked.append(cmd)
        return Got("\n".join(json.dumps(r) for r in runs))
    days = [dt.date(2026, 12, 16)]
    now = dt.datetime(2026, 12, 16, 2, 30, tzinfo=dt.timezone.utc)
    runs[0]["close_ms"], runs[1]["close_ms"] = close - 15 * 3_600_000 + 3_600_000, close - 15 * 3_600_000 + 2 * 3_600_000
    out = D.spotting(days, ssh, config=D.SSH_CONFIG, now=now)
    assert out == ("Spotting on Mainnet (2 runs, 4 sent): sent after :12: SOL reclaim 01:00 sent 15:13; "
                   "ETH break_hold 01:00 dropped (late); BTC funding_flip 01:00 refused (403).")
    assert asked[0][-1].startswith("cat ") and "runs-2026-12-16.jsonl" in asked[0][-1]
    assert D.spotting(days, lambda cmd, **kw: Got(json.dumps(runs[1])), config=D.SSH_CONFIG,
                      now=dt.datetime(2026, 12, 16, 1, 30, tzinfo=dt.timezone.utc)) == ""
    #: THE HOURS WITHOUT A RUN, A FAILED RUN, A MARKET UNREAD
    late_day = dt.datetime(2026, 12, 16, 10, 30, tzinfo=dt.timezone.utc)
    bad = dict(runs[1], failed="Unread: x", unread=["SOL"])
    assert D.spotting(days, lambda cmd, **kw: Got(json.dumps(bad)), config=D.SSH_CONFIG, now=late_day) == (
        "Spotting on Mainnet (1 runs, 1 sent): ran 1 of 10 hours; 02:00 failed (Unread: x); unread: SOL.")
    assert D.spotting(days, lambda cmd, **kw: Got("", 255), config=D.SSH_CONFIG) == "Spotting on Mainnet: not read (ssh 255)."
    #: NO LINE READ (the day of its installation, a path wrong) IS SAID AS SUCH, NEVER AS HOURS MISSED; NO MARKET
    #: WATCHED (no operator on the machine) IS SAID; A LINE OF ANOTHER SHAPE NEVER FAILS IT (adversarial review, 12-17)
    assert D.spotting(days, lambda cmd, **kw: Got(""), config=D.SSH_CONFIG, now=late_day) == (
        "Spotting on Mainnet: no run line read.")
    empty = dict(runs[1], coins=[])
    assert D.spotting(days, lambda cmd, **kw: Got(json.dumps(empty)), config=D.SSH_CONFIG,
                      now=dt.datetime(2026, 12, 16, 2, 30, tzinfo=dt.timezone.utc)) == (
        "Spotting on Mainnet (1 runs, 1 sent): no market watched (no operator, or an empty watchlist).")
    odd = "\n".join([json.dumps(runs[1]), "7", json.dumps({"late_sends": [{"coin": "X"}], "dropped": ["y"]})])
    assert D.spotting(days, lambda cmd, **kw: Got(odd), config=D.SSH_CONFIG,
                      now=dt.datetime(2026, 12, 16, 2, 30, tzinfo=dt.timezone.utc)) == ""
    assert D.spotting(days, config=tmp_path / "absent") == ""


def test_spotting_s_day_counters_unread_and_the_quiet_notice_are_said(tmp_path):
    """S3 (« Quiet at the limits »): in the same read, the counters job's reads that failed, the quiet notice's outcome,
    the events quieted; a clean counters day adds nothing."""
    close = dt.datetime(2026, 12, 16, 1, 0, tzinfo=dt.timezone.utc).timestamp() * 1000
    hour = {"close_ms": int(close), "coins": ["SOL"], "sent": 0, "late_sends": [], "dropped": [], "refused": [],
            "quieted": 2}
    t = int(close) + 20 * 60_000
    lines = [hour, {"t_ms": t, "net": "mainnet", "ok": True, "reached": "day_loss", "notice": "notice"},
             {"t_ms": t + 300_000, "net": "mainnet", "ok": False, "why": "dex xyz unread"},
             {"t_ms": t + 600_000, "net": "mainnet", "ok": True}, {"t_ms": t, "net": "mainnet", "skipped": "no limit"}]
    asked = []

    def ssh(cmd, **kw):
        asked.append(cmd)
        return Got("\n".join(json.dumps(r) for r in lines))
    out = D.spotting([dt.date(2026, 12, 16)], ssh, config=D.SSH_CONFIG,
                     now=dt.datetime(2026, 12, 16, 2, 30, tzinfo=dt.timezone.utc))
    assert out == ("Spotting on Mainnet (1 runs, 0 sent): 2 quieted at a limit; counters unread 1 of 3 reads "
                   "(dex xyz unread); quiet notice 01:20 notice.")
    assert "counters-runs-2026-12-16.jsonl" in asked[0][-1]
    clean = [hour | {"quieted": 0}, {"t_ms": t, "net": "mainnet", "ok": True}]
    assert D.spotting([dt.date(2026, 12, 16)], lambda cmd, **kw: Got("\n".join(json.dumps(r) for r in clean)),
                      config=D.SSH_CONFIG, now=dt.datetime(2026, 12, 16, 2, 30, tzinfo=dt.timezone.utc)) == ""


# -- The monthly review (epic value measure, S1: VM-REQ-42, VM-REQ-43, technical design AD-28) -----------------------

A2E, A8E = D.OPERATOR_ACCOUNTS
#: THE ACCESS KIT'S SSH CONFIGURATION, the only one the Mainnet guard lets run (never read here: the runner is a double)
KIT = D.SSH_CONFIG


def _record(r="-5.19", se="6.10", r_trades=28, dollars="-17.87", trades=30, month="2026-12", superseded=()):
    res = {"r": {"r": r, "trades": r_trades}, "se": se, "dollars": {"dollars": dollars, "trades": trades},
           "logic": {"insights": 3}}
    return {"through_ms": 0, "months": {month: {"end_ms": 0, "current": res, "superseded": list(superseded)}}}


class Mainnet:
    """The machine's double: `cat` of the records it holds, in the order asked; a path it does not hold on stderr."""

    def __init__(self, records, reports=None):
        self.records, self.reports, self.asked = records, reports or {}, []

    def __call__(self, cmd, **kw):
        self.asked.append((cmd, kw))
        out, err = [], []
        for path in cmd[cmd.index("cat") + 1:]:
            address = next(a for a in D.OPERATOR_ACCOUNTS if a in path)
            held = self.reports if "/spotting/report-" in path else self.records
            if address in held:
                out.append(json.dumps(held[address]))
            else:
                err.append(f"cat: {path}: No such file or directory")
        return type("Got", (), {"stdout": "\n".join(out), "stderr": "\n".join(err),
                                "returncode": 1 if err else 0})()


JAN1 = dt.datetime(2027, 1, 1, 8, 0, tzinfo=dt.timezone.utc)


def test_the_first_session_after_a_month_end_says_each_account_s_r_its_error_and_sample(tmp_path):
    machine = Mainnet({A2E: _record()})
    cache = tmp_path / "read.json"
    out = D.month_end_lines(run=machine, cache=cache, config=KIT, now=JAN1)
    #: A PLAIN ENGLISH HEADER, NO CODE WITHOUT ITS NAME, NO FRENCH IN AN ENGLISH LINE (S3 mock-ups' readers, 98)
    assert out == ("Month ends on Mainnet:\n"
                   "  0x2e50…6ba7 last 30 trades at 1 Jan 2027: -5.19 R ± 6.10 over 28 trades with a stop known, -$17.87 over 30 trades\n"
                   "  0x8e99…cdd9 last 30 trades at 1 Jan 2027: not recorded yet (no view of the account since the month end)")
    #: ONE `cat` OF THE EXACT PATHS, spotting's reports beside (VM-REQ-43), judged by the real guard, 6 seconds in all
    [(cmd, kw)] = machine.asked
    assert cmd[-5:] == ["cat", D.MONTH_ENDS.format(address=A2E), D.MONTH_ENDS.format(address=A8E),
                        D.SPOTTING_REPORT.format(address=A2E, month="2026-12"),
                        D.SPOTTING_REPORT.format(address=A8E, month="2026-12")]
    assert "mnew" in cmd and kw["timeout"] == 6 and "*" not in " ".join(cmd)
    #: the next session within the day: no read, the month already said, only the missing account again
    again = D.month_end_lines(run=machine, cache=cache, config=KIT, now=JAN1 + dt.timedelta(hours=3))
    assert len(machine.asked) == 1 and "0x2e50" not in again and "0x8e99…cdd9 last 30 trades at 1 Jan 2027: not recorded yet" in again
    #: a day later: read again; the second account viewed, said once; then nothing
    machine.records[A8E] = _record(r="1.20", se=None, r_trades=7, dollars="12.50", trades=9)
    later = D.month_end_lines(run=machine, cache=cache, config=KIT, now=JAN1 + dt.timedelta(days=1))
    assert len(machine.asked) == 2 and later.endswith(
        "  0x8e99…cdd9 last 30 trades at 1 Jan 2027: 1.20 R over 7 trades with a stop known, $12.50 over 9 trades")
    assert "0x2e50" not in later
    assert D.month_end_lines(run=machine, cache=cache, config=KIT,
                             now=JAN1 + dt.timedelta(days=1, hours=1)) == ""


def test_a_month_end_read_again_that_differs_is_said_as_a_restatement_with_its_cause(tmp_path):
    machine = Mainnet({A2E: _record(), A8E: _record(r="0.50", se="2.00", r_trades=12)})
    cache = tmp_path / "read.json"
    D.month_end_lines(run=machine, cache=cache, config=KIT, now=JAN1)
    machine.records[A2E] = _record(r="-5.10", superseded=[{"cause": "data"}])
    out = D.month_end_lines(run=machine, cache=cache, config=KIT, now=JAN1 + dt.timedelta(days=1))
    assert out.splitlines()[1:] == [
        "  0x2e50…6ba7 last 30 trades at 1 Jan 2027 restated (data): -5.10 R ± 6.10 over 28 trades with a stop known, -$17.87 over 30 "
        "trades; was -5.19 R ± 6.10 over 28 trades with a stop known, -$17.87 over 30 trades"]


def test_a_read_the_guard_asks_for_fails_or_times_out_says_why_and_no_figure(tmp_path):
    import subprocess
    machine = Mainnet({A2E: _record(), A8E: _record()})
    out = D.month_end_lines(run=machine, judge=lambda cmd: "a destructive gesture", cache=tmp_path / "a.json",
                            config=KIT, now=JAN1)
    assert machine.asked == [] and out.endswith("  not read (the Mainnet guard asks: a destructive gesture)")

    def slow(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, kw["timeout"])
    assert D.month_end_lines(run=slow, cache=tmp_path / "b.json", config=KIT, now=JAN1).endswith(
        "  not read (no answer within 6 s)")
    down = lambda cmd, **kw: type("Got", (), {"stdout": "", "stderr": "Connection refused", "returncode": 255})()
    out = D.month_end_lines(run=down, cache=tmp_path / "d.json", config=KIT, now=JAN1)
    assert out.endswith("  not read (ssh 255: Connection refused)") and "R" not in out.split("\n", 1)[1]
    #: the guard itself, on that command: it passes (no glob, no secret, nothing written); with an ssh configuration
    #: other than the kit's it asks, and nothing runs
    assert D._guard(D.month_end_command(KIT)) is None
    other = tmp_path / "ssh_config"
    assert D._guard(D.month_end_command(other))
    assert D.month_end_lines(run=machine, cache=tmp_path / "e.json", config=other, now=JAN1).endswith(
        "can run a program)") and machine.asked == []


def test_no_spotting_monthly_report_no_spotting_line_and_no_read_without_the_access_kit(tmp_path, monkeypatch):
    """VM-REQ-43: no report of spotting for the month (spotting story 7.5): no line in its place. A Mac without
    the access kit, or a session given a fake runner for GitHub only, reads nothing on Mainnet."""
    machine = Mainnet({A2E: _record(), A8E: _record()})
    out = D.month_end_lines(run=machine, cache=tmp_path / "a.json", config=KIT, now=JAN1)
    assert "potting" not in out
    assert D.month_end_lines(cache=tmp_path / "b.json", config=tmp_path / "absent", now=JAN1) == ""
    called = []
    monkeypatch.setattr(D, "read_month_ends", lambda *a, **k: called.append(a) or {"reason": "x"})
    monkeypatch.setattr(D.actions_minutes, "_load", lambda _c: {"runs": RUNS})
    D.said(dt.date(2026, 11, 27), lambda cmd, **kw: Got(json.dumps(PRS)))
    assert called == []


def _spotting_report(month="2026-12", **over):
    share = lambda n, of, pct: {"n": n, "of": of, "pct": pct}  # noqa: E731
    alerts = {"sent": 40, "opened": share(10, 40, "25.0"), "traded": share(3, 40, "7.5")}
    ours = {"trades": 3, "r_trades": 2, "mean_r": "0.35"}
    return {"month": month, "alerts": alerts, "from_alerts": dict(ours, by_id=2),
            "others": {"trades": 20, "r_trades": 20, "mean_r": "-0.10"}, "not_read": 0,
            "by_event": {"reclaim": dict(alerts, trades=ours)},
            "by_spot": {"not_agreeing": {"sent": 1, "opened": None, "traded": share(0, 1, "0.0"),
                                         "trades": {"trades": 0, "r_trades": 0, "mean_r": None}}},
            "month_pace": {"trades": 23, "per_day": "0.74", "under_1h": share(2, 23, "8.7")},
            "before": {"trades": 45, "per_day": "1.50", "under_1h": share(9, 45, "20.0")}, **over}


def test_spotting_s_monthly_report_is_said_beside_the_month_end_once_then_restated_with_the_former(tmp_path):
    """VM-REQ-43, VM-REQ-42 (spotting story 7.5, C7): every figure with its sample; a line whose figures changed said
    again with the former, the others not."""
    machine = Mainnet({A2E: _record(), A8E: _record()}, {A2E: _spotting_report()})
    cache = tmp_path / "read.json"
    out = D.month_end_lines(run=machine, cache=cache, config=KIT, now=JAN1).splitlines()
    head = "  0x2e50…6ba7 spotting, Dec 2026: "
    assert out[1].startswith("  0x2e50…6ba7 last 30 trades") and out[-1].startswith("  0x8e99…cdd9 last 30 trades")
    assert out[2:-1] == [
        head + "40 alerts sent, 25 % opened within 1h (of 40), 7.5 % traded (of 40)",
        head + "3 trades from alerts, 2 by the alert's id, mean 0.35 R over 2 trades; 20 trades not from alerts, "
               "mean -0.10 R over 20 trades",
        head + "swept: 40 alerts sent, 25 % opened within 1h (of 40), 7.5 % traded (of 40), mean 0.35 R over 2 trades",
        head + "spot not agreeing: 1 alert sent, no share opened within 1h, 0 % traded (of 1), no mean R",
        head + "0.74 trades a day, 8.7 % held under 1h (of 23); the 30 days before the first alert 1.5 trades a day, "
               "20 % held under 1h (of 45)"]
    assert D.month_end_lines(run=machine, cache=cache, config=KIT, now=JAN1 + dt.timedelta(hours=1)) == ""
    machine.reports[A2E] = _spotting_report(others={"trades": 21, "r_trades": 21, "mean_r": "-0.12"})
    out = D.month_end_lines(run=machine, cache=cache, config=KIT, now=JAN1 + dt.timedelta(days=1))
    ours = "3 trades from alerts, 2 by the alert's id, mean 0.35 R over 2 trades; "
    assert out.splitlines()[1:] == [f"  0x2e50…6ba7 spotting, Dec 2026 restated: {ours}21 trades not from alerts, mean "
                                    f"-0.12 R over 21 trades; was {ours}20 trades not from alerts, mean -0.10 R over "
                                    "20 trades"]


def test_a_spotting_report_unreadable_or_odd_never_hides_the_month_ends(tmp_path):
    machine = Mainnet({A2E: _record(), A8E: _record()}, {A8E: {"month": "2026-12", "alerts": "x"}})

    def denied(cmd, **kw):
        got = machine(cmd, **kw)
        got.stderr = got.stderr.replace("No such file or directory", "Permission denied")
        return got
    out = D.month_end_lines(run=denied, cache=tmp_path / "a.json", config=KIT, now=JAN1)
    assert out.count("-5.19 R") == 2 and "0x2e50…6ba7 spotting, Dec 2026: not read (its report is unreadable)" in out
    assert "0x8e99…cdd9 spotting, Dec 2026: not read (a report of an unexpected shape)" in out


def test_the_read_fits_what_the_session_start_has_left_and_its_attempt_is_kept_before_it(tmp_path, monkeypatch):
    """Adversarial review of c130c57b: the hook's 30 s are shared (fetch 8, GitHub 5 + 5, spotting 8): the month ends
    are read within what is left, or at the next start; the attempt is kept before the read, so a start killed during
    it, or a record of an unexpected shape, never makes every start read Mainnet again."""
    machine = Mainnet({A2E: _record(), A8E: _record()})
    out = D.month_end_lines(run=machine, cache=tmp_path / "a.json", config=KIT, now=JAN1, timeout=0.5)
    assert machine.asked == [] and out == ("Month ends on Mainnet: not read at this session start (its time spent "
                                           "before them); read at the next one.")
    assert D.month_end_lines(run=machine, cache=tmp_path / "a.json", config=KIT, now=JAN1, timeout=4)
    assert machine.asked[0][1]["timeout"] == 4

    def killed(cmd, **kw):
        raise KeyboardInterrupt
    cache = tmp_path / "b.json"
    try:
        D.month_end_lines(run=killed, cache=cache, config=KIT, now=JAN1)
    except KeyboardInterrupt:
        pass
    again = Mainnet({A2E: _record()})
    out = D.month_end_lines(run=again, cache=cache, config=KIT, now=JAN1 + dt.timedelta(hours=1))
    assert again.asked == [] and out.endswith("  not read (the read did not end)")
    odd = Mainnet({A2E: {"months": {"2026-12": {"current": {"r": "-5.19", "dollars": "x"}}}}, A8E: _record()})
    out = D.month_end_lines(run=odd, cache=tmp_path / "c.json", config=KIT, now=JAN1)
    assert "0x2e50…6ba7 last 30 trades at 1 Jan 2027: not read (a record of an unexpected shape)" in out and "0x8e99…cdd9 last 30 trades at 1 Jan 2027: -5.19" in out
    assert D.month_end_lines(run=odd, cache=tmp_path / "c.json", config=KIT, now=JAN1 + dt.timedelta(hours=2)) \
        .count("unexpected shape") == 1 and len(odd.asked) == 1
    #: said() hands the read what is left of its 20 s
    seen = {}
    monkeypatch.setattr(D, "month_end_lines", lambda today, ssh, timeout: seen.setdefault("t", timeout) and "")
    monkeypatch.setattr(D.actions_minutes, "_load", lambda _c: {"runs": RUNS})
    monkeypatch.setattr(D, "spotting", lambda *a, **k: "")
    D.said(dt.date(2026, 11, 27), lambda cmd, **kw: Got(json.dumps(PRS)), ssh=machine)
    assert 0 < seen["t"] <= D.MONTH_ENDS_TIMEOUT_S
    #: THE REVIEW'S MONTH WITH NO MONTH END TO SAY: THE SAME PLAIN HEADER (S3 mock-ups' readers, 98)
    monkeypatch.setattr(D, "review_lines", lambda today, ssh, timeout: ("", "  0x2e50…6ba7 review, November: 3 orders"))
    out = D.said(dt.date(2026, 12, 1), lambda cmd, **kw: Got(json.dumps(PRS)), ssh=machine)
    assert out.endswith("\nMonth ends on Mainnet:\n  0x2e50…6ba7 review, November: 3 orders") and "OKR-1" not in out


def test_a_record_present_but_unreadable_fails_the_read_never_said_not_recorded(tmp_path):
    def answer(stderr, code=1):
        return lambda cmd, **kw: type("Got", (), {"stdout": "", "stderr": stderr, "returncode": code})()
    p2, p8 = (D.MONTH_ENDS.format(address=a) for a in (A2E, A8E))
    out = D.month_end_lines(run=answer(f"cat: {p2}: No such file or directory\ncat: {p8}: Permission denied"),
                            cache=tmp_path / "a.json", config=KIT, now=JAN1)
    assert "not recorded" not in out and "not read (" in out


def test_a_month_end_evaluated_without_a_result_and_a_new_logic_with_equal_figures(tmp_path):
    """Correctness review of c130c57b: a record evaluated past the month end without its result (no trade before it,
    or a window not computable) is never said « no view »; a new logic restating no figure says nothing."""
    jan1_ms = int(dt.datetime(2027, 1, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
    machine = Mainnet({A2E: _record(), A8E: {"through_ms": jan1_ms, "months": {}}})
    cache = tmp_path / "a.json"
    out = D.month_end_lines(run=machine, cache=cache, config=KIT, now=JAN1)
    assert out.endswith("  0x8e99…cdd9 last 30 trades at 1 Jan 2027: no result (no trade closed before it, or its window not computable)")
    relogic = _record(superseded=[{"cause": "logic"}])
    relogic["months"]["2026-12"]["current"]["logic"] = {"insights": 4}
    machine.records[A2E] = relogic
    out = D.month_end_lines(run=machine, cache=cache, config=KIT, now=JAN1 + dt.timedelta(days=1))
    assert "0x2e50" not in out


def test_spotting_s_mainnet_read_is_judged_by_the_mainnet_guard_first(tmp_path):
    """Adversarial review of #1750: a session hook is no tool call, so the Mainnet guard judges the spotting read itself,
    as the month ends' read; a read it would ask Vincent for is never run."""
    import datetime as dt
    ran, seen = [], []
    config = tmp_path / "ssh_config"
    config.write_text("")
    said = D.spotting([dt.date(2026, 12, 17)], ssh=lambda *a, **k: ran.append(a), config=config,
                      judge=lambda command: seen.append(command) or "a secret read")
    assert ran == [] and "mnew" in seen[0] and "the Mainnet guard asks: a secret read" in said


# -- The pre-order review's week and month (PRD 4.5, PO-REQ-98, PO-REQ-109; technical design 2.3.0, AD-81, AD-83) ------

WEEK_LINES = ["Review, 7 to 13 Dec, 0x2e50:",
              "  14 orders, 6 flagged: 2 dropped, both would have lost, +$11.70 (1.60R); 1 changed, −$2.90 (−0.40R)",
              "  From alerts: 1 trade, +$3.70 (0.50R)"]
MONTH_LINES = ["  0x2e50 review, November: 17 orders, 8 flagged, avoided +$12.40 (1.70R)",
               "    Stop likely hit: 2 dropped, both would have lost, +$17.20 (2.40R)"]


class Coach:
    """The machine's double: one quiet `cat` of the person's files it holds, in the order asked."""

    def __init__(self, docs):
        self.docs, self.asked = docs, []

    def __call__(self, cmd, **kw):
        self.asked.append(cmd)
        out = [json.dumps(d) for n, d in self.docs.items() if f"/coach/vincent/{n}.json" in " ".join(cmd)]
        return type("Got", (), {"stdout": "\n".join(out), "stderr": "", "returncode": 0})()


def test_monday_s_digest_prints_the_week_s_lines_once_and_the_month_s_under_the_month_ends(tmp_path):
    machine = Coach({"week-2026-W50": {"name": "2026-W50", "lines": WEEK_LINES}})
    cache = tmp_path / "review.json"
    #: MONDAY 14 DEC: the week of 7 to 13 Dec, read from deploy/person.json's person, judged by the Mainnet guard
    assert D.review_names(dt.date(2026, 12, 14)) == {"week": "2026-W50"}
    week, month = D.review_lines(dt.date(2026, 12, 14), run=machine, cache=cache, config=KIT)
    assert week.splitlines() == WEEK_LINES and month == ""
    assert "/var/lib/openinterests-mainnet/momentum-breakout/mainnet/coach/vincent/week-2026-W50.json" in \
        " ".join(machine.asked[0])
    #: ONCE: a later session says nothing and reads nothing
    assert D.review_lines(dt.date(2026, 12, 14), run=machine, cache=cache, config=KIT) == ("", "")
    assert len(machine.asked) == 1
    #: WEDNESDAY, THE WEEK SAID ALREADY: nothing read
    assert D.review_lines(dt.date(2026, 12, 16), run=machine, cache=cache, config=KIT) == ("", "")
    assert len(machine.asked) == 1
    #: A WEEK DUE FROM MONDAY TO WEDNESDAY (a night failed on Monday read on Tuesday), NEVER LATER
    assert D.review_names(dt.date(2026, 12, 16)) == {"week": "2026-W50"}
    assert D.review_names(dt.date(2026, 12, 17)) == {}
    #: TUESDAY 1 DEC: the month before, November; the week before not written here, nothing said for it
    machine = Coach({"month-2026-11": {"name": "2026-11", "lines": MONTH_LINES}})
    assert D.review_names(dt.date(2026, 12, 1)) == {"week": "2026-W48", "month": "2026-11"}
    week, month = D.review_lines(dt.date(2026, 12, 1), run=machine, cache=tmp_path / "m.json", config=KIT)
    assert (week, month.splitlines()) == ("", MONTH_LINES)


def test_a_review_file_not_written_yet_says_nothing_and_a_refused_read_says_why(tmp_path):
    machine = Coach({})
    assert D.review_lines(dt.date(2026, 12, 14), run=machine, cache=tmp_path / "a.json", config=KIT) == ("", "")
    #: NOT THERE YET (a session before the night ends, review of b1193d08): the next session start reads again, and
    #: the next day too, until the file is said
    assert D.review_lines(dt.date(2026, 12, 14), run=machine, cache=tmp_path / "a.json", config=KIT) == ("", "")
    machine.docs["week-2026-W50"] = {"name": "2026-W50", "lines": WEEK_LINES}
    week, _ = D.review_lines(dt.date(2026, 12, 15), run=machine, cache=tmp_path / "a.json", config=KIT)
    assert week.splitlines() == WEEK_LINES and len(machine.asked) == 3
    #: THE MACHINE UNREACHED: said, never taken for an absence
    down = lambda cmd, **kw: type("Got", (), {"stdout": "", "stderr": "Connection refused", "returncode": 255})()
    assert D.review_lines(dt.date(2026, 12, 21), run=down, cache=tmp_path / "c.json", config=KIT)[0] == \
        "Review on Mainnet: not read (the machine unreached)."
    week, _ =D.review_lines(dt.date(2026, 12, 21), run=machine, cache=tmp_path / "b.json", config=KIT,
                             judge=lambda cmd: "a destructive gesture")
    assert week == "Review on Mainnet: not read (the Mainnet guard asks: a destructive gesture)."
