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


@pytest.mark.skip(reason="retired with the Watchlist (lot H1, 81-trading-intelligence/RETRAIT-SURFACES.md): its surface is out of the interface, its code kept")
def test_each_row_of_the_left_list_names_its_strategy_and_opens_its_idea(tmp_path, sdk_types, browser):
    s, _short = _desk_scene(tmp_path)
    srv = Served(s, tmp_path)
    p = _tab(srv, browser, "/asset/avax/?from=ideas&idea=avax-long")
    #: one close, one market: by the strategy's name (§3.4); BTC's Short, a market Testnet does not trade, at the foot
    assert p.is_visible(".lp") and _rows(p) == ["avax-short", "avax-long"]
    assert p.inner_text(".lp [data-off]") == "1 not traded on Testnet"
    for r in p.query_selector_all(".lp a.irow"):
        said = r.inner_text()
        assert ("Spot bid · Breakout" in said or "Short build-up · Breakdown" in said) and ("Long" in said or "Short" in said)
        assert re.search(r"\d+[mhd] ago|just now", said), said          # the scene's clock, not the browser's
    assert p.get_attribute(".lp a.irow.here", "data-idea") == "avax-long"
    _shot(p, "c-list-1280.png")
    #: a click changes the idea, the list kept on the left, the other card open
    p.click('.lp a.irow[data-idea="avax-short"]')
    p.wait_for_selector('.lp a.irow.here[data-idea="avax-short"]')
    assert p.get_attribute(OPEN, "data-idea") == "avax-short" and "from=ideas" in p.url
    #: under 1 180 px, no column on the left
    q = _tab(srv, browser, "/asset/avax/?from=ideas&idea=avax-long", width=400)
    assert not q.is_visible(".lp") and q.get_attribute(OPEN, "data-idea") == "avax-long"
    _shot(q, "c-from-ideas-400.png")
    srv.server.shutdown()


@pytest.mark.skip(reason="retired with the Watchlist (lot H1, 81-trading-intelligence/RETRAIT-SURFACES.md): its surface is out of the interface, its code kept")
def test_the_list_follows_the_user_s_filters_the_address_s_first(tmp_path, sdk_types, browser):
    """§3.4: the address's filters first — a strategy not followed included, in its side —, else the device's last
    choice among those followed (`oi.ideas`, the Ideas page's), else the strategies followed; the filter said over the
    list."""
    import json
    from openinterests.app import idea_list
    s, _short = _desk_scene(tmp_path)
    f = mine(s.root).joinpath(*idea_list.FOLLOWING_FILE)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"following": [LONG], "at": "2026-11-15T00:00:00Z"}))
    srv = Served(s, tmp_path)
    p = _tab(srv, browser, "/asset/avax/?from=ideas&idea=avax-long", store=f'{{"long":["{LONG}"],"short":[]}}')
    assert _rows(p) == ["avax-long"] and "Spot bid · Breakout" in p.inner_text(".lp .cdsc")
    p = _tab(srv, browser, "/asset/avax/?from=ideas&idea=avax-long", store='{"long":[],"short":["short-build-up-breakdown"]}')
    assert _rows(p) == ["avax-long"] and p.inner_text(".lp .cdsc") == "Followed"       # not followed: no choice kept
    p = _tab(srv, browser, "/asset/avax/?from=ideas&idea=avax-long&strategy=short-build-up-breakdown")
    assert sorted(_rows(p)) == ["avax-long", "avax-short"]
    #: the next asset opened from the list keeps the address's filters
    assert "short=short-build-up-breakdown" in p.get_attribute('.lp a.irow[data-idea="avax-short"]', "href")
    srv.server.shutdown()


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


@pytest.mark.skip(reason="retired with the Watchlist (lot H1, 81-trading-intelligence/RETRAIT-SURFACES.md): its surface is out of the interface, its code kept")
def test_a_page_left_open_reads_its_ideas_at_its_minute_the_card_gives_way_to_the_trade(tmp_path, sdk_types, browser):
    s, short = _desk_scene(tmp_path)
    srv = Served(s, tmp_path)
    p = _tab(srv, browser, "/asset/avax/?from=ideas&idea=avax-short", clock=True)
    _take(s, short)
    p.clock.run_for(61_000)
    p.wait_for_function("() => !document.querySelector('.idea [aria-expanded=\"true\"]')", timeout=10000)
    assert p.get_attribute('.idea [data-idea="avax-long"]', "aria-expanded") == "false"
    assert "Idea not found" not in p.inner_text(".dside")
    #: the chart holds the trade's prices, never the idea's level
    names = p.evaluate("() => Object.values(document.getElementById('oichart').oiChart.oiHeld||{})"
                       ".map(l => l.options().title)")
    assert "Level" not in names
    #: the list on the left read again: the Short taken has left it, no row marked, the filters applied again
    p.wait_for_function("() => !document.querySelector('.lp a.irow[data-idea=\"avax-short\"]')", timeout=5000)
    assert _rows(p) == ["avax-long"] and p.query_selector(".lp a.irow.here") is None
    assert p.inner_text(".lp .cdsc") == "Followed"
    _shot(p, "c-minute-gave-way-1280.png")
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


@pytest.mark.skip(reason="retired with the Watchlist (lot H1, 81-trading-intelligence/RETRAIT-SURFACES.md): its surface is out of the interface, its code kept")
@pytest.mark.parametrize("width", [1280, 400])
def test_the_strategies_list_comes_back_at_the_height_it_was_left(tmp_path, sdk_types, browser, width):
    """§5.1: the Strategies tab, or the browser's back, gives the list back with its scroll height — the filters and the
    tab are the Ideas page's own (`oi.ideas`, `oi.ideas.tab`)."""
    s, _short = _desk_scene(tmp_path)
    srv = Served(s, tmp_path)
    tall = "".join(f'<a class="row" href="/asset/avax/?from=ideas&idea=avax-short" style="display:block;height:80px">'
                   f"Row {n}</a>" for n in range(60))
    (tmp_path / "site" / "watchlist").mkdir()
    (tmp_path / "site" / "watchlist" / "index.html").write_text(ui.shell("Watchlist", "Watchlist", tall))
    p = browser.new_page(viewport={"width": width, "height": 860}, has_touch=width < 900, is_mobile=width < 900)
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(f"http://127.0.0.1:{srv.port}/watchlist/")
    p.evaluate("window.scrollTo(0, 1500)")
    p.wait_for_timeout(200)
    p.click("text=Row 25")
    p.wait_for_selector("#oiprep")
    p.go_back()
    p.wait_for_function("() => Math.abs(window.scrollY - 1500) < 4", timeout=5000)
    p.click("text=Row 25")
    p.wait_for_selector("#oiprep")
    #: the Strategies tab: a new visit of the list, the same height
    p.click("nav.desk a:text('Watchlist')" if width >= 900 else "nav.tabs a[href='watchlist/']")
    p.wait_for_function("() => location.pathname === '/watchlist/' && Math.abs(window.scrollY - 1500) < 4", timeout=5000)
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


@pytest.mark.skip(reason="retired with the Watchlist (lot H1, 81-trading-intelligence/RETRAIT-SURFACES.md): its surface is out of the interface, its code kept")
def test_the_list_says_no_ideas_when_the_strategies_followed_leave_none(tmp_path, sdk_types, browser):
    """Codex on fef4c809: ideas listed, none of a strategy followed, no choice made — every row hidden; the list says
    « No ideas », never an empty pane."""
    import json
    from openinterests.app import idea_list
    s, _short = _desk_scene(tmp_path)
    f = mine(s.root).joinpath(*idea_list.FOLLOWING_FILE)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"following": [], "at": "2026-11-15T00:00:00Z"}))
    srv = Served(s, tmp_path)
    p = _tab(srv, browser, "/asset/avax/?from=ideas&idea=avax-long")
    assert _rows(p) == [] and p.is_visible('.lp [data-empty="none"]') and not p.is_visible('.lp [data-empty="match"]')
    assert p.inner_text(".lp [data-said]") == "Followed"
    srv.server.shutdown()
