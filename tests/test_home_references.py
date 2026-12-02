"""THE HOME'S PINNED REFERENCES (lot H1): each state of the Home — no idea, zero, one, several Ready, all out of their zone,
the capture late — on the real capture of `tests/home_scene.py`, pinned under `tests/fixtures/home/web/` once Vincent has
validated the integrated screens (D7 — GO WITH CONDITIONS: « Vincent valide les écrans réels intégrés »). Written by a
re-pin (`python3 scripts/local_tests.py --repin`, `OI_UX_GOLDENS=write`) after his words, never before: until then, each
state fails « not pinned »."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from tests import home_scene as S

HERE = Path(__file__).parent / "fixtures" / "home" / "web"


@pytest.fixture(autouse=True)
def _network(monkeypatch):
    monkeypatch.setenv("OI_NETWORK", "mainnet")


@pytest.mark.parametrize("state", S.STATES)
def test_the_home_reads_exactly_as_its_reference(state):
    text = S.page(state)
    path = HERE / f"home-{state}.html"
    if os.environ.get("OI_UX_GOLDENS") == "write":
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    assert path.exists(), f"« home/web/home-{state}.html » not pinned — Vincent's validation of the integrated Home"
    assert text == path.read_text(encoding="utf-8"), f"« home/web/home-{state}.html » changed — Vincent's validation"
