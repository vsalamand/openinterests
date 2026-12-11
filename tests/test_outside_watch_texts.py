"""THE OUTSIDE WATCH'S TELEGRAM TEXTS, PINNED (framing 91, lot 5; validated by Vincent on 2026-12-11: « ok, continue »).

Each text the watch can send (`scripts/machine/outside_watch.py::message`) is written once under
tests/fixtures/outside_watch/ux/ and pinned by its sha256 in VALIDATED.json: a visible change fails here until
Vincent validates it.

    OI_UX_GOLDENS=write pytest tests/test_outside_watch_texts.py      # re-write the texts, then his validation
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "tests" / "fixtures" / "outside_watch" / "ux"
sys.path.insert(0, str(ROOT / "scripts" / "machine"))
import outside_watch as W  # noqa: E402

STATES = {
    "site-down": lambda: W.message("app.openinterests.trade", "unreachable: [Errno -2] Name or service not known"),
    "site-back": lambda: W.message("app.openinterests.trade", None),
    "backup-late": lambda: W.message("backups", "no archive kept since 2026-12-10 02:06 UTC"),
    "backup-kept-again": lambda: W.message("backups", None, ("2026-12-10",)),
}


@pytest.mark.parametrize("state", sorted(STATES))
def test_each_text_reads_exactly_as_the_reference(state):
    text = STATES[state]()
    path = GOLDEN / f"{state}.html"
    if os.environ.get("OI_UX_GOLDENS") == "write":
        path.write_text(text + "\n", encoding="utf-8")
    assert text + "\n" == path.read_text(encoding="utf-8"), f"the text « {state} » changed: Vincent's decision"


def test_no_text_changes_without_vincent_s_validation():
    manifest = json.loads((GOLDEN / "VALIDATED.json").read_text())
    got = {p.stem: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(GOLDEN.glob("*.html"))}
    assert got == manifest["states"], "a visible text changed without Vincent's validation"
