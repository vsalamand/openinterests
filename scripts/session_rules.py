#!/usr/bin/env python3
"""THE RULES IN FORCE, AT EACH SESSION (Vincent, 2026-11-13: « la session doit retrouver les règles en vigueur et vérifier
qu'elle ne travaille pas avec des instructions périmées d'un ancien worktree »). Run by the project's SessionStart hook
(`.claude/settings.json`); its output is the session's first context.

    python3 scripts/session_rules.py [<worktree>]

It names the one authority — docs/LIVRAISON.md as on main, « La chaîne de qualité » — and compares this worktree's
instructions (docs/LIVRAISON.md, CLAUDE.md, .claude/skills) with origin/main's, after a short fetch. A worktree whose base
is older than main and whose instructions differ is told STALE, with how to read main's. It never blocks a session:
whatever fails is said, and it exits 0."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

WATCHED = ("docs/LIVRAISON.md", "CLAUDE.md", ".claude/skills")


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
                "(« La chaîne de qualité »): read it before working.")
    differ = [p for p in WATCHED if _git(top, "rev-parse", f"HEAD:{p}") != _git(top, "rev-parse", f"origin/main:{p}")]
    based = subprocess.run(["git", "-C", top, "merge-base", "--is-ancestor", "origin/main", "HEAD"],
                           capture_output=True).returncode == 0
    branch = _git(top, "rev-parse", "--abbrev-ref", "HEAD") or "?"
    fresh = "" if fetched else " (main not refreshed: the fetch failed — offline?)"
    if differ and not based:
        return (f"STALE RULES: this worktree (branch {branch}) is based before main {main}{fresh} and its "
                f"{', '.join(differ)} differ from main's. Do not rely on them: read `git show origin/main:docs/LIVRAISON.md` "
                f"(« La chaîne de qualité ») and main's CLAUDE.md and skills, or merge main into this branch first.")
    said = (f"Rules in force: docs/LIVRAISON.md as on main {main}{fresh} — « La chaîne de qualité » names each stage's "
            f"controls and how each tool is triggered (Codex through scripts/codex_review.py); CLAUDE.md points to it.")
    if differ:
        said += f" On main's base, this branch changes {', '.join(differ)}: its own version applies to its work."
    return said


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    try:
        print(report(argv[0] if argv else "."))
    except Exception as exc:                            # noqa: BLE001 — a session is never blocked by this check
        print(f"Rules in force not read ({exc}). The authority is docs/LIVRAISON.md on main.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
