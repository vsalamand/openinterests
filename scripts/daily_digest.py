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


def weekly(run=None, timeout: float = 5) -> str:
    """THE WEEKLY NET, SAID WHEN RED (framing 89-livraison-continue, Vincent 2026-12-08: « un rouge se corrige en
    priorité et se dit dans le résumé du jour »): the last scheduled run of `browser-nightly.yml` on main, one line when
    it ended other than a success; nothing when green or still running; unread, said so. A FULL PROOF THAT PASSED AFTER
    IT ON ITS COMMIT OR A DESCENDANT OF IT (`descends`; the commit its title names, else its head), whatever started it,
    played every test again: the red is no longer said (framing 91, lot 3: run 47008432729 of 2026-12-03 was said at
    every session's start after twenty green full proofs on main; review of c0242f11: `deliver.py --sha` proves older
    commits of main too)."""
    got = (run or subprocess.run)(["gh", "run", "list", "--workflow", "browser-nightly.yml", "--branch", "main",
                                   "--limit", "40", "--json",
                                   "databaseId,status,conclusion,headSha,createdAt,event,displayTitle"],
                                  capture_output=True, text=True, timeout=timeout)
    if got.returncode != 0:
        return f"Weekly full proof: not read ({(got.stderr or 'gh failed').strip()[:120]})."
    every = sorted(json.loads(got.stdout or "[]"), key=lambda r: r.get("createdAt") or "", reverse=True)
    runs = [r for r in every if r.get("event", "schedule") == "schedule"]
    if not runs or runs[0].get("status") != "completed" or runs[0].get("conclusion") == "success":
        return ""
    r = runs[0]
    if any(x.get("conclusion") == "success" and (x.get("createdAt") or "") > (r.get("createdAt") or "")
           and descends(proven(x), str(r.get("headSha") or "")) for x in every):
        return ""
    #: A DUPLICATE REFUSED (run 49356153760, 2026-12-14): a relaunch whose inputs did not change refuses itself and ends
    #: in failure; a green full proof of that exact commit, before it as well, already answers for it
    if any(x.get("conclusion") == "success" and x is not r and proven(x) == proven(r) for x in every):
        return ""
    return (f"Weekly full proof RED, fix it first: run {r.get('databaseId')} on {str(r.get('headSha'))[:8]} "
            f"({r.get('createdAt', '')[:10]}, {r.get('conclusion')}): `gh run view {r.get('databaseId')} --log-failed`.")


#: SPOTTING'S RUNS ON MAINNET (epic-spotting-notifications, technical design AD-19), read over SSH with the deliveries'
#: access, a few seconds at most: the sends past :12 and the events dropped or refused, said here
SSH_CONFIG = Path.home() / ".cache" / "openinterests" / "mainnet-gestes" / "acces" / "ssh_config"
SPOTTING_RUNS = "/var/lib/openinterests-mainnet/momentum-breakout/spotting/runs-{day}.jsonl"


def _hhmm(ms) -> str:
    return dt.datetime.fromtimestamp(int(ms) / 1000, dt.timezone.utc).strftime("%H:%M")


def spotting(days: list, ssh=None, config: Path = SSH_CONFIG, now: "dt.datetime | None" = None) -> str:
    """Spotting on Mainnet over `days`: the hours it did not run, the runs that failed or read a market not, each
    message sent after :12 and each event dropped or refused, with its reason; « » when it ran clean; « not read »
    when the machine did not answer."""
    now = now or dt.datetime.now(dt.timezone.utc)
    if ssh is None and not config.exists():
        return ""
    paths = " ".join(SPOTTING_RUNS.format(day=d.isoformat()) for d in days)
    try:
        got = (ssh or subprocess.run)(["ssh", "-F", str(config), "-o", "BatchMode=yes", "-o", "ConnectTimeout=4", "mnew",
                                       f"cat {paths} 2>/dev/null; true"], capture_output=True, text=True, timeout=8)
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
    if not late and not out:
        return ""
    sent = sum(int(r.get("sent") or 0) for r in runs)
    return (f"Spotting on Mainnet ({len(runs)} runs, {sent} sent): "
            + "; ".join(([f"sent after :12: {', '.join(late)}"] if late else []) + out) + ".")


def said(today: "dt.date | None" = None, run=None, ssh=None) -> str:
    """At a session's start: a delivery left pending first, then yesterday and today so far, the weekly full proof when
    it is red, the tests in quarantine, spotting's late sends and drops on Mainnet (read only by a real session, `run`
    not given, or when `ssh` is given)."""
    today = today or dt.datetime.now(dt.timezone.utc).date()
    days = [today - dt.timedelta(days=1), today]
    runs = actions_minutes._load(actions_minutes.CACHE)["runs"]
    waiting = pending()
    out = ((waiting + "\n") if waiting else "") + "The day's digest (what merged without asking, and why):\n" + digest(
        merged(days[0], run, timeout=5), runs, days)
    try:
        red = weekly(run)
    except Exception as exc:                                # noqa: BLE001: said, never taken for a green
        red = f"Weekly full proof: not read ({exc})."
    held = quarantine()
    try:
        spot = spotting(days, ssh) if run is None or ssh is not None else ""
    except Exception as exc:                                # noqa: BLE001: a line it cannot read never hides the digest
        spot = f"Spotting on Mainnet: not read ({type(exc).__name__})."
    return out + ("\n" + red if red else "") + ("\n" + held if held else "") + ("\n" + spot if spot else "")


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
