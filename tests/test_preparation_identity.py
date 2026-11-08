"""SUCCESSIVE PREPARATIONS ARE NEVER CONFUSED (GPT review of #1223's closure, 2026-11-08): dropped then made again, a
preparation's revision restarted at 1 — an old tab holding revision 1 changed the new one, and an old visit's reset,
arriving late, dropped it. A revision now only grows for an asset, across drops; a reset names the revision it saw."""
from __future__ import annotations

import pytest

from tests.test_asset_page import browser, scene  # noqa: F401 — the fixture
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


def test_a_reset_naming_no_revision_never_drops_a_preparation(tmp_path, sdk_types):
    """Consolidated review of #1227: a page served before the fix sends its reset without a revision — it dropped the
    newest preparation, the objection's second sentence. A reset names the preparation it saw, or drops nothing."""
    from openinterests.research import manual
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"stop": "10", "base": "0", "page": True})
    got = s.desk.leave("AVAX")
    assert got["ok"] is False and manual.draft(s.root, "AVAX")["stop"] == "10"


def test_a_refused_reset_keeps_the_panel_hidden_until_the_page_reads_the_newer_preparation(tmp_path, sdk_types, browser):
    """Consolidated review of #1227: after a refused reset, the old panel showed again before the page read the newer
    preparation — a gesture then changed what the page never showed. Hidden until the new view is applied."""
    import re
    from tests.test_asset_page import Served
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"stop": "10", "base": "0", "page": True})
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    held = []
    p.route("**/api/asset/leave", lambda r: held.append(("leave", r)))
    p.route("**/api/asset/view*", lambda r: held.append(("view", r)) if held and held[0][0] == "leave" else r.continue_())
    p.goto(srv.url())
    p.wait_for_function("() => true")
    for _ in range(100):
        if any(k == "leave" for k, _ in held):
            break
        p.wait_for_timeout(50)
    #: another page makes a newer preparation meanwhile: this visit's reset is refused
    rev = s.desk.asset("AVAX")["rev"]
    s.desk.prepare("AVAX", {"stop": "9.9", "base": str(rev), "page": True})
    next(r for k, r in held if k == "leave").continue_()
    for _ in range(100):
        if any(k == "view" for k, _ in held):
            break
        p.wait_for_timeout(50)
    assert any(k == "view" for k, _ in held)
    assert p.evaluate("() => getComputedStyle(document.getElementById('oiprep')).visibility") == "hidden"
    next(r for k, r in held if k == "view").continue_()
    p.wait_for_function("() => getComputedStyle(document.getElementById('oiprep')).visibility === 'visible'")
    assert "$9.9" in p.inner_text("#oiprep")
    srv.server.shutdown()
