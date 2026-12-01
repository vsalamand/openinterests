"""MARKETS' THEMES IN A REAL BROWSER (metrics mandate, revision 3, §1.5 and §3; M2, validated on 2026-12-01): an open
page keeps its theme; a family's ⓘ opens its sheet over the editor; a profile that kept nothing opens on Overview and the
floor; the captures without categories. What the script draws is what the server writes next."""
from __future__ import annotations

import pytest

from openinterests.app import columns
from openinterests.app import ui
from tests.test_markets_columns_browser import Scene, _board, _open, _same_as_the_server, _settled, browser  # noqa: F401



def _until(cond, seconds=5):
    import time
    end = time.time() + seconds
    while not cond():
        assert time.time() < end, "never true"
        time.sleep(0.05)


def test_an_open_page_keeps_its_theme_when_another_device_chooses_another(tmp_path, browser):
    """Independent review before UX-M2, the themes' tabs since M2: a theme is navigation — another device's choice never
    moves an open page nor is refused; it is the one the next page opens on."""
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve())
    p.click('#oithemes [data-view="flows"]')
    _until(lambda: columns.load(scene.root)["view"] == "flows")
    #: THE OTHER DEVICE: Trend, kept although it never saw this page's version
    q = _open(browser, scene.serve())
    q.click('#oithemes [data-view="trend"]')
    _until(lambda: columns.load(scene.root)["view"] == "trend")
    assert q.locator(".oitoast").count() == 0
    #: THE MINUTE'S RENDER REACHES THE FIRST PAGE: it stays on Flows
    page = scene.render()
    import json as _j
    import re as _re
    nd = _j.loads(_re.search(r'<script id="oidata" type="application/json">(.*?)</script>', page, _re.S).group(1).replace("<\\/", "</"))
    p.evaluate("d=>oiColumns.refresh(d)", nd)
    assert p.get_attribute("#oithemes .on", "data-view") == "flows" and p.inner_text('[data-col="0"] .ctn') == "Spot buying"
    #: A PAGE OPENED NOW opens on the last theme chosen
    r = _open(browser, scene.serve())
    assert r.get_attribute("#oithemes .on", "data-view") == "trend"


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


@pytest.mark.journey
def test_a_profile_that_kept_nothing_opens_on_overview_all_and_the_floor(tmp_path, browser):
    """A new user's Markets (M2): Overview's Gainers, Losers, Most traded, Heavy volume; every type; the floor « Volume 24h
    from $5M » the one filter active (decided by Vincent, 2026-11-30), no « Clear »."""
    scene = Scene(tmp_path, kept=False)
    p = _open(browser, scene.serve())
    assert p.get_attribute("#oithemes .on", "data-view") == "overview"
    assert p.inner_text('.gfd [data-g="types"]') == "All"
    assert [x.strip() for x in p.locator(".board .ctn").all_inner_texts()] == [
        "Gainers", "Losers", "Most traded", "Heavy volume"]
    assert p.inner_text('.gfd [data-m="volume_usd"]') == "Volume 24h from $5M" and not p.query_selector('.gfd [data-g="clear"]')
    assert columns.load(scene.root)["scope"]["where"] == [columns.FLOOR]
    assert p.locator('.board [data-act="add"]').count() == 0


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
    columns.save_scope(scene.root, {"tf": "7d", "types": [], "where": []}, at_ms=columns.FLOOR_SINCE_MS + 2)
    #: THE USER'S OWN OVERVIEW, Rel. volume first; THEN EACH BIG FIGURE (2026-11-21) — the script's as the server's
    columns.save(scene.root, {"view": "overview", "custom": {"overview": {"columns": [
        {"metric": "volume_x", "order": "highest", "window": "24h"},
        {"metric": "spot_cvd_pct", "order": "highest", "window": "24h"},
        {"metric": "oi_change", "order": "highest", "window": "24h"},
        {"metric": "funding", "order": "lowest", "window": "%/8h"}]}}}, at_ms=3)
    scene.render()
    p = _open(browser, scene.serve())
    assert '<div class="sub lv">$40.0M · 24h</div>' in p.inner_html('[data-col="0"] [data-coin="AERO"]')
    before = _board(p)
    p.evaluate("oiColumns.draw()")
    assert _board(p) == before
    _same_as_the_server(p, scene)
    #: AT 24H, WHERE EVERY COLUMN HAS ROWS: each big figure alone (Vincent, 2026-12-01), drawn by the script as the server
    #: writes it
    columns.save_scope(scene.root, {"tf": "24h", "types": [], "where": [], "v": columns.FLOOR_SINCE_MS + 2}, at_ms=4)
    scene.render()
    p = _open(browser, scene.serve())
    p.evaluate("oiColumns.draw()")
    _same_as_the_server(p, scene)
    assert p.inner_text('[data-col="1"] [data-coin="AERO"] .cv') == "+25.5%"
    assert p.inner_text('[data-col="2"] [data-coin="SOL"] .cv')[:1] in "+−0"
    assert p.inner_text('[data-col="3"] [data-coin="SOL"] .cv').endswith("%")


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
    #: MOST TRADED (M2's Overview), where every market read is
    assert p.query_selector('[data-col="2"] [data-coin="BTC"]') and not p.query_selector('[data-coin="xyz:NVDA"]')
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
    assert p.query_selector('[data-col="2"] [data-coin="BTC"]') and p.is_hidden("#oiempty")
