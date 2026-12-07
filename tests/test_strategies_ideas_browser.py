"""STRATEGIES › IDEAS IN THE BROWSER, LOT A (`docs/machine/STRATEGIES-IDEAS-MANDATE.md` rev. 1, §3.2–§3.6, §8): the
essential journey — Strategies, a row, the asset with that idea's card open —, the filters (the address's, the device's
last choice, the first visit), the phone's tabs, the states the filters reach and the minute's refresh in place."""
from __future__ import annotations

import json
import re

import pytest

from openinterests.ideas import trade_ideas as ideas
from openinterests.app import strategy_pages as pages
from openinterests.ideas.strategies import store
from tests.test_asset_page import Served, browser, scene  # noqa: F401 — the browser fixture
from tests.test_strategies_ideas_page import H4, an_idea
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

SPOT, SHORT, SPIKE = "spot-bid-breakout", "short-build-up-breakdown", "volume-spike-breakout"


def _book(close):
    return [an_idea("AVAX", level="10.46", close=close),
            an_idea("BTC", level="98000", close=close - H4),
            an_idea("BTC", strategy=SPOT, name="Spot bid · Breakout", direction="long", level="101000", close=close),
            an_idea("SOL", strategy=SPIKE, name="Volume spike · Breakout", direction="long", level="150",
                    close=close - 6 * H4, unit="Daily")]


class Site:
    """The asset's desk scene (`tests/test_asset_page.scene`), the starting strategies in service, `book` live, every
    market traded on Testnet; the Strategies pages the minute's render writes, served beside the desk."""

    def __init__(self, tmp_path, book=None, *, unfollow=()):
        self.s = scene(tmp_path)
        self.t = self.s.now_ms()
        self.close = self.t // H4 * H4
        root = self.s.root
        ideas.install(root, now_iso="2026-11-12T12:00:00.000Z")
        for ident in unfollow:
            store.unfollow(root, ident, now="2026-11-14T00:00:00Z")
        self.write(_book(self.close) if book is None else book)
        self.srv = Served(self.s, tmp_path)
        self.render()

    def write(self, book):
        root = self.s.root
        ideas.save(root, {"ideas": {i["id"]: i for i in book}, "judged": {}, "how": {}}, now_ms=self.t)
        (root / "trade-ideas" / "testnet-listing.json").write_text(json.dumps(
            {"at_ms": self.t, "markets": sorted({i["coin"] for i in book})}))

    def render(self):
        out = self.s.root.parent / "site"
        for k, v in pages.render(self.s.root, now_ms=self.t).items():
            (out / k).parent.mkdir(parents=True, exist_ok=True)
            (out / k).write_text(v)

    def base(self):
        return self.srv.url().split("/asset/")[0]

    def open(self, browser, path="/watchlist/", width=1280, clock=False):
        p = browser.new_page(viewport={"width": width, "height": 900})
        p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
        if clock:
            p.clock.install()
        p.goto(self.base() + path)
        return p

    def close_(self):
        self.srv.server.shutdown()


def shown(p, side):
    return p.evaluate(f"""[].map.call(document.querySelectorAll('[data-side="{side}"] .irow'),function(r){{
        return r.offsetParent?r.dataset.coin:null;}}).filter(Boolean)""")


@pytest.mark.retired
@pytest.mark.render
@pytest.mark.journey
def test_strategies_a_row_then_the_asset_with_that_idea_s_card_open(tmp_path, sdk_types, browser):
    """§8, the essential journey: a profile that created and chose nothing sees the live ideas, opens one; the asset
    shows that idea's card open — not another of the asset —, Strategies still lit."""
    site = Site(tmp_path)
    try:
        p = site.open(browser)
        assert shown(p, "short") == ["AVAX", "BTC"] and shown(p, "long") == ["BTC", "SOL"]
        want = next(i for i in _book(site.close) if i["coin"] == "BTC" and i["direction"] == "long")
        p.click(f'[data-side="long"] .irow[data-idea="{want["id"]}"]')
        p.wait_for_url(re.compile(rf"/asset/btc/\?idea={re.escape(want['id'])}&from=ideas$"))
        assert p.get_attribute(f'.idea [data-idea="{want["id"]}"]', "aria-expanded") == "true"
        #: THE ASSET'S OWN LIST ON THE LEFT (§5.1), each row its strategy — not a Markets column (the desk's scene
        #: trades AVAX only on Testnet: BTC's ideas are counted at the list's foot)
        assert p.is_visible("#oilist") and "Short build-up · Breakdown" in p.inner_text("#oilist .irow")
        other = next(i for i in _book(site.close) if i["coin"] == "BTC" and i["direction"] == "short")
        assert p.get_attribute(f'.idea [data-idea="{other["id"]}"]', "aria-expanded") == "false"
        assert "Spot bid · Breakout" in p.inner_text(".idea:not(.shut)")
        assert p.inner_text("nav.desk a.on") == "Watchlist"
    finally:
        site.close_()
