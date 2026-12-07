#!/usr/bin/env python3
"""NO TEST FOR A RARE CASE WITHOUT IMPACT (Vincent, 2026-12-07: « N'optimise pas pour les edge cases », « cela doit être
gardé par un hook. Comme les tests sans impact doivent être supprimés et jamais ajoutés »). That day three of four red
full proofs fell on browser tests of rare layout cases (a legend's line count, a late font, a dock's height); the
chart lot alone had grown its test file from 31 to 90 tests.

Claude Code's PreToolUse hook on `Edit`, `MultiEdit` and `Write` (`tool_input`: `file_path`, `old_string`,
`new_string`, `edits`, `content`):

    python3 scripts/test_impact_guard.py hook

A write that adds a test (`def test_`) to a browser test file, or creates one, is refused (exit 2, one line on stderr)
unless the file guards what has impact: the capital (orders, execution, account, stop, signature, keys, Mainnet), an
essential journey (`journey` in its name), or the delivery's own tooling (`IMPACT`). A browser test is one that
drives a browser in what the write adds (a test taking the `browser` fixture, or Playwright launched). Unit tests,
which run in milliseconds and never flake on a font, are never refused; nor is removing a test or changing one.
Anything unread lets the write go (exit 0).
"""
import json
import os
import re
import sys

#: a file whose name says it guards the capital, an essential journey or the delivery's tooling
IMPACT = re.compile(r"order|execution|account|stop|sign|key|capital|mainnet|wallet|approv|position|isolation|"
                    r"journey|ticket|trad|entry|exit|size|fill|settle|confirm|budget|network|_rr|risk|"
                    r"merge|guard|harness|local_tests|pr_says|deliver|proof|ci_", re.I)
#: A BROWSER TEST IS ONE THAT DRIVES A BROWSER: a test taking the `browser` fixture or launching Playwright in what the
#: write adds — never a word in a docstring, nor the file's other tests (a unit test beside a browser one goes)
BROWSER = re.compile(r"def test_\w*\([^)]*\bbrowser\b|sync_playwright\(|\.chromium\.launch\(|mark\.render\b|"
                     r"\b_open\(|\.goto\(|\.evaluate\(|\.locator\(|\.screenshot\(")
TEST = re.compile(r"^\s*def test_", re.M)


def tests_added(given: dict, before: str) -> int:
    """How many `def test_` the write adds to the file as it stood (`before`)."""
    if "content" in given:
        return len(TEST.findall(str(given.get("content") or ""))) - len(TEST.findall(before))
    edits = given.get("edits") or [{"old_string": given.get("old_string"), "new_string": given.get("new_string")}]
    return sum(len(TEST.findall(str(e.get("new_string") or ""))) - len(TEST.findall(str(e.get("old_string") or "")))
               for e in edits)


def judge(event: dict):
    """None to let the write go, else the refusal's text."""
    given = event.get("tool_input") or {}
    path = str(given.get("file_path") or "")
    name = os.path.basename(path)
    if not (re.fullmatch(r"test_\w+\.py", name) and "/tests/" in path) or IMPACT.search(name):
        return None
    try:
        before = open(path).read()
    except OSError:
        before = ""
    added = (str(given.get("content") or "") + str(given.get("new_string") or "")
             + "".join(str(e.get("new_string") or "") for e in given.get("edits") or []))
    if not BROWSER.search(added) or tests_added(given, before) <= 0:
        return None
    return (f"Test refusé : {name} est un test navigateur sans capital ni parcours essentiel (Vincent, 2026-12-07 : "
            "« N'optimise pas pour les edge cases »). Un défaut de mise en page se corrige sans test et se dit en limite "
            "dans la PR. / Test refused: a browser test with no capital or essential journey is never added.")


def main() -> int:
    if sys.argv[1:] != ["hook"]:
        print(__doc__)
        return 0
    try:
        refusal = judge(json.load(sys.stdin))
    except Exception:
        return 0
    if refusal:
        print(refusal, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
