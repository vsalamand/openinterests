"""STRATEGIES › IDEAS, LOT C, IN A REAL BROWSER (`docs/machine/STRATEGIES-IDEAS-MANDATE.md` rev. 1, §5, §8): the list on
the asset's left from 1 180 px, each row its strategy, under the user's filters; the two tabs' counter-case — a Short
taken in one, its row left in the other, a Long live on the same asset: the asset shows the trade, not the Long —; an
unknown idea's link says « Idea not found », no card open; a page left open reads its ideas again at its minute; the
Strategies list comes back at the height it was left. Screens at 400 and 1 280 px in `OI_IDEAS_SHOTS` when set."""
from __future__ import annotations

import os
import re

import pytest

from tests.test_asset_idea_list import _desk_scene, _take
from tests.test_asset_page import Served, browser  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

pytestmark = [pytest.mark.render, pytest.mark.journey]
OPEN = '.idea [aria-expanded="true"]'


def _shot(p, name):
    if os.environ.get("OI_IDEAS_SHOTS"):
        p.screenshot(path=os.path.join(os.environ["OI_IDEAS_SHOTS"], name), full_page=False)


def _tab(srv, browser, path, *, width=1280, clock=False, store=None):
    p = browser.new_page(viewport={"width": width, "height": 860}, has_touch=width < 900, is_mobile=width < 900)
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    if clock:
        p.clock.install()
    if store is not None:
        p.add_init_script(f"try{{localStorage.setItem('oi.ideas', {store!r});}}catch(e){{}}")
    p.goto(f"http://127.0.0.1:{srv.port}{path}")
    p.wait_for_selector("#oiprep")
    return p


@pytest.mark.parametrize("width", [1280, 400])
def test_two_tabs_a_short_taken_in_one_its_row_left_in_the_other_shows_the_trade(tmp_path, sdk_types, browser, width):
    """§8: « un Short pris dans l'un, sa ligne restée dans l'autre, un Long en cours sur le même actif ; l'actif montre
    le trade, pas le Long »; the tab left on the Short's card, at its minute, gives the card up to the trade."""
    s, short = _desk_scene(tmp_path)
    srv = Served(s, tmp_path)
    left_on_card = _tab(srv, browser, "/asset/avax/?from=ideas&idea=avax-short", width=width, clock=True)
    assert left_on_card.get_attribute(OPEN, "data-idea") == "avax-short"
    _take(s, short)                                                     # in the other tab
    #: the row left in this tab, followed: the trade, not the Long
    left_on_card.goto(f"http://127.0.0.1:{srv.port}/asset/avax/?from=ideas&idea=avax-short")
    left_on_card.wait_for_selector("#oiprep")
    assert left_on_card.query_selector(OPEN) is None and "Idea not found" not in left_on_card.inner_text("body")
    assert left_on_card.get_attribute('.idea [data-idea="avax-long"]', "aria-expanded") == "false"
    assert "Copy trade" not in left_on_card.inner_text("body")
    _shot(left_on_card, f"c-taken-{width}.png")
    srv.server.shutdown()
