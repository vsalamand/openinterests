"""THE HOME IN A REAL BROWSER (framing `openinterests-reviews/90-home-watchlist/CADRAGE.md`, §4 point 4 and §5 lot 4;
mock-ups v9 validated: « OK, c'est tout bon pour moi. »), through the dashboard, the common pages and the desk's real
routes, two accounts and a visitor:

- the open interest's cards and the chart's last values say the same figure, at 1 280 and 400 px;
- an account's watchlist in its order, its own period kept in the account; none for a visitor;
- each card's first three rows are those Markets draws for the same account (its themes, its scope, its filters);
- a card's title opens Markets on its theme with the account's types, nothing of its setting saved;
- Markets' period chosen on the Home is Markets' own (`scope.tf`)."""
from __future__ import annotations

import functools
import json
import os
import re
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from openinterests.account import files as af
from openinterests.app import columns, pages, ui, watchlist, web_decide
from openinterests.market import capture, chart
from tests import home_scene
from tests.test_account_routes import A, B, ORIGIN, TableSignIn, _dashboard_module, _sessions
from tests.test_asset_page import browser, scene  # noqa: F401
from tests.test_markets_themes import BASES, CAP, FACTS, mk
from tests.test_wiring_frontier import sdk_types  # noqa: F401

pytestmark = [pytest.mark.journey, pytest.mark.render, pytest.mark.real_account]


@pytest.fixture
def home_site(tmp_path, monkeypatch, sdk_types):
    with af.account(A):
        s = scene(tmp_path)
    now = s.now_ms()
    cap = {**CAP, "t_ms": now - 30_000,
           "ctx": {**CAP["ctx"], "xyz:SP500": ["2000000", "6100", "6100", "0.00002", "600000000"]},
           "categories": {**CAP["categories"], "xyz:SP500": "indices"}}
    facts = {**FACTS, "t_ms": now - 60_000,
             "markets": {**FACTS["markets"], "xyz:SP500": mk(-2, trend=("down", "down"))}}
    #: THE CHANGES' BASES IN THE STORE, AS THE DESK READS THEM (`columns.bases`): Markets' page and the Home's part one table
    for w, ago in (("24h", 24), ("1h", 1)):
        capture.append(s.root, {"t_ms": cap["t_ms"] - ago * 3_600_000, "ctx": {**CAP["ctx"], **BASES[w]}})
    capture.append(s.root, cap)
    bases = columns.bases(s.root, cap)
    assert bases.get("24h") and bases.get("1h")
    (s.root / "markets-facts.json").write_text(json.dumps(facts))
    home_scene.write_history(s.root, 9 * 24, now - 30_000)
    cookies = _sessions(tmp_path, monkeypatch)
    monkeypatch.delenv("OI_TRADING", raising=False)
    s.desk.signin = TableSignIn(ORIGIN)
    with af.account(B):
        columns.save_view(s.root, "positioning")
        columns.save_scope(s.root, {"tf": "24h", "types": ["Crypto"], "where": [columns.FLOOR]}, at_ms=now)
        v = watchlist.star(s.root, "ETH", True, base=None, at_ms=now)["v"]
        watchlist.star(s.root, "xyz:NVDA", True, base=v, at_ms=now + 1)
    files = ui.pages([], capture=cap, now_ms=now, bases=bases, extra=facts, common=True)
    files[ui.HOME_FILE] = pages.home(s.root, cap, bases, facts, now_ms=now)
    files[chart.LIBRARY_FILE] = chart.library()
    site = tmp_path / "home-site"
    for name, body in files.items():
        path = site / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body)
    desk = web_decide.serve(s.desk, 0)
    handler = type("Dashboard", (_dashboard_module().Handler,),
                   {"api_port": desk.server_address[1], "strategies_port": None})
    dashboard = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(handler, directory=site))
    threading.Thread(target=dashboard.serve_forever, daemon=True).start()
    try:
        yield s, f"http://127.0.0.1:{dashboard.server_address[1]}", cookies
    finally:
        dashboard.shutdown()
        dashboard.server_close()
        desk.shutdown()
        desk.server_close()


#: THE MINI-CURVES' CANDLES, AS HYPERLIQUID ANSWERS THEM (the browser reads them itself): a rising day for every asset
def _candles(route):
    body = json.loads(route.request.post_data or "{}")
    req = body.get("req") or {}
    t0 = int(req.get("startTime") or 0)
    out = [{"t": t0 + k * 3_600_000, "c": str(100 + k + (3 if k % 4 == 0 else 0))} for k in range(25)]
    route.fulfill(status=200, content_type="application/json", body=json.dumps(out))


def _page(browser, base, width, now, cookie=None, height=900):
    p = browser.new_page(viewport={"width": width, "height": height})
    p.clock.set_fixed_time(now)
    if cookie:
        name, value = cookie.split("=", 1)
        p.context.add_cookies([{"name": name, "value": value, "url": base.replace("http:", "https:") + "/",
                                "secure": True}])
    p.route("https://api.hyperliquid.xyz/info", _candles)
    p.route(re.compile(r"^(?!http://127\.0\.0\.1|https://api\.hyperliquid\.xyz/info).*"), lambda r: r.abort())
    p.route_web_socket(re.compile(r"wss?://.*"), lambda ws: None)
    return p


def _home(p, base):
    p.goto(base + "/home/")
    p.wait_for_function("() => !document.querySelector('#hmkc.hwait') && window.oiHomeChart"
                        " && Object.keys(oiHomeChart.last()).length === 4")


def _cards(p) -> dict:
    """{theme: [[coin, …] per card]} as the Home draws them."""
    return p.evaluate("""() => Object.fromEntries([...document.querySelectorAll('#hmkc .hth')].map(t =>
        [t.dataset.view, [...t.querySelectorAll('.hcard')].map(c => [...c.querySelectorAll('.hcr')].map(r => r.dataset.coin))]))""")


@pytest.mark.parametrize("width", (1280, 400))
def test_the_cards_and_the_chart_s_last_values_say_the_same_figure(browser, home_site, width):
    s, base, _cookies = home_site
    p = _page(browser, base, width, s.now_ms())
    _home(p, base)
    cards = p.evaluate("""() => Object.fromEntries([...document.querySelectorAll('#hoic .hchip')].map(c =>
        [c.dataset.s, c.querySelector('b').textContent]))""")
    assert cards == p.evaluate("oiHomeChart.last()")
    assert all(re.fullmatch(r"\$\d+\.\d\dB", x) for x in cards.values()), cards
    #: THE TOOLTIP, AS COINGLASS'S: the date and hour, the Total, each line's share then its dollars — inside the chart
    p.evaluate("oiHomeChart.hover(40)")
    tip = p.locator(".htip")
    assert re.match(r"\d{4}-\d\d-\d\d \d\d:00 \$\d+\.\d\dB Crypto \d+\.\d% \$\d+\.\d\dB TradFi", " ".join(tip.inner_text().split()))
    box, chart_box = tip.bounding_box(), p.locator("#hoichart").bounding_box()
    assert chart_box["x"] <= box["x"] and box["x"] + box["width"] <= chart_box["x"] + chart_box["width"] + 1


def test_the_chart_s_period_is_kept_in_the_browser_and_a_longer_one_than_the_history_is_greyed(browser, home_site):
    s, base, _cookies = home_site
    p = _page(browser, base, 1280, s.now_ms())
    _home(p, base)
    assert p.evaluate("oiHomeChart.period()") == "All"
    p.click('#hoi [data-menu="oi"] .dd')
    assert p.locator('#hoi [data-k="30D"]').is_disabled() and p.locator("#hoi .hnote").inner_text().startswith(
        "History since")
    #: A CAPTURE BETWEEN THE RENDER AND THE PERIOD'S READ (code review of 40fbaabd): the open hour moved
    from openinterests.market import home_oi
    now_doc = json.loads((s.root / home_oi.NOW).read_text())
    (s.root / home_oi.NOW).write_text(json.dumps({**now_doc, "Total": 9_876_000_000, "Crypto": 5_432_000_000,
                                                  "TradFi": 4_437_000_000, "BTC": 2_345_000_000}))
    p.click('#hoi [data-k="7D"]')
    p.wait_for_function("oiHomeChart.period() === '7D'")
    assert p.evaluate("localStorage.getItem('oi.home.oi')") == "7D"
    #: THE CARDS WRITTEN FROM THE SERIES DRAWN: the chart's last values, the new open hour's
    chips = ("Object.fromEntries([...document.querySelectorAll('#hoic .hchip')].map(c => [c.dataset.s,"
             " c.querySelector('b').textContent]))")
    assert p.evaluate("oiHomeChart.last()") == p.evaluate(chips) == {
        "Total": "$9.88B", "Crypto": "$5.43B", "TradFi": "$4.44B", "BTC": "$2.35B"}
    assert p.locator('#hoic [data-s="Crypto"] em').inner_text() == "55.0%"
    p.reload()
    _home(p, base)
    p.wait_for_function("oiHomeChart.period() === '7D'")
    assert p.locator('#hoi [data-menu="oi"] .dd').inner_text().strip() == "7D"


@pytest.mark.parametrize("width", (1280, 400))
def test_the_account_s_part_arrives_blurred_in_its_place_and_nothing_moves(browser, home_site, width):
    """« Nothing jumps »: the watchlist's place held by this browser's count of it, Markets blurred, until the part."""
    s, base, cookies = home_site
    p = _page(browser, base, width, s.now_ms(), cookies["B"])
    _home(p, base)
    assert p.evaluate("localStorage.getItem('oi.home.w')") == "2"
    held = []
    p.route("**/api/home/part", lambda r: held.append(r))
    p.reload()
    p.wait_for_function("document.querySelectorAll('#hwl .hwr.hsk').length === 2")
    tops = "[...document.querySelectorAll('#hmk, #hmk .hcard')].slice(0, 3).map(e => e.getBoundingClientRect().top + scrollY)"
    before = p.evaluate(tops)
    assert p.locator("#hmkc.hwait").count() == 1 and p.locator("#hwl.hwait").count() == 1 and held
    p.unroute("**/api/home/part")
    held[0].continue_()
    p.wait_for_function("!document.querySelector('#hmkc.hwait') && document.querySelectorAll('#hwl .hwr:not(.hsk)').length === 2")
    assert p.evaluate(tops) == before


def test_the_account_s_watchlist_and_markets_are_markets_own(browser, home_site):
    s, base, cookies = home_site
    p = _page(browser, base, 1280, s.now_ms(), cookies["B"])
    _home(p, base)
    assert p.evaluate("[...document.querySelectorAll('#hwl .hwr')].map(r => r.dataset.coin)") == ["ETH", "xyz:NVDA"]
    #: « — » WITHOUT A SPOT MARKET (NVDA), its curve drawn by the browser
    nvda = p.locator('#hwl .hwr[data-coin="xyz:NVDA"] .hwc')
    assert nvda.nth(5).inner_text().strip() == "—"
    p.wait_for_function("document.querySelectorAll('#hwl .hsp polyline').length === 2")
    home = _cards(p)
    assert len(home) == 4 and sum(len(c) for cs in home.values() for c in cs) >= 10, home
    #: EACH CARD'S FIRST THREE ARE MARKETS' FIRST THREE, THEME BY THEME, FOR THE SAME ACCOUNT (its Crypto filter)
    m = _page(browser, base, 1280, s.now_ms(), cookies["B"])
    m.goto(base + "/markets/")
    for view, got in home.items():
        m.click(f'#oithemes [data-view="{view}"]')
        m.wait_for_selector(f'#oithemes [data-view="{view}"].on')
        want = m.evaluate("""() => [...document.querySelectorAll('.board [data-col]')].map(c =>
            [...c.querySelectorAll('.row[data-coin]')].slice(0, 3).map(r => r.dataset.coin))""")
        assert got == want, view
    assert "xyz:NVDA" not in json.dumps(home)                  # Crypto only, as B's Markets


def test_a_visitor_sees_no_watchlist_and_the_product_s_setting(browser, home_site):
    s, base, _cookies = home_site
    p = _page(browser, base, 400, s.now_ms())
    _home(p, base)
    assert p.locator("#hwl").is_hidden() and p.locator("#hwl .hwr").count() == 0
    assert "xyz:NVDA" in json.dumps(_cards(p))                 # every type, the product's setting


def test_a_card_title_opens_markets_on_its_theme_with_the_account_s_types(browser, home_site):
    s, base, cookies = home_site
    with af.account(B):
        before = columns.load(s.root)
    p = _page(browser, base, 400, s.now_ms(), cookies["B"])
    _home(p, base)
    p.locator('#hmkc .hth[data-view="overview"] .hcard[data-col="losers"] .hct').click()
    p.wait_for_selector('#oithemes [data-view="overview"].on')
    p.wait_for_function("document.documentElement.dataset.oiPart !== 'wait'")
    assert p.evaluate("oiColumns.config().scope.types") == ["Crypto"]
    assert p.locator(".rd.ph").get_attribute("data-col") == "1"
    with af.account(B):
        assert columns.load(s.root) == before


def test_markets_period_chosen_on_the_home_is_markets_own_and_the_watchlist_keeps_its_own(browser, home_site):
    s, base, cookies = home_site
    p = _page(browser, base, 1280, s.now_ms(), cookies["B"])
    _home(p, base)
    with p.expect_response("**/api/home/part"):
        p.click('#hmk [data-menu="mtf"] .dd')
        p.click('#hmk [data-menu="mtf"] [data-k="4h"]')
    p.wait_for_function("!document.querySelector('#hmkc.hwait')")
    with p.expect_response("**/api/home/part"):
        p.click('#hwl [data-menu="wtf"] .dd')
        p.click('#hwl [data-menu="wtf"] [data-k="7d"]')
    p.wait_for_function("document.querySelector('#hwl .hwh span:nth-child(2)').textContent === '7d'")
    with af.account(B):
        assert columns.load(s.root)["scope"]["tf"] == "4h" and watchlist.period(s.root) == "7d"
        assert watchlist.load(s.root)["coins"] == ["ETH", "xyz:NVDA"]
    p.reload()
    _home(p, base)
    assert p.locator('#hmk [data-menu="mtf"] .dd').inner_text().strip() == "4h"
    assert p.locator('#hwl [data-menu="wtf"] .dd').inner_text().strip() == "7d"


#: THE SCREENS OF THE SELF-REVIEW (skill `revue-produit-ux`, §0 bis): written only when asked (`OI_HOME_SHOTS`, a folder)
@pytest.mark.skipif(not os.environ.get("OI_HOME_SHOTS"), reason="captures on demand")
def test_home_captures(browser, home_site):
    s, base, cookies = home_site
    out = Path(os.environ["OI_HOME_SHOTS"])
    out.mkdir(parents=True, exist_ok=True)
    for width, height in ((1440, 900), (1280, 800), (400, 860)):
        for who in ("B", None):
            p = _page(browser, base, width, s.now_ms(), cookies[who], height)
            _home(p, base)
            p.wait_for_timeout(400)
            tag = "" if who else "-visitor"
            p.screenshot(path=str(out / f"home{tag}-{width}-first-screen.png"))
            if who:
                p.screenshot(path=str(out / f"home-{width}.png"), full_page=True)
                p.click('#hoi [data-menu="oi"] .dd')
                p.locator("#hoi").screenshot(path=str(out / f"home-period-menu-{width}.png"))
                p.keyboard.press("Escape")
                p.click("#hoi .hinfo")
                p.locator("#hoi").screenshot(path=str(out / f"home-oi-info-{width}.png"))
                p.keyboard.press("Escape")
                p.evaluate("oiHomeChart.hover(120)")
                p.locator("#hoi").screenshot(path=str(out / f"home-oi-hover-{width}.png"))
                #: THE PERIOD MENUS OPEN, IN THE SCREEN THEY OPEN IN (a menu overflows its section)
                for menu, sec in (("wtf", "hwl"), ("mtf", "hmk")):
                    p.evaluate(f"document.getElementById('{sec}').scrollIntoView()")
                    p.click(f'#{sec} [data-menu="{menu}"] .dd')
                    p.screenshot(path=str(out / f"home-{menu}-menu-{width}.png"))
                    p.keyboard.press("Escape")
            p.close()
    #: NO WATCHLIST AND A CAPTURE LATE: the account with an empty list, two hours after the capture
    with af.account(B):
        v = watchlist.load(s.root)["v"]
        v = watchlist.star(s.root, "ETH", False, base=v, at_ms=s.now_ms() + 5)["v"]
        watchlist.star(s.root, "xyz:NVDA", False, base=v, at_ms=s.now_ms() + 6)
    for width, height in ((1440, 900), (400, 860)):
        p = _page(browser, base, width, s.now_ms(), cookies["B"], height)
        _home(p, base)
        p.wait_for_timeout(400)
        p.screenshot(path=str(out / f"home-empty-{width}-first-screen.png"))
        p.close()
