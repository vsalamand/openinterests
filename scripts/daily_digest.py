#!/usr/bin/env python3
"""THE DAY'S MERGES, SAID AFTER THEM (Vincent's « Ok » of 2026-11-27 on reviews/73 §4–§5, item 6: the agent merges
alone what a revert undoes, « puis un résumé du jour »). It replaces the ratification before a merge for everything
outside Vincent's column: what merged, why — each PR's **Result.** line, as `scripts/pr_says.py` required it — and the
GitHub Actions minutes each one billed.

    python3 scripts/daily_digest.py [--day YYYY-MM-DD]      one UTC day (default: yesterday)

No scheduler: `scripts/session_rules.py` prints it at each session's start (yesterday and today so far). It reads
`gh pr list` only; the minutes come from the counter's cache (`scripts/actions_minutes.py`), never a new reading, so a
session start stays short. What runs now is said (framing 91, lot 3): no workflow tests a PR, so a PR says the minutes of
its branch's runs and of the full proof dispatched on its merge commit, when it has any; each day says every minute
billed that day, by workflow — the full proofs of the deliveries above all. Python 3.9: the Mac's
own `python3` runs it."""
from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import actions_minutes  # noqa: E402
import mainnet_reads  # noqa: E402

#: THE RESULT LINE AS `pr_says.py` READS IT: its words up to a blank line or the next label
RESULT = re.compile(r"\*\*Result\.?\*\*\.?(.*?)(?=\n\s*\n|\n\s*\*\*[A-Z]|\Z)", re.S)
WIDTH = 160


def merged(since: dt.date, run=None, timeout: float = 10) -> list:
    """The PRs merged on or after `since` (UTC), oldest first. Raises when gh cannot say: never an empty day."""
    got = (run or subprocess.run)(["gh", "pr", "list", "--state", "merged", "--search", f"merged:>={since.isoformat()}", "--limit", "100",
               "--json", "number,title,body,headRefName,mergedAt,mergeCommit"], capture_output=True, text=True,
                                timeout=timeout)
    if got.returncode != 0:
        raise RuntimeError((got.stderr or "gh failed").strip()[:200])
    return sorted(json.loads(got.stdout or "[]"), key=lambda p: p.get("mergedAt") or "")


def result(body: str) -> str:
    m = RESULT.search(body or "")
    said = re.sub(r"\s+", " ", m.group(1)).strip() if m else ""
    if not said:
        return "(no Result line)"
    return said if len(said) <= WIDTH else said[:WIDTH - 1].rstrip() + "…"


def minutes(pr: dict, runs: dict) -> tuple:
    """`(billed minutes, of which the full proof)` of a PR in the counter's cache: its branch's runs, and the full proof
    `scripts/deliver.py` dispatched on its merge commit (a run on main named `browser-nightly <sha>`)."""
    branch, merge = pr.get("headRefName") or "", (pr.get("mergeCommit") or {}).get("oid") or ""
    own = actions_minutes.pr_minutes(branch, runs) if branch else 0
    #: ONLY deliver.py's DISPATCH (review of c0242f11): the Monday run on main carries main's head too, and counts in the
    #: day's total alone
    proof = sum(j["min"] for r in runs.values() if merge and r.get("event") == "workflow_dispatch"
                and str(r.get("name", "")).startswith("browser-nightly") and str(r.get("name", "")).endswith(merge)
                for j in r.get("jobs") or ())
    return own + proof, proof


def spent(runs: dict, day: dt.date) -> str:
    """Every minute billed on `day` (each job on the day it started, as `actions_minutes.per_day`), by workflow, the
    costliest first."""
    by = {}
    for r in runs.values():
        jobs = [j for j in r.get("jobs") or () if (j.get("started_at") or r.get("created_at") or "")[:10] == str(day)]
        if jobs:
            n, m = by.get(str(r.get("name") or "?").split(" ")[0], (0, 0))
            by[str(r.get("name") or "?").split(" ")[0]] = (n + 1, m + sum(j["min"] for j in jobs))
    #: A RUN THE COUNTER HAS NOT READ WHOLE (review of c0242f11: the session's short read keeps one it could not read
    #: with no job, `done` false): said, never counted as nothing
    unread = sum(1 for r in runs.values() if not r.get("done") and str(r.get("created_at") or "")[:10] == str(day))
    late = f", {unread} run{'s' if unread > 1 else ''} not read yet" if unread else ""
    if not by:
        return "nothing billed" + late
    parts = sorted(by.items(), key=lambda kv: (-kv[1][1], kv[0]))
    return (f"{sum(m for _n, m in by.values())} min billed{late} — "
            + ", ".join(f"{w} {n} run{'s' if n > 1 else ''} {m} min" for w, (n, m) in parts))


def digest(prs: list, runs: dict, days: list) -> str:
    """The lines of each day of `days`, its PRs and their minutes, then every minute the day billed."""
    out = []
    for day in days:
        of_day = [p for p in prs if (p.get("mergedAt") or "")[:10] == day.isoformat()]
        out.append(f"Merged on {day.isoformat()} (UTC): {len(of_day) or 'nothing'}")
        for p in of_day:
            m, proof = minutes(p, runs)
            billed = f" — {m} min billed" + (" (its full proof)" if proof == m else
                                             f" ({proof} its full proof)" if proof else "") if m else ""
            out.append(f"  #{p['number']} — {result(p.get('body'))}{billed}")
        out.append(f"  Actions on {day.isoformat()}: {spent(runs, day)}")
    return "\n".join(out)


SHA = re.compile(r"\b([0-9a-f]{40})$")


def proven(run: dict) -> str:
    """The commit a full proof proved: the one its title names (`browser-nightly <sha>`, deliver.py's), else its head."""
    m = SHA.search(str(run.get("displayTitle") or ""))
    return m.group(1) if m else str(run.get("headSha") or "")


def descends(commit: str, red: str) -> bool:
    """`commit` is `red` or a descendant of it, and on origin/main; unknown (an object missing here), False: the red
    stays said."""
    root = str(Path(__file__).resolve().parents[1])
    ok = lambda a, b: subprocess.run(["git", "-C", root, "merge-base", "--is-ancestor", a, b],  # noqa: E731
                                     capture_output=True, timeout=5).returncode == 0
    return bool(SHA.fullmatch(commit) and SHA.fullmatch(red)) and ok(red, commit) and ok(commit, "origin/main")


def daily(run=None, timeout: float = 5, logs: "Path | None" = None) -> str:
    """THE DAILY FULL PROOF OF MAIN'S HEAD, SAID WHEN RED (Vincent, 2026-12-17, « oui si c'est la reco »; it replaces
    the weekly net of framing 89, « un rouge se corrige en priorité et se dit dans le résumé du jour »): the last
    scheduled run of `browser-nightly.yml` on main, judged by THE FIRST ANSWER FOR ITS COMMIT (its oldest concluded
    run, a success or a failure, whatever started it: a scheduled run whose head was already answered skips its jobs
    and ends in success, and a relaunch refuses itself and ends in failure (run 49356153760, 2026-12-14): neither is
    an answer); one line when it is red; nothing when green or still running; unread, said so. A FULL PROOF THAT PASSED
    AFTER IT ON ITS COMMIT OR A DESCENDANT OF IT (`descends`; the first answer for that commit), whatever started it,
    played every test again: the red is no longer said (framing 91, lot 3)."""
    got = (run or subprocess.run)(["gh", "run", "list", "--workflow", "browser-nightly.yml", "--branch", "main",
                                   "--limit", "40", "--json",
                                   "databaseId,status,conclusion,headSha,createdAt,event,displayTitle"],
                                  capture_output=True, text=True, timeout=timeout)
    if got.returncode != 0:
        return f"Daily full proof: not read ({(got.stderr or 'gh failed').strip()[:120]})."
    every = sorted(json.loads(got.stdout or "[]"), key=lambda r: r.get("createdAt") or "", reverse=True)
    runs = [r for r in every if r.get("event", "schedule") == "schedule"]
    if not runs or runs[0].get("status") != "completed":
        return ""
    first = {}
    for x in reversed(every):
        if x.get("status") == "completed" and x.get("conclusion") in ("success", "failure"):
            first.setdefault(proven(x), x)
    r = first.get(proven(runs[0]), runs[0])
    if r.get("conclusion") == "success":
        return ""
    if any(x.get("conclusion") == "success" and (x.get("createdAt") or "") > (r.get("createdAt") or "")
           and descends(sha, proven(r)) for sha, x in first.items()):
        return ""
    #: A FULL PROOF `deliver.py` READ GREEN on that commit or a descendant (its delivery logs' `proven_by`; correctness
    #: review of #1737, B: a run that failed before its tests answered nothing, the next day's proved the head)
    if any(descends(c, proven(r)) for c in proven_commits(logs)):
        return ""
    return (f"Daily full proof RED, fix it first: run {r.get('databaseId')} on {proven(r)[:8]} "
            f"({r.get('createdAt', '')[:10]}, {r.get('conclusion')}): `gh run view {r.get('databaseId')} --log-failed`; "
            "`python3 scripts/deliver.py --resume` judges it job by job and, its tests red, puts a fast release it "
            "contains back.")


#: SPOTTING'S RUNS ON MAINNET (epic-spotting-notifications, technical design AD-19), read over SSH with the deliveries'
#: access, a few seconds at most: the sends past :12 and the events dropped or refused, said here
SSH_CONFIG = mainnet_reads.SSH_CONFIG
SPOTTING_RUNS = "/var/lib/openinterests-mainnet/momentum-breakout/spotting/runs-{day}.jsonl"
#: ITS DAY COUNTERS' RUNS (S3, « Quiet at the limits »), in the same read: the reads that failed and the quiet notice
COUNTERS_RUNS = "/var/lib/openinterests-mainnet/momentum-breakout/spotting/counters-runs-{day}.jsonl"


def _counters(lines: list) -> list:
    """The counters job's words: its runs that failed or read nothing, the quiet notice not accepted, the days quiet."""
    out = []
    reads = [r for r in lines if "ok" in r]
    bad = [r for r in reads if not r.get("ok")]
    if bad:
        out.append(f"counters unread {len(bad)} of {len(reads)} reads ({bad[-1].get('why')})")
    failed = [r for r in lines if r.get("failed")]
    if failed:
        out.append(f"counters failed {len(failed)} times ({failed[-1]['failed']})")
    for r in lines:
        n = str(r.get("notice") or "")
        if n:
            out.append(f"quiet notice {_hhmm(r['t_ms'])} {n}")
    return out


def _hhmm(ms) -> str:
    return dt.datetime.fromtimestamp(int(ms) / 1000, dt.timezone.utc).strftime("%H:%M")


def spotting(days: list, ssh=None, config: Path = SSH_CONFIG, now: "dt.datetime | None" = None, judge=None) -> str:
    """Spotting on Mainnet over `days`: the hours it did not run, the runs that failed or read a market not, each
    message sent after :12 and each event dropped or refused, with its reason; « » when it ran clean; « not read »
    when the machine did not answer."""
    now = now or dt.datetime.now(dt.timezone.utc)
    if ssh is None and not config.exists():
        return ""
    paths = [p.format(day=d.isoformat()) for d in days for p in (SPOTTING_RUNS, COUNTERS_RUNS)]
    #: THROUGH THE CORE'S MAINNET READS: judged by the Mainnet guard, then run (adversarial review of #1750: a session
    #: hook is no tool call, so no hook judges what it runs on Mainnet)
    try:
        got = mainnet_reads.cat(paths, quiet=True, connect=4, timeout=8, config=config, run=ssh, judged=judge)
    except mainnet_reads.Refused as exc:
        return f"Spotting on Mainnet: not read ({exc})."
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"Spotting on Mainnet: not read ({type(exc).__name__})."
    runs = []
    for raw in (got.stdout or "").splitlines():
        try:
            runs.append(json.loads(raw))
        except ValueError:
            continue
    if got.returncode != 0 and not runs:
        return f"Spotting on Mainnet: not read (ssh {got.returncode})."
    counters = _counters([r for r in runs if isinstance(r, dict) and r.get("close_ms") is None
                          and isinstance(r.get("t_ms"), int)])
    runs = [r for r in runs if isinstance(r, dict) and r.get("close_ms") is not None]
    if not runs:
        #: NO LINE READ (no file yet, the day of its installation; its timer never started; a path or rights wrong):
        #: said as such, never counted as hours without a run
        return "Spotting on Mainnet: no run line read."
    late = [f"{x.get('coin')} {x.get('kind')} {_hhmm(r['close_ms'])} sent {_hhmm(x.get('t_ms') or 0)}"
            for r in runs for x in r.get("late_sends") or [] if isinstance(x, dict)]
    out = [f"{x.get('coin')} {x.get('kind')} {_hhmm(r['close_ms'])} {fate} ({x.get('reason')})"
           for r in runs for fate in ("dropped", "refused") for x in r.get(fate) or [] if isinstance(x, dict)]
    #: THE HOURS WITHOUT A RUN (its timer off, the machine down): one run per hour closed since its first line read,
    #: so that the day of its installation is not read as hours missed
    ran = {int(r["close_ms"]) for r in runs}
    start = dt.datetime.combine(min(days), dt.time(), dt.timezone.utc)
    end = min(now, start + dt.timedelta(days=len(days)))
    first = max(start.timestamp() * 1000, min(ran))
    hours = max(0, int((end.timestamp() * 1000 - first) // 3_600_000))
    if len(ran) < hours - 1:
        out.insert(0, f"ran {len(ran)} of {hours} hours")
    #: NO MARKET WATCHED (no operator named on the machine, a watchlist read empty): every run clean, nothing sent
    if not any(r.get("coins") for r in runs):
        out.insert(0, "no market watched (no operator, or an empty watchlist)")
    failed = [f"{_hhmm(r['close_ms'])} failed ({r['failed']})" for r in runs if r.get("failed")]
    if any(r.get("sending") == "not configured" for r in runs):
        failed.insert(0, "sending not configured")
    unread = sorted({str(c) for r in runs for c in r.get("unread") or []})
    out += failed + ([f"unread: {', '.join(unread)}"] if unread else [])
    quieted = sum(int(r.get("quieted") or 0) for r in runs)
    out += ([f"{quieted} quieted at a limit"] if quieted else []) + counters
    if not late and not out:
        return ""
    sent = sum(int(r.get("sent") or 0) for r in runs)
    return (f"Spotting on Mainnet ({len(runs)} runs, {sent} sent): "
            + "; ".join(([f"sent after :12: {', '.join(late)}"] if late else []) + out) + ".")


#: THE MONTHLY REVIEW (epic value measure, S1: VM-REQ-42, technical design AD-28): Vincent's two accounts, lower-cased
#: (on-chain addresses), their month ends read on Mainnet by one `cat` of their exact records, judged first by the
#: Mainnet guard, at most once a day, 6 seconds in all; the answer kept on the Mac
OPERATOR_ACCOUNTS = ("0x2e50af7fca1a68c990c8292b3ef8155ec76c6ba7", "0x8e99e278560c02656dea0ae0e0f06e8c3aa3cdd9")
MONTH_ENDS = "/var/lib/openinterests-mainnet/momentum-breakout/mainnet/accounts/{address}/month-ends.json"
#: SPOTTING'S MONTHLY REPORT BESIDE THEM (VM-REQ-43, C7; spotting S5, `spotting.report`), in the same `cat`
SPOTTING_REPORT = ("/var/lib/openinterests-mainnet/momentum-breakout/mainnet/accounts/{address}/spotting/"
                   "report-{month}.json")
MONTH_ENDS_CACHE = Path.home() / ".cache" / "openinterests" / "month-ends" / "read.json"
MONTH_ENDS_EVERY_S, MONTH_ENDS_TIMEOUT_S = 24 * 3600, 6
#: THE DIGEST'S SHARE OF THE SESSION START (`session_rules.py`: the hook's 30 s, its fetch 8 of them, 2 kept)
SAID_BUDGET_S = 20


def month_end_paths(month: str) -> list:
    return [MONTH_ENDS.format(address=a) for a in OPERATOR_ACCOUNTS] + [
        SPOTTING_REPORT.format(address=a, month=month) for a in OPERATOR_ACCOUNTS]


def month_end_command(config: Path = SSH_CONFIG, month: "str | None" = None) -> str:
    month = month or _month_key(dt.datetime.now(dt.timezone.utc).date())
    return mainnet_reads.command(month_end_paths(month), connect=3, config=config)


def _guard(command: str) -> "str | None":
    """The Mainnet guard's reason to ask Vincent, or None (the core's `mainnet_reads.judge`)."""
    return mainnet_reads.judge(command)


def read_month_ends(month: str, run=None, judge=None, config: Path = SSH_CONFIG,
                    timeout: float = MONTH_ENDS_TIMEOUT_S) -> dict:
    """`{"records": {address: the record | None when absent}, "reports": {address: spotting's report of `month` | None
    when absent}, "unread": [the accounts whose report is there and unreadable]}`, or `{"reason": why not read}`: one
    `cat` of the exact paths, run only when the guard passes it, 6 seconds in all. A path `cat` could not read is named
    on its stderr; the files it printed are the others', in order. A report unreadable never hides the month ends."""
    paths = month_end_paths(month)
    try:
        got = mainnet_reads.cat(paths, connect=3, timeout=timeout, config=config, run=run, judged=judge)
    except mainnet_reads.Refused as exc:
        return {"reason": str(exc)}
    except subprocess.TimeoutExpired:
        return {"reason": f"no answer within {timeout:g} s"}
    except OSError as exc:
        return {"reason": f"{type(exc).__name__}: {exc}"}
    #: ABSENT ONLY BY `cat`'s OWN LINE FOR THAT PATH (adversarial review of c130c57b): a record present but unreadable
    #: fails the read, never « not recorded yet »
    errors = (got.stderr or "").splitlines()
    missing = {p for p in paths if f"cat: {p}: No such file or directory" in errors}
    reports = dict(zip(paths[len(OPERATOR_ACCOUNTS):], OPERATOR_ACCOUNTS))
    unread = {p for p in reports if p not in missing and any(e.startswith(f"cat: {p}: ") for e in errors)}
    missing |= unread
    if got.returncode not in (0, 1) or (got.returncode == 1 and not missing):
        return {"reason": f"ssh {got.returncode}: {(got.stderr or '').strip()[:120]}"}
    docs, text, at = [], got.stdout or "", 0
    decoder = json.JSONDecoder()
    try:
        while text[at:].strip():
            at += len(text[at:]) - len(text[at:].lstrip())
            doc, at = decoder.raw_decode(text, at)
            docs.append(doc)
    except ValueError as exc:
        return {"reason": f"a record unreadable ({exc})"}
    present = [p for p in paths if p not in missing]
    if len(docs) != len(present):
        return {"reason": f"{len(docs)} records read for {len(present)} files"}
    by_path = dict(zip(present, docs))
    return {"records": {a: by_path.get(MONTH_ENDS.format(address=a)) for a in OPERATOR_ACCOUNTS},
            "reports": {a: by_path.get(p) for p, a in reports.items()}, "unread": [reports[p] for p in sorted(unread)]}


def _short(address: str) -> str:
    return f"{address[:6]}…{address[-4:]}"


def _month_key(today: dt.date) -> str:
    """The month the latest month end closed, `YYYY-MM`."""
    return (today.replace(day=1) - dt.timedelta(days=1)).strftime("%Y-%m")


def _window_label(today: dt.date) -> str:
    """WHAT A MONTH END IS, SAID (pre-order review PRD, revision 4, slice 0): the last 30 trades at the month's end,
    « last 30 trades at 1 Dec 2026 » — never « 2026-11 », which Portfolio's « Closed in November » means otherwise."""
    end = today.replace(day=1)
    return f"last 30 trades at {end.day} {end.strftime('%b %Y')}"


def _figures(res: dict) -> dict:
    r, d = res.get("r") or {}, res.get("dollars") or {}
    #: THE FIGURES SAID ONLY (correctness review of c130c57b): a new logic giving the same figures restates nothing
    return {"r": r.get("r"), "se": res.get("se"), "r_trades": r.get("trades"), "dollars": d.get("dollars"),
            "trades": d.get("trades")}


def _said_figures(f: dict) -> str:
    error = f" ± {f['se']}" if f.get("se") is not None else ""
    dollars = str(f.get("dollars") or "?")
    dollars = f"-${dollars[1:]}" if dollars.startswith("-") else f"${dollars}"
    return (f"{f.get('r')} R{error} over {f.get('r_trades')} trades with a stop known, "
            f"{dollars} over {f.get('trades')} trades")


#: THE EVENTS' NAMES AS THE ALERTS SAY THEM (`spotting.texts`)
EVENT_NAMES = {"reclaim": "swept", "break_hold": "broke and held", "funding_flip": "funding flipped"}
SPOT_NAMES = {"agreeing": "spot agreeing", "not_agreeing": "spot not agreeing"}


def _trades(n) -> str:
    return f"{n} trade{'' if n == 1 else 's'}"


def _pct(share: "dict | None", what: str) -> str:
    """« 25 % opened within 1h (of 40) »; no sample, no share."""
    return f"{float(share['pct']):g} % {what} (of {share['of']})" if share else f"no share {what}"


def _group(g: dict) -> str:
    n = g["sent"]
    return (f"{n} alert{'' if n == 1 else 's'} sent, {_pct(g['opened'], 'opened within 1h')}, "
            f"{_pct(g['traded'], 'traded')}")


def _mean(g: "dict | None") -> str:
    if g is None:
        return "not known (the history cut)"
    return f"mean {g['mean_r']} R over {_trades(g['r_trades'])}" if g["mean_r"] is not None else "no mean R"


def _pace(p: "dict | None") -> str:
    if p is None:
        return "not known (the history cut)"
    return f"{float(p['per_day']):g} trades a day, {_pct(p['under_1h'], 'held under 1h')}"


def spotting_report_lines(rep: dict) -> dict:
    """SPOTTING'S MONTHLY REPORT IN WORDS (VM-REQ-43; SP-REQ-56 to SP-REQ-59), `{its part: its line}`: each figure as the
    report states it, with its sample."""
    ours, others = rep["from_alerts"], rep["others"]
    out = {"alerts": _group(rep["alerts"]),
           "r": ("trades from alerts and others not known (the history cut)" if ours is None or others is None else
                 f"{_trades(ours['trades'])} from alerts, {ours['by_id']} by the alert's id, {_mean(ours)}; "
                 f"{_trades(others['trades'])} not from alerts, {_mean(others)}")
                + (f"; {_trades(rep['not_read'])} whose alert is not read" if rep["not_read"] else "")}
    for groups, names in ((rep["by_event"], EVENT_NAMES), (rep["by_spot"], SPOT_NAMES)):
        for k, g in groups.items():
            out[k] = f"{names.get(k, k)}: {_group(g)}, {_mean(g['trades'])}"
    if rep.get("trending"):
        #: THE SCAN'S MESSAGES (framing 109-spotting), counted apart from the watchlist's alerts
        n = rep["trending"]["sent"]
        out["trending"] = (f"trending: {n} message{'' if n == 1 else 's'} sent, "
                           f"{_pct(rep['trending']['opened'], 'opened within 1h')}")
    out["pace"] = f"{_pace(rep['month_pace'])}; the 30 days before the first alert {_pace(rep['before'])}"
    return out


def _spotting_said(address: str, month: str, kept: dict) -> list:
    """ONE ACCOUNT'S SPOTTING LINES BESIDE ITS MONTH END (VM-REQ-43): said once, then only a line whose figures changed,
    with the former (VM-REQ-42); no report for the month, nothing."""
    label = f"  {_short(address)} spotting, {dt.date.fromisoformat(month + '-01').strftime('%b %Y')}"
    if address in (kept.get("unread") or ()):
        return [f"{label}: not read (its report is unreadable)"]
    rep = (kept.get("reports") or {}).get(address)
    try:
        if not rep or rep.get("month") != month:
            return []
        new = spotting_report_lines(rep)
    except (AttributeError, KeyError, TypeError, ValueError):
        return [f"{label}: not read (a report of an unexpected shape)"]
    said = kept.setdefault("spotting_said", {})
    last = said.get(address) or {}
    former = last.get("lines") if last.get("month") == month else {}
    said[address] = {"month": month, "lines": new}
    return [f"{label}: {text}" if k not in former else f"{label} restated: {text}; was {former[k]}"
            for k, text in new.items() if former.get(k) != text]


def _month_end_said(address: str, month: str, today: dt.date, kept: dict) -> list:
    """ONE ACCOUNT'S MONTH-END LINE, from the records kept: said once, restated when its figures changed, or why it has
    none."""
    label, said = f"  {_short(address)} {_window_label(today)}", kept.setdefault("said", {})
    try:
        rec = (kept.get("records") or {}).get(address) or {}
        entry = (rec.get("months") or {}).get(month) or {}
        res = entry.get("current")
        new = _figures(res) if res else None
        former = (entry.get("superseded") or [{}])[-1].get("cause") if res else None
    except (AttributeError, TypeError, IndexError):
        return [f"{label}: not read (a record of an unexpected shape)"]
    if not res:
        #: EVALUATED WITHOUT A RESULT (correctness review of c130c57b): its window not computable under a cut history,
        #: or no trade closed before it — never said « no view »
        ended = int(dt.datetime.combine(today.replace(day=1), dt.time(), dt.timezone.utc).timestamp() * 1000)
        evaluated = isinstance(rec.get("through_ms"), int) and rec["through_ms"] >= ended
        return [f"{label}: " + ("no result (no trade closed before it, or its window not computable)" if evaluated
                                else "not recorded yet (no view of the account since the month end)")]
    last = said.get(address) or {}
    if last.get("month") == month and last.get("figures") == new:
        return []
    said[address] = {"month": month, "figures": new}
    if last.get("month") != month:
        return [f"{label}: {_said_figures(new)}"]
    return [f"{label} restated ({former or 'unknown'}): {_said_figures(new)}; was {_said_figures(last['figures'])}"]


def month_end_lines(today: "dt.date | None" = None, run=None, judge=None, cache: "Path | None" = None,
                    config: Path = SSH_CONFIG, now: "dt.datetime | None" = None,
                    timeout: float = MONTH_ENDS_TIMEOUT_S) -> str:
    """THE MONTH ENDS OF VINCENT'S ACCOUNTS FOR docs/PILOTAGE.md §1 (VM-REQ-42, AD-28): at the first session after a
    month end, each account's R with its « ± » and its sample, dollars beside; again when a later read differs from what
    was said (a restatement: the new figure, the former, the cause); a record without the month: no view since; a read
    that failed or that the guard asks for: its reason, no figure. Nothing otherwise. Spotting's lines beside each
    account's while its report exists for the month (`_spotting_said`)."""
    now = now or dt.datetime.now(dt.timezone.utc)
    today = today or now.date()
    cache = cache or MONTH_ENDS_CACHE
    try:
        kept = json.loads(cache.read_text())
        kept = kept if isinstance(kept, dict) else {}
    except (OSError, ValueError):
        kept = {}
    month = _month_key(today)
    #: NO READ WITHIN A DAY, OR THE FIRST SESSION OF A NEW MONTH: read again — once a day at most, but for that first
    #: session, which says the month end the day it ends (VM-REQ-42)
    if now.timestamp() - float(kept.get("tried_at") or 0) >= MONTH_ENDS_EVERY_S or kept.get("month") != month:
        if ssh_unavailable(run, config):
            return ""
        if timeout < 1:
            return ("Month ends on Mainnet: not read at this session start (its time spent before them); "
                    "read at the next one.")
        #: THE ATTEMPT KEPT BEFORE THE READ (adversarial review of c130c57b): a session start killed during it, or a
        #: record of an unexpected shape, never makes every start read Mainnet again
        kept.update(tried_at=now.timestamp(), month=month, reason="the read did not end")
        _keep_cache(cache, kept)
        got = read_month_ends(month, run, judge, config, timeout=timeout)
        kept.update(reason=got.get("reason"))
        if "records" in got:
            kept.update(records=got["records"], reports=got.get("reports"), unread=got.get("unread"))
    out = []
    if kept.get("reason"):
        out.append(f"  not read ({kept['reason']})")
    else:
        for address in OPERATOR_ACCOUNTS:
            out += _month_end_said(address, month, today, kept) + _spotting_said(address, month, kept)
    _keep_cache(cache, kept)
    if not out:
        return ""
    return "\n".join([MONTH_ENDS_HEAD] + out)


#: A PLAIN HEADER (pre-order review S3's readers, `98-pre-order-review-s3`): no code without its name, no French in an
#: English line; the figures are the last 30 trades', never a promise (docs/PILOTAGE.md §1)
MONTH_ENDS_HEAD = "Month ends on Mainnet:"


#: THE PRE-ORDER REVIEW'S WEEK AND MONTH (PRD 4.5, PO-REQ-98, PO-REQ-109; technical design 2.3.0, AD-81, AD-83): the
#: files the night writes for Vincent's person (deploy/person.json), their lines printed as written — each Monday the
#: week before, in the month's first seven days the month before —, read at most once a day by one quiet `cat`
REVIEW_DIR = "/var/lib/openinterests-mainnet/momentum-breakout/mainnet/coach/{person}/"
PERSON_FILE = Path(__file__).resolve().parents[1] / "deploy" / "person.json"
WATCHLIST_REPORT = ("/var/lib/openinterests-mainnet/momentum-breakout/mainnet/accounts/{address}/watchlist/"
                    "report-{month}.json")
REVIEW_CACHE = Path.home() / ".cache" / "openinterests" / "review-lines" / "read.json"
REVIEW_TIMEOUT_S = 6


def _person(path: Path = PERSON_FILE) -> "str | None":
    try:
        name = json.loads(path.read_text()).get("person")
    except (OSError, ValueError, AttributeError):
        return None
    return name if isinstance(name, str) and re.fullmatch(r"[a-z0-9-]{1,32}", name) else None


def review_names(today: dt.date) -> dict:
    """`{kind: name}` of the files due on `today`: the ISO week before from Monday to Wednesday (« 2026-W50 »: Monday's
    first, a night failed on Monday read on Tuesday — adversarial review of b1193d08), the month before in the month's
    first seven days (« 2026-11 »)."""
    out = {}
    if today.weekday() <= 2:
        year, week, _ = (today - dt.timedelta(days=today.weekday() + 7)).isocalendar()
        out["week"] = f"{year}-W{week:02d}"
    if today.day <= 7:
        out["month"] = (today.replace(day=1) - dt.timedelta(days=1)).strftime("%Y-%m")
    return out


def review_lines(today: "dt.date | None" = None, run=None, judge=None, cache: "Path | None" = None,
                 config: Path = SSH_CONFIG, timeout: float = REVIEW_TIMEOUT_S, person: "str | None" = None) -> tuple:
    """`(week lines, month lines)`, each a text or "": the files due and not said yet, read by one `cat` judged by the
    Mainnet guard; each file's lines said once. A file not written yet says nothing and is read again at the next
    session start while it is due (the week Monday to Wednesday, the month its first seven days); every due file read,
    not again that day; a read that fails says its reason."""
    today = today or dt.datetime.now(dt.timezone.utc).date()
    cache = cache or REVIEW_CACHE
    person = person or _person()
    due = review_names(today)
    try:
        kept = json.loads(cache.read_text())
        kept = kept if isinstance(kept, dict) else {}
    except (OSError, ValueError):
        kept = {}
    said = kept.setdefault("said", [])
    wanted = {k: n for k, n in due.items() if f"{k}-{n}" not in said}
    #: THE WATCHLIST'S MONTH OF VINCENT'S ACCOUNTS (agent watchlist, story 8.2; AW-REQ-56 to AW-REQ-61), in the same read,
    #: under the review's month; an account without one says nothing and holds nothing back
    lists = {f"watchlist-{a}-{due['month']}": WATCHLIST_REPORT.format(address=a, month=due["month"])
             for a in OPERATOR_ACCOUNTS if "month" in due}
    lists = {n: p for n, p in lists.items() if n not in said}
    if not (wanted or lists) or person is None or kept.get("tried") == today.isoformat():
        return "", ""
    if ssh_unavailable(run, config):
        return "", ""
    if timeout < 1:
        return "Review on Mainnet: not read at this session start (its time spent before it).", ""
    paths = [REVIEW_DIR.format(person=person) + f"{k}-{n}.json" for k, n in sorted(wanted.items())] + list(lists.values())
    try:
        got = mainnet_reads.cat(paths, quiet=True, connect=3, timeout=timeout, config=config, run=run, judged=judge)
    except mainnet_reads.Refused as exc:
        return f"Review on Mainnet: not read ({exc}).", ""
    except (subprocess.TimeoutExpired, OSError) as exc:
        return f"Review on Mainnet: not read ({type(exc).__name__}).", ""
    docs, text, at = {}, got.stdout or "", 0
    #: THE MACHINE UNREACHED (ssh's 255) OR A FILE NOT THERE YET (a session before the night ends): not tried today,
    #: the next session start reads again (review of b1193d08: a failed read taken for an absence lost the week)
    if getattr(got, "returncode", 0) == 255 and not text.strip():
        return "Review on Mainnet: not read (the machine unreached).", ""
    decoder = json.JSONDecoder()
    try:
        while text[at:].strip():
            at += len(text[at:]) - len(text[at:].lstrip())
            doc, at = decoder.raw_decode(text, at)
            if isinstance(doc, dict):
                docs[doc.get("name")] = doc
    except ValueError as exc:
        return f"Review on Mainnet: a file unreadable ({exc}).", ""
    out = {"week": "", "month": ""}
    for kind, name in wanted.items():
        doc = docs.get(name)
        if doc is None:
            continue
        lines = [str(x) for x in doc.get("lines") or ()]
        out[kind] = "\n".join(lines)
        said.append(f"{kind}-{name}")
    for name in lists:
        if name in docs:
            out["month"] = "\n".join(x for x in (out["month"], *map(str, docs[name].get("lines") or ())) if x)
            said.append(name)
    if all(n in docs for n in wanted.values()):
        kept["tried"] = today.isoformat()
    _keep_cache(cache, kept)
    return out["week"], out["month"]


def _keep_cache(cache: Path, kept: dict) -> None:
    try:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(kept))
    except OSError:
        pass


def ssh_unavailable(run, config: Path) -> bool:
    """No access kit on this Mac (a fresh clone, CI), and no runner given: nothing read, nothing said."""
    return run is None and not config.exists()


def said(today: "dt.date | None" = None, run=None, ssh=None) -> str:
    """At a session's start: a delivery left pending first, the fast releases awaiting the daily full proof, a rollback
    still marked, then yesterday and today so far, the daily full proof when it is red, the tests in quarantine,
    spotting's late sends and drops on Mainnet and the month ends of Vincent's accounts (`month_end_lines`; both read
    only by a real session, `run` not given, or when `ssh` is given)."""
    import time
    start = time.monotonic()
    today = today or dt.datetime.now(dt.timezone.utc).date()
    days = [today - dt.timedelta(days=1), today]
    runs = actions_minutes._load(actions_minutes.CACHE)["runs"]
    waiting = "\n".join(x for x in (left_closed(), pending(), unproven(), rolled_back()) if x)
    out = ((waiting + "\n") if waiting else "") + "The day's digest (what merged without asking, and why):\n" + digest(
        merged(days[0], run, timeout=5), runs, days)
    try:
        red = daily(run)
    except Exception as exc:                                # noqa: BLE001: said, never taken for a green
        red = f"Daily full proof: not read ({exc})."
    held = quarantine()
    try:
        spot = spotting(days, ssh) if run is None or ssh is not None else ""
    except Exception as exc:                                # noqa: BLE001: a line it cannot read never hides the digest
        spot = f"Spotting on Mainnet: not read ({type(exc).__name__})."
    try:
        #: WHAT IS LEFT OF THE SESSION START'S BUDGET (adversarial review of c130c57b: 8 + 5 + 5 + 8 + 6 s exceeded the
        #: hook's 30 s, and a killed hook says nothing at all): the month ends read within it, or at the next start
        left = SAID_BUDGET_S - (time.monotonic() - start) - 1
        months = month_end_lines(today, ssh, timeout=min(MONTH_ENDS_TIMEOUT_S, left)) \
            if run is None or ssh is not None else ""
    except Exception as exc:                                # noqa: BLE001: a line it cannot read never hides the digest
        months = f"Month ends on Mainnet: not read ({type(exc).__name__})."
    try:
        #: THE PRE-ORDER REVIEW'S WEEK, EACH MONDAY, AND ITS MONTH UNDER THE MONTH ENDS (PO-REQ-98, PO-REQ-109)
        left = SAID_BUDGET_S - (time.monotonic() - start) - 1
        week, month = review_lines(today, ssh, timeout=min(REVIEW_TIMEOUT_S, left)) \
            if run is None or ssh is not None else ("", "")
    except Exception as exc:                                # noqa: BLE001: a line it cannot read never hides the digest
        week, month = f"Review on Mainnet: not read ({type(exc).__name__}).", ""
    if month:
        months = (months or MONTH_ENDS_HEAD) + "\n" + month
    return out + ("\n" + red if red else "") + ("\n" + held if held else "") + ("\n" + spot if spot else "") + (
        "\n" + week if week else "") + ("\n" + months if months else "")


#: THE TESTS IN QUARANTINE (the lighter delivery circuit, Vincent 2026-12-15): out of every run, said until fixed
QUARANTINE = Path(__file__).resolve().parents[1] / "tests" / "quarantine.txt"


QUARANTINE_DAYS = 14


def quarantine(path: Path = QUARANTINE, today=None) -> str:
    """The tests out of every run (`<YYYY-MM-DD> <node id>`, 14 days, tests/conftest.py's rule), and those whose 14
    days are over, played again until their line is removed."""
    today = today or dt.datetime.now(dt.timezone.utc).date()
    try:
        lines = [x.strip() for x in path.read_text(encoding="utf-8").splitlines()
                 if x.strip() and not x.lstrip().startswith("#")]
    except OSError:
        return ""
    held, over = [], []
    for x in lines:
        m = re.match(r"(\d{4}-\d\d-\d\d)\s+(\S+)$", x)
        try:
            day = dt.date.fromisoformat(m.group(1)) if m else None
        except ValueError:
            day = None
        (held if day is not None and 0 <= (today - day).days <= QUARANTINE_DAYS else over).append(m.group(2) if m else x)
    out = []
    if held:
        out.append(f"Tests in quarantine, out of every run until fixed ({len(held)}, tests/quarantine.txt): "
                   + "; ".join(held[:5]) + (" …" if len(held) > 5 else ""))
    if over:
        out.append(f"Quarantine over ({QUARANTINE_DAYS} days, or no date), played again: fix them or remove their line "
                   f"({len(over)}): " + "; ".join(over[:5]) + (" …" if len(over) > 5 else ""))
    return "\n".join(out)


#: THE DELIVERY LEFT PENDING BY scripts/deliver.py (review 1 of the circuit, 2026-12-15)
PENDING = Path.home() / ".cache" / "openinterests" / "deliveries" / "PENDING.json"


def pending(path: "Path | None" = None) -> str:
    """A line when a delivery is pending; LOUD when its rollback failed (a release red on its full proof still served)."""
    path = path or PENDING
    try:
        text = path.read_text()
    except FileNotFoundError:
        return ""
    except OSError as exc:
        return f"A delivery may be pending ({path} unread: {exc}): `python3 scripts/deliver.py --resume`."
    try:
        got = json.loads(text)
        got = got if isinstance(got, dict) else {}
    except ValueError:
        got = {}
    sha, prev, state = str(got.get("sha", "?"))[:8], str(got.get("previous", "?"))[:8], got.get("state", "unread")
    if state == "rollback_failed":
        return (f"ROLLBACK FAILED: {sha} is still served on Mainnet after a red full proof; {prev} was to be put back "
                f"({got.get('why', '')}). `python3 scripts/deliver.py --resume` tries again; no delivery meanwhile.")
    return (f"A delivery is pending: {sha} ({got.get('lane', '?')} lane, {state}, since {got.get('since', '?')}); "
            "`python3 scripts/deliver.py --resume` continues it; no other delivery meanwhile.")


def proven_commits(logs: "Path | None" = None) -> set:
    """The commits whose full proof `scripts/deliver.py` read green (`proven_by` in its delivery logs)."""
    logs = logs or PENDING.parent
    got = set()
    for p in sorted(logs.glob("*.json")) if logs.is_dir() else ():
        try:
            log = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        by = log.get("proven_by") if isinstance(log, dict) else None
        if isinstance(by, dict) and SHA.fullmatch(str(by.get("commit") or "")):
            got.add(by["commit"])
    return got


def unproven(logs: "Path | None" = None) -> str:
    """THE FAST RELEASES SERVED AWAITING THE DAILY FULL PROOF (Vincent, 2026-12-17): their delivery logs marked
    `proof_due` by `scripts/deliver.py`, never rolled back; one line, from the logs alone (no GitHub reading)."""
    logs = logs or PENDING.parent
    due = []
    for p in sorted(logs.glob("*.json")) if logs.is_dir() else ():
        if not re.fullmatch(r"[0-9a-f]{40}", p.stem):
            continue
        try:
            log = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(log, dict) and log.get("proof_due") and not log.get("rolled_back"):
            due.append((str(log.get("installed") or log.get("served") or "?"), p.stem))
    if not due:
        return ""
    due.sort()
    return (f"Fast releases served awaiting the daily full proof ({len(due)}, the first installed {due[0][0]}): "
            + ", ".join(s[:8] for _t, s in due[:6]) + (" …" if len(due) > 6 else "")
            + ". `python3 scripts/deliver.py --resume` reads the daily run once it has ended: green proves them, red "
              "puts the last proven release back.")


def left_closed(logs: "Path | None" = None) -> str:
    """MAINNET READ CLOSED OR A SERVICE DOWN AFTER A SWAP (LEFT_CLOSED.json, `scripts/deliver.py --resume`; incident of
    2026-12-17, 13:17 UTC): LOUD until a `--resume` reads it open and up."""
    f = (logs or PENDING.parent) / "LEFT_CLOSED.json"
    try:
        got = json.loads(f.read_text())
    except FileNotFoundError:
        return ""
    except (OSError, ValueError):
        got = {}
    got = got if isinstance(got, dict) else {}
    return (f"MAINNET LEFT CLOSED OR A SERVICE DOWN, read {got.get('at', '?')} at the delivery of "
            f"{str(got.get('sha', '?'))[:8]}: {got.get('why', 'unread')}. Read it (`mainnet-env.sh inspect`); unless "
            "Vincent closed trading himself, say it to him. `python3 scripts/deliver.py --resume` reads it again.")


def rolled_back(logs: "Path | None" = None) -> str:
    """A FAST DELIVERY ROLLED BACK, while no full proof has been green since (ROLLED_BACK.json, `scripts/deliver.py`)."""
    f = (logs or PENDING.parent) / "ROLLED_BACK.json"
    try:
        got = json.loads(f.read_text())
    except FileNotFoundError:
        return ""
    except (OSError, ValueError):
        got = {}
    got = got if isinstance(got, dict) else {}
    return (f"A fast delivery was rolled back ({str(got.get('sha', '?'))[:8]}, {got.get('at', '?')}; "
            f"{str(got.get('previous', '?'))[:8]} put back): the next delivery takes the capital lane.")


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    day = (dt.date.fromisoformat(argv[1]) if argv[:1] == ["--day"] and len(argv) > 1
           else dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=1))
    try:
        prs = merged(day)
    except Exception as exc:                                # noqa: BLE001 — said, never taken for an empty day
        print(f"The merged PRs could not be read ({exc}): the digest of {day} is not said.")
        return 2
    print(digest(prs, actions_minutes._load(actions_minutes.CACHE)["runs"], [day]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
