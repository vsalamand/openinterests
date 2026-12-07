"""STRATEGIES › LIBRARY, LOT B (Strategies › Ideas mandate rev. 1 §4, §7, §8; Vincent, 2026-11-14: « le remplacement de
Playbook par Library filtrée sur Followed »): the toggles « Followed n », « Mine », « Archived » in place of the Library ·
Archived selector; Portfolio's Playbook tab gone, its address sent on to Library filtered on Followed, every link to it now Library's."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

import pytest

from openinterests.ideas import trade_ideas as ideas
from openinterests.app import pages as mpages
from openinterests.app import portfolio_page
from openinterests.ideas.strategies import library
from openinterests.ideas.strategies import store
from openinterests.app import strategy_pages as pages, playbook
from tests.test_strategies_edit_page import _dashboard

NOW = "2026-11-13T09:00:00.000Z"
H4 = 4 * 3_600_000
SHORT, SPOT, VOLUME = "short-build-up-breakdown", "spot-bid-breakout", "volume-spike-breakout"
ROOT = Path(__file__).resolve().parents[1]


def _idea(coin, strategy, close_ms, end=None):
    return {"id": f"{strategy}-{coin}-{close_ms}", "coin": coin, "strategy": strategy, "direction": "short",
            "close_ms": close_ms, "name": strategy, "end": end, "unit": "4h", "trigger": {"level": 1.5},
            "valid_until_ms": close_ms + 3 * H4}


@pytest.fixture
def root(tmp_path):
    """The three starting strategies in service; SHORT has three ideas in course — one on a market Testnet does not
    trade — and one ended; SPOT none."""
    ideas.install(tmp_path, now_iso=NOW)
    book = [_idea("BNB", SHORT, 2 * H4), _idea("ARB", SHORT, H4), _idea("xyz:HOOD", SHORT, H4),
            _idea("XRP", SHORT, H4, end={"reason": "stop", "at_ms": 3 * H4})]
    ideas.save(tmp_path, {"ideas": {i["id"]: i for i in book}, "judged": {}}, now_ms=3 * H4)
    listing = tmp_path / mpages.LISTING_FILE
    #: READ NOW (the minute's render keeps it an hour): fresh, as Ideas requires it
    listing.write_text(json.dumps({"at_ms": int(time.time() * 1000), "markets": ["BNB", "ARB", "XRP"]}))
    return tmp_path


def test_the_toggles_followed_n_mine_archived_replace_the_library_archived_selector(root):
    store.unfollow(root, VOLUME, now=NOW)
    html = library.page(root)
    chips = re.findall(r'<button type="button" class="gch" data-lf="(\w+)" aria-pressed="false">(.*?)</button>', html)
    assert chips == [("followed", 'Followed <em data-lfn>2</em>'), ("mine", "Mine"), ("archived", "Archived")]
    assert "data-show=" not in html and ">Archived</button>" not in html.split('class="ibar sltg"')[0]
    #: « Ideas · Library » beside the title (§2), Library marked: the two views, never a Library · Archived selector
    assert re.search(r'<nav class="sview"[^>]*><a href="watchlist/">Ideas</a><a href="watchlist/library/" aria-current="page">Library</a></nav>', html)
    #: EACH ROW SAYS WHAT THE TOGGLES READ — followed, the user's own
    assert re.findall(r'data-sid="([^"]+)" data-followed="(\d)" data-mine="(\d)"', html)[:3] == [
        (SHORT, "1", "1"), (SPOT, "1", "1"), (VOLUME, "0", "1")]


def test_the_library_answers_at_strategies_library_a_reserved_word(root):
    page = playbook.page_at(root, "/watchlist/library/?followed=1")
    assert page is not None and 'data-lf="followed"' in page and "watchlist/library/index.html" in playbook.files(root)
    assert "library" in store.RESERVED


def test_the_playbook_tab_is_gone_its_address_sends_on_to_library_followed(root):
    assert [n for n, _ in portfolio_page.PAGES] == ["Portfolio", "Risk", "Trade journal"]    # Settings: the account menu's
    assert "Playbook" not in portfolio_page.nav("Portfolio") and "pcount" not in portfolio_page.nav("Portfolio")
    srv = _dashboard()
    for path in ("/portfolio/playbook/", "/portfolio/playbook", "/portfolio/playbook/index.html"):
        assert srv.former_address(path) == "/home/"                 # the Watchlist out of the interface (lot H1)
    assert 'url=/watchlist/library/?followed=1"' in pages.render(root)["portfolio/playbook/index.html"]


def test_no_page_nor_way_back_leads_to_the_playbook_any_more(root):
    """« Tous les liens et retours qui visaient le Playbook visent Library » (§4); Markets' « Choose strategies » leaves
    with its column (lot D)."""
    files = pages.render(root)
    for rel, html in files.items():
        if rel != "portfolio/playbook/index.html":
            assert "portfolio/playbook" not in html and ">Playbook<" not in html, rel
    src = ROOT / "src" / "openinterests" / "ideas"
    #: with the strategies' modules the code organisation's step 2 moved to `market/` (docs/machine/ORG-STEP-2.md)
    moved = [src.parent / "market" / f for f in ("daily_cache.py", "markets_facts.py", "markets_sources.py",
                                                 "binance.py")]
    #: and the pages step 3 moved to `app/` (docs/machine/ORG-STEP-3.md), Portfolio's among them
    moved += sorted((src.parent / "app").glob("*.py"))
    for f in list((src / "strategies").glob("*.py")) + moved:
        assert not re.search(r'(href=|location\.href = )"/?portfolio/playbook', f.read_text()), f.name
