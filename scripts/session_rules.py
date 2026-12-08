#!/usr/bin/env python3
"""THE RULES IN FORCE, AT EACH SESSION (Vincent, 2026-11-13: « la session doit retrouver les règles en vigueur et vérifier
qu'elle ne travaille pas avec des instructions périmées d'un ancien worktree »). Run by the project's SessionStart hook
(`.claude/settings.json`); its output is the session's first context.

    python3 scripts/session_rules.py [<worktree>]

It names the rules in force — CLAUDE.md as on main, the path-scoped rules (.claude/rules/) and the phase skills — and
compares this worktree's instructions (CLAUDE.md, .claude/rules, .claude/skills) with origin/main's, after a short fetch.
A worktree whose base is older than main and whose instructions differ is told STALE, with how to read main's. Then the
served product's last walk, the month's Actions minutes, the day's digest of what merged without asking (reviews/73,
item 6), and the ratified PRs still open. CLAUDE.md itself is loaded by Claude Code: nothing of it is printed again
here (Anthropic, code.claude.com/docs/en/memory: every line loaded costs context and adherence). It never blocks a session:
whatever fails is said, and it exits 0."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

WATCHED = ("CLAUDE.md", ".claude/rules", ".claude/skills")
AUTHORITY = "CLAUDE.md"
#: THE SERVED PRODUCT'S LAST WALK (`scripts/journey_check.py`, run by `scripts/deploy_testnet.sh` at each deployment)
WALKS = Path.home() / ".cache/openinterests/journeys"


def _git(root, *args, timeout=20) -> "str | None":
    try:
        got = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=timeout)
    except (subprocess.SubprocessError, OSError):
        return None
    return got.stdout.strip() if got.returncode == 0 else None


def report(root) -> str:
    root = Path(root)
    top = _git(root, "rev-parse", "--show-toplevel")
    if top is None:
        return "Rules in force not read: not a git worktree. The authority is CLAUDE.md on main (vsalamand/openinterests)."
    #: 8 S, NOT 20 (fresh-context review): fetch, minutes, digest and the PR read must fit the hook's 30 s together
    fetched = _git(top, "fetch", "-q", "origin", "main", timeout=8) is not None
    main = _git(top, "rev-parse", "--short", "origin/main")
    if main is None:
        return ("Rules in force not read: origin/main unknown here. The authority is CLAUDE.md on main "
                ": read it before working.")
    differ = [p for p in WATCHED if _git(top, "rev-parse", f"HEAD:{p}") != _git(top, "rev-parse", f"origin/main:{p}")]
    based = subprocess.run(["git", "-C", top, "merge-base", "--is-ancestor", "origin/main", "HEAD"],
                           capture_output=True).returncode == 0
    branch = _git(top, "rev-parse", "--abbrev-ref", "HEAD") or "?"
    fresh = "" if fetched else " (main not refreshed: the fetch failed — offline?)"
    if differ and not based:
        return (f"STALE RULES: this worktree (branch {branch}) is based before main {main}{fresh} and its "
                f"{', '.join(differ)} differ from main's. Do not rely on them: read `git show origin/main:CLAUDE.md` "
                f"and main's rules and skills, or merge main into this branch first.")
    said = (f"Rules in force: CLAUDE.md as on main {main}{fresh}, with the rules of .claude/rules/ (loaded with the files "
            f"they govern); the steps of each phase are the project skills `cadrage`, `livraison` and `qualite` "
            f"(.claude/skills/), each ending with its trace.")
    if differ:
        said += f" On main's base, this branch changes {', '.join(differ)}: its own version applies to its work."
    return said


#: THE DELIVERY RULE IN FORCE (framing 89-livraison-continue, Vincent 2026-12-08: « je ne veux pas que ces regles soient
#: seulement dans ta mémoire. Elles doivent etre appliquées automatiquement »), said at each session; the merge guard,
#: deploy/mainnet-env.sh, scripts/deliver.py and scripts/proof_dispatch_guard.py apply it
DELIVERY = ("Delivery in force (framing 89-livraison-continue): Vincent's words on a framing and its mock-ups, written "
            "in its folder of openinterests-reviews, release every PR of that work touching references he validated "
            "(`--ratified \"<his words>\" --framing <NN-folder>`, the PR's **Framing.** citing it; no head); the "
            "guardrails and the capital still need his words on the head (`--ratified-head`); `scripts/deliver.py` "
            "records a local proof when every path changed since the commit Mainnet serves is listed without capital "
            "(deploy/local-proof-paths.txt), and dispatches the full proof otherwise, never by hand; the full proof "
            "runs weekly on main (Monday 03:00 UTC), a red fixed first.")


def walked(walks: Path = WALKS) -> str:
    """THE SERVED PRODUCT AS ITS LAST DEPLOYMENT'S WALK SAW IT (Vincent, 2026-11-21: « déclencher les règles
    automatiquement à travers les sessions et les chantiers »): its commit, its age, its pages with findings — what a
    session takes up before building on it. None walked: said."""
    import json
    import time
    f = walks / "last" / "journeys.json"
    if not f.exists():
        return ("The served product's walk: none kept here — the next `scripts/deploy_testnet.sh` walks it; "
                "until then nothing says what a visitor sees.")
    pages = json.loads(f.read_text()).get("pages") or {}
    bad = sorted(k for k, x in pages.items() if x.get("errors") or x.get("failed") or x.get("flashes")
                 or any(a.get("most", 0) > 1 for a in (x.get("asks") or {}).values()))
    hours = (time.time() - f.stat().st_mtime) / 3600
    return (f"The served product's last walk: {(walks / 'last').resolve().name}, {hours:.0f} h ago, {len(pages)} pages — "
            + (f"findings on {', '.join(bad[:8])}{' …' if len(bad) > 8 else ''} ({f})" if bad else "nothing found")
            + ". A deployment walks it again (`scripts/deploy_testnet.sh`, exit 3 on anything new).")


#: A RATIFIED PR NEVER WAITS (remise à plat, Vincent 2026-11-26): #1531, ratified on 2026-11-25, stayed a draft and its
#: rule was lost; a ratification is recorded on the PR as a comment opening « **Ratified by Vincent »
RATIFIED = r"^\*\*Ratified by Vincent"
#: THE FILTER gh RUNS (Codex review of c932b5ba: `\*` written raw into a jq string is an invalid escape, so the filter
#: never compiled and nothing was ever said): the regex serialised as a JSON string, which jq reads as its own
#: ONLY THE OWNER'S COMMENTS (security review of 31b1fb75: anyone who can comment could otherwise make a session say
#: « merge today »); the agent writes under that account too, so this is a reminder, never a ratification: his words do
JQ = (".[] | select(any(.comments[]; .author.login == \"vsalamand\" and (.body | test("
      + __import__("json").dumps(RATIFIED) + ")))) | .number")


def ratified_open(run=subprocess.run) -> str:
    """The open PRs Vincent ratified and nobody merged — said at each session, never left for later."""
    got = run(["gh", "pr", "list", "--state", "open", "--limit", "50", "--json", "number,comments", "--jq",
               JQ],
              capture_output=True, text=True, timeout=5)
    if got.returncode != 0:
        return "Ratified PRs still open: not read (gh failed)."
    nums = [f"#{n}" for n in got.stdout.split()]
    return (f"RATIFIED BY VINCENT AND STILL OPEN (per its comment): {', '.join(nums)} — his words in a session decide; "
            f"once read, merge today (skill `livraison`, §4)."
            if nums else "No ratified PR is waiting.")


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    #: EACH LINE OUT AS IT IS SAID (fresh-context review): a hook killed at its timeout keeps what was printed
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except (AttributeError, ValueError):
        pass
    try:
        print(report(argv[0] if argv else "."))
    except Exception as exc:                            # noqa: BLE001 — a session is never blocked by this check
        print(f"Rules in force not read ({exc}). The authority is CLAUDE.md on main.")
    print(DELIVERY)
    try:
        print(walked())
    except Exception as exc:                            # noqa: BLE001
        print(f"The served product's last walk not read ({exc}).")
    #: THE AUTO MODE RULES THIS CHECKOUT VERSIONS, SAID WHEN THE USER'S SETTINGS DIFFER — never installed from here: a
    #: repository does not grant itself approvals (code.claude.com/docs/en/auto-mode-config)
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import auto_mode
        versioned = (Path(argv[0] if argv else ".") / ".claude" / "auto-mode.json").exists()
        said = auto_mode.check() if versioned else ""
        if said:
            print(said)
    except Exception as exc:                            # noqa: BLE001
        print(f"Auto mode rules not checked ({exc}); `python3 scripts/auto_mode.py check` checks them.")
    #: GITHUB ACTIONS SPENDING AND HOW TO SPARE IT (Vincent, 2026-11-21: « Le coût de GitHub Actions doit être maîtrisé »
    #: ; « Assure toi aussi que toutes les améliorations de process soient persistantes et déclenchent automatiquement »)
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import actions_minutes
        #: THE SHORT READING, FROM ITS CURSOR, SAID « ≈ » (CADRAGE-r3 §2.4): the full one reads re-runs again
        runs, complete = actions_minutes.collect(budget_s=12, short=True)
        print(actions_minutes.line(actions_minutes.summary(runs), complete, approx=True))
    except Exception as exc:                            # noqa: BLE001
        print(f"GitHub Actions spending not read ({exc}); `python3 scripts/actions_minutes.py` reads it.")
    #: WHAT MERGED WITHOUT ASKING, AND WHY (Vincent's « Ok » of 2026-11-27, reviews/73 item 6: the digest after, in place
    #: of the ratification before) — yesterday and today, from GitHub and the minutes' cache just refreshed above
    try:
        import daily_digest
        print(daily_digest.said())
    except Exception as exc:                            # noqa: BLE001
        print(f"The day's digest not read ({exc}); `python3 scripts/daily_digest.py` reads it.")
    #: LAST, AND SHORT (Codex review of f4c3ead2): a slow GitHub may only cost this reminder, never the rules above —
    #: the hook has 30 s in all (.claude/settings.json)
    try:
        print(ratified_open())
    except Exception as exc:                            # noqa: BLE001
        print(f"Ratified PRs still open: not read ({exc}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
