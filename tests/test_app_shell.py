"""THE APP'S SHELL ON EVERY PAGE (framing 107, lot « shell », validated by Vincent on 2026-12-22): the mark and the three tabs,
the positions' menu, Available, Search, the account's chip; one palette and one font; what each journey depends on."""
from __future__ import annotations

import json
import re

import pytest

from openinterests.app import account_bar, columns, ui
from tests import home_scene as H
from tests.test_asset_page import browser  # noqa: F401
from tests.test_common_pages_browser import PART, Scene, _filled
from tests.test_portfolio_head import _page
from tests.test_terminal_account import BOOK, STATES, _fig

ADDR = "0x" + "a1" * 20


def _files(address=ADDR, active="Portfolio", steps=3):
    cap, bases, facts = H.real()
    now = cap["t_ms"] + 60_000
    with ui.account(address, steps):
        page = ui.shell(active, active, '<p style="height:1600px">x</p>')
    return {"index.html": page, **ui.assets(), ui.SEARCH_FILE: json.dumps(
        {**ui.search_rows(cap, bases=bases, extra=facts, now_ms=now),
         "tape": ui.tape_rows(cap, bases=bases, extra=facts, now_ms=now)}),
        "api/account/positions": json.dumps({"account": account_bar.payload(_fig(STATES, BOOK))})}


def test_every_page_has_the_mark_the_tabs_and_the_search_the_open_one_said():
    for active in ("Home", "Markets", "Portfolio"):
        page = ui.shell(active, active, "x", network="mainnet")
        top = page.split('<div class="top">')[1].split('id="oitape"')[0]
        assert top.startswith('<span class="oilogo"><svg') and 'class="sfind"' in top
        assert re.findall(r'<a class="(on|)"[^>]*>(\w+)</a>', top) == [
            ("on" if t == active else "", t) for t in ("Home", "Markets", "Portfolio")]
        assert page.count(f'<a class="on" aria-current="page" href="{dict(ui.TABS)[active]}">') == 2


def test_one_palette_and_one_font_in_the_app():
    css = ui.assets()[ui.STYLE_FILE]
    assert "--oi-t-" not in css and "Plex" not in css + ui.assets()[ui.SCRIPT_FILE] + ui.FONTS
    assert "family=Inter:wght@400;500;600" in ui.FONTS


def test_the_nearest_level_within_one_percent_is_said_the_longer_period_on_a_tie():
    def lv(**k):
        return {"lvl": {g: {"x": columns.D(x), "n": f"{x}% {w}", "l": n} for g, (x, w, n) in k.items()}}
    assert ui.level_words(lv(day=("0.4", "under", "High"), week=("0.4", "under", "High"))) == ["0.4% under", "Prev week High"]
    assert ui.level_words(lv(day=("0.0", "over", "Low"), qy=("0.9", "over", "Q4 High"))) == ["At", "Prev day Low"]
    assert ui.level_words(lv(qy=("1.0", "over", "2026 Low"))) == ["1.0% over", "2026 Low"]
    assert ui.level_words(lv(day=("1.1", "over", "Low"))) is None and ui.level_words({}) is None


def test_the_orders_are_named_in_the_list_and_counted_only_without_a_position():
    fig = {"net": "main", "available": columns.D("5"), "positions": [], "orders": account_bar.pending(
        [{"coin": "BTC", "side": "A", "limitPx": "70000", "orderType": "Limit"}])}
    assert '<b>1</b><i class="pbo">order</i>' in account_bar.bar(fig)
    line = " ".join(re.sub(r"<[^>]+>", " ", account_bar.listing(fig)).split())
    assert line == "Open orders BTC Sell Limit $70,000"
    both = account_bar.bar(dict(_fig(STATES, BOOK), orders=fig["orders"]))
    assert "position" in both and "order" not in both


def _box(p, sel):
    return p.evaluate("s=>{var r=document.querySelector(s).getBoundingClientRect();return [r.x,r.y,r.width,r.height]}", sel)


@pytest.mark.render
@pytest.mark.journey
@pytest.mark.parametrize("width", (1280, 400))
def test_the_positions_and_the_account_open_from_the_bar(width):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, p = _page(pw, width, _files(steps=1))
        p.evaluate("a=>window.oiAccountDraw(a)", account_bar.payload(dict(_fig(STATES, BOOK), orders=[
            {"coin": "BTC", "long": True, "kind": "Limit", "px": columns.D("43200")}])))
        assert _box(p, ".top")[3] == (48 if width == 1280 else 56) and _box(p, ".tape")[3] == 44
        assert p.evaluate("document.documentElement.scrollWidth") == width
        p.click(".posb")
        assert [" ".join(x.split()) for x in p.locator(".cpop .apl .apln b").all_inner_texts()] == [
            "ETH", "SOL", "NVDA xyz", "BTC"]
        assert p.locator(".cpop .aplh").all_inner_texts() == ["Positions", "Open orders"]
        p.keyboard.press("Escape")
        p.click(".achip")
        assert [x.strip() for x in p.locator(".cpop .srow").all_inner_texts()][-3:] == [
            "Set my risk", "Notifications", "Settings"]
        b.close()


@pytest.mark.render
@pytest.mark.journey
@pytest.mark.parametrize("width", (1280, 400))
def test_a_line_says_its_dex_and_its_mark_small_and_fits(width):
    """Vincent, 2026-12-08 (framing 88, C21): « juste ajouter le mark price en petit », the dex tag beside the name — on a
    position and on an order, whole at 400 px with BRENTOIL; an order's mark a skeleton until the stream gives it."""
    from playwright.sync_api import sync_playwright
    oil = {"coin": "xyz:BRENTOIL", "long": False}
    fig = _fig(STATES, BOOK)
    fig["positions"] = [dict(fig["positions"][0], **oil, mark=columns.D("93.12"), pnl=columns.D("-1234.56"),
                             roe=columns.D("-0.427"))]
    fig["orders"] = [dict(oil, kind="Limit", px=columns.D("92.4"))]
    with sync_playwright() as pw:
        b, p = _page(pw, width, _files())
        p.evaluate("a=>window.oiAccountDraw(a)", account_bar.payload(fig))
        p.click(".posb")
        assert p.locator(".cpop .apl .oi-sk[data-px]").count() == 1
        p.evaluate("[...document.querySelectorAll('.cpop .apl .oi-sk')].forEach(e=>{oiSk.done(e);e.textContent='$93.120'})")
        rows = p.evaluate("""() => [...document.querySelectorAll('.cpop .apl')].map(a => [...a.querySelectorAll('.apln>:not(.logo),.aplf>*')]
          .map(e => e.innerText.replace(/\\s+/g, ' ').trim()).join(' '))""")          # the logo's letter apart
        assert rows == ["BRENTOIL xyz Short $93.120 −$1,234.56 −42.7%", "BRENTOIL xyz Sell $93.120 Limit $92.400"]
        got = p.evaluate("""() => [...document.querySelectorAll('.cpop .apl')].map(a => {
          const r = e => a.querySelector(e).getBoundingClientRect(), s = getComputedStyle;
          return {gap: r('.aplf').right <= a.getBoundingClientRect().right && [...a.querySelectorAll('.aplf>*')][0]
                    .getBoundingClientRect().left - r('.apln em').right,
                  wide: a.scrollWidth - a.clientWidth, small: parseFloat(s(a.querySelector('.apln em')).fontSize)
                    < parseFloat(s(a.querySelector('.apln b')).fontSize)}})""")
        assert all(g["gap"] >= 6 and g["wide"] <= 0 and g["small"] for g in got), got
        b.close()


@pytest.mark.render
@pytest.mark.journey
@pytest.mark.parametrize("width", (1280, 400))
def test_search_finds_any_market_from_any_page(width):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, p = _page(pw, width, _files())
        p.click(".sfind"); p.wait_for_selector(".kpal .krow")
        assert p.locator(".krow").count() == (10 if width == 1280 else 12)
        p.keyboard.type("o")
        names = [x.split("\n")[0].lower() for x in p.locator(".krow .kn").all_inner_texts()]
        first = [n.startswith("o") for n in names]
        assert all("o" in n for n in names) and first == sorted(first, reverse=True) and first[0]
        p.fill(".kpal input", "zzzz")
        assert p.inner_text(".knone") == "No market"
        p.click(".kx"); assert not p.query_selector(".kpal")
        p.keyboard.press("Control+k"); p.keyboard.type("btc"); p.wait_for_selector(".krow")
        with p.expect_request(re.compile(r"/asset/btc/")):
            p.keyboard.press("Enter")
        b.close()


@pytest.mark.render
@pytest.mark.journey
@pytest.mark.part_unwaited
@pytest.mark.parametrize("width", (1280, 400))
def test_the_chip_keeps_its_place_while_the_account_loads(tmp_path, browser, width):  # noqa: F811
    from tests.test_common_pages_browser import ADDR as WHO
    with ui.account(WHO, 3):
        chip = ui.account_chip(None)
    s = Scene(tmp_path)
    s.answer, s.hold_part = (200, dict(PART, chip=chip)), True
    p = s.open(browser, width=width, watch=False)
    before, search = _box(p, "[data-oi-chip]"), _box(p, ".sfind")
    s.hold_part = False
    s.release()
    _filled(p)
    after = _box(p, ".top .achip")
    #: AN ADDRESS'S LETTERS ARE NOT OF ONE WIDTH: the right edge, the height, and the width to a few pixels
    assert abs(before[0] + before[2] - after[0] - after[2]) < 1 and before[1] == after[1] and before[3] == after[3]
    assert abs(before[2] - after[2]) <= 8 and abs(search[0] - _box(p, ".sfind")[0]) <= 8
    p.close()
