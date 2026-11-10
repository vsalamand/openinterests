"""THE FIVE DORA LINES OF A WEEK (docs/LIVRAISON.md, « DORA »), from the sources it names and no other: the merged PRs
and their commits (`gh pr list`), their `tests.yml` runs (`gh run list`), the merges on main. A figure that cannot be
computed is printed « unknown », never zero.

    python scripts/dora_week.py [--until 2026-11-10] [--days 7]

Change Lead Time is measured to the merge on main (the environment of a change without capital); a deploy to the VPS
is not journaled on GitHub, so its time is not counted here. A PR is a fix of an earlier one when its title says
fix/correct/revert; rework, a PR with more than one non-cancelled tests run."""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import subprocess
from datetime import datetime, timedelta, timezone


def gh(*args):
    return json.loads(subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout or "[]")


def _t(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def _h(x: float) -> str:
    return f"{x:.1f} h" if x >= 1 else f"{x * 60:.0f} min"


def week(until: datetime, days: int) -> list:
    since = until - timedelta(days=days)
    span = f"merged:{since.date().isoformat()}..{(until - timedelta(days=1)).date().isoformat()}"
    prs = [p for p in gh("pr", "list", "--state", "merged", "--search", span, "--limit", "100", "--json",
                         "number,title,mergedAt,headRefName")
           if since <= _t(p["mergedAt"]) < until]
    for p in prs:
        p["commits"] = gh("pr", "view", str(p["number"]), "--json", "commits")["commits"]
    leads, fixes, reworked = [], [], 0
    for p in prs:
        firsts = [_t(c["committedDate"]) for c in p["commits"] if c.get("committedDate")]
        if firsts:
            leads.append((_t(p["mergedAt"]) - min(firsts)).total_seconds() / 3600)
        if re.search(r"\b(fix|fixes|correct|revert)", p["title"], re.I):
            fixes.append(p)
        runs = gh("run", "list", "--workflow", "tests.yml", "--branch", p["headRefName"], "--limit", "30",
                  "--json", "conclusion,status")
        if len([r for r in runs if r.get("conclusion") != "cancelled"]) > 1:
            reworked += 1
    n = len(prs)
    lead = (f"median {_h(statistics.median(leads))}, p90 {_h(sorted(leads)[math.ceil(0.9 * len(leads)) - 1])} "
            f"over {len(leads)} PRs" if leads else "unknown")
    return [f"Change Lead Time (first commit → merge on main): {lead}",
            f"Deployment Frequency: {n} merges on main in {days} days",
            f"Change Fail Rate: {f'{len(fixes) / n:.0%} ({len(fixes)} of {n} PRs fix an earlier one)' if n else 'unknown'}",
            "Failed Deployment Recovery Time: unknown (the fixed PR is not named in a machine-readable way)",
            f"Deployment Rework Rate: {f'{reworked / n:.0%} ({reworked} of {n} PRs ran tests more than once)' if n else 'unknown'}"]


def main(argv=None) -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--until", default=datetime.now(timezone.utc).date().isoformat())
    a.add_argument("--days", type=int, default=7)
    x = a.parse_args(argv)
    until = datetime.fromisoformat(x.until).replace(tzinfo=timezone.utc) + timedelta(days=1)
    for line in week(until, x.days):
        print("-", line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
