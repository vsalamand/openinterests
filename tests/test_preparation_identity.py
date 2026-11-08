"""SUCCESSIVE PREPARATIONS ARE NEVER CONFUSED (GPT review of #1223's closure, 2026-11-08): dropped then made again, a
preparation's revision restarted at 1 — an old tab holding revision 1 changed the new one, and an old visit's reset,
arriving late, dropped it. A revision now only grows for an asset, across drops; a reset names the revision it saw."""
from __future__ import annotations

import pytest

from tests.test_asset_page import scene
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _rev(s):
    from openinterests.research import manual
    return int((manual.draft(s.root, "AVAX") or {}).get("rev") or 0)


def test_an_old_tab_never_changes_the_preparation_made_after_a_reset(tmp_path, sdk_types):
    from openinterests.research import manual
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"stop": "10", "base": "0", "page": True})          # tab A: revision 1
    a_base = str(_rev(s))
    assert s.desk.leave("AVAX", base=a_base)["ok"]                             # tab B: a new visit resets it
    b = s.desk.asset("AVAX")                                                  # what the new page shows
    s.desk.prepare("AVAX", {"stop": "9.9", "base": str(b["rev"]), "page": True})   # tab B prepares
    assert str(_rev(s)) != a_base                                               # never revision 1 again
    got = s.desk.prepare("AVAX", {"target": "12", "base": a_base, "page": True})   # tab A, its old revision
    assert got.get("ok") is False and "another page" in (got.get("say") or ""), got
    assert manual.draft(s.root, "AVAX")["stop"] == "9.9" and "target" not in manual.draft(s.root, "AVAX")


def test_a_late_reset_never_drops_the_preparation_made_after_it(tmp_path, sdk_types):
    from openinterests.research import manual
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"stop": "10", "base": "0", "page": True})
    old = str(_rev(s))                                                         # a visit saw this revision
    assert s.desk.leave("AVAX", base=old)["ok"]                                # one reset answered
    b = s.desk.asset("AVAX")                                                  # what the new page shows
    s.desk.prepare("AVAX", {"stop": "9.9", "base": str(b["rev"]), "page": True})   # the new preparation
    got = s.desk.leave("AVAX", base=old)                                        # the same reset, late
    assert got["ok"] is False
    assert manual.draft(s.root, "AVAX")["stop"] == "9.9"
