"""FRAMING 61, LOT 3 — THE DESKTOP'S GRID AND THE NAVIGATION (N1 – N4, « Où est l'argent »): Balances per platform from
the reads the product makes (each perp DEX's `clearinghouseState`, the spot's `spotClearinghouseState`), their sum the
Portfolio's value, a phone's row under the positions; Risk's three settings and their effect on a trade's size, never a
limit of the account, its example sized by the order path's own function; the Trade journal a desktop's table; the
Playbook's count; Search's palette (⌘K, the keyboard); the account menu, which never navigates."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D

import pytest

from openinterests.account import history as account_history, profile
from openinterests.app import portfolio_page as pf, profile_page, trades, ui
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam
from tests.portfolio_figures import given as _given
from tests.account_scene import mine

ADDR = "0x2e50aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa6ba7"
NOW = 1_794_300_000_000


def _post(xyz_fails=False):
    def post(body):
        if body["type"] == "clearinghouseState":
            if body.get("dex") == "xyz":
                if xyz_fails:
                    raise OSError("unread")
                return {"marginSummary": {"accountValue": "0.0"}, "withdrawable": "0.0", "assetPositions": []}
            return {"marginSummary": {"accountValue": "61.15"}, "withdrawable": "54.39", "assetPositions": []}
        if body["type"] == "userAbstraction":           # a standard account, as Vincent's reads « disabled »
            return "disabled"
        if body["type"] == "spotClearinghouseState":
            return {"balances": [{"coin": "USDC", "token": 0, "total": "899.0", "hold": "0.0", "entryNtl": "0.0"}]}
        return []
    return post


SPOT = {"balances": [{"coin": "USDC", "total": "899.0", "hold": "0.0"}], "at_ms": NOW}


def _value_doc(value):
    period = {"accountValueHistory": [[NOW - 1000, "964.96"], [NOW, value]], "pnlHistory": [[NOW - 1000, "0"], [NOW, "-4.81"]]}
    return {"periods": {p: period for p in ("day", "week", "month", "allTime")}, "at_ms": NOW, "fresh": True}


# -- Balances ------------------------------------------------------------------------------------------------------

def test_the_book_keeps_each_dex_s_value_from_the_same_read():
    book = trades.book(None, ADDR, now_ms=NOW, post=_post(), funds=True)
    assert book["dexes"][""]["value"] == D("61.15") and book["dexes"][""]["usable"] == D("54.39")
    assert book["dexes"]["xyz"]["value"] == D("0.0")


def test_balances_per_platform_and_their_sum_is_portfolio_s_value(monkeypatch):
    """The Balances card decomposes the value Portfolio shows: perps + XYZ + spot USDC = the account's value (the
    figures read on 2026-11-13, framing 61)."""
    book = trades.book(None, ADDR, now_ms=NOW, post=_post(), funds=True)
    _given(monkeypatch, SPOT=SPOT)
    _given(monkeypatch, HEAD=pf.head(_value_doc("960.15"), {"open": True}, now_ms=NOW))
    html = pf.frame("Portfolio", "<div class=\"posx\">positions</div>", book=book)
    card = re.search(r'<section class="pcard2 pbals">(.*?)</section>', html).group(1)
    lines = re.findall(r'<div class="srow bal"><span>([^<]+)</span><b>(\$[\d,.]+)(?:<small> · (\$[\d,.]+) available</small>)?</b>',
                       card)
    assert lines == [("Hyperliquid perps", "$61.15", "$54.39"), ("XYZ perps", "$0.00", ""), ("Spot USDC", "$899.00", "")]
    total = sum(D(v[1:].replace(",", "")) for _l, v, _f in lines)
    value = re.search(r'<div class="pbal">\$([\d,.]+)</div>', html).group(1)
    assert total == D(value.replace(",", "")) == D("960.15")


def test_a_phone_s_balances_one_row_under_the_positions_its_platforms_in_a_sheet(monkeypatch):
    book = trades.book(None, ADDR, now_ms=NOW, post=_post(), funds=True)
    _given(monkeypatch, SPOT=SPOT)
    html = pf.frame("Portfolio", '<div class="posx">positions</div>', book=book)
    row = '<button type="button" class="pbrow" data-sheet="oibals"><span>Balances</span><b>$54.39 available to trade</b>'
    assert row in html and html.index('class="posx"') < html.index(row)          # positions first (Vincent)
    assert '<template id="oibals" data-title="Balances"><div class="bals">' in html


def test_a_platform_not_read_is_unknown_never_zero_and_no_free_total_is_guessed(monkeypatch):
    book = trades.book(None, ADDR, now_ms=NOW, post=_post(xyz_fails=True), funds=True)
    rows = pf.balances(book, None)
    assert rows == [("Hyperliquid perps", D("61.15"), D("54.39")), ("XYZ perps", None, None), ("Spot USDC", None, None)]
    assert pf.free_to_trade(rows) is None
    assert '<span>XYZ perps</span><b>—</b>' in pf.balances_list(rows) and "<b>—</b>" in pf.balances_row(rows)
    #: without a book (no account, no read): loading, never a figure
    assert "oi-sk" in pf.balances_list(None) and "oi-sk" in pf.balances_row(None)


def test_the_spot_is_read_once_a_minute_read_only_its_last_answer_kept(tmp_path):
    asked = []

    def read(body):
        asked.append(body)
        if len(asked) > 1:
            raise OSError("down")
        return {"balances": [{"coin": "USDC", "total": "899.0", "hold": "0.0"}]}
    assert account_history.spot(tmp_path, "testnet", ADDR, now_ms=NOW, read=read)["balances"][0]["total"] == "899.0"
    assert account_history.spot(tmp_path, "testnet", ADDR, now_ms=NOW + 30_000, read=read)["at_ms"] == NOW
    assert len(asked) == 1 and asked[0] == {"type": "spotClearinghouseState", "user": ADDR}
    got = account_history.spot(tmp_path, "testnet", ADDR, now_ms=NOW + 61_000, read=read)
    assert len(asked) == 2 and got["at_ms"] == NOW                     # the failed read keeps the last answer
    assert account_history.spot(tmp_path / "x", "testnet", ADDR, now_ms=NOW, read=lambda b: 1 / 0) is None


# -- Risk ----------------------------------------------------------------------------------------------------------

def _risk_root(tmp_path, capital="964.96"):
    profile.write_profile(tmp_path, capital, at_ms=NOW)
    profile.write_max_drawdown(tmp_path, "50", at_ms=NOW)
    profile.write_risk(tmp_path, "pct", "1", at_ms=NOW)
    (mine(tmp_path) / trades.MARGIN_FILE).write_text(json.dumps({"": {"usable": "54.39", "at_ms": NOW}}))


def _text(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<style>.*?</style>|<script.*?</script>|data-tip=\"[^\"]*\"",
                                                               "", html, flags=re.S)))


def test_risk_never_says_a_limit_of_the_account(tmp_path, monkeypatch):
    """Vincent's objection (« Risk suggère toujours une limite du compte »): the max drawdown is the targeted daily move
    of a position; no line speaks of a limit, a loss or a capital « at the limit »; the ⓘ says what it is."""
    _risk_root(tmp_path)
    monkeypatch.setattr(profile, "_volatility", lambda r, c, now_ms: D("0.061"))
    _given(monkeypatch, VALUE=D("960.15"))
    page = profile_page.render(tmp_path, address=None, strategy_dexes=(), now_ms=NOW)["portfolio/risk/index.html"]
    words = _text(page)
    for gone in ("limit", "Loss at the limit", "Capital left", "to reach it", "Max-loss trades"):
        assert gone not in words, gone
    assert 'data-tip="Sizes each trade. Not a limit on your account."' in page
    day = profile.daily_target(D("964.96"), D("50")).quantize(D("0.01"))
    assert f"50% · ${day} daily swing" in words and day == D("10.10")


def test_risk_s_example_is_the_size_the_order_path_gives(tmp_path, monkeypatch):
    """« Size of a trade »: the smaller of the size the max loss at the stop allows and the size whose daily move is the
    targeted one — the value `sizing.size_at` gives for a manual trade's budget, its stop one daily range away."""
    from openinterests.orders import sizing
    _risk_root(tmp_path)
    monkeypatch.setattr(profile, "_volatility", lambda r, c, now_ms: D("0.061"))
    ex = profile_page.size_example(tmp_path, now_ms=NOW)
    budget, _ = profile.manual_budget(tmp_path)
    price = D(80_000)                                                  # another price: the same value
    size, _ = sizing.size_at({"initial_stop": str(price * (1 - D("0.061"))), "risk_budget": budget,
                               "vol_1d": "0.061"}, price, 8)
    assert abs(size * price - ex["value"]) < D("0.01")
    assert ex["value"].quantize(D(1)) == min(ex["by_loss"], ex["by_day"]).quantize(D(1)) == D(158)   # 9.65 ÷ 6.1 %
    assert ex["by_day"].quantize(D(1)) == D(166)                                                     # 10.10 ÷ 6.1 %
    _given(monkeypatch, VALUE=D("960.15"))
    words = _text(profile_page.render(tmp_path, address=None, strategy_dexes=(), now_ms=NOW)["portfolio/risk/index.html"])
    assert ("From the max loss per trade ≈ $158 From the daily swing ≈ $166 Position · the smaller of the two ≈ $158"
            in words)
    assert "BTC · position, the smaller ≈ $158" in words                               # a phone's line
    #: no volatility read: no example invented
    monkeypatch.setattr(profile, "_volatility", lambda r, c, now_ms: None)
    assert profile_page.size_example(tmp_path, now_ms=NOW) is None


def test_the_capital_beside_the_account_amber_only_above_it(tmp_path, monkeypatch):
    _risk_root(tmp_path)
    _given(monkeypatch, VALUE=D("960.15"))
    page = profile_page.render(tmp_path, address=None, strategy_dexes=(), now_ms=NOW)["portfolio/risk/index.html"]
    assert ('<span class="pk amb">Above the account value</span><span class="pv amb">+$4.81</span>' in page)
    assert "Account value</span><span class=\"pv\">$960.15" in page
    assert "Available to trade</span><span class=\"pv\">$54.39" in page
    _given(monkeypatch, VALUE=D("2000"))
    assert "Above the account value" not in profile_page.render(
        tmp_path, address=None, strategy_dexes=(), now_ms=NOW)["portfolio/risk/index.html"]
    #: a free margin read too long ago is not now's
    assert profile_page.free_margin(tmp_path, now_ms=NOW + pf.STALE_MS + 1) is None


# -- the Trade journal ----------------------------------------------------------------------------------------------

def test_a_desktop_s_trade_journal_is_a_table_like_trade_history():
    t = {"coin": "BTC", "side": "Long", "entry": D("76621"), "exit": D("80001"), "size": D("0.00385"),
         "net": D("12.92"), "fees": D("0.09"), "closed_ms": NOW}
    u = dict(t, coin="SOL", entry=D("108.09"), exit=D("106.66"), size=D("1.04"), net=D("-1.59"), closed_ms=NOW - 1000)
    numbers = [("SOL", NOW - 1000, 9, "Expansion after compression", D("1.6"))]
    html = pf.journal_body([t, u], numbers)
    table = re.search(r'<div class="jt jj">(.*)', html).group(1)
    assert re.findall(r"<span>([^<]+)</span>", re.search(r'<div class="jh">(.*?)</div>', table).group(1)) == [
        "Closed", "Asset", "Strategy", "Size", "Entry → Exit", "Fees", "Net", "R"]
    rows = re.findall(r'<a class="jr"( data-origin)? href="([^"]+)">(.*?)</a>', table)
    assert [r[0] for r in rows] == ["", " data-origin"]
    assert '<span class="by sec"></span>' in rows[0][2] and "Manual" not in html            # no word for no strategy
    assert '<span class="by sec">Expansion after compression</span>' in rows[1][2]
    assert rows[1][2].endswith('<span class="sec">−0.99R</span>') and rows[0][2].endswith('<span class="sec">—</span>')
    assert 'data-jf="">All</button>' in html and 'data-jf="s">Strategies</button>' in html and "jnone" not in html
    assert html.index('class="row hold jrow"') < html.index('class="jt jj"')                # a phone's list kept


# -- Search's markets -------------------------------------------------------------------------------------------------

def test_search_s_table_by_volume_as_markets_reads_them():
    cap = {"t_ms": NOW - 1000, "ctx": {"XRP": ["2.4e8", "1.02455", "1.02455", "0", "5.25e8"],
                                        "XMR": ["180000", "535.87", "535.87", "0", "4.49e7"],
                                        "xyz:XYZ100": ["900", "28324.5", "28324.5", "0", "2.88e8"]},
           "prev_day": {"XRP": "1.0519", "XMR": "553.6"}, "categories": {}}
    rows = ui.search_rows(cap, now_ms=NOW)["rows"]
    assert [r["c"] for r in rows] == ["XRP", "xyz:XYZ100", "XMR"]
    xmr = rows[2]
    assert (xmr["n"], xmr["p"], xmr["d"], xmr["t"], xmr["v"], xmr["o"], xmr["h"]) == (
        "XMR", "$535.87", "−3.2%", "neg", "$44.9M", "$96.5M", "/asset/xmr/")
    assert rows[1]["x"] == "xyz" and rows[1]["d"] == "—"                     # no previous day price: not read
    files = ui.pages([], capture=cap, now_ms=NOW)
    assert json.loads(files[ui.SEARCH_FILE])["rows"] == json.loads(json.dumps(ui.search_rows(cap, now_ms=NOW)))["rows"]


# -- in the browser ----------------------------------------------------------------------------------------------------

def _site(cap=None):
    cap = cap or {"t_ms": NOW - 1000, "ctx": {"XRP": ["2.4e8", "1.02455", "1.02455", "0", "5.25e8"],
                                               "XMR": ["180000", "535.87", "535.87", "0", "4.49e7"],
                                               "BTC": ["95000", "73790", "73790", "0", "2.1e9"]},
                  "prev_day": {}, "categories": {}}
    with ui.account(ADDR, 3):
        page = ui.shell("Markets", "Markets", "<p id=\"away\" style=\"height:400px\">Markets</p>", network="Testnet")
    return {"index.html": page, ui.SEARCH_FILE: json.dumps(ui.search_rows(cap, now_ms=NOW)), **ui.assets()}


@pytest.mark.render
@pytest.mark.journey
def test_search_reads_its_data_again_when_a_minute_old():
    """CODEX ON 910530bc: once read, Search never read `search.json` again for the page's life — reopened minutes later
    on a page left open, it showed the first read's prices as current. Reopened past a minute, it reads them again."""
    from playwright.sync_api import sync_playwright
    from tests.test_portfolio_components import _page
    with sync_playwright() as pw:
        b, p = _page(pw, 1280, _site())
        reads = []
        p.on("request", lambda r: reads.append(r.url) if r.url.endswith("search.json") else None)
        p.keyboard.press("Control+k"); p.wait_for_selector(".kpal .krow"); p.keyboard.press("Escape")
        p.keyboard.press("Control+k"); p.wait_for_selector(".kpal .krow"); p.keyboard.press("Escape")
        assert len(reads) == 1                                             # within the minute: the rows read
        p.evaluate("window.oiSearchAt = Date.now() - 61000")              # a minute later
        with p.expect_request(re.compile(r"search\.json")):
            p.keyboard.press("Control+k")
        p.wait_for_selector(".kpal .krow")
        b.close()


@pytest.mark.render
@pytest.mark.journey
def test_search_never_shows_figures_no_longer_current_as_current():
    """GPT'S REVIEW OF bb356467: first read fine, reopened after 61 s, the read refused — the old prices stayed as
    current. The markets stay and open; their figures say « — »."""
    from playwright.sync_api import sync_playwright
    from tests.test_portfolio_components import _page
    with sync_playwright() as pw:
        b, p = _page(pw, 1280, _site())
        p.keyboard.press("Control+k"); p.wait_for_selector(".kpal .krow")
        first = p.locator(".krow .kp").first.inner_text()
        assert first != "\u2014"
        p.keyboard.press("Escape")
        p.evaluate("window.oiSearchAt = Date.now() - 61000")
        p.route("**/search.json", lambda r: r.abort())
        p.keyboard.press("Control+k"); p.wait_for_selector(".kpal .krow")
        p.wait_for_function("document.querySelector('.krow .kp').textContent === '\u2014'", timeout=5000)
        assert p.locator(".krow .kn b").first.inner_text().startswith("BTC")          # the market still there
        assert {c.inner_text() for c in p.locator(".krow .kp, .krow .kd, .krow .kv, .krow .ko").all()} == {"\u2014"}
        with p.expect_request(re.compile(r"/asset/btc/")):
            p.keyboard.press("Enter")
        b.close()


@pytest.mark.render
@pytest.mark.journey
@pytest.mark.parametrize("width", [400, 1280])
def test_command_k_opens_search_the_keyboard_narrows_moves_and_opens(width):
    from playwright.sync_api import sync_playwright
    from tests.test_portfolio_components import _page
    with sync_playwright() as pw:
        b, p = _page(pw, width, _site())
        p.keyboard.press("Control+k")
        p.wait_for_selector(".kpal .krow")
        assert p.evaluate("document.activeElement.closest('.kpal') !== null")
        assert [r.inner_text().split("\n")[0] for r in p.locator(".krow .kn b").all()] == ["BTC", "XRP", "XMR"]
        p.keyboard.type("x")
        assert p.locator(".krow").count() == 2
        assert p.locator('.krow[aria-selected="true"] .kn b').inner_text() == "XRP"
        p.keyboard.press("ArrowDown")
        assert p.locator('.krow[aria-selected="true"] .kn b').inner_text() == "XMR"
        box = p.locator(".kpal").bounding_box()
        if width < 900:                                                   # the whole screen on a phone
            assert box["x"] == 0 and box["y"] == 0 and box["width"] == width
        else:                                                             # centred on a desktop
            assert abs(box["x"] + box["width"] / 2 - width / 2) <= 1
        p.keyboard.press("Escape")
        assert p.locator(".kpal, .kscrim").count() == 0
        p.click(".sfind")                                                 # the bar's Search opens it too
        p.wait_for_selector(".kpal .krow")
        p.keyboard.type("xm")
        with p.expect_request(re.compile(r"/asset/xmr/")):
            p.keyboard.press("Enter")
        b.close()


@pytest.mark.render
@pytest.mark.journey
@pytest.mark.parametrize("width", [400, 1280])
def test_the_account_chip_opens_its_menu_never_another_page_and_copy_takes_the_whole_address(width):
    from playwright.sync_api import sync_playwright
    from tests.test_portfolio_components import _page
    with sync_playwright() as pw:
        b, p = _page(pw, width, _site())
        p.evaluate("Object.defineProperty(navigator,'clipboard',{value:{writeText:function(t){window.__copied=t;"
                   "return Promise.resolve();}}})")
        url = p.url
        p.click(".achip")
        menu = p.locator(".cpop")
        assert menu.locator(".ph3").inner_text() == "Account" and p.url == url
        assert "0x2e50…6ba7" in menu.inner_text() and "Testnet" in menu.inner_text()
        #: ITS ONE LINK, SETTINGS (Vincent, 2026-11-20) — none to Portfolio nor anywhere else
        assert [menu.locator("a").nth(i).get_attribute("href") for i in range(menu.locator("a").count())] == [
            "portfolio/settings/"]
        chip, box = p.locator(".achip").bounding_box(), menu.bounding_box()
        if width < 900:
            assert p.locator(".cpop.sheet").count() == 1
        else:
            assert box["y"] >= chip["y"] + chip["height"] and box["x"] + box["width"] <= width - 8
        p.click(".acopy")
        p.wait_for_selector(".oitoast")
        assert p.evaluate("window.__copied") == ADDR and p.url == url
        b.close()


@pytest.mark.render
@pytest.mark.journey
def test_one_grid_on_a_desktop_and_a_phone_s_positions_before_the_balances(monkeypatch):
    """N1: the bar's first tab, Portfolio's tabs, the value, the positions' first column on the same 24 px edge, the
    right card on the bar's right edge; a phone shows the positions, then the Balances row."""
    from playwright.sync_api import sync_playwright
    from tests.test_portfolio_components import _page
    book = trades.book(None, ADDR, now_ms=NOW, post=_post(), funds=True)
    _given(monkeypatch, SPOT=SPOT)
    _given(monkeypatch, HEAD=pf.head(_value_doc("960.15"), {"open": True}, now_ms=NOW))
    body = ('<div class="posx"><div class="posh"><b>Positions</b></div><div class="lh d"><span>Asset</span></div>'
            '<div class="row hold"><span class="mid">BTC</span></div></div>')
    with ui.account(ADDR, 3):
        files = {"index.html": ui.shell("Portfolio", "Portfolio", pf.frame("Portfolio", body, book=book)), **ui.assets()}
    with sync_playwright() as pw:
        b, p = _page(pw, 1280, files)
        left = lambda s: round(p.locator(s).first.bounding_box()["x"])       # noqa: E731
        assert left("nav.desk a") == left(".btabs.pnav") == left(".pbal") == left(".posx .lh.d") == 24
        card = p.locator(".pcards").bounding_box()
        assert round(card["x"] + card["width"]) == 1280 - 24 and not p.locator(".pbrow").is_visible()
        b.close()
        b, p = _page(pw, 400, files)
        pos, bal = p.locator(".posh").bounding_box(), p.locator(".pbrow").bounding_box()
        assert pos["y"] < bal["y"] and "$54.39 available to trade" in p.locator(".pbrow").inner_text()
        assert not p.locator(".pcards").is_visible()
        b.close()


# -- round 2: one place for the account, no « Manual », the margin's platform ------------------------------------------

def test_settings_keeps_only_what_lives_nowhere_else_its_card_sized_to_it():
    """« Une chose, un seul endroit » (Vincent): the address and the network are the account menu's (N3); Settings keeps
    Notifications, one card on the grid's edge, a content's width on a desktop — never three rows stretched across."""
    with ui.account(ADDR, 3):
        page = profile_page.settings_page(address=ADDR)
    body = page.split('<div class="pfo pfs">', 1)[1].split("</div></div>", 1)[0]
    assert "Notifications" in body and "Account" not in body and "Network" not in body and "0x2e50" not in body
    assert ".pfs .psets.pcard{margin:18px 0 0;max-width:480px}" in page
    assert page.count("0x2e50…6ba7") == 2                         # the chip and its menu, nowhere else


def test_a_trade_without_a_strategy_says_nothing_in_its_strategy_cell(tmp_path, sdk_types):
    """Framing 61, N2: « Manual » leaves the product — the asset's order history says no word for a free trade."""
    from tests.test_asset_page import _confirmed, scene
    s = scene(tmp_path)
    _confirmed(s)
    rows = s.desk._orders("AVAX")
    assert rows and all(r["who"] == "" for r in rows)
    assert ">Manual<" not in s.desk.asset_page("avax", "0") and "Manual" not in json.dumps(rows)


def test_the_margin_refusal_says_available_to_trade_the_rule_unchanged():
    """Vincent, 2026-11-19 (« ok go »): « available » everywhere for the free amount — the refusal says « Available to
    trade », Risk's and Portfolio's name; no platform: only Hyperliquid's own markets are traded."""
    from openinterests.execution import margin as mg
    _lev, why = mg.choose(notional="56.55", limit="0.16493", stop="0.17951", short=True, free="5.37", max_leverage=3)
    assert mg.figures(why) == (D("5.37"), D("19.24"), 3)                          # the sentence and its parser as before
    assert mg.short_line(why) == "Available to trade $5.37 · $19.24 needed at 3×"
    assert mg.status_words(why) == "available to trade $5.37, $19.24 needed"
    #: a sentence of before, in a record kept, read as before
    old = "the free margin $5.37 does not cover the $56.55 position even at 3× isolated, 2% kept"
    assert mg.figures(old) == mg.figures(why) and mg.short_line(old) == mg.short_line(why)
    #: Portfolio's Balances name the platforms with the same words
    assert [r[0] for r in pf.balances(trades.book(None, ADDR, now_ms=NOW, post=_post(), funds=True), SPOT)] == [
        mg.platform(""), mg.platform("xyz:HOOD"), "Spot USDC"]


def test_the_ticket_s_insufficient_margin_says_its_platform_behind_its_i(tmp_path, sdk_types):
    from tests.test_trade_block_never_blocked import _no_profile
    from tests.test_asset_page import scene
    s = scene(tmp_path)
    _no_profile(s)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12", "risk": "300"})
    page = s.desk.asset_page("avax", "0")
    #: SAID WHERE THE SIZE IS DECIDED (mock-up 1796555864-7b22, C8, GO of 2026-12-06): under the Size row, its ⓘ with it,
    #: « Reset size » beside it; « Place order » greyed at its place
    assert re.search(r'<div class="szx" role="status"><span class="szw">Insufficient margin<button type="button" '
                     r'class="oii" aria-label="More" data-tip="Available to trade \$[\d,.]+ · \$[\d,.]+ '
                     r'needed at \d+×">', page)
    assert '<button type="button" class="go" disabled>Place order</button>' in page


# -- round 3 ---------------------------------------------------------------------------------------------------------

def _short_ticket(tmp_path):
    from tests.test_trade_block_never_blocked import _no_profile
    from tests.test_asset_page import scene
    s = scene(tmp_path)
    _no_profile(s)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12", "risk": "300"})
    return s.desk.asset_page("avax", "0")


def test_the_margin_line_writes_its_amounts_as_the_product_does(tmp_path, sdk_types):
    from openinterests.execution import margin as mg
    _lev, why = mg.choose(notional="15300", limit="10.2", stop="10", short=False, free="1000", max_leverage=10)
    assert mg.short_line(why) == "Available to trade $1,000.00 · $1,561.23 needed at 10×"
    assert mg.status_words(why) == "available to trade $1,000.00, $1,561.23 needed"
    assert re.search(r'data-tip="Available to trade \$1,\d{3}\.\d\d · \$1,\d{3}\.\d\d needed', _short_ticket(tmp_path))


@pytest.mark.render
@pytest.mark.journey
@pytest.mark.parametrize("width", [400, 1280])
def test_the_ticket_s_margin_i_opens_its_tip_and_leaves_the_button_its_width(width, tmp_path, sdk_types):
    """Independent review of lot 3: the ⓘ took the row's buttons' style (an invisible 171 px button) and the panel's
    click handler swallowed its tap — no tip ever opened."""
    from playwright.sync_api import sync_playwright
    from tests.test_portfolio_components import _page
    files = {"index.html": _short_ticket(tmp_path), **ui.assets()}
    with sync_playwright() as pw:
        b, p = _page(pw, width, files)
        #: THE REFUSAL UNDER THE SIZE ROW (C8, GO of 2026-12-06), its ⓘ with it; the button keeps its row
        row = p.locator("#oiprep .decide .row2")
        go, i = row.locator(".go"), p.locator("#oiprep .szx .oii")
        assert go.inner_text() == "Place order" and p.locator("#oiprep .szx .szw").inner_text() == "Insufficient margin"
        gb, ib, rb = go.bounding_box(), i.bounding_box(), row.bounding_box()
        assert ib["width"] <= 28 and ib["height"] <= 28
        assert gb["width"] >= rb["width"] - 1                                    # the button keeps the row
        i.click()
        tip = p.locator(".oitip")
        assert tip.count() == 1 and re.match(r"Available to trade \$1,\d{3}\.\d\d · \$", tip.inner_text())
        b.close()


def _journal_page(numbers=()):
    t = {"coin": "BTC", "side": "Long", "entry": D("76621"), "exit": D("80001"), "size": D("0.00385"),
         "net": D("12.92"), "fees": D("0.09"), "closed_ms": NOW}
    u = dict(t, coin="SOL", entry=D("108.09"), exit=D("106.66"), size=D("1.04"), net=D("-1.59"), closed_ms=NOW - 1000)
    return ui.shell("Trade journal", "Portfolio", pf.frame("Trade journal", pf.journal_body([t, u], numbers)))


@pytest.mark.render
@pytest.mark.journey
def test_strategies_with_no_trade_from_a_strategy_says_so_never_a_bare_header():
    """Independent review of lot 3: « Strategies » with no strategy's trade left the table's header alone. The bar is a
    desktop's (second review: the validated phone mockup n2-400 has none — a phone keeps its list)."""
    from playwright.sync_api import sync_playwright
    from tests.test_portfolio_components import _page
    rows, width = ".jj .jr", 1280
    with sync_playwright() as pw:
        b, p = _page(pw, 400, {"index.html": _journal_page(), **ui.assets()})
        assert not p.locator(".jbar").is_visible() and p.locator(".jrow:visible").count() == 2
        assert not p.locator(".jnone").is_visible()
        b.close()
        b, p = _page(pw, width, {"index.html": _journal_page(), **ui.assets()})
        assert p.locator(f"{rows}:visible").count() == 2 and not p.locator(".jnone").is_visible()
        p.click('[data-jf="s"]')
        assert p.locator(f"{rows}:visible").count() == 0 and p.locator(".jnone").inner_text() == "No trade from a strategy"
        p.click('[data-jf=""]')
        assert p.locator(f"{rows}:visible").count() == 2 and not p.locator(".jnone").is_visible()
        b.close()
        numbers = [("SOL", NOW - 1000, 9, "Expansion after compression", D("1.6"))]
        b, p = _page(pw, width, {"index.html": _journal_page(numbers), **ui.assets()})
        p.click('[data-jf="s"]')
        assert p.locator(f"{rows}:visible").count() == 1 and p.locator(".jnone").count() == 0
        assert "SOL" in p.locator(f"{rows}:visible").inner_text()
        b.close()


def test_the_account_menu_leads_to_set_my_risk_while_its_dot_says_it_the_network_without_a_dot():
    for steps, shown in ((1, True), (3, False), (None, False)):
        with ui.account(ADDR, steps):
            page = ui.shell("Markets", "Markets", "", network="Testnet")
        menu = re.search(r'<template id="oiacct" data-title="Account">(.*?)</template>', page).group(1)
        assert ('<a class="srow arisk" href="portfolio/risk/set/"><span>Set my risk</span><b>›</b></a>' in menu) is shown
        assert '<b class="anet">Testnet</b>' in menu and "<i>" not in menu


@pytest.mark.render
@pytest.mark.journey
@pytest.mark.parametrize("width", [400, 1280])
def test_the_chip_s_dot_opens_a_menu_that_leads_to_set_my_risk(width):
    from playwright.sync_api import sync_playwright
    from tests.test_portfolio_components import _page
    with ui.account(ADDR, 1):
        files = {"index.html": ui.shell("Markets", "Markets", "<p>Markets</p>", network="Testnet"), **ui.assets()}
    with sync_playwright() as pw:
        b, p = _page(pw, width, files)
        assert p.locator(".achip .odot").count() == 1
        p.click(".achip")
        with p.expect_request(re.compile(r"/portfolio/risk/set/")):
            p.click(".cpop .arisk")
        b.close()


def test_risk_on_a_phone_keeps_the_validated_mockup_the_desktop_says_free_margin_and_amber(tmp_path, monkeypatch):
    """Vincent, 2026-11-13, on the phone's Risk with the free margin and the amber line added: « on s'en fout de ça,
    supprime ». The phone keeps the validated mockup; the desktop's card says them."""
    _risk_root(tmp_path)
    _given(monkeypatch, VALUE=D("960.15"))
    page = profile_page.render(tmp_path, address=None, strategy_dexes=(), now_ms=NOW)["portfolio/risk/index.html"]
    phone = page.split('<div class="rkp">', 1)[1]
    assert "Available to trade" not in phone and "Above the account value" not in phone
    desk = page.split('<div class="rkd">', 1)[1].split('<div class="rkp">', 1)[0]
    assert "$54.39" in desk and "+$4.81" in desk


def test_other_spot_tokens_are_said_not_read_never_left_out_and_the_reads_instant():
    book = trades.book(None, ADDR, now_ms=NOW, post=_post(), funds=True)
    spot = {"balances": [{"coin": "USDC", "total": "899.0"}, {"coin": "HYPE", "total": "2.5"},
                         {"coin": "PURR", "total": "40"}, {"coin": "JEFF", "total": "0.0"}], "at_ms": NOW}
    rows = pf.balances(book, spot)
    #: WHAT IT HOLDS, NAMED (second review of lot 3); its value « — », never an approximated difference
    assert rows[-2:] == [("Spot USDC", D("899.0"), None), ("Other spot · HYPE, PURR", None, None)]
    assert '<span>Other spot · HYPE, PURR</span><b>—</b>' in pf.balances_list(rows) and pf.free_to_trade(rows) == D("54.39")
    assert not any(r[0].startswith("Other spot") for r in pf.balances(book, SPOT))       # none held: no line
    #: one instant: nothing said; reads a minute apart: the card says when it was read, the oldest
    assert pf.read_at(book, spot) is None and "Updated" not in pf.balances_list(rows, pf.read_at(book, spot))
    late = dict(spot, at_ms=NOW + 120_000)
    assert pf.read_at(book, late) == NOW
    assert f'<div class="bwhen">Updated {ui.at(NOW)}</div>' in pf.balances_list(rows, pf.read_at(book, late), NOW + 120_000)
    #: a read of another day: its day with its time (`ui.at`'s dhm)
    day = 86_400_000
    assert f'Updated {ui.at(NOW - day, "dhm")}</div>' in pf.balances_list(rows, NOW - day, NOW)
    assert 'data-f="dhm"' in pf.when_words(NOW - day, NOW) and 'data-f="hm"' in pf.when_words(NOW, NOW + 60_000)


@pytest.mark.render
@pytest.mark.journey
@pytest.mark.parametrize("width", [400, 1280])
def test_the_ticket_s_tip_closes_when_another_control_opens(width, tmp_path, sdk_types):
    """Second review of lot 3: the ⓘ's tip stayed over the Entry menu opened next."""
    from playwright.sync_api import sync_playwright
    from tests.test_portfolio_components import _page
    files = {"index.html": _short_ticket(tmp_path), **ui.assets()}
    with sync_playwright() as pw:
        b, p = _page(pw, width, files)
        p.locator("#oiprep .szx .oii").click()
        assert p.locator(".oitip").count() == 1
        p.locator('#oiprep [data-menu="entry"]').click()
        assert p.locator(".oitip").count() == 0
        b.close()


@pytest.mark.render
@pytest.mark.journey
@pytest.mark.parametrize("width", [400, 1280])
def test_an_origin_s_chip_alone_says_the_journal_s_filter(width):
    """Second review of lot 3: `?origin=` showed its chip and the bar with « All » lit while one line showed."""
    from playwright.sync_api import sync_playwright
    from tests.test_portfolio_components import _page, SITE
    numbers = [("SOL", NOW - 1000, 9, "Expansion after compression", D("1.6"))]
    with sync_playwright() as pw:
        b, p = _page(pw, width, {"index.html": _journal_page(numbers), **ui.assets()})
        p.goto(SITE + "?origin=Expansion%20after%20compression")
        assert p.inner_text(".jfilter .fchip") == "Expansion after compression · 1" and not p.locator(".jbar").is_visible()
        rows = ".jrow:visible" if width < 900 else ".jj .jr:visible"
        assert p.locator(rows).count() == 1
        b.close()
