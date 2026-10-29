"""THE PREPARED ENTRY'S TELEGRAM TEXTS, AS VINCENT VALIDATED THEM (UX-P, 2026-10-21, f746af9a): the list, the card and
the confirmation at Approve for A, B and C, the card prepared, the trader's messages, the card cancelled — played
through the desk on the path scene (`tests/prepared_entry_scene.py`). Each text is pinned by its sha256 in
`tests/fixtures/momentum/ux-prepared/VALIDATED.json`: a visible change fails here until he validates it."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import pytest

from tests.prepared_entry_scene import journeys
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture

GOLDEN = Path(__file__).parent / "fixtures" / "momentum" / "ux-prepared"


@pytest.fixture
def texts(tmp_path, sdk_types):
    return journeys(tmp_path)


def _expected(manifest) -> dict:
    """The validated hashes, with the CANDIDATES awaiting Vincent's grouped decision over them (the four journeys,
    2026-10-29): listed state by state, never a validation — validated, they move into « states »."""
    return dict(manifest["states"], **(manifest.get("candidate") or {}).get("states", {}))


def test_each_text_reads_exactly_as_its_reference(texts):
    manifest = json.loads((GOLDEN / "VALIDATED.json").read_text())
    assert sorted(texts) == sorted(_expected(manifest))
    for state, text in texts.items():
        path = GOLDEN / f"{state}.html"
        if os.environ.get("OI_UX_GOLDENS") == "write":
            path.write_text(text + "\n", encoding="utf-8")
        assert text + "\n" == path.read_text(encoding="utf-8"), f"the visible text of « {state} » changed — Vincent's decision"


def test_no_text_changes_without_vincent_s_validation():
    manifest = json.loads((GOLDEN / "VALIDATED.json").read_text())
    got = {p.stem: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(GOLDEN.glob("*.html"))}
    assert got == _expected(manifest) and manifest["validated"]["by"] == "Vincent"
