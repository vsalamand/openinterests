"""STRATEGIES › IDEAS' NEW SURFACES, PINNED (`docs/machine/STRATEGIES-IDEAS-MANDATE.md` rev. 1, §8, checkpoint UX-S2):
Ideas on the real day of 2026-11-14 and with no idea at all, and the library at its own address — each by its sha256 in
`tests/fixtures/strategies_ideas/web/VALIDATED.json`. Pinned at construction; validated by Vincent at the checkpoint,
its words then recorded by hand (a new surface is never named silently, `scripts/name_validation.py`)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from openinterests.research.strategies import pages
from tests.test_parcours_common import pinned, pinned_part
from tests.test_strategies_ideas_page import NOW, real_day, scene

HERE = Path(__file__).parent / "fixtures" / "strategies_ideas" / "web"


def part(root) -> dict:
    """THE SCENE'S ACCOUNT PART (plan A3, lot 2), as the desk answers it — no chip: these references named no account."""
    from openinterests.account import files as account_files
    from openinterests.research.momentum_breakout import pages as mpages
    from tests.conftest import SCENE_ACCOUNT
    with account_files.account(account_files.configured(root) or SCENE_ACCOUNT):
        return dict(mpages.account_part(root, None), account=None, chip="", steps=None)


def states(tmp_path, parts=None) -> dict:
    from openinterests.account import files as account_files
    from openinterests.research.strategies import playbook
    from tests.conftest import SCENE_ACCOUNT
    day = pages.render(real_day(tmp_path / "day"), now_ms=NOW)
    empty = pages.render(scene(tmp_path / "empty", []), now_ms=NOW)
    #: AN ADDRESS'S PUBLIC PROFILE (UX-B1 mockup 13; Vincent on UX-B2, 2026-11-18): the operator's, its catalogue
    prof = real_day(tmp_path / "prof")
    (prof / account_files.OPERATOR).write_text(json.dumps({"address": SCENE_ACCOUNT}))
    if parts is not None:
        parts.update({"strategies-ideas": part(tmp_path / "day"), "strategies-ideas-empty": part(tmp_path / "empty"),
                      "strategies-library": part(tmp_path / "day"), "watchlist-profile": part(prof)})
    return {"strategies-ideas": day["watchlist/index.html"], "strategies-ideas-empty": empty["watchlist/index.html"],
            "strategies-library": day["watchlist/library/index.html"],
            "watchlist-profile": playbook.page_at(prof, f"watchlist/by/{SCENE_ACCOUNT}/")}


def test_each_surface_reads_as_its_reference(tmp_path):
    parts = {}
    for name, text in states(tmp_path, parts).items():
        pinned(f"{name}.html", text, "../strategies_ideas/web")
        pinned_part(f"{name}.part.json", parts[name], "../strategies_ideas/web")


def test_no_surface_changes_without_its_pin():
    manifest = json.loads((HERE / "VALIDATED.json").read_text())
    got = {p.stem: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(HERE.glob("*.html"))}
    assert got == manifest["states"], "a Strategies › Ideas surface changed without its pin"
