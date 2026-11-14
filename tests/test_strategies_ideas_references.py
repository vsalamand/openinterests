"""STRATEGIES › IDEAS' NEW SURFACES, PINNED (`docs/machine/STRATEGIES-IDEAS-MANDATE.md` rev. 1, §8, checkpoint UX-S2):
Ideas on the real day of 2026-11-14 and with no idea at all, and the library at its own address — each by its sha256 in
`tests/fixtures/strategies_ideas/web/VALIDATED.json`. Pinned at construction; validated by Vincent at the checkpoint,
its words then recorded by hand (a new surface is never named silently, `scripts/name_validation.py`)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from openinterests.research.strategies import pages
from tests.test_parcours_common import pinned
from tests.test_strategies_ideas_page import NOW, real_day, scene

HERE = Path(__file__).parent / "fixtures" / "strategies_ideas" / "web"


def states(tmp_path) -> dict:
    day = pages.render(real_day(tmp_path / "day"), now_ms=NOW)
    empty = pages.render(scene(tmp_path / "empty", []), now_ms=NOW)
    return {"strategies-ideas": day["strategies/index.html"], "strategies-ideas-empty": empty["strategies/index.html"],
            "strategies-library": day["strategies/library/index.html"]}


def test_each_surface_reads_as_its_reference(tmp_path):
    for name, text in states(tmp_path).items():
        pinned(f"{name}.html", text, "../strategies_ideas/web")


def test_no_surface_changes_without_its_pin():
    manifest = json.loads((HERE / "VALIDATED.json").read_text())
    got = {p.stem: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(HERE.glob("*.html"))}
    assert got == manifest["states"], "a Strategies › Ideas surface changed without its pin"
