#!/usr/bin/env python3
"""GITHUB ACTIONS SPENDING, MEASURED AND SAID (Vincent, 2026-11-21: « C'est pas possible de payer 50€ d'actions GitHub en
10 jours » ; « Le coût de GitHub Actions doit être maîtrisé »). Every job of every run, its minutes rounded up as GitHub
bills them, kept in a cache each call completes. IT OBSERVES AND EXPLAINS, IT DECIDES NOTHING (CI budget, CADRAGE-r3
§2.3–2.4; Vincent, 2026-11-26: GitHub's budget for Actions alerts at 75 % and 90 %, it never stops usage).

    python3 scripts/actions_minutes.py            the month: billed minutes, the last five days' pace, the projection
    python3 scripts/actions_minutes.py said       one line, within 12 s — the SessionStart hook's; « ≈ »: from its cursor
    python3 scripts/actions_minutes.py pr <n>     the minutes a PR's runs billed — `merge_when_green.sh` says them
    python3 scripts/actions_minutes.py pr <n> <head>  PR and exact-head totals (tests workflow, all attempts)
    python3 scripts/actions_minutes.py budget     the month against its share of the 3,000 by today; exit 1 when over,
                                                  2 when the reading is incomplete (INDETERMINATE)
    python3 scripts/actions_minutes.py bill       the counter against GitHub's bill of the month (the `user` scope);
                                                  exit 1 beyond 5 % apart; the scope missing is said, never a failure

THE READING (CADRAGE-r3 §2.4): outside the short one, each reading lists the runs created in the last 35 days and at
least 31 days before the month began (a run can be re-run for 30) and reads again the jobs of any run whose attempt or update changed; a job's minutes go to the month
of its own start, attempt by attempt (`jobs?filter=all`); a reading that misses a run is INDETERMINATE — neither « within
the budget » nor « over ». Billing as read from the account's own bill (2026-11-21: $50.05 reached near 11,300
minutes): 3,000 minutes included a month, then $0.006 a Linux minute — an inference, said as such. Nothing here changes a
setting; a read that fails is said, never taken for zero."""
from __future__ import annotations

import concurrent.futures as cf
import datetime as dt
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

REPO = "vsalamand/openinterests"
OWNER = REPO.split("/")[0]
CACHE = Path(os.environ.get("OI_ACTIONS_CACHE") or Path.home() / ".cache/openinterests/actions/jobs.json")
INCLUDED, RATE = 3000, 0.006
#: A RUN CAN BE RE-RUN FOR 30 DAYS: the full reading lists 35, and every run created up to 31 days before the month
WINDOW_DAYS = 35
#: THE COUNTER AGAINST THE BILL: beyond this, the counter says itself not reliable
BILL_GAP = 0.05


def _gh(path: str, q: str, timeout: float = 30) -> list:
    out = subprocess.run(["gh", "api", "--paginate", path, "--jq", q], capture_output=True, text=True, timeout=timeout)
    if out.returncode:
        raise RuntimeError(out.stderr.strip()[:200])
    return [json.loads(x) for x in out.stdout.splitlines() if x.strip()]


def _today() -> dt.date:
    return dt.datetime.now(dt.timezone.utc).date()


def billed(job: dict) -> int:
    """A job's minutes as GitHub bills them: its duration rounded up to the minute; unfinished, none yet."""
    if not job.get("started_at") or not job.get("completed_at"):
        return 0
    f = lambda s: dt.datetime.fromisoformat(s.replace("Z", "+00:00"))  # noqa: E731
    sec = (f(job["completed_at"]) - f(job["started_at"])).total_seconds()
    return math.ceil(sec / 60) if sec > 0 else 0


def _load(cache: Path) -> dict:
    try:
        return json.loads(cache.read_text())
    except (OSError, ValueError):
        return {"runs": {}}


def collect(cache: "Path | None" = None, *, budget_s: float = 600, since: str = "2026-11-01", short: bool = False,
            today: "dt.date | None" = None) -> tuple:
    """The cache completed within `budget_s`: `(runs, complete)` — `runs` {id: run with its jobs' billed minutes}.
    `short`: from the cursor (the oldest run not read whole, else the newest known) — fast, approximate; otherwise the
    last 35 days listed, any run new, unfinished, re-run or updated read again."""
    cache = cache or CACHE
    data, start = _load(cache), time.monotonic()
    runs = data["runs"]
    if short:
        #: FROM THE OLDEST RUN NOT YET READ WHOLE (Codex on d8784c95): never past a run a former call could not read
        pending = [r["created_at"] for r in runs.values() if not r.get("done")]
        known = [r["created_at"] for r in runs.values() if r.get("done")]
        after = (min(pending) if pending else max(known) if known else since)[:10]
    else:
        #: THE LAST 35 DAYS, AND AT LEAST 31 BEFORE THE MONTH MEASURED BEGAN (Codex code review of 09f88092): a run created
        #: before that window and re-run this month, within its 30 days, is billed this month
        day = today or _today()
        after = str(min(day - dt.timedelta(days=WINDOW_DAYS), day.replace(day=1) - dt.timedelta(days=31)))
    listed = _gh(f"repos/{REPO}/actions/runs?created=>={after}&per_page=100",
                 ".workflow_runs[] | {id, name, event, head_branch, head_sha, created_at, updated_at, status, run_attempt}",
                 timeout=max(5, budget_s))

    def stale(r) -> bool:
        kept = runs.get(str(r["id"]))
        #: A RUN RE-RUN KEEPS ITS ID AND ADDS JOBS (Codex on d8784c95): read again when its attempt or update changed
        return not (kept and kept.get("done") and kept.get("run_attempt", 1) >= r.get("run_attempt", 1)
                    and (short or kept.get("updated_at") == r.get("updated_at")))
    todo = [r for r in listed if stale(r)]
    complete = True

    def jobs(r):
        left = budget_s - (time.monotonic() - start)
        if left <= 1:
            return r, None
        try:
            return r, _gh(f"repos/{REPO}/actions/runs/{r['id']}/jobs?filter=all&per_page=100",
                          ".jobs[] | {name, conclusion, started_at, completed_at}", timeout=left)
        except Exception:                                # noqa: BLE001 — read next time, never taken for zero
            return r, None
    with cf.ThreadPoolExecutor(8) as ex:
        for r, js in ex.map(jobs, todo):
            if js is None:
                complete = False
                #: KEPT AS NOT READ, so that the next call starts from it
                runs.setdefault(str(r["id"]), dict(r, done=False, jobs=[]))["done"] = False
                continue
            runs[str(r["id"])] = dict(r, done=r["status"] == "completed",
                                      jobs=[{"name": j["name"], "conclusion": j["conclusion"], "min": billed(j),
                                             "started_at": j.get("started_at")} for j in js])
    cache.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache.with_suffix(".tmp")
    tmp.write_text(json.dumps({"runs": runs}))
    tmp.replace(cache)
    return runs, complete


def per_day(runs: dict) -> dict:
    """The billed minutes of each day: each job on the day it STARTED (a re-run is billed when it ran), else its run's."""
    out = {}
    for r in runs.values():
        for j in r.get("jobs") or ():
            day = (j.get("started_at") or r["created_at"])[:10]
            out[day] = out.get(day, 0) + j["min"]
    return out


def summary(runs: dict, today: "dt.date | None" = None) -> dict:
    """The month's billed minutes, the last five days' pace and the month's projection, with their cost."""
    today = today or _today()
    month = today.strftime("%Y-%m")
    days = per_day(runs)
    mtd = sum(v for d, v in days.items() if d.startswith(month) and d <= str(today))
    last5 = [days.get(str(today - dt.timedelta(days=k)), 0) for k in range(1, 6)]
    pace = sum(last5) / 5
    days_in = (dt.date(today.year + today.month // 12, today.month % 12 + 1, 1) - dt.timedelta(days=1)).day
    projected = mtd + pace * (days_in - today.day + 1)
    #: THE MONTH'S SHARE, DAY BY DAY (Vincent, 2026-11-26: « rester dans le quota » — the 3,000 included, shared out
    #: evenly): what the month may have spent by the end of today, and today's own spending
    prorata = INCLUDED * today.day / days_in
    return {"month": month, "mtd": mtd, "pace": pace, "projected": projected,
            "cost_mtd": max(0, mtd - INCLUDED) * RATE, "cost_projected": max(0, projected - INCLUDED) * RATE,
            "daily": INCLUDED / days_in, "prorata": prorata, "today": days.get(str(today), 0),
            "over": mtd > prorata}


def line(s: dict, complete: bool = True, approx: bool = False) -> str:
    """One line. Incomplete: INDETERMINATE, no verdict; approximate (the short reading): « ≈ »."""
    if not complete:
        return (f"GitHub Actions, {s['month']}: INDETERMINATE — some runs were not read; ≥ {s['mtd']:,} billed min so "
                f"far, no verdict against the budget (`python3 scripts/actions_minutes.py budget` reads again).")
    a = "≈ " if approx else ""
    warn = " — ABOVE the 3,000 included: group related PRs, no CI on drafts" if s["projected"] > INCLUDED else ""
    budget = (f" Budget: {a}{s['today']:,} min today of ~{s['daily']:.0f} a day; the month {a}{s['mtd']:,} of "
              f"{s['prorata']:,.0f} allowed by today — {'OVER BUDGET' if s['over'] else 'within'}.") if "daily" in s else ""
    return (f"GitHub Actions, {s['month']}: {a}{s['mtd']:,} billed min so far (~${s['cost_mtd']:.0f} beyond the included), "
            f"{s['pace']:,.0f} a day over the last five days, ~{s['projected']:,.0f} projected (~${s['cost_projected']:.0f})"
            f"{warn}{' (from the cursor: a re-run of an older run is read by the full reading)' if approx else ''}; "
            f"no spending is authorised beyond the budget (Vincent, 2026-11-21).{budget}")


def pr_minutes(branch: str, runs: dict, *, head: "str | None" = None) -> int:
    return sum(j["min"] for r in runs.values() if r.get("head_branch") == branch
               and (head is None or (r.get("name") == "tests" and r.get("head_sha") == head))
               for j in r.get("jobs") or ())


def bill(today: "dt.date | None" = None) -> int:
    """THE COUNTER AGAINST THE BILL (CADRAGE-r3 §2.4): GitHub's billed Actions minutes of the month, by day
    (`GET /users/{user}/settings/billing/usage`), against this counter's; beyond 5 % apart, the counter is NOT RELIABLE
    (exit 1). The token without the `user` scope cannot read it: said, exit 0 — granting it is Vincent's gesture."""
    today = today or _today()
    got = subprocess.run(["gh", "api", f"/users/{OWNER}/settings/billing/usage?year={today.year}&month={today.month}"],
                         capture_output=True, text=True)
    if got.returncode != 0:
        why = got.stderr.strip()[:200]
        scope = ' — the token lacks the "user" scope (granting it is Vincent\'s gesture: `gh auth refresh -s user`)' \
            if "scope" in why else ""
        print(f"GitHub's bill not read ({why}){scope}; the counter is ours, not the bill.")
        return 0
    try:
        items = json.loads(got.stdout or "{}").get("usageItems") or []
    except ValueError:
        print("GitHub's bill not read (not JSON); the counter is ours, not the bill.")
        return 0
    month = today.strftime("%Y-%m")
    billed_min = sum(float(i.get("quantity") or 0) for i in items
                     if str(i.get("product", "")).lower() == "actions" and str(i.get("unitType", "")).lower() == "minutes"
                     and str(i.get("date", "")).startswith(month)
                     and i.get("repositoryName", REPO) in (REPO, REPO.split("/")[1]))
    runs, complete = collect(budget_s=120, today=today)
    counted = sum(v for d, v in per_day(runs).items() if d.startswith(month) and d <= str(today))
    gap = abs(counted - billed_min) / billed_min if billed_min else (0.0 if not counted else 1.0)
    said = (f"GitHub Actions, {month}: {billed_min:,.0f} billed by GitHub, {counted:,} counted here "
            f"({gap:.1%} apart){'' if complete else ', the counter INDETERMINATE'}")
    if gap > BILL_GAP:
        print(f"{said} — the counter is NOT RELIABLE beyond {BILL_GAP:.0%}")
        return 1
    print(said)
    return 0


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["said"]:
        try:
            runs, complete = collect(budget_s=12, short=True)
            print(line(summary(runs), complete, approx=True))
        except Exception as exc:                         # noqa: BLE001 — a session is never blocked by this
            print(f"GitHub Actions spending not read ({exc}); `python3 scripts/actions_minutes.py` reads it.")
        return 0
    if argv[:1] == ["budget"]:
        #: EXIT 1 WHEN THE MONTH SPENT MORE THAN ITS SHARE BY TODAY, 2 WHEN IT CANNOT BE SAID — what the merge script and
        #: the DORA read. It observes and explains, it decides nothing (CADRAGE-r3 §2.3)
        runs, complete = collect(budget_s=60)
        s = summary(runs)
        print(line(s, complete))
        if not complete:
            return 2
        return 1 if s["over"] else 0
    if argv[:1] == ["bill"]:
        return bill()
    if argv[:1] == ["pr"] and len(argv) in (2, 3):
        branch = subprocess.run(["gh", "pr", "view", argv[1], "--json", "headRefName", "-q", ".headRefName"],
                                capture_output=True, text=True).stdout.strip()
        runs, complete = collect(budget_s=60)
        if len(argv) == 3:
            if not branch or not complete:
                return 2
            head_minutes = pr_minutes(branch, runs, head=argv[2])
            if not head_minutes:
                return 2  # the run's jobs are not visible yet
            print(pr_minutes(branch, runs), head_minutes)
        else:
            print(pr_minutes(branch, runs))
        return 0
    runs, complete = collect()
    print(line(summary(runs), complete))
    return 0


if __name__ == "__main__":
    sys.exit(main())
