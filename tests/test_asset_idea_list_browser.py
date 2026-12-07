"""STRATEGIES › IDEAS, LOT C, IN A REAL BROWSER (`docs/machine/STRATEGIES-IDEAS-MANDATE.md` rev. 1, §5, §8): the list on
the asset's left from 1 180 px, each row its strategy, under the user's filters; the two tabs' counter-case — a Short
taken in one, its row left in the other, a Long live on the same asset: the asset shows the trade, not the Long —; an
unknown idea's link says « Idea not found », no card open; a page left open reads its ideas again at its minute; the
Strategies list comes back at the height it was left. Screens at 400 and 1 280 px in `OI_IDEAS_SHOTS` when set."""
from __future__ import annotations

import os
import re

import pytest

from openinterests.app import ui
from tests.test_asset_idea_list import LONG, _desk_scene, _take
from tests.test_asset_page import Served, browser  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam
from tests.account_scene import mine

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


def _rows(p):
    return p.eval_on_selector_all(".lp a.irow:not([hidden])", "rs => rs.map(r => r.dataset.idea)")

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

def test_a_card_left_open_and_still_live_is_kept_as_it_is_at_its_minute(tmp_path, sdk_types, browser):
    """The minute redraws the ideas only when what they say changed: a « Why » opened stays open, the preparation
    untouched."""
    s, _short = _desk_scene(tmp_path)
    srv = Served(s, tmp_path)
    p = _tab(srv, browser, "/asset/avax/?from=ideas&idea=avax-short", clock=True)
    p.click(".iwhy summary")
    p.evaluate("document.getElementById('oiideas').dataset.mine = '1'")
    p.clock.run_for(61_000)
    p.wait_for_timeout(600)
    assert p.evaluate("document.getElementById('oiideas').dataset.mine") == "1"
    assert p.evaluate("document.querySelector('.iwhy').open") is True
    srv.server.shutdown()


@pytest.mark.parametrize("width", [1280, 400])
def test_an_unknown_idea_s_link_says_idea_not_found_and_opens_none(tmp_path, sdk_types, browser, width):
    s, _short = _desk_scene(tmp_path)
    srv = Served(s, tmp_path)
    p = _tab(srv, browser, "/asset/avax/?from=ideas&idea=avax-short-1700000000000", width=width, clock=True)
    assert p.is_visible("text=Idea not found") and p.query_selector(OPEN) is None
    assert {x.get_attribute("aria-expanded") for x in p.query_selector_all(".idea:not(.gone) .ih")} == {"false"}
    _shot(p, f"c-not-found-{width}.png")
    #: still so after its minute
    p.clock.run_for(61_000)
    p.wait_for_timeout(600)
    assert p.is_visible("text=Idea not found") and p.query_selector(OPEN) is None
    srv.server.shutdown()

@pytest.mark.parametrize("width", [1280, 400])
def test_the_idea_cards_share_the_ticket_s_edges_never_the_screen_s(tmp_path, sdk_types, browser, width):
    """ON A PHONE THE CARDS RAN EDGE TO EDGE (served a77eac4f, 2026-11-14): the asset's ideas, its open card and its folded
    ones, line up with the order ticket under them — its 16 px from the screen's edges on a phone, its column on a desktop;
    each card names its price Mainnet's, the ticket its own Testnet's (Vincent, 2026-11-14)."""
    s, _short = _desk_scene(tmp_path)
    srv = Served(s, tmp_path)
    p = _tab(srv, browser, "/asset/avax/?from=ideas&idea=avax-long", width=width)
    tb = p.eval_on_selector("#oiprep", "e => { const r = e.getBoundingClientRect(); return [r.left, r.right]; }")
    cards = p.eval_on_selector_all(".ideas .idea", "es => es.map(e => { const r = e.getBoundingClientRect(); "
                                                  "return [r.left, r.right]; })")
    assert len(cards) == 2 and all(c == tb for c in cards), (cards, tb)
    if width < 900:
        assert tb == [16, width - 16]
    assert p.inner_text(".idea:not(.shut) .ib .cr >> nth=0").split("\n")[0] == "Price"
    assert p.inner_text("#oiprep .hr >> nth=0").split("\n")[0] == "Testnet price"
    _shot(p, f"c-network-{width}.png")
    srv.server.shutdown()
