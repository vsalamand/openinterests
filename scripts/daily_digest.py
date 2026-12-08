#!/usr/bin/env python3
"""THE DAY'S MERGES, SAID AFTER THEM (Vincent's « Ok » of 2026-11-27 on reviews/73 §4–§5, item 6: the agent merges
alone what a revert undoes, « puis un résumé du jour »). It replaces the ratification before a merge for everything
outside Vincent's column: what merged, why — each PR's **Result.** line, as `scripts/pr_says.py` required it — and the
GitHub Actions minutes each one billed.

    python3 scripts/daily_digest.py [--day YYYY-MM-DD]      one UTC day (default: yesterday)

No scheduler: `scripts/session_rules.py` prints it at each session's start (yesterday and today so far). It reads
`gh pr list` only; the minutes come from the counter's cache (`scripts/actions_minutes.py`), never a new reading, so a
session start stays short — a PR not yet counted says « minutes not counted yet », never zero. Python 3.9: the Mac's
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

#: THE RESULT LINE AS `pr_says.py` READS IT: its words up to a blank line or the next label
RESULT = re.compile(r"\*\*Result\.?\*\*\.?(.*?)(?=\n\s*\n|\n\s*\*\*[A-Z]|\Z)", re.S)
WIDTH = 160


def merged(since: dt.date, run=None, timeout: float = 10) -> list:
    """The PRs merged on or after `since` (UTC), oldest first. Raises when gh cannot say: never an empty day."""
    got = (run or subprocess.run)(["gh", "pr", "list", "--state", "merged", "--search", f"merged:>={since.isoformat()}", "--limit", "100",
               "--json", "number,title,body,headRefName,mergedAt"], capture_output=True, text=True, timeout=timeout)
    if got.returncode != 0:
        raise RuntimeError((got.stderr or "gh failed").strip()[:200])
    return sorted(json.loads(got.stdout or "[]"), key=lambda p: p.get("mergedAt") or "")


def result(body: str) -> str:
    m = RESULT.search(body or "")
    said = re.sub(r"\s+", " ", m.group(1)).strip() if m else ""
    if not said:
        return "(no Result line)"
    return said if len(said) <= WIDTH else said[:WIDTH - 1].rstrip() + "…"


def minutes(branch: str, runs: dict) -> "int | None":
    """Billed minutes of the branch's runs in the counter's cache; None when the cache has none of them yet."""
    if not any(r.get("head_branch") == branch for r in runs.values()):
        return None
    return actions_minutes.pr_minutes(branch, runs)


def digest(prs: list, runs: dict, days: list) -> str:
    """The lines of each day of `days`, its PRs and their minutes, then the total."""
    out = []
    for day in days:
        of_day = [p for p in prs if (p.get("mergedAt") or "")[:10] == day.isoformat()]
        out.append(f"Merged on {day.isoformat()} (UTC): {len(of_day) or 'nothing'}")
        total, unknown = 0, 0
        for p in of_day:
            m = minutes(p.get("headRefName") or "", runs)
            total += m or 0
            unknown += m is None
            billed = "minutes not counted yet" if m is None else f"{m} min billed"
            out.append(f"  #{p['number']} — {result(p.get('body'))} — {billed}")
        if of_day:
            out.append(f"  Actions: {total} min billed by these PRs" + (f", {unknown} not counted yet" if unknown else ""))
    return "\n".join(out)


def weekly(run=None, timeout: float = 5) -> str:
    """THE WEEKLY NET, SAID WHEN RED (framing 89-livraison-continue, Vincent 2026-12-08: « un rouge se corrige en
    priorité et se dit dans le résumé du jour »): the last scheduled run of `browser-nightly.yml` on main, one line when
    it ended other than a success; nothing when green or still running; unread, said so."""
    got = (run or subprocess.run)(["gh", "run", "list", "--workflow", "browser-nightly.yml", "--event", "schedule",
                                   "--branch", "main", "--limit", "1", "--json",
                                   "databaseId,status,conclusion,headSha,createdAt"],
                                  capture_output=True, text=True, timeout=timeout)
    if got.returncode != 0:
        return f"Weekly full proof: not read ({(got.stderr or 'gh failed').strip()[:120]})."
    runs = json.loads(got.stdout or "[]")
    if not runs or runs[0].get("status") != "completed" or runs[0].get("conclusion") == "success":
        return ""
    r = runs[0]
    return (f"Weekly full proof RED, fix it first: run {r.get('databaseId')} on {str(r.get('headSha'))[:8]} "
            f"({r.get('createdAt', '')[:10]}, {r.get('conclusion')}): `gh run view {r.get('databaseId')} --log-failed`.")


def said(today: "dt.date | None" = None, run=None) -> str:
    """At a session's start: yesterday and today so far, then the weekly full proof when it is red."""
    today = today or dt.datetime.now(dt.timezone.utc).date()
    days = [today - dt.timedelta(days=1), today]
    runs = actions_minutes._load(actions_minutes.CACHE)["runs"]
    out = "The day's digest (what merged without asking, and why):\n" + digest(merged(days[0], run, timeout=5), runs, days)
    try:
        red = weekly(run)
    except Exception as exc:                                # noqa: BLE001: said, never taken for a green
        red = f"Weekly full proof: not read ({exc})."
    return out + ("\n" + red if red else "")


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
