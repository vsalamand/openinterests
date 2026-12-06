#!/usr/bin/env python3
"""The push guard for every git client (Vincent, 2026-12-06: the delivery rules apply whatever the harness).
`scripts/push_guard.py` is a Claude Code hook; this adapter gives the same answer to git itself:

    sh scripts/install_hooks.sh        # once per clone: git config core.hooksPath .githooks

`.githooks/pre-push` then runs this script with the refs git is about to push on stdin, one per line
(`<local ref> <local sha> <remote ref> <remote sha>`, githooks(5)). Each commit pushed is handed to
`push_guard.refused()`: a tree `scripts/local_tests.py` has not stamped on this machine is refused (exit 1, the reason
on stderr), a stamped one goes, a ref deletion goes. As the Claude Code hook, it never blocks on its own failure: a
line it cannot read, a tree it cannot resolve, it lets the push go (exit 0). `git push --no-verify` skips it: the
merge is where a proof is required of everyone (`docs/ci-pilote.md`). Python 3.9: the Mac's own `python3` runs it."""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import push_guard  # noqa: E402

SHA = re.compile(r"[0-9a-f]{40,64}")


def main(stdin, cwd: str, stamps: Path = push_guard.STAMPS) -> int:
    try:
        for line in stdin:
            fields = line.split()
            if len(fields) != 4 or not SHA.fullmatch(fields[1]) or not fields[1].strip("0"):
                continue                                    # not a ref line, or a deletion: nothing is pushed
            why = push_guard.refused(f"git push origin {fields[1]}", cwd, stamps)
            if why:
                sys.stderr.write(why + "\n")
                return 1
    except Exception:                                       # noqa: BLE001 — the hook never blocks on its own failure
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.stdin, os.getcwd()))
