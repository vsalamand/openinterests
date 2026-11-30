"""STRATEGIES › IDEAS AND LIBRARY, THE INDEPENDENT REVIEW OF THE INTEGRATION (4/5, 2026-11-14): one form for « Browse
Library », one label for « Followed » with its count on both pages, one « Next close » — the right one for the side's
strategies —, « Clear filters » on the asset's list too; and, in a real browser at 400 and 1 280 px, the phone's Library
row keeping its plan and Stop, the way to Library clear of the columns, one rule between visible rows, a loading price no
wider than a price, the ended rows aligned with the live ones, the filters' bar at the same height on both pages, the
folded card's chevron centred on its title."""
from __future__ import annotations

import re

import pytest

from openinterests.ideas import trade_ideas as ideas
from openinterests.app import idea_list
from openinterests.ideas.strategies import ideas_page, library
from openinterests.ideas.strategies import store
from tests.test_asset_idea_list import LIVE, NOW as ANOW, STRATS
from tests.test_asset_page import browser  # noqa: F401 — the fixture
from tests.test_strategies_ideas_page import H, H4, NOW, an_idea, real_day, scene
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

SPOT, SPIKE = "spot-bid-breakout", "volume-spike-breakout"
DAY = 24 * H


def test_browse_library_is_one_form_the_product_s_button():
    """« Browse Library »: the button « You follow no strategy » already offers, never a bare text link."""
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as d:
        html = ideas_page.page(scene(Path(d), []), now_ms=NOW)
    assert html.count('<a class="btn" href="watchlist/library/">Browse Library</a>') == 2 and "slgo" not in html


def test_ideas_shows_the_strategies_library_says_followed(tmp_path):
    """One object, one figure: the strategies Ideas shows by itself are those Library counts « Followed » — no
    « Followed » toggle of its own on Ideas (Vincent, 2026-11-15)."""
    import json
    root = real_day(tmp_path)
    store.unfollow(root, SPOT, now="2026-11-14T00:00:00Z")
    n = int(re.search(r'data-lf="followed"[^>]*>Followed <em data-lfn>(\d+)</em>', library.page(root, NOW)).group(1))
    html = ideas_page.page(root, now_ms=NOW)
    data = json.loads(re.search(r'<script type="application/json" id="sidata">(.*?)</script>', html).group(1))
    assert len(data["followed"]) == n and SPOT not in data["followed"] and 'data-f="followed"' not in html


def test_one_next_close_the_side_s_strategies_own(tmp_path):
    """The next close said once — in the empty column, as §3.6 says —, the earliest close of that side's strategies in
    service: the Long side with only a Daily strategy says the day's close, never the 4H's."""
    root = scene(tmp_path, [])
    store.unobserve(root, SPOT, now="2026-11-14T00:00:00Z")
    html = ideas_page.page(root, now_ms=NOW)
    assert "next close" not in html.split('<div id="sideas">')[0]
    col = lambda side: html.split(f'data-side="{side}"', 1)[1].split("</section>", 1)[0]  # noqa: E731
    assert f'Next close <time data-at="{(NOW // DAY + 1) * DAY}"' in col("long")
    assert f'Next close <time data-at="{(NOW // H4 + 1) * H4}"' in col("short")


def test_the_asset_s_list_says_clear_filters_when_they_leave_nothing():
    html = idea_list.section(LIVE, {}, strategies=STRATS, states={}, now_ms=ANOW)
    match = re.search(r'<div class="cempty" data-empty="match" hidden>(.*?)</div>', html).group(1)
    assert "No ideas match" in match and '<button type="button" class="btn" data-iclear>Clear filters</button>' in match


# -- in a real browser ------------------------------------------------------------------------------------------------
@pytest.mark.skip(reason="retired with the Watchlist (lot H1, 81-trading-intelligence/RETRAIT-SURFACES.md): its surface is out of the interface, its code kept")
@pytest.mark.render
@pytest.mark.journey
def test_the_asset_s_clear_filters_lists_every_idea_again(tmp_path, sdk_types, browser):
    from tests.test_asset_idea_list import _desk_scene
    from tests.test_asset_idea_list_browser import Served, _rows, _tab
    s, _short = _desk_scene(tmp_path)
    srv = Served(s, tmp_path)
    #: EACH SIDE ITS CHOICE (Vincent, 2026-11-15): a Long strategy named, the Long side's only — the Short side keeps
    #: the strategies followed
    p = _tab(srv, browser, f"/asset/avax/?idea=avax-long&from=ideas&strategy={SPIKE}")
    assert _rows(p) == ["avax-short"] and not p.is_visible('[data-empty="match"]')
    p = _tab(srv, browser, f"/asset/avax/?idea=avax-long&from=ideas&long={SPIKE}&short={SPIKE}")
    assert _rows(p) == [] and p.is_visible('[data-empty="match"]')
    p.click("[data-iclear]")
    assert _rows(p) == ["avax-short", "avax-long"] and "long=" not in p.url and "short=" not in p.url
    srv.server.shutdown()


def _site(tmp_path):
    from tests.test_strategies_ideas_browser import Site, _book
    site = Site(tmp_path)
    t = site.t // H * H
    site.write(_book(site.close) + [dict(an_idea("ETH", level="3100", close=site.close - H4),
                                         end={"reason": "stop", "at_ms": t - H})])
    site.render()
    return site


@pytest.mark.render
@pytest.mark.journey
@pytest.mark.parametrize("width", [1280, 400])
def test_the_layout_holds(tmp_path, sdk_types, browser, width):
    site = _site(tmp_path)
    try:
        p = site.open(browser, width=width)
        p.evaluate("localStorage.clear()")
        p.reload()
        #: A LOADING PRICE NO WIDER THAN A PRICE (SOL's is never read in the scene)
        assert p.evaluate("Math.max(...[...document.querySelectorAll('.irow .ipx.oi-sk')].map(e=>e.offsetWidth))") <= 96
        #: NO FILTERS' BAR ON IDEAS (Vincent, 2026-11-15): each column's filter in its header
        assert p.query_selector(".ibar") is None and p.query_selector(".stop .icap")
        if width > 900:
            #: THE ENDED ROWS ALIGNED WITH THE LIVE ONES: the logo's size, the market's and the strategy's left edges
            p.click(".iend summary")
            box = lambda q: p.evaluate(f"(()=>{{var r=document.querySelector('{q}').getBoundingClientRect();"  # noqa: E731
                                       "return [Math.round(r.left),Math.round(r.width)];})()")
            assert box(".erow .logo") == box('[data-side="long"] .irow .logo')
            assert box(".erow .enm")[0] == box('[data-side="long"] .irow .inm')[0]
            assert abs(box(".erow .ist")[0] - box('[data-side="long"] .irow .ist')[0]) <= 1
            #: ONE RULE BETWEEN VISIBLE ROWS: the first row hidden by a filter leaves none under the header
            p.goto(site.base() + "/watchlist/?strategy=volume-spike-breakout")
            first = '[data-side="long"] .irow:not([hidden])'
            assert p.evaluate(f"getComputedStyle(document.querySelector('{first}')).borderTopWidth") == "0px"
        p.goto(site.base() + "/watchlist/library/")
        if width < 900:
            #: THE PHONE'S LIBRARY ROW: ITS NAME, SIDE, UNIT AND FOLLOW, NOTHING ELSE (Vincent on UX-B2, 2026-11-18)
            row = p.locator('.slib[data-list="library"] .slr[data-sid="short-build-up-breakdown"]')
            assert row.inner_text().split("\n") == ["Short build-up · Breakdown", "SHORT", "4H", "✓ Following"], \
                row.inner_text()
        #: « BROWSE LIBRARY » CLEAR OF THE COLUMNS
        site.write([])
        site.render()
        p.goto(site.base() + "/watchlist/")
        gap = p.evaluate("""document.querySelector('#sideas > .ibrowse').getBoundingClientRect().top
            - document.querySelector('.icols').getBoundingClientRect().bottom""")
        assert gap >= 12
    finally:
        site.close_()


@pytest.mark.render
@pytest.mark.journey
def test_a_folded_card_s_chevron_sits_on_its_title_s_line(tmp_path, sdk_types, browser):
    from tests.test_asset_idea_list import _desk_scene
    from tests.test_asset_idea_list_browser import Served, _tab
    s, _short = _desk_scene(tmp_path)
    srv = Served(s, tmp_path)
    p = _tab(srv, browser, "/asset/avax/?idea=avax-short&from=ideas")
    mid = lambda q: p.evaluate(f"(()=>{{var r=document.querySelector('{q}').getBoundingClientRect();"  # noqa: E731
                               "return r.top+r.height/2;})()")
    for q in ('.idea.shut .ih', '.idea:not(.shut):not(.ended) .ih'):
        assert abs(mid(f"{q} .chev") - mid(f"{q} b")) <= 2
    srv.server.shutdown()
