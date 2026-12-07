#!/usr/bin/env python3
"""TWO REVIEWS OF A KIND PER PULL REQUEST, THEN MERGE (Vincent, 2026-12-07: « Il faut un hook ou un garde fou
automatique qui empêche ces dérives »). PR #1645, a chart fix with no capital at stake, went through ten code reviews;
each rare case they found was fixed with its own test, the test file grew from 31 to 90 tests, and two of those tests
broke the full proof. The rule already existed as text (skill `qualite` §2: « Deux passes au plus », a rare,
recoverable case with no capital becomes a stated limit) and was not applied.

Claude Code hooks:

    python3 scripts/review_budget.py hook    PreToolUse on Skill, Agent, Task and SendMessage
    python3 scripts/review_budget.py post    PostToolUse on Agent and Task

What counts as a review, and only that (a builder's brief never counts, whatever its words):
- the `code-review` skill, its pull request read from its arguments (kind `code`);
- an agent launched as `relecteur` or `relecteur-routine`, its pull request read from its prompt (`PR #n`, `#n`,
  `pull/n`); kind `ergonomics` when the prompt names ergonomics or `revue-produit-ux` §8, else `code`. `post` keeps
  that agent's id with its pull request and kind;
- a message (`SendMessage`) to an agent kept that way: a further round of the same review.

The third review of a kind on the same pull request is refused (exit 2, one line on stderr) unless the pull request
touches the capital (the paths of `.claude/rules/capital.md`). The adversarial review (`relecteur-adverse`, Fable) is
never counted. Anything unread lets the launch go (exit 0): no number, no `gh`, an unknown tool.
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
NUMBER = re.compile(r"(?:\bPR\s*#?\s*|pull request\s*#?\s*|/pull/|(?<![\w/])#)(\d{3,6})\b", re.I)
ERGONOMICS = re.compile(r"ergonom|revue-produit-ux[^\n]{0,20}§\s*8", re.I)
#: the launch's result is structured (`{"agentId": "a418…", …}`), its text form `agentId: a418…` is the model's
AGENT_ID = re.compile(r"agentId\"?\s*:\s*\"?([0-9a-z]+)")


def load(path: str, empty):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return empty


def save(path: str, data) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f)


def launched(event: dict):
    """(pr, kind) for a reviewer's launch, else None."""
    tool, given = event.get("tool_name"), event.get("tool_input") or {}
    if tool == "Skill" and given.get("skill") == "code-review":
        args = str(given.get("args") or "")
        found = NUMBER.search(args) or re.search(r"(?<![\w.])(\d{3,6})(?![\w.])", args)
        return (int(found.group(1)), "code") if found else None
    if tool in ("Agent", "Task") and given.get("subagent_type") in REVIEWERS:
        prompt = str(given.get("prompt") or "")
        found = NUMBER.search(prompt)
        if found:
            return int(found.group(1)), ("ergonomics" if ERGONOMICS.search(prompt) else "code")
    return None


def review(event: dict, store: str):
    """(pr, kind) for a review, a launch or a further round sent to a reviewer, else None."""
    if event.get("tool_name") == "SendMessage":
        kept = load(os.path.join(store, "reviewers.json"), {})
        seen = kept.get(str((event.get("tool_input") or {}).get("to") or ""))
        return (seen["pr"], seen["kind"]) if seen else None
    return launched(event)


def touches_capital(pr: int):
    """True, False, or None when unread."""
    try:
        out = subprocess.run(["gh", "pr", "diff", str(pr), "--name-only"], capture_output=True, text=True,
                             timeout=8, check=True).stdout.split()
    except Exception:
        return None
    return any(fnmatch.fnmatch(p, g) for p in out for g in CAPITAL)


def judge(event: dict, store: str = STORE, capital=touches_capital):
    """None to let the review go, else the refusal's text. Records the reviews it lets go."""
    seen = review(event, store)
    if not seen:
        return None
    pr, kind = seen
    path = os.path.join(store, f"{pr}.json")
    done = load(path, [])
    count = sum(1 for d in done if d.get("kind") == kind)
    if count >= LIMIT and capital(pr) is False:
        return (f"Revue refusée : PR #{pr} a déjà {count} revues « {kind} », sans capital (Vincent, 2026-12-07). "
                "Trier les constats : courant ou garantie cassée dans un cas réaliste, corrigé ; le reste, une ligne "
                "de limite dans la PR, sans test nouveau ; puis fusionner. / Review refused: PR "
                f"#{pr} already had {count} {kind} reviews and touches no capital: triage, write limits, merge.")
    done.append({"kind": kind, "at": int(time.time())})
    save(path, done)
    return None


def keep(event: dict, store: str = STORE) -> None:
    """After a reviewer's launch, keep its id with its pull request and kind, so its further rounds count."""
    seen = launched(event)
    found = AGENT_ID.search(json.dumps(event.get("tool_response") or ""))
    if seen and found:
        path = os.path.join(store, "reviewers.json")
        kept = load(path, {})
        kept[found.group(1)] = {"pr": seen[0], "kind": seen[1]}
        save(path, kept)


def main() -> int:
    if sys.argv[1:] not in (["hook"], ["post"]):
        print(__doc__)
        return 0
    try:
        event = json.load(sys.stdin)
        if sys.argv[1] == "post":
            keep(event)
            return 0
        refusal = judge(event)
    except Exception:
        return 0
    if refusal:
        print(refusal, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
