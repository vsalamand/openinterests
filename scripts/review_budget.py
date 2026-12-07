#!/usr/bin/env python3
"""TWO REVIEWS OF A KIND PER PULL REQUEST, THEN MERGE (Vincent, 2026-12-07: « Il faut un hook ou un garde fou
automatique qui empêche ces dérives »). PR #1645, a chart fix with no capital at stake, went through ten code reviews;
each rare case they found was fixed with its own test, the test file grew from 31 to 90 tests, and two of those tests
broke the full proof. The rule already existed as text (skill `qualite` §2: « Deux passes au plus », a rare,
recoverable case with no capital becomes a stated limit) and was not applied.

Claude Code's PreToolUse hook on `Skill` (`tool_input`: `skill`, `args`) and on `Agent` (`prompt`, `subagent_type`):

    python3 scripts/review_budget.py hook

A review of a pull request is counted by its number and its kind: `code` (the `code-review` skill, a `relecteur` or
`relecteur-routine` agent) or `ergonomics` (a prompt that names ergonomics or `revue-produit-ux` §8). The third
review of a kind on the same pull request is refused (exit 2, one line on stderr) unless the pull request touches the
capital (the paths of `.claude/rules/capital.md`) or the review is the adversarial one (`relecteur-adverse`, Fable),
which the capital and the guardrails require. The refusal says what to do instead: triage, a limit line, merge.
Anything unread lets the launch go (exit 0): no number, no `gh`, an unknown tool.
"""
import fnmatch
import json
import os
import re
import subprocess
import sys
import time

LIMIT = 2
STORE = os.path.expanduser("~/.cache/openinterests/review-budget")
CAPITAL = ("src/openinterests/orders/*", "src/openinterests/execution/*", "src/openinterests/account/*",
           "docs/CONTRAT-CAPITAL.md")
REVIEWERS = {"relecteur", "relecteur-routine"}
PR = re.compile(r"(?:PR|pull request)\s*#?\s*(\d{3,6})", re.I)
ERGONOMICS = re.compile(r"ergonom|revue-produit-ux[^\n]{0,20}§\s*8", re.I)


def review(event: dict):
    """(pr, kind) for a review launch, else None."""
    tool, given = event.get("tool_name"), event.get("tool_input") or {}
    if tool == "Skill" and given.get("skill") == "code-review":
        args = str(given.get("args") or "")
        found = PR.search(args) or re.search(r"(?<![\w.])(\d{3,6})(?![\w.])", args)
        return (int(found.group(1)), "code") if found else None
    if tool in ("Agent", "Task"):
        prompt = str(given.get("prompt") or "")
        kind = given.get("subagent_type")
        if kind == "relecteur-adverse":
            return None
        if kind not in REVIEWERS and not re.search(r"\breview\b|\brevue\b", prompt[:400], re.I):
            return None
        found = PR.search(prompt)
        if not found:
            return None
        return int(found.group(1)), ("ergonomics" if ERGONOMICS.search(prompt) else "code")
    return None


def touches_capital(pr: int):
    """True, False, or None when unread."""
    try:
        out = subprocess.run(["gh", "pr", "diff", str(pr), "--name-only"], capture_output=True, text=True,
                             timeout=8, check=True).stdout.split()
    except Exception:
        return None
    return any(fnmatch.fnmatch(p, g) for p in out for g in CAPITAL)


def judge(event: dict, store: str = STORE, capital=touches_capital):
    """None to let the launch go, else the refusal's text. Records the launches it lets go."""
    seen = review(event)
    if not seen:
        return None
    pr, kind = seen
    path = os.path.join(store, f"{pr}.json")
    try:
        done = json.load(open(path))
    except Exception:
        done = []
    count = sum(1 for d in done if d.get("kind") == kind)
    if count >= LIMIT and capital(pr) is False:
        return (f"Revue refusée : PR #{pr} a déjà {count} revues « {kind} », sans capital (Vincent, 2026-12-07). "
                "Trier les constats : courant ou garantie cassée dans un cas réaliste, corrigé ; le reste, une ligne "
                "de limite dans la PR, sans test nouveau ; puis fusionner. / Review refused: PR "
                f"#{pr} already had {count} {kind} reviews and touches no capital: triage, write limits, merge.")
    os.makedirs(store, exist_ok=True)
    done.append({"kind": kind, "at": int(time.time())})
    with open(path, "w") as f:
        json.dump(done, f)
    return None


def main() -> int:
    if sys.argv[1:] != ["hook"]:
        print(__doc__)
        return 0
    try:
        event = json.load(sys.stdin)
    except Exception:
        return 0
    refusal = judge(event)
    if refusal:
        print(refusal, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
