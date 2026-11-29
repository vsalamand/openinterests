#!/usr/bin/env python3
"""NOTHING IS PUSHED THAT DID NOT PASS ITS TESTS ON THIS MAC FIRST (Vincent, 2026-11-29: « Moi je veux de l'assurance et
un système automatique. Je n'ai aucune confiance en toi et ta mémoire » — five CI rounds of 47 minutes on #1568, the
CI used to discover what a local run would have shown). Claude Code's PreToolUse hook on `Bash` (event JSON on stdin):

    python3 scripts/push_guard.py hook

A `git push` is refused (exit 2, the reason on stderr, which Claude reads) unless `scripts/local_tests.py` passed on
the exact tree pushed: it leaves a stamp named after that tree under `STAMPS` when it exits 0. A push that only deletes
a ref, or a push from a repository without `scripts/local_tests.py` (the reviews' repository), goes. A CI job rerun
by hand (`gh run rerun`) is refused: a flaky test is made deterministic, never rerun (skill `livraison`, §5). The hook never
blocks on its own failure: unreadable input, a tree it cannot resolve, it lets the command go (exit 0). Python 3.9:
the Mac's own `python3` runs it."""
from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

#: WHERE `scripts/local_tests.py` LEAVES ITS STAMPS: one empty file per tree that passed
STAMPS = Path.home() / ".cache" / "openinterests" / "local-green"


def said(tree: str, where: str) -> str:
    return (f"Push refused: the tests this change concerns have not passed on this Mac for the tree pushed ({tree[:8]}). "
            f"Run `python3 scripts/local_tests.py` in {where} — the tests the change concerns, and every test of the "
            "test files it changes, journeys included — then push once it is green (Vincent, 2026-11-29: « de "
            "l'assurance et un système automatique »).")


def _git(where: str, *args: str) -> "str | None":
    r = subprocess.run(["git", "-C", where, *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def pushes(command: str, cwd: str) -> list:
    """`[(repository directory, source revision)]` for each `git push` in this shell command; `cd` followed."""
    out, here = [], cwd
    for part in re.split(r"&&|\|\||;|\n|\|", command):
        try:
            tokens = shlex.split(part, comments=True)
        except ValueError:
            tokens = part.split()
        while tokens and re.fullmatch(r"\w+=\S*", tokens[0]):
            tokens = tokens[1:]
        if not tokens:
            continue
        if tokens[0] == "cd" and len(tokens) > 1:
            here = os.path.join(here, os.path.expanduser(tokens[1]))
            continue
        if tokens[0].rsplit("/", 1)[-1] != "git":
            continue
        i, where = 1, here
        while i < len(tokens) and tokens[i].startswith("-"):        # git's own options: -C <dir>, -c k=v
            if tokens[i] in ("-C", "-c") and i + 1 < len(tokens):
                if tokens[i] == "-C":
                    where = os.path.join(where, os.path.expanduser(tokens[i + 1]))
                i += 2
            else:
                i += 1
        if i >= len(tokens) or tokens[i] != "push":
            continue
        args = tokens[i + 1:]
        if any(a in ("-d", "--delete") for a in args):
            continue
        positional = [a for a in args if not a.startswith("-")]
        specs = positional[1:] or ["HEAD"]
        for spec in specs:
            src = spec.lstrip("+").split(":", 1)[0]
            if src:                                                 # `:branch` deletes it
                out.append((where, src))
    return out


RERUN = ("A CI job is never rerun by hand (skill `livraison`, §5: « Un test instable n'est pas relancé : il est rendu "
         "déterministe dans le lot suivant »): make the flaky test deterministic, or fix the defect, then push.")


def reruns(command: str) -> bool:
    """`gh run rerun …` anywhere in this shell command."""
    for part in re.split(r"&&|\|\||;|\n|\|", command):
        tokens = part.split()
        if len(tokens) >= 3 and tokens[0].rsplit("/", 1)[-1] == "gh" and tokens[1:3] == ["run", "rerun"]:
            return True
    return False


def refused(command: str, cwd: str, stamps: Path = STAMPS) -> "str | None":
    """Why this shell command may not run, or None."""
    if reruns(command):
        return RERUN
    for where, src in pushes(command, cwd):
        top = _git(where, "rev-parse", "--show-toplevel")
        if not top or not (Path(top) / "scripts" / "local_tests.py").exists():
            continue
        tree = _git(where, "rev-parse", f"{src}^{{tree}}")
        if tree and not (stamps / tree).exists():
            return said(tree, top)
    return None


def hook(stdin) -> int:
    try:
        ev = json.loads(stdin.read())
        command = (ev.get("tool_input") or {}).get("command") or ""
        why = refused(command, ev.get("cwd") or os.getcwd())
    except Exception:                                       # noqa: BLE001 — the hook never blocks on its own failure
        return 0
    if why:
        sys.stderr.write(why + "\n")
        return 2
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["hook"]:
        sys.exit(hook(sys.stdin))
    print(__doc__)
