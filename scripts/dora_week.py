"""THE FIVE DORA LINES OF A WEEK (skill `dora`), from the sources it names and no other: the merged PRs
and their commits (`gh pr list`), the full proofs of the Mainnet candidates (`gh run list`), the merges on main. A
figure that cannot be
computed is printed « unknown », never zero.

    python scripts/dora_week.py [--until 2026-11-10] [--days 7]

Merge and service apart (Vincent, 2026-11-13): the lead time runs to the merge on main. The VPS repository's reflog
(through `OI_VPS`) dates each update of the repository — the fast-forward of `scripts/deploy_testnet.sh` — and each
reset back; it is said as what it is, « VPS repository updated », NEVER as a service: the fast-forward comes before the
restarts and the checks, and no proof of a successful deployment is kept (Vincent's objection to #1299). Service stays
« unknown ». A PR is a fix of an earlier one only when its title says so (fix/correct/revert); rework is a Mainnet
candidate's full proof that did not end green (framing 91, lot 3). Each line gives the week before in brackets."""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

REMOTE_DIR = "/root/openinterests"
#: MORE THAN A WEEK EVER HOLDS: at 100, the 118 merges of 2026-12-16 to 22 were said « 100 »
LIMIT = "1000"
#: WHAT `scripts/deliver.py` KEEPS OF EACH MAINNET DELIVERY
DELIVERIES = Path.home() / ".cache" / "openinterests" / "deliveries"


def gh(*args):
    return json.loads(subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout or "[]")


def _t(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def _h(x: float) -> str:
    return f"{x:.1f} h" if x >= 1 else f"{x * 60:.0f} min"


def deployments(vps: "str | None") -> "list | None":
    """[(instant, sha, "deploy" | "rollback")], oldest first, from the VPS repository's reflog; None when unread."""
    if not vps:
        return None
    try:
        out = subprocess.run(["ssh", "-o", "ConnectTimeout=8", vps, f"git -C {REMOTE_DIR} reflog --date=iso-strict "
                              '--format="%gd %H %gs"'], check=True, capture_output=True, text=True, timeout=60).stdout
    except (subprocess.SubprocessError, OSError):
        return None
    return parse_reflog(out)


def parse_reflog(text: str) -> list:
    got = []
    for line in text.splitlines():
        m = re.match(r"HEAD@\{([^}]+)\} ([0-9a-f]{40}) (.*)", line.strip())
        if not m:
            continue
        kind = "deploy" if "Fast-forward" in m.group(3) else "rollback" if m.group(3).startswith("reset") else None
        if kind:
            got.append((_t(m.group(1)), m.group(2), kind))
    return sorted(got)


def recoveries(deploys: list) -> list:
    """FROM THE FAILED DEPLOYMENT TO ITS ROLL BACK (Codex's review of 87a10454), seconds, one per roll back: the
    deployment it undid is the one just before it; none before it, None — unknown, never the next release."""
    out = []
    for k, (t, _sha, kind) in enumerate(deploys):
        if kind != "rollback":
            continue
        prev = next((d for d in reversed(deploys[:k]) if d[2] == "deploy"), None)
        out.append(None if prev is None else int((t - prev[0]).total_seconds()))
    return out


def mainnet(since: datetime, until: datetime, folder: "Path | None" = None) -> str:
    """MAINNET'S ROLL BACKS, from the deliveries' records: the VPS reflog is Testnet's, and it alone said « no deployment
    rolled back » of the week of 2026-12-16 to 22, when five took seven releases back. Releases taken back within a
    minute are one roll back; its time runs from the last of them installed."""
    docs = []
    for f in sorted((folder or DELIVERIES).glob("*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(d, dict) and d.get("installed"):
            docs.append(d)
    if not docs:
        return "Mainnet unknown (no delivery record read)"
    shipped = sum(since <= _t(d["installed"]) < until for d in docs)
    backs = []
    for d in sorted((d for d in docs if d.get("rolled_back")), key=lambda d: d["rolled_back"]):
        at, put = _t(d["rolled_back"]), _t(d["installed"])
        if not since <= at < until:
            continue
        if backs and at - backs[-1][0] < timedelta(minutes=1):
            backs[-1] = (backs[-1][0], max(backs[-1][1], put), backs[-1][2] + 1)
        else:
            backs.append((at, put, 1))
    return f"Mainnet {len(backs)} roll backs, {sum(b[2] for b in backs)} releases taken back of {shipped} installed" + (
        ": " + ", ".join(_h((at - put).total_seconds() / 3600) for at, put, _n in backs) if backs else "")


def served_at(merge_sha: str, merged: datetime, deploys: list, contains) -> "datetime | None":
    """The first deployment after the merge whose served commit contains it."""
    return next((t for t, sha, kind in deploys if kind == "deploy" and t >= merged and contains(merge_sha, sha)), None)


def _contains(a: str, b: str) -> bool:
    return subprocess.run(["git", "merge-base", "--is-ancestor", a, b], capture_output=True).returncode == 0


def _lead(xs: list) -> str:
    return (f"median {_h(statistics.median(xs))}, p90 {_h(sorted(xs)[math.ceil(0.9 * len(xs)) - 1])} over {len(xs)} PRs"
            if xs else "unknown")


def week(until: datetime, days: int, deploys: "list | None" = None) -> list:
    since = until - timedelta(days=days)
    span = f"merged:{since.date().isoformat()}..{(until - timedelta(days=1)).date().isoformat()}"
    prs = [p for p in gh("pr", "list", "--state", "merged", "--search", span, "--limit", LIMIT, "--json",
                         "number,title,mergedAt,headRefName,mergeCommit")
           if since <= _t(p["mergedAt"]) < until]
    with ThreadPoolExecutor(8) as pool:                                   # one call per PR, in minutes when in turn
        for p, got in zip(prs, pool.map(lambda p: gh("pr", "view", str(p["number"]), "--json", "commits"), prs)):
            p["commits"] = got["commits"]
    leads, served, fixes, reworked = [], [], [], 0
    for p in prs:
        firsts = [_t(c["committedDate"]) for c in p["commits"] if c.get("committedDate")]
        if firsts:
            leads.append((_t(p["mergedAt"]) - min(firsts)).total_seconds() / 3600)
            at = (served_at((p.get("mergeCommit") or {}).get("oid") or "", _t(p["mergedAt"]), deploys, _contains)
                  if deploys else None)
            if at is not None:
                served.append((at - min(firsts)).total_seconds() / 3600)
        if re.search(r"\b(fix|fixes|correct|revert)", p["title"], re.I):
            fixes.append(p)
    #: REWORK, FROM WHAT RUNS NOW (framing 91, lot 3): no workflow tests a PR since 2026-12-06, so a second `tests.yml`
    #: run said 0 %. A Mainnet candidate's full proof (`scripts/deliver.py` dispatches it on the commit its title names)
    #: that ends other than green is a new commit and a new proof: red or cancelled, against all completed in the week
    proofs = [r for r in gh("run", "list", "--workflow", "browser-nightly.yml", "--branch", "main", "--limit", LIMIT,
                            "--json", "conclusion,status,createdAt,displayTitle,event")
              if r.get("status") == "completed" and r.get("event") == "workflow_dispatch"
              and re.search(r"\b[0-9a-f]{40}$", r.get("displayTitle") or "") and since <= _t(r["createdAt"]) < until]
    reworked = sum(r.get("conclusion") != "success" for r in proofs)
    n = len(prs)
    since = until - timedelta(days=days)
    if deploys is None:
        shipped, recovery = "unknown updates (the VPS's reflog not read)", "unknown (the VPS's reflog not read)"
    else:
        mine = [d for d in deploys if since <= d[0] < until]
        shipped = f"{sum(1 for d in mine if d[2] == 'deploy')} updates"
        backs = [r for d, r in zip([d for d in deploys if d[2] == "rollback"], recoveries(deploys)) if since <= d[0] < until]
        recovery = ("no deployment rolled back; one fixed forward is not identified" if not backs else
                    f"{len(backs)} rolled back: " + ", ".join("unknown" if r is None else _h(r / 3600) for r in backs))
    return [f"Change Lead Time: to the merge on main {_lead(leads)}; to the VPS repository updated "
            + (_lead(served) if deploys is not None else "unknown (the VPS's reflog not read)")
            + (f" ({len(leads) - len(served)} merged, not yet in it)" if deploys is not None and len(served) < len(leads)
               else "") + "; to service on Testnet: unknown (no proof of a successful deployment is kept)",
            f"Deployment Frequency: {n} merges on main, {shipped} of the VPS repository (not a proof of service), in "
            f"{days} days",
            f"Change Fail Rate: {f'{len(fixes) / n:.0%} ({len(fixes)} of {n} PRs fix an earlier one' if n else 'unknown ('}"
            f"{', ' if n else ''}by PR titles: a fix not titled so is missed)",
            f"Failed Deployment Recovery Time: {mainnet(since, until)}; Testnet {recovery}",
            "Deployment Rework Rate: " + (
                f"{reworked / len(proofs):.0%} ({reworked} of {len(proofs)} full proofs of a Mainnet candidate red, "
                "each a new commit and a new proof; a cancelled proof counts red)" if proofs else
                "unknown (no full proof of a Mainnet candidate in these days)")]


def main(argv=None) -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--until", default=datetime.now(timezone.utc).date().isoformat())
    a.add_argument("--days", type=int, default=7)
    x = a.parse_args(argv)
    until = datetime.fromisoformat(x.until).replace(tzinfo=timezone.utc) + timedelta(days=1)
    deploys = deployments(os.environ.get("OI_VPS"))
    now, before = week(until, x.days, deploys), week(until - timedelta(days=x.days), x.days, deploys)
    for line, prev in zip(now, before):
        print("-", line, f"[week before: {prev.split(': ', 1)[1]}]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
