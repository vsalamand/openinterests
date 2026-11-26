#!/usr/bin/env python3
"""THE RULES IN FORCE, AT EACH SESSION (Vincent, 2026-11-13: « la session doit retrouver les règles en vigueur et vérifier
qu'elle ne travaille pas avec des instructions périmées d'un ancien worktree »). Run by the project's SessionStart hook
(`.claude/settings.json`); its output is the session's first context.

    python3 scripts/session_rules.py [<worktree>]

It names the one authority — docs/LIVRAISON.md as on main, and the phase skills — and compares this worktree's
instructions (docs/LIVRAISON.md, CLAUDE.md, .claude/skills) with origin/main's, after a short fetch. A worktree whose base
is older than main and whose instructions differ is told STALE, with how to read main's. It never blocks a session:
whatever fails is said, and it exits 0."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

WATCHED = ("docs/LIVRAISON.md", "CLAUDE.md", ".claude/skills")
#: THE SERVED PRODUCT'S LAST WALK (`scripts/journey_check.py`, run by `scripts/deploy_testnet.sh` at each deployment)
WALKS = Path.home() / ".cache/openinterests/journeys"


#: HOW A CHANGE SPARES CI AND THIS MAC (Vincent, 2026-11-21), each held by a mechanism (docs/LIVRAISON.md, « Ce qui se
#: déclenche seul »)
SPARING = ("Sparing CI and this Mac (Vincent, 2026-11-21): related PRs go as one integration PR, one suite for all "
           "(#1482); the CI runs when a PR turns ready, once per head (`scripts/ci_ask.sh <n>` for a new head; a push "
           "runs nothing); a PR waiting for Vincent carries `stop`, the merge script refuses it; locally, "
           "only `python3 scripts/local_tests.py` (targeted, one process, nice) — a whole suite or several processes here "
           "is refused by the Bash hook; the whole suite and every journey run in CI; never a whole suite on the VPS.")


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
        return "Rules in force not read: not a git worktree. The authority is docs/LIVRAISON.md on main (vsalamand/openinterests)."
    fetched = _git(top, "fetch", "-q", "origin", "main") is not None
    main = _git(top, "rev-parse", "--short", "origin/main")
    if main is None:
        return ("Rules in force not read: origin/main unknown here. The authority is docs/LIVRAISON.md on main "
                ": read it before working.")
    differ = [p for p in WATCHED if _git(top, "rev-parse", f"HEAD:{p}") != _git(top, "rev-parse", f"origin/main:{p}")]
    based = subprocess.run(["git", "-C", top, "merge-base", "--is-ancestor", "origin/main", "HEAD"],
                           capture_output=True).returncode == 0
    branch = _git(top, "rev-parse", "--abbrev-ref", "HEAD") or "?"
    fresh = "" if fetched else " (main not refreshed: the fetch failed — offline?)"
    if differ and not based:
        return (f"STALE RULES: this worktree (branch {branch}) is based before main {main}{fresh} and its "
                f"{', '.join(differ)} differ from main's. Do not rely on them: read `git show origin/main:docs/LIVRAISON.md` "
                f"and main's CLAUDE.md and skills, or merge main into this branch first.")
    said = (f"Rules in force: docs/LIVRAISON.md as on main {main}{fresh}, one page; the steps of each phase are the "
            f"project skills `cadrage`, `livraison` and `qualite` (.claude/skills/), each ending with its trace.")
    if differ:
        said += f" On main's base, this branch changes {', '.join(differ)}: its own version applies to its work."
    return said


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


DECIDE = "Décider et avancer"


def section(root, heading: str) -> "str | None":
    """The body of `## <heading>` in docs/LIVRAISON.md, to the next `## ` — None when there is none. MAIN'S TEXT FIRST
    (origin/main, as fetched by `report`): a worktree branched before the rule changed hears the rule in force, never
    its own older copy; outside git, the file here."""
    doc = _git(root, "show", "origin/main:docs/LIVRAISON.md") or \
        (Path(root) / "docs" / "LIVRAISON.md").read_text(encoding="utf-8")
    parts = doc.split(f"\n## {heading}\n", 1)
    if len(parts) < 2:
        return None
    return parts[1].split("\n## ", 1)[0].strip()


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    try:
        print(report(argv[0] if argv else "."))
    except Exception as exc:                            # noqa: BLE001 — a session is never blocked by this check
        print(f"Rules in force not read ({exc}). The authority is docs/LIVRAISON.md on main.")
    try:
        print(walked())
    except Exception as exc:                            # noqa: BLE001
        print(f"The served product's last walk not read ({exc}).")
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
    print(SPARING)
    #: HOW TO DECIDE AND MOVE ON, ITS TEXT ITSELF (Vincent, 2026-11-23: « J'attends de toi une recommandation assumée et
    #: un résultat livré » ; « que cela soit ancré automatiquement, à travers les sessions et le projet »)
    try:
        body = section(Path(argv[0]) if argv else Path("."), DECIDE)
        print(f"\n{DECIDE} (docs/LIVRAISON.md):\n{body}" if body else
              f"\n« {DECIDE} » not found in docs/LIVRAISON.md: read it on main.")
    except Exception as exc:                            # noqa: BLE001
        print(f"« {DECIDE} » not read ({exc}): docs/LIVRAISON.md on main.")
    #: THE LIST ITSELF, NOT A POINTER (Vincent, 2026-11-15: « je veux surtout que cette règle soit complètement intégrée
    #: et durable »): this hook runs at each session's start and after each summary of the conversation, which lost the
    #: rules a pointer named
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import presentation_check
        print("\nAvant de présenter à Vincent — la liste (docs/LIVRAISON.md; a page asking a decision carries its box "
              "id=\"oi-checklist\", one data-check per key; the Artifact hook refuses it otherwise):\n"
              + presentation_check.said(Path(argv[0]) if argv else Path(".")))
    except Exception as exc:                            # noqa: BLE001
        print(f"The list before presenting not read ({exc}): docs/LIVRAISON.md, « Avant de présenter à Vincent ».")
    #: LAST, AND SHORT (Codex review of f4c3ead2): a slow GitHub may only cost this reminder, never the rules above —
    #: the hook has 30 s in all (.claude/settings.json)
    try:
        print(ratified_open())
    except Exception as exc:                            # noqa: BLE001
        print(f"Ratified PRs still open: not read ({exc}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
