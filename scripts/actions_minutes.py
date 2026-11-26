#!/usr/bin/env python3
"""GITHUB ACTIONS SPENDING, MEASURED AND SAID (Vincent, 2026-11-21: « C'est pas possible de payer 50€ d'actions GitHub en
10 jours » ; « Le coût de GitHub Actions doit être maîtrisé »). Every job of every run, its minutes rounded up as GitHub
bills them, kept in a cache that each call completes with the runs since its last one.

    python3 scripts/actions_minutes.py            the month: billed minutes, the last five days' pace, the projection
    python3 scripts/actions_minutes.py said       one line, within a time budget — the SessionStart hook's
    python3 scripts/actions_minutes.py pr <n>     the minutes a PR's runs billed — `merge_when_green.sh` says them
    python3 scripts/actions_minutes.py budget [--apply]  the month against its share of the 3,000 by today; exit 1 when
                                                  over; --apply sets the CI_ECONOMY variable that tests.yml reads

Billing as read from the account's own bill (2026-11-21: $50.05 reached near 11,300 minutes): 3,000 minutes included a
month, then $0.006 a Linux minute — an inference, said as such. Nothing here changes a setting; a read that fails is
said, never taken for zero."""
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
CACHE = Path(os.environ.get("OI_ACTIONS_CACHE") or Path.home() / ".cache/openinterests/actions/jobs.json")
INCLUDED, RATE = 3000, 0.006


def _gh(path: str, q: str, timeout: float = 30) -> list:
    out = subprocess.run(["gh", "api", "--paginate", path, "--jq", q], capture_output=True, text=True, timeout=timeout)
    if out.returncode:
        raise RuntimeError(out.stderr.strip()[:200])
    return [json.loads(x) for x in out.stdout.splitlines() if x.strip()]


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


def collect(cache: "Path | None" = None, *, budget_s: float = 600, since: str = "2026-11-01") -> tuple:
    """The cache completed with the runs it lacks, within `budget_s`: `(runs, complete)` — `runs` {id: run with its
    jobs' billed minutes}; a run still going is read again next time."""
    cache = cache or CACHE
    data, start = _load(cache), time.monotonic()
    runs = data["runs"]
    #: FROM THE OLDEST RUN NOT YET READ WHOLE (Codex on d8784c95): never past a run a former call could not read
    pending = [r["created_at"] for r in runs.values() if not r.get("done")]
    known = [r["created_at"] for r in runs.values() if r.get("done")]
    after = (min(pending) if pending else max(known) if known else since)[:10]
    listed = _gh(f"repos/{REPO}/actions/runs?created=>={after}&per_page=100",
                 ".workflow_runs[] | {id, name, event, head_branch, head_sha, created_at, status, run_attempt}",
                 timeout=max(5, budget_s))
    #: A RUN RE-RUN KEEPS ITS ID AND ADDS JOBS (Codex on d8784c95): read again when its attempt is newer
    todo = [r for r in listed if not (str(r["id"]) in runs and runs[str(r["id"])].get("done")
                                      and runs[str(r["id"])].get("run_attempt", 1) >= r.get("run_attempt", 1))]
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
                                      jobs=[{"name": j["name"], "conclusion": j["conclusion"], "min": billed(j)} for j in js])
    cache.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache.with_suffix(".tmp")
    tmp.write_text(json.dumps({"runs": runs}))
    tmp.replace(cache)
    return runs, complete


def summary(runs: dict, today: "dt.date | None" = None) -> dict:
    """The month's billed minutes, the last five days' pace and the month's projection, with their cost."""
    today = today or dt.datetime.now(dt.timezone.utc).date()
    month = today.strftime("%Y-%m")
    per_day = {}
    for r in runs.values():
        day = r["created_at"][:10]
        per_day[day] = per_day.get(day, 0) + sum(j["min"] for j in r.get("jobs") or ())
    mtd = sum(v for d, v in per_day.items() if d.startswith(month))
    last5 = [per_day.get(str(today - dt.timedelta(days=k)), 0) for k in range(1, 6)]
    pace = sum(last5) / 5
    days_in = (dt.date(today.year + today.month // 12, today.month % 12 + 1, 1) - dt.timedelta(days=1)).day
    projected = mtd + pace * (days_in - today.day + 1)
    #: THE MONTH'S BUDGET, DAY BY DAY (Vincent, 2026-11-26: « rester dans le quota » — the 3,000 included, shared out
    #: evenly): what the month may have spent by the end of today, and today's own spending
    prorata = INCLUDED * today.day / days_in
    return {"month": month, "mtd": mtd, "pace": pace, "projected": projected,
            "cost_mtd": max(0, mtd - INCLUDED) * RATE, "cost_projected": max(0, projected - INCLUDED) * RATE,
            "daily": INCLUDED / days_in, "prorata": prorata, "today": per_day.get(str(today), 0),
            "over": mtd > prorata}


def line(s: dict, complete: bool = True) -> str:
    warn = " — ABOVE the 3,000 included: group related PRs, no suite on drafts or `stop` PRs" if s["projected"] > INCLUDED else ""
    budget = (f" Budget: {s['today']:,} min today of ~{s['daily']:.0f} a day; the month {s['mtd']:,} of "
              f"{s['prorata']:,.0f} allowed by today — {'OVER BUDGET' if s['over'] else 'within'}.") if "daily" in s else ""
    return (f"GitHub Actions, {s['month']}: {s['mtd']:,} billed min so far (~${s['cost_mtd']:.0f} beyond the included), "
            f"{s['pace']:,.0f} a day over the last five days, ~{s['projected']:,.0f} projected (~${s['cost_projected']:.0f})"
            f"{warn}{'' if complete else ' (some runs not read yet)'}; no spending is authorised beyond the budget "
            f"(Vincent, 2026-11-21).{budget}")


def pr_minutes(branch: str, runs: dict) -> int:
    return sum(j["min"] for r in runs.values() if r.get("head_branch") == branch for j in r.get("jobs") or ())


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["said"]:
        try:
            runs, complete = collect(budget_s=12)
            print(line(summary(runs), complete))
        except Exception as exc:                         # noqa: BLE001 — a session is never blocked by this
            print(f"GitHub Actions spending not read ({exc}); `python3 scripts/actions_minutes.py` reads it.")
        return 0
    if argv[:1] == ["budget"]:
        #: EXIT 1 WHEN THE MONTH SPENT MORE THAN ITS SHARE BY TODAY — what the merge script and the DORA read.
        #: `--apply`: THE POLICY BEFORE THE NEXT SPENDING (Codex framing review, 2026-11-26: a budget only said after the
        #: fact changes nothing) — the repository variable CI_ECONOMY on when over, off when within; tests.yml reads it
        #: (journeys of a PR wait for the night unless orders, accounts or execution change). A read that fails or is
        #: incomplete changes nothing and says so.
        runs, complete = collect(budget_s=60)
        s = summary(runs)
        print(line(s, complete))
        if "--apply" in argv:
            if not complete:
                print("CI_ECONOMY unchanged: the month's runs were not all read")
            else:
                want = "on" if s["over"] else "off"
                got = subprocess.run(["gh", "variable", "set", "CI_ECONOMY", "--repo", REPO, "--body", want],
                                     capture_output=True, text=True)
                print(f"CI_ECONOMY {want}" if got.returncode == 0 else f"CI_ECONOMY not set ({got.stderr.strip()[:120]})")
        return 1 if s["over"] else 0
    if argv[:1] == ["pr"] and len(argv) == 2:
        branch = subprocess.run(["gh", "pr", "view", argv[1], "--json", "headRefName", "-q", ".headRefName"],
                                capture_output=True, text=True).stdout.strip()
        runs, _ = collect(budget_s=60)
        print(pr_minutes(branch, runs))
        return 0
    runs, complete = collect()
    print(line(summary(runs), complete))
    return 0


if __name__ == "__main__":
    sys.exit(main())
