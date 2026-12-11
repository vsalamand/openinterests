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
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "tests" / "fixtures" / "outside_watch" / "ux"
sys.path.insert(0, str(ROOT / "scripts" / "machine"))
import outside_watch as W  # noqa: E402

KEPT = 1796868360.0                                  # 2026-12-10 02:06 UTC, the last archive the stamp says


def _backup_late() -> str:
    """The cause as `backup_problem` words it (never a sentence written here): 2026-12-11 without its archive."""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / W.BACKUP_STAMP).write_text(f"{KEPT}\n")
        problem = W.backup_problem(Path(d), KEPT + 2 * W.DAY_S, KEPT)
    assert problem
    return W.message("backups", problem)


STATES = {
    "site-down": lambda: W.message("app.openinterests.trade", "unreachable: [Errno -2] Name or service not known"),
    "site-back": lambda: W.message("app.openinterests.trade", None),
    "backup-late": _backup_late,
    "backup-kept-again": lambda: W.message("backups", None, ("2026-12-11",)),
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
