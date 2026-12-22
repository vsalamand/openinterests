"""MARKETS' THEMES IN A REAL BROWSER (metrics mandate, revision 3, §1.5 and §3; M2, validated on 2026-12-01): an open
page keeps its theme; a family's ⓘ opens its sheet over the editor; a profile that kept nothing opens on Levels and the
floor; the captures without categories. What the script draws is what the server writes next."""
from __future__ import annotations

import pytest

from openinterests.app import columns
from tests.test_markets_columns_browser import Scene, _open, _settled, browser  # noqa: F401



@pytest.mark.journey
def test_a_profile_that_kept_nothing_opens_on_levels_all_markets_and_the_floor(tmp_path, browser):
    """A new user's Markets (framing 93-markets-levels, Vincent 2026-12-14: « Markets Levels puis Movers »): Levels, all
    its lists, then Previous day, week, month, Quarter · Year; every type; the floor « 24h volume from $5M » the page's
    one filter (decided by Vincent, 2026-11-30), no « Clear »."""
    scene = Scene(tmp_path, kept=False)
    p = _open(browser, scene.serve())
    assert p.get_attribute("#oithemes .on", "data-view") == "levels"
    assert p.inner_text('#oifilters [data-g="types"]').strip() == "All markets"
    assert p.locator(".mls [data-l] span").all_inner_texts() == ["All", "Prev day", "Prev week", "Prev month", "Quarter, year"]
    assert p.inner_text('#oifilters [data-edit="page:0"]') == "24h volume from $5M"
    assert not p.query_selector('#oifilters [data-g="clear"]')
    assert columns.load(scene.root)["scope"]["where"] == [columns.FLOOR]
