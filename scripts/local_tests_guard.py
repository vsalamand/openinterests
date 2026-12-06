#!/usr/bin/env python3
"""NO WHOLE SUITE ON THIS MAC (Vincent, 2026-11-21: « conserve les tests locaux ciblés, à un processus en priorité basse,
et les parcours complets en CI » ; « Ne reporte pas la consommation sur des suites complètes systématiques sur mon Mac
ou sur le VPS de production »). Claude Code's PreToolUse hook on `Bash` (event JSON on stdin):

    python3 scripts/local_tests_guard.py hook

A command that runs pytest on the whole `tests` directory, or on several processes (`-n 2`, `-n auto`), or every journey
(`-m journey` without a file), is refused — exit 2, the reason on stderr, which Claude reads — with the way to run what
the change concerns: `scripts/local_tests.py`. pytest on named files, one process, goes. Anything unread lets the
command go (exit 0): this guard never blocks what it does not understand. A test run piped into `tail` or `head` is
refused too: its output goes to a file, its failures read there. Python 3.9: the Mac's own `python3` runs it."""
from __future__ import annotations

import json
import re
import shlex
import sys

SAID = ("Not on this Mac (Vincent, 2026-11-21): local tests are targeted, low priority, on the script's processes "
        "alone (four at most, 2026-12-06); the whole suite runs in the proof. Run `python3 scripts/local_tests.py` "
        "(the tests the change concerns, their browser tests by its plan; `--repin` to rewrite the pinned references), or name the test files, without `-n`.")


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


CUT = ("A test run's output is never cut by `tail` or `head` (2026-11-29: a run piped to `tail` kept 2 of 55 failures' "
       "names): write it to a file (`> <log> 2>&1`), then read its failures there.")


def _runs_tests(tokens: list) -> bool:
    return _invoked(tokens) is not None or any(t.endswith("local_tests.py") for t in tokens)


def cut(command: str) -> "str | None":
    """Why this command cuts a test run's output, or None: pytest or `local_tests.py` piped into `tail` or `head`."""
    for segment in re.split(r"&&|\|\||;|\n", command):
        stages = segment.split("|")
        for k, stage in enumerate(stages[:-1]):
            try:
                tokens = shlex.split(stage, comments=True)
            except ValueError:
                tokens = stage.split()
            if not _runs_tests(tokens):
                continue
            for later in stages[k + 1:]:
                head = (later.split() or [""])[0].rsplit("/", 1)[-1]
                if head in ("tail", "head"):
                    return CUT
    return None


def refused(command: str) -> "str | None":
    """Why this shell command is refused here, or None."""
    if cut(command):
        return CUT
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
