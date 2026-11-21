#!/usr/bin/env python3
"""NO WHOLE SUITE ON THIS MAC (Vincent, 2026-11-21: « conserve les tests locaux ciblés, à un processus en priorité basse,
et les parcours complets en CI » ; « Ne reporte pas la consommation sur des suites complètes systématiques sur mon Mac
ou sur le VPS de production »). Claude Code's PreToolUse hook on `Bash` (event JSON on stdin):

    python3 scripts/local_tests_guard.py hook

A command that runs pytest on the whole `tests` directory, or on several processes (`-n 2`, `-n auto`), or every journey
(`-m journey` without a file), is refused — exit 2, the reason on stderr, which Claude reads — with the way to run what
the change concerns: `scripts/local_tests.py`. pytest on named files, one process, goes. Anything unread lets the
command go (exit 0): this guard never blocks what it does not understand. Python 3.9: the Mac's own `python3` runs it."""
from __future__ import annotations

import json
import re
import shlex
import sys

SAID = ("Not on this Mac (Vincent, 2026-11-21): local tests are targeted, one process, low priority; the whole suite and "
        "the journeys run in CI. Run `python3 scripts/local_tests.py` (the tests the change concerns; `--journeys` for "
        "theirs, `--repin` to rewrite the pinned references), or name the test files, without `-n`.")


#: WHAT MAY RUN PYTEST AS A COMMAND (Codex on fad64cce: `uv run pytest`, `nice -n 19 uv run …`) — never `grep pytest`
LAUNCHERS = {"nice", "env", "uv", "uvx", "run", "poetry", "pipenv", "time", "nohup"}


def _invoked(tokens: list) -> "int | None":
    """The index of pytest's first own argument when this command runs pytest, else None."""
    i = 0
    while i < len(tokens) and re.fullmatch(r"\w+=\S*", tokens[i]):            # VAR=value before the command
        i += 1
    if i >= len(tokens):
        return None
    head = tokens[i].rsplit("/", 1)[-1]
    if not (head in LAUNCHERS or head.startswith("python") or head in ("pytest", "py.test")):
        return None
    for k in range(i, len(tokens)):
        t = tokens[k].rsplit("/", 1)[-1]
        if t in ("pytest", "py.test"):
            return k + 1
        if tokens[k] == "-m" and k + 1 < len(tokens) and tokens[k + 1] == "pytest":
            return k + 2
    return None


def refused(command: str) -> "str | None":
    """Why this shell command is refused here, or None."""
    for part in re.split(r"&&|\|\||;|\n|\|", command):
        try:
            tokens = shlex.split(part, comments=True)
        except ValueError:
            tokens = part.split()
        at = _invoked(tokens)
        if at is None:
            continue
        args = tokens[at:]
        if any(t.rstrip("/") in ("tests", "./tests") for t in args):
            return SAID
        if any(t in ("-n", "--numprocesses") and k + 1 < len(args) and args[k + 1] != "0" and args[k + 1] != "1"
               for k, t in enumerate(args)) or any(re.fullmatch(r"-n(?:auto|[2-9]|\d{2,})", t) for t in args):
            return SAID
        targets = [t for t in args if not t.startswith("-") and ("/" in t or t.endswith(".py") or "::" in t)]
        if not targets:
            return SAID                                     # no target: `testpaths`, the whole suite
    return None


def hook(stdin) -> int:
    try:
        ev = json.loads(stdin.read())
        command = (ev.get("tool_input") or {}).get("command") or ""
    except (ValueError, AttributeError):
        return 0
    why = refused(command)
    if why:
        sys.stderr.write(why + "\n")
        return 2
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["hook"]:
        sys.exit(hook(sys.stdin))
    print(__doc__)
