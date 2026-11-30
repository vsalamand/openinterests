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


#: the strategies' menu as the page shows it — each its id, its count, ticked — and the phone's tabs
MENU = """[].map.call(document.querySelectorAll('.cpop [data-st]'),function(b){
    return [b.dataset.st,b.querySelector('.n').textContent,b.classList.contains('on')];})"""
TABS = """[].map.call(document.querySelectorAll('.itabs [data-tab]'),function(b){
    return [b.textContent,b.getAttribute('aria-selected')];})"""


def chip(p, side):
    """A column's strategies' choice, said under its title as Markets' columns say theirs (Vincent, 2026-11-15)."""
    return p.inner_text(f'.icol[data-side="{side}"] [data-said]').strip()


def pick(p, side, ident):
    p.click(f'.icol[data-side="{side}"] [data-f]')
    p.click(f'.cpop [data-st="{ident}"]')
    p.keyboard.press("Escape")


def shown(p, side):
    return p.evaluate(f"""[].map.call(document.querySelectorAll('[data-side="{side}"] .irow'),function(r){{
        return r.offsetParent?r.dataset.coin:null;}}).filter(Boolean)""")


@pytest.mark.skip(reason="retired with the Watchlist (lot H1, 81-trading-intelligence/RETRAIT-SURFACES.md): its surface is out of the interface, its code kept")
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


@pytest.mark.render
@pytest.mark.journey
def test_ideas_shows_the_strategies_followed_each_column_its_filter_the_address_s_first_then_the_device_s(
        tmp_path, sdk_types, browser):
    """Vincent, 2026-11-15: « j'ai unfollow les 3 strategies et pourtant la page Ideas n'a pas bougé », « c'est chargé
    en terme d'UI, 2 blocs de filtres », « le filtre de stratégie affiché comme les filtres des colonnes. Ex: colonne
    Long = filtre de strategie Long » — Ideas shows the strategies followed; each column's header narrows it: the
    address's choice first, else the device's last, else the strategies followed; under 1 180 px, the same."""
    site = Site(tmp_path, unfollow=(SPOT,))
    try:
        for width in (1280, 1000):
            p = site.open(browser, width=width)
            p.evaluate("localStorage.clear()")
            p.reload()
            assert len(p.query_selector_all(".icol .ich .chd .ctitle[data-f]")) == 2
            #: MARKETS' COLUMN HEADER: its title opens the menu, its line says the choice; no fields' labels
            assert p.inner_text('.icol[data-side="short"] .ctitle').split() == ["Short", "·", "2"]
            assert "Strategy" not in p.inner_text(".icol .ich") and "Signal" not in p.inner_text(".icol .ich")
            assert shown(p, "long") == ["SOL"] and shown(p, "short") == ["AVAX", "BTC"]   # Spot bid not followed
            assert chip(p, "long") == chip(p, "short") == "Followed"
            assert "on" not in p.get_attribute('.icol[data-side="long"] [data-f]', "class")
            #: EACH ROW CARRIES THE FILTERS (§5.1): none chosen, none carried — the asset's list shows the followed too
            assert all(h_.endswith("&from=ideas") for h_ in p.evaluate(
                "[].map.call(document.querySelectorAll('.icol .irow'),function(r){return r.getAttribute('href');})"))
            #: A LINK NAMING A STRATEGY NOT FOLLOWED (Library's « live ideas »): its ideas, in its side's column
            p.goto(site.base() + f"/watchlist/?strategy={SPOT}")
            assert shown(p, "long") == ["BTC"] and shown(p, "short") == ["AVAX", "BTC"]
            assert chip(p, "long") == "Spot bid · Breakout" and chip(p, "short") == "Followed"
            assert all(h_.endswith(f"&long={SPOT}") for h_ in p.evaluate(
                "[].map.call(document.querySelectorAll('.icol .irow'),function(r){return r.getAttribute('href');})"))
            p.goto(site.base() + "/watchlist/")
            assert shown(p, "long") == ["SOL"]
            #: ONE COLUMN'S CHOICE LEAVES THE OTHER AS IT WAS
            pick(p, "short", SHORT)
            assert p.evaluate("location.search") == f"?short={SHORT}"
            assert shown(p, "short") == ["AVAX", "BTC"] and shown(p, "long") == ["SOL"] and chip(p, "long") == "Followed"
            p.goto(site.base() + "/watchlist/")
            assert chip(p, "short") == "Short build-up · Breakdown" and chip(p, "long") == "Followed"   # remembered
            #: AN OLD ADDRESS, « followed=1 »: what the page shows by itself; a strategy no longer in service: no choice
            p.evaluate("localStorage.clear()")
            p.goto(site.base() + "/watchlist/?followed=1")
            assert shown(p, "long") == ["SOL"] and shown(p, "short") == ["AVAX", "BTC"]
            p.goto(site.base() + "/watchlist/?strategy=gone-strategy")
            assert chip(p, "long") == "Followed" and shown(p, "long") == ["SOL"]
            #: THE FORMER SINGLE CHOICE KEPT ON THE DEVICE IS NONE
            p.evaluate(f"localStorage.setItem('oi.ideas', JSON.stringify({{followed:true,strategies:['{SHORT}']}}))")
            p.goto(site.base() + "/watchlist/")
            assert shown(p, "long") == ["SOL"] and chip(p, "long") == chip(p, "short") == "Followed"
            p.close()
    finally:
        site.close_()


@pytest.mark.render
@pytest.mark.journey
def test_a_column_s_menu_lists_its_side_s_strategies_followed_each_its_count(tmp_path, sdk_types, browser):
    """A column's menu: « All followed » and its count, each strategy of its side followed with its count — one not
    followed only when the address names it (independent review of fef4c809: never the other side's) —; the header says
    the choice, lit; a choice that empties its column says « No ideas match » and « Clear filter » there, which brings
    the strategies followed back."""
    site = Site(tmp_path, unfollow=(SPOT,))
    try:
        p = site.open(browser)
        p.evaluate("localStorage.clear()")
        p.reload()
        menu = lambda: p.evaluate(MENU)  # noqa: E731
        p.click('.icol[data-side="long"] [data-f]')
        assert menu() == [["", "1", True], [SPIKE, "1", False]]
        assert p.inner_text(".cpop [data-st='']").split()[:2] == ["All", "followed"]
        p.click(f'.cpop [data-st="{SPIKE}"]')
        assert chip(p, "long") == "Volume spike · Breakout" and shown(p, "long") == ["SOL"]
        assert "on" in p.get_attribute('.icol[data-side="long"] [data-f]', "class")
        assert p.evaluate("location.search") == f"?long={SPIKE}" and shown(p, "short") == ["AVAX", "BTC"]
        p.click('.cpop [data-st=""]')
        assert chip(p, "long") == "Followed" and p.evaluate("location.search") == ""
        p.keyboard.press("Escape")
        p.click('.icol[data-side="short"] [data-f]')
        assert menu() == [["", "2", True], [SHORT, "2", False]]
        p.keyboard.press("Escape")
        p.goto(site.base() + f"/watchlist/?strategy={SPOT}")
        p.click('.icol[data-side="long"] [data-f]')
        assert menu() == [["", "1", False], [SPOT, "1", True], [SPIKE, "1", False]]
        p.click(f'.cpop [data-st="{SPIKE}"]')
        assert chip(p, "long") == "2 strategies" and shown(p, "long") == ["BTC", "SOL"]
        p.keyboard.press("Escape")
        site.write([i for i in _book(site.close) if i["strategy"] != SPOT])
        site.render()
        p.goto(site.base() + f"/watchlist/?strategy={SPOT}")
        assert p.is_visible('[data-side="long"] [data-empty="match"]') and shown(p, "short") == ["AVAX", "BTC"]
        p.click('[data-side="long"] [data-clear]')
        assert shown(p, "long") == ["SOL"] and p.evaluate("location.search") == "" and chip(p, "long") == "Followed"
    finally:
        site.close_()


@pytest.mark.render
@pytest.mark.journey
def test_a_choice_kept_on_the_device_never_undoes_an_unfollow(tmp_path, sdk_types, browser):
    """Independent review of fef4c809, Vincent's complaint again: a strategy chosen, then unfollowed in Library — back on
    Ideas, its ideas are gone; only an address may name a strategy not followed."""
    site = Site(tmp_path)
    try:
        p = site.open(browser)
        p.evaluate("localStorage.clear()")
        p.reload()
        p.click('.icol[data-side="long"] [data-f]')
        p.click(f'.cpop [data-st="{SPIKE}"]')
        p.keyboard.press("Escape")
        assert shown(p, "long") == ["SOL"]
        store.unfollow(site.s.root, SPIKE, now="2026-11-14T00:00:00Z")
        site.render()
        p.goto(site.base() + "/watchlist/")
        assert shown(p, "long") == ["BTC"] and chip(p, "long") == "Followed"
    finally:
        site.close_()


@pytest.mark.render
@pytest.mark.journey
def test_no_strategy_followed_says_so_and_leads_to_the_library(tmp_path, sdk_types, browser):
    """§3.6, Vincent 2026-11-15 (« j'ai unfollow les 3 strategies »): nothing followed — « You follow no strategy » and
    one gesture, « Browse Library », in place of the columns."""
    site = Site(tmp_path, unfollow=(SPOT, SHORT, SPIKE))
    try:
        p = site.open(browser, "/watchlist/")
        p.evaluate("localStorage.clear()")
        p.reload()
        assert p.is_visible("text=You follow no strategy")
        assert p.get_attribute('[data-state="none"] a', "href") == "watchlist/library/"
        assert not p.is_visible('[data-side="long"]') and not p.is_visible('[data-side="short"]')
    finally:
        site.close_()


@pytest.mark.render
@pytest.mark.journey
def test_a_phone_shows_long_and_short_as_tabs_the_first_with_ideas_then_the_last_chosen(tmp_path, sdk_types, browser):
    """§3.3: on a phone the tabs « Long · n » and « Short · n »; first visit, the first holding ideas; a tab chosen is
    the one shown next time; the counts follow the filters."""
    site = Site(tmp_path)
    try:
        site.write([i for i in _book(site.close) if i["direction"] == "short"])
        site.render()
        p = site.open(browser, width=400)
        p.evaluate("localStorage.clear()")
        p.reload()
        tabs = lambda: p.evaluate(TABS)  # noqa: E731
        assert tabs() == [["Long · 0", "false"], ["Short · 2", "true"]]
        assert p.is_visible('[data-side="short"] .irow') and not p.is_visible('[data-side="long"]')
        assert not p.is_visible('[data-side="short"] .iwy')
        p.click('.itabs [data-tab="long"]')
        assert p.is_visible('[data-side="long"]') and "No ideas" in p.inner_text('[data-side="long"]')
        p.reload()
        assert tabs()[0] == ["Long · 0", "true"]
        assert p.evaluate("document.documentElement.scrollWidth") <= 400
    finally:
        site.close_()


@pytest.mark.render
@pytest.mark.journey
def test_the_minute_s_refresh_updates_the_columns_in_place_keeping_filters_and_scroll(tmp_path, sdk_types, browser):
    """§3.4 « Mise à jour »: a minute later the page reads its new version — a new idea in its column —, never reloads;
    the filters and the scroll stay."""
    many = [an_idea(f"C{k:02d}", level="1", close=0) for k in range(30)]
    site = Site(tmp_path)
    try:
        book = _book(site.close)
        older = [dict(i, close_ms=site.close - 2 * H4, judged_at_ms=site.close - 2 * H4 + 60_000) for i in many]
        site.write(book + older)
        site.render()
        p = site.open(browser, clock=True)
        p.evaluate("localStorage.clear()")
        pick(p, "short", SHORT)
        p.evaluate("window.scrollTo(0, 400)")
        p.evaluate("window.oiLoaded = 1")
        site.write(book + older + [an_idea("ETH", level="3000", close=site.close)])
        site.render()
        p.clock.run_for(61_000)
        p.wait_for_function("document.querySelector('[data-side=\"short\"] .irow[data-coin=\"ETH\"]') !== null")
        assert p.evaluate("window.oiLoaded") == 1
        assert chip(p, "short") == "Short build-up · Breakdown"
        assert p.evaluate("window.scrollY") == 400
    finally:
        site.close_()


@pytest.mark.render
@pytest.mark.journey
def test_the_minute_s_refresh_takes_the_follows_the_server_renders_now(tmp_path, sdk_types, browser):
    """WHAT THE PAGE SHOWS AFTER ITS MINUTE IS WHAT THE SERVER RENDERS NOW: a strategy unfollowed in another tab leaves
    Ideas at the next minute, without a reload."""
    site = Site(tmp_path)
    try:
        p = site.open(browser, clock=True)
        p.evaluate("localStorage.clear()")
        p.reload()
        assert shown(p, "long") == ["BTC", "SOL"]
        p.evaluate("window.oiLoaded = 1")
        store.unfollow(site.s.root, SPOT, now="2026-11-14T00:00:00Z")          # another tab
        site.render()
        p.clock.run_for(61_000)
        p.wait_for_function("""[].filter.call(document.querySelectorAll('[data-side="long"] .irow'),
            function(r){return r.offsetParent;}).length === 1""", timeout=10000)
        assert shown(p, "long") == ["SOL"] and p.evaluate("window.oiLoaded") == 1
    finally:
        site.close_()


@pytest.mark.skip(reason="retired with the Watchlist (lot H1, 81-trading-intelligence/RETRAIT-SURFACES.md): its surface is out of the interface, its code kept")
@pytest.mark.render
@pytest.mark.journey
@pytest.mark.parametrize("width", [1280, 400])
def test_the_return_to_the_list_gives_back_the_filters_of_the_list_left(tmp_path, sdk_types, browser, width):
    """Vincent's objection at UX-S2 (2026-11-14): Ideas opened through a filtered address, an idea opened on the asset,
    the Strategies tab — or the browser's back — gives back THAT list, its filters, never the device's older choice;
    BTC, listed under « Spot bid · Breakout », is still there."""
    site = Site(tmp_path, unfollow=(SPOT,))
    try:
        p = site.open(browser, width=width)
        p.evaluate("localStorage.clear()")
        p.reload()
        assert shown(p, "long") == ["SOL"]                               # the strategies followed
        p.goto(site.base() + f"/watchlist/?strategy={SPOT}")
        if width < 900:
            p.click('.itabs [data-tab="long"]')
        assert shown(p, "long") == ["BTC"]
        tab = "nav.desk a:text('Watchlist')" if width >= 900 else "nav.tabs a:has-text('Watchlist')"
        for back in (lambda: p.click(tab), p.go_back):
            p.click('[data-side="long"] .irow[data-coin="BTC"]')
            p.wait_for_url(re.compile(r"/asset/btc/"))
            back()
            p.wait_for_url(re.compile(r"/watchlist/\?"))
            if width < 900:
                p.click('.itabs [data-tab="long"]')
            assert shown(p, "long") == ["BTC"] and chip(p, "long") == "Spot bid · Breakout"
    finally:
        site.close_()



@pytest.mark.render
@pytest.mark.journey
def test_an_idea_ended_with_its_strategy_switched_off_is_still_said_while_it_is_followed(tmp_path, sdk_types, browser):
    """Codex on fef4c809: a strategy switched off leaves service, not « Followed » — its ideas' « Strategy off » end
    stays in « Ended · 24h »."""
    site = Site(tmp_path, unfollow=(SPOT,))              # a choice written: following no longer means in service
    try:
        store.unobserve(site.s.root, SPIKE, now="2026-11-14T00:00:00Z")
        site.render()
        p = site.open(browser)
        p.evaluate("localStorage.clear()")
        p.reload()
        p.click(".iend summary")
        assert p.is_visible('.erow[data-coin="SOL"]') and "Strategy off" in p.inner_text('.erow[data-coin="SOL"]')
    finally:
        site.close_()
