"""A BROWSER STARTED BY A TEST IS STOPPED EVEN WHEN ITS PAGE FAILS (CI of #1625, run 46686369059).

A fixture that starts Playwright by hand (`sync_playwright().start()`) and fails before its `yield` — the Builder's
`.kcard` never shown once its address led to the Home (lot H1) — never reached its `pw.stop()`: the asyncio loop it
left running in the pytest worker made every later Playwright test of that worker fail (« It looks like you are using
Playwright Sync API inside the asyncio loop »), 147 tests over four parts after one timeout. A `with
sync_playwright()` block stops it whatever happens; a hand-started one is followed at once by the `try:` whose
`except` stops it."""
from __future__ import annotations

from pathlib import Path

TESTS = Path(__file__).resolve().parent


def unguarded(text: str) -> list:
    """The lines that start Playwright by hand without a `try:` right after them."""
    lines = text.splitlines()
    return [i + 1 for i, line in enumerate(lines) if "sync_playwright().start()" in line
            and not (i + 1 < len(lines) and lines[i + 1].strip() == "try:")]


def test_a_hand_started_playwright_is_stopped_when_its_page_fails():
    got = {p.name: unguarded(p.read_text(encoding="utf-8")) for p in sorted(TESTS.glob("*.py")) if p.name != Path(__file__).name}
    assert {k: v for k, v in got.items() if v} == {}


def test_the_guard_reads_a_start_without_its_try():
    assert unguarded("pw = playwright.sync_playwright().start()\nb = pw.chromium.launch()\n") == [1]
    assert unguarded("pw = playwright.sync_playwright().start()\ntry:\n    b = pw.chromium.launch()\n") == []
