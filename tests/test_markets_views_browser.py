"""MARKETS' VIEWS IN A REAL BROWSER (metrics mandate, revision 3, §1.5 and §3): the view's menu switches the columns
in place, never touching « My columns »; a proposed view changed and reset; a family's ⓘ opens its sheet over the
editor; on a phone, eight columns named with 32 characters each listed whole in the title's switcher, reached and edited; the initial filter, removed,
stays removed. What the script draws is what the server writes next."""
from __future__ import annotations

import pytest

from openinterests.app import columns
from openinterests.app import ui
from tests.test_markets_columns_browser import Scene, _board, _open, _same_as_the_server, _settled, browser  # noqa: F401



def test_the_view_menu_switches_in_place_and_my_columns_stay_as_kept(tmp_path, browser):
    scene = Scene(tmp_path)
    mine = columns.load(scene.root)["columns"]
    p = _open(browser, scene.serve())
    assert p.inner_text('.gfd [data-g="view"]') == "My columns"
    p.click('.gfd [data-g="view"]')
    #: EXPLORE FIRST, « MY COLUMNS » LAST (Trade Ideas mandate §4.1, Vincent 2026-11-12); the flows' view named as
    #: Data's question and the four cases in trader words (framing 61, lot 2, validated with its screens 99484d3e)
    assert [x.replace("\n", "") for x in p.locator(".cpop [data-vw]").all_inner_texts()] == [
        "Overview", "Explore", "Price × open interest", "Spot / perps pressure", "My columns✓"]
    p.click('.cpop [data-vw="pxoi"]')
    p.wait_for_selector('[data-col="0"] .ctn:text("OI rising as price rises")')
    _settled(p)
    _until(lambda: columns.load(scene.root)["view"] == "pxoi")
    assert columns.load(scene.root)["columns"] == mine
    #: ITS RULE UNDER ITS TITLE, as the server writes it (framing 61, lot 2, round 6: Markets says Data's answers)
    assert p.inner_text('[data-col="1"] .cdsc') == "OI ≥ +2% · Price ↓"
    _same_as_the_server(p, scene)
    #: A PROPOSED VIEW CHANGED: its column's order; « My columns » untouched; then reset
    p.click('[data-col="0"] [data-act="order"]')
    p.wait_for_selector('[data-col="0"] [aria-label="Lowest first"]')
    _settled(p)
    kept = columns.load(scene.root)
    assert kept["custom"]["pxoi"]["columns"][0]["order"] == "lowest" and kept["columns"] == mine
    _same_as_the_server(p, scene)
    p.click('[data-col="0"] [data-act="menu"]')
    p.click(".cpop .pview")
    p.wait_for_selector('[data-col="0"] [aria-label="Highest first"]')
    _settled(p)
    assert columns.load(scene.root)["custom"] == {} and columns.load(scene.root)["columns"] == mine
    _same_as_the_server(p, scene)


def _until(cond, seconds=5):
    import time
    end = time.time() + seconds
    while not cond():
        assert time.time() < end, "never true"
        time.sleep(0.05)


def test_an_open_page_keeps_its_view_when_another_device_chooses_another(tmp_path, browser):
    """Independent review before UX-M2: the view is navigation — another device's choice never moves an open page nor
    is refused; it is the one the next page opens on."""
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve())
    p.click('.gfd [data-g="view"]')
    p.click('.cpop [data-vw="flows"]')
    p.wait_for_selector('[data-col="0"] .ctn:text("CVD Spot %")')
    _until(lambda: columns.load(scene.root)["view"] == "flows")
    #: THE OTHER DEVICE: Price × open interest, kept although it never saw this page's version
    q = _open(browser, scene.serve())
    q.click('.gfd [data-g="view"]')
    q.click('.cpop [data-vw="pxoi"]')
    _until(lambda: columns.load(scene.root)["view"] == "pxoi")
    assert q.locator(".oitoast").count() == 0
    #: THE MINUTE'S RENDER REACHES THE FIRST PAGE: it stays on Flows
    page = scene.render()
    import json as _j
    import re as _re
    nd = _j.loads(_re.search(r'<script id="oidata" type="application/json">(.*?)</script>', page, _re.S).group(1).replace("<\\/", "</"))
    p.evaluate("d=>oiColumns.refresh(d)", nd)
    #: THE FLOWS' VIEW, NAMED AS DATA'S QUESTION (framing 61, lot 2); its id still « flows »
    assert (p.inner_text('.gfd [data-g="view"]') == "Spot / perps pressure"
            and p.inner_text('[data-col="0"] .ctn') == "CVD Spot %")
    #: A PAGE OPENED NOW opens on the last view chosen
    r = _open(browser, scene.serve())
    assert r.inner_text('.gfd [data-g="view"]') == "Price × open interest"


def test_a_family_s_info_opens_its_sheet_over_the_editor(tmp_path, browser):
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve())
    p.click('[data-col="0"] [data-act="menu"]')
    fams = p.locator(".cpop .pfam span").all_inner_texts()
    #: DATA'S QUESTIONS (framing 61, lot 2, second review), as the strategy's page groups its conditions
    assert fams[-6:] == ["Price", "Activity", "Positioning change", "Spot / perps pressure", "Volatility", "Book & funding"]
    assert p.locator('.cpop [data-m="volume_x"]').inner_text() == "Rel. volume"
    p.click('.cpop [data-fam="positioning"]')
    p.wait_for_selector(".cpop.ffiche")
    sheet = p.inner_text(".cpop.ffiche")
    assert "Change in the number of open contracts" in sheet and "Funding" not in sheet
    #: OUTSIDE AN ASSET, no reading
    assert "Common readings" not in sheet
    p.keyboard.press("Escape")
    assert p.locator(".cpop.ffiche").count() == 0 and p.locator(".cpop").count() == 1


def test_on_a_phone_eight_columns_of_32_characters_are_each_reached_and_edited(tmp_path, browser):
    scene = Scene(tmp_path)
    names = [f"Spot + · Perps − watch list no {i}" for i in range(8)]
    columns.save(scene.root, {"columns": [{"metric": "price_change", "order": "highest", "name": n} for n in names],
                              "phone": 0, "v": 1}, at_ms=2)
    scene.render()
    p = _open(browser, scene.serve(), width=400)
    shown = lambda: [i for i in range(8) if p.is_visible(f'[data-col="{i}"]')]      # noqa: E731

    def switch(at, to):
        """THE TITLE IS THE COLUMNS' SWITCHER on a phone (Trade Ideas mandate §4.1, Vincent 2026-11-12: tabs running off
        the screen do not work on the mobile web — refreshed from the former tabs): every column listed, its name whole
        and on screen, the one shown checked; choosing one closes the sheet and shows that column alone."""
        p.click(f'[data-col="{at}"] [data-act="menu"]')
        p.wait_for_selector(".cpop.sheet .plist.sw")
        items = p.locator('.cpop .plist.sw [data-sw]:not([data-sw="add"]):not([data-sw="edit"])')
        assert items.count() == 8
        sheet = p.locator(".cpop.sheet").bounding_box()
        for k in range(8):
            span = items.nth(k).locator("span").first
            assert span.inner_text() == current[k], k
            assert span.evaluate("e => e.scrollWidth <= e.clientWidth"), current[k]
            box = span.bounding_box()
            assert box["x"] >= sheet["x"] - 1 and box["x"] + box["width"] <= sheet["x"] + sheet["width"] + 1, current[k]
        assert p.locator('.cpop .plist.sw [data-sw].on').get_attribute("data-sw") == str(at)
        p.click(f'.cpop [data-sw="{to}"]')
        p.wait_for_function(f"() => {{const c = document.querySelector('[data-col=\"{to}\"]'); return c && c.offsetParent}}")
        assert p.locator(".cpop").count() == 0 and shown() == [to]
        assert p.inner_text(f'[data-col="{to}"] .ctn') == current[to]

    current = list(names)
    assert shown() == [0]
    #: each other column reached from the one shown; the first last, the one shown at the opening
    at = 0
    for i in [*range(1, 8), 0]:
        switch(at, i)
        at = i
    #: « EDIT THIS COLUMN » OPENS ITS COLUMN'S MENU: its name kept whole in the field
    switch(0, 7)
    p.click('[data-col="7"] [data-act="menu"]')
    p.click('.cpop [data-sw="edit"]')
    p.wait_for_selector(".cpop.sheet .pname")
    assert p.input_value(".cpop .pname") == names[7]
    p.fill(".cpop .pname", "Renamed")
    p.click(".cpop .pgo")
    p.wait_for_selector('[data-col="7"] .ctn:text("Renamed")')
    _settled(p)
    assert columns.load(scene.root)["columns"][7]["name"] == "Renamed"
    current[7] = "Renamed"
    #: THE COLUMN CHOSEN IS KEPT ON THE DEVICE (D3, Vincent 2026-11-13: « après un choix explicite, conserve-le »): back on
    #: Markets, whatever column the server wrote, the one chosen shown at once
    switch(7, 3)
    scene.render()
    p.goto(p.url)
    p.wait_for_selector('[data-col="3"]', state="visible", timeout=3000)
    assert shown() == [3]
    #: A FAR COLUMN SHOWN AT THE OPENING IS ON SCREEN
    switch(3, 7)
    scene.render()
    p.goto(p.url)
    p.wait_for_selector('[data-col="7"]', state="visible", timeout=3000)
    assert shown() == [7]
    box = p.locator('[data-col="7"]').bounding_box()
    assert box["x"] >= -1 and box["x"] + box["width"] <= 401
    switch(7, 3)
    switch(3, 5)


@pytest.mark.journey
def test_a_profile_that_kept_nothing_opens_on_overview_all_and_no_filter(tmp_path, browser):
    """A new user's Markets: Overview, the reference lists' columns, Explore one gesture away; every market, no filter
    active (Vincent, 2026-11-21: « il faut que ce soit sur tous les markets », « Aucun filtre actif par défaut »)."""
    scene = Scene(tmp_path, kept=False)
    p = _open(browser, scene.serve())
    assert p.inner_text('.gfd [data-g="view"]') == "Overview"
    assert p.inner_text('.gfd [data-g="types"]') == "All"
    assert [x.strip() for x in p.locator(".board .ctn").all_inner_texts()] == [
        "Price %", "Volume Perps $", "Open interest %", "Funding rate %"]
    assert p.inner_text('.gfd [data-m="volume_usd"]') == "Volume Perps $ 24h" and not p.query_selector('.gfd [data-g="clear"]')
    assert columns.load(scene.root)["scope"]["where"] == []
    q = _open(browser, scene.serve())
    assert q.inner_text('.gfd [data-m="volume_usd"]') == "Volume Perps $ 24h"
    #: « MY COLUMNS » EMPTY, its « + Column »
    q.click('.gfd [data-g="view"]')
    q.click('.cpop [data-vw="mine"]')
    q.wait_for_selector('.board [data-act="add"]')
    assert q.locator(".board section.rd").count() == 0


def test_the_24h_volume_under_volume_x_says_its_period_when_the_bar_s_is_another_drawn_as_the_server(tmp_path, browser):
    from tests import test_markets_views as V

    class Facts(Scene):
        """Markets with Volume × read (the views' facts)."""

        def render(self):
            files = ui.pages([], capture=V.CAP, now_ms=V.CAP["t_ms"], held={}, bases=V.BASES,
                             config=columns.load(self.root), extra=V.FACTS)
            for k, v in files.items():
                (self.site / k).parent.mkdir(parents=True, exist_ok=True)
                (self.site / k).write_text(v)
            return files["markets/index.html"]

    scene = Facts(tmp_path, kept=False)
    columns.save_scope(scene.root, {"tf": "7d", "types": [], "where": []}, at_ms=2)
    #: « MY COLUMNS », Rel. volume first; THEN EACH BIG FIGURE'S WORD OR UNIT (2026-11-21) — the script's as the server's
    columns.save(scene.root, {"columns": [{"metric": "volume_x", "order": "highest", "window": "24h"},
                                          {"metric": "spot_cvd_pct", "order": "highest", "window": "24h"},
                                          {"metric": "oi_change", "order": "highest", "window": "24h"},
                                          {"metric": "funding", "order": "lowest", "window": "%/8h"}], "phone": 0}, at_ms=3)
    scene.render()
    p = _open(browser, scene.serve())
    assert '<div class="sub lv">$40.0M · 24h</div>' in p.inner_html('[data-col="0"] [data-coin="AERO"]')
    before = _board(p)
    p.evaluate("oiColumns.draw()")
    assert _board(p) == before
    _same_as_the_server(p, scene)
    #: AT 24H, WHERE EVERY COLUMN HAS ROWS: each big figure alone (Vincent, 2026-12-01), drawn by the script as the server
    #: writes it
    columns.save_scope(scene.root, {"tf": "24h", "types": [], "where": [], "v": 2}, at_ms=4)
    scene.render()
    p = _open(browser, scene.serve())
    p.evaluate("oiColumns.draw()")
    _same_as_the_server(p, scene)
    assert p.inner_text('[data-col="1"] [data-coin="AERO"] .cv') == "+25.5%"
    assert p.inner_text('[data-col="2"] [data-coin="SOL"] .cv')[:1] in "+−0"
    assert p.inner_text('[data-col="3"] [data-coin="SOL"] .cv').endswith("%/8h")


def test_categories_unread_the_script_s_crypto_keeps_the_first_dex_markets_as_the_server(tmp_path, browser):
    """A capture without Hyperliquid's categories (2026-11-21): « Crypto » lists the first DEX's markets — the script's
    redraw as the server's —, never an empty board. Markets opens on All since 036576e2 (2026-11-21): the scope is set to
    Crypto here, so the guarantee stays the one this test was written for; the opening on All is checked apart below."""
    from tests import test_markets_views as V

    class Unread(Scene):
        def render(self):
            files = ui.pages([], capture=dict(V.CAP, categories={}), now_ms=V.CAP["t_ms"], held={}, bases=V.BASES,
                             config=columns.load(self.root), extra=V.FACTS)
            for k, v in files.items():
                (self.site / k).parent.mkdir(parents=True, exist_ok=True)
                (self.site / k).write_text(v)
            return files["markets/index.html"]

    scene = Unread(tmp_path, kept=False)
    columns.save_scope(scene.root, {"tf": "24h", "types": ["Crypto"], "where": []}, at_ms=1)      # nothing kept yet
    scene.render()
    p = _open(browser, scene.serve())
    p.evaluate("oiColumns.draw()")
    _same_as_the_server(p, scene)
    assert p.query_selector('[data-col="0"] [data-coin="BTC"]') and not p.query_selector('[data-coin="xyz:NVDA"]')
    assert p.is_hidden("#oiempty")


def test_categories_unread_the_opening_on_all_is_never_an_empty_board(tmp_path, browser):
    """Markets opens on All (036576e2, 2026-11-21): a capture without Hyperliquid's categories still fills the board —
    the script's redraw as the server's, every market, the first DEX's among them."""
    from tests import test_markets_views as V

    class Unread(Scene):
        def render(self):
            files = ui.pages([], capture=dict(V.CAP, categories={}), now_ms=V.CAP["t_ms"], held={}, bases=V.BASES,
                             config=columns.load(self.root), extra=V.FACTS)
            for k, v in files.items():
                (self.site / k).parent.mkdir(parents=True, exist_ok=True)
                (self.site / k).write_text(v)
            return files["markets/index.html"]

    scene = Unread(tmp_path, kept=False)
    scene.render()
    p = _open(browser, scene.serve())
    p.evaluate("oiColumns.draw()")
    _same_as_the_server(p, scene)
    assert p.query_selector('[data-col="0"] [data-coin="BTC"]') and p.is_hidden("#oiempty")
