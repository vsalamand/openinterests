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
import sys

PYTEST = re.compile(r"\bpytest\b")
#: THE WHOLE SUITE: `tests` or `tests/` as a path argument, alone (never `tests/test_x.py`)
WHOLE = re.compile(r"(?:^|\s)\.?/?tests/?(?=\s|$|;|&|\|)")
PROCESSES = re.compile(r"(?:^|\s)-n\s*(?:auto|[2-9]|\d{2,})\b|--numprocesses")
SAID = ("Not on this Mac (Vincent, 2026-11-21): local tests are targeted, one process, low priority; the whole suite and "
        "the journeys run in CI. Run `python3 scripts/local_tests.py` (the tests the change concerns; `--journeys` for "
        "theirs, `--repin` to rewrite the pinned references), or name the test files, without `-n`.")


def refused(command: str) -> "str | None":
    """Why this shell command is refused here, or None."""
    for part in re.split(r"&&|\|\||;|\n|\|", command):
        #: PYTEST RUN, NOT NAMED: `-m pytest`, or `pytest` heading the command (never `grep pytest`)
        m = re.search(r"-m\s+pytest\b", part) or re.match(
            r"\s*(?:\w+=\S*\s+)*(?:nice(?:\s+-n\s+\d+)?\s+)?(?:\S*/)?pytest\b", part)
        if not m:
            continue
        part = part[m.end():]                             # pytest's own arguments — never `nice -n 19` before it
        if WHOLE.search(part) or PROCESSES.search(part):
            return SAID
        #: NO TARGET AT ALL RUNS `testpaths`, the whole suite (Codex on d8784c95: `python -m pytest -q`)
        if not re.search(r"(?:^|\s)[\w./-]*(?:/|\.py\b)", part):
            return SAID
        if re.search(r"-m\s+[\"']?journey\b", part) and not re.search(r"tests/test_\S+\.py", part):
            return SAID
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
