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
import re
import threading
from http.server import ThreadingHTTPServer

import pytest

from openinterests.account import files as af
from openinterests.app import columns, pages, ui, watchlist, web_decide
from openinterests.market import capture, chart
from tests import home_scene
from tests.price_scene import priced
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
    cap, before = priced(cap, BASES, {"xyz:SP500": facts["markets"]["xyz:SP500"]})
    #: THE CHANGES' BASES IN THE STORE, AS THE DESK READS THEM (`columns.bases`): Markets' page and the Home's part one
    #: table — a field the scene does not give (`priced`) as it is now
    for w, ago in (("7d", 168), ("24h", 24), ("4h", 4), ("1h", 1)):
        capture.append(s.root, {"t_ms": cap["t_ms"] - ago * 3_600_000, "ctx": {
            c: [now_ if was is None else was for now_, was in zip(v, before[w].get(c) or [None] * 5)]
            for c, v in cap["ctx"].items()}})
    capture.append(s.root, cap)
    bases = columns.bases(s.root, cap)
    assert bases.get("24h") and bases.get("1h")
    (s.root / "markets-facts.json").write_text(json.dumps(facts))
    home_scene.write_history(s.root, 9 * 24, now - 30_000)
    from openinterests.market import home_oi
    monkeypatch.setattr(home_oi, "HISTORY", home_scene.cut(tmp_path / "history.csv"))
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
    p.wait_for_function("() => !document.querySelector('#hmkc.hwait')"
                        " && document.querySelectorAll('#hoic .hchip b').length === 4")


def _cards(p) -> dict:
    """{theme: [[coin, …] per card]} as the Home draws them."""
    return p.evaluate("""() => Object.fromEntries([...document.querySelectorAll('#hmkc .hth')].map(t =>
        [t.dataset.view, [...t.querySelectorAll('.hcard')].map(c => [...c.querySelectorAll('.hcr')].map(r => r.dataset.coin))]))""")


@pytest.mark.parametrize("width", (1280, 400))
def test_the_four_tiles_say_the_open_interest_without_a_chart(browser, home_site, width):
    """Framing 93, lot 3 (Vincent, 2026-12-14: « je suis d'accord pour enlever le chart, mais j'aimerais bien garder
    pour l'instant au moins les vignettes »): the four tiles in dollars, no chart and no period menu."""
    s, base, _cookies = home_site
    p = _page(browser, base, width, s.now_ms())
    _home(p, base)
    cards = p.evaluate("""() => Object.fromEntries([...document.querySelectorAll('#hoic .hchip')].map(c =>
        [c.dataset.s, c.querySelector('b').textContent]))""")
    assert list(cards) == ["Total", "Crypto", "TradFi", "BTC"]
    assert all(re.fullmatch(r"\$\d+\.\d\dB", x) for x in cards.values()), cards
    assert p.locator("#hoichart, #hoi [data-menu='oi']").count() == 0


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


def _live_event(s, coin, *, day=None):
    """Spotting's files as its run writes them (story 7.6): `coin` swept PDL at the desk's last close, B followed;
    `day` « quiet », a read of the day that reached B's day loss limit; « held », its last read 20 minutes old."""
    from openinterests.spotting import counters as ct, detect as dt, limits as lm, live, store
    close = int(s.desk.clock() * 1000) // dt.H * dt.H
    e = {"id": dt.event_id(coin, dt.RECLAIM, ["PDL"], close), "coin": coin, "kind": dt.RECLAIM,
         "levels": [{"name": "PDL", "price": "3300"}], "close_ms": close, "close": "3352.9", "extreme": "3290",
         "move": "up", "mean_rate": None, "bridged_hour_ms": None}
    store.write_events(s.root, [e])
    live.write(s.root, close, {coin: {"id": e["id"], "kind": e["kind"], "close_ms": close}})
    lm.note_followed(s.root, B)
    if day:
        folder = af.account_root(s.root, B)
        now = int(s.desk.clock() * 1000)
        #: B'S PROFILE KEPT (its watchlist), ITS DAY LOSS LIMIT ADDED
        doc = json.loads((folder / "profile.json").read_text())
        (folder / "profile.json").write_text(json.dumps(dict(doc, allocated_usd="10000", spotting={
            "limits": [{"at_ms": now - 30 * dt.H, "day_loss_pct": "2"}]})))
        quiet = day == "quiet"
        ct.write(folder, {"t_ms": now - (1 if quiet else 20) * 60_000, "ok": True, "day": lm.day_of(now),
                          "trades": 1, "day_pnl_usd": "-300" if quiet else "0", "day_loss_pct": "3.00" if quiet else "0",
                          "reached": ct.DAY_LOSS if quiet else None, "limits_effective": {"day_loss_pct": "2"}})
        assert ct.state(folder, now) == day
    return close


@pytest.mark.parametrize("width", (1280, 400))
def test_a_watched_market_with_a_live_event_carries_its_emoji_and_close_and_no_row_grows(browser, home_site, width):
    """Spotting, story 7.6 (`home-event-1280`, `-400`, validated by Vincent on 2026-12-16): ETH swept at the last close
    reads 🧹 and its close, named « Swept PDL » for screen readers; at 1 280 after the name, at 400 the emoji on the
    logo's corner and the close under the 24h change; NVDA unmarked; both rows the same height; nothing moves once the
    watchlist shows; the marked row opens its asset page; nothing else for spotting on the Home."""
    from openinterests.spotting import texts
    s, base, cookies = home_site
    close = _live_event(s, "ETH")
    p = _page(browser, base, width, s.now_ms(), cookies["B"])
    _home(p, base)
    p.wait_for_function("document.querySelectorAll('#hwl .hwr:not(.hsk)').length === 2")
    eth, nvda = p.locator('#hwl .hwr[data-coin="ETH"]'), p.locator('#hwl .hwr[data-coin="xyz:NVDA"]')
    mark = eth.get_by_role("img", name="Swept PDL")
    assert mark.count() == 1 and mark.inner_text() == texts.EMOJI["reclaim"] and mark.is_visible()
    assert nvda.locator(".hemo, .hevt, .hevt2").count() == 0
    time_ = eth.locator(".hevt" if width == 1280 else ".hevt2")
    assert time_.is_visible() and time_.inner_text() == texts.close_time(close)
    assert eth.locator(".hevt2" if width == 1280 else ".hevt").is_visible() is False
    box = lambda loc: loc.bounding_box()                                             # noqa: E731
    assert box(eth)["height"] == box(nvda)["height"]
    if width == 1280:
        #: AFTER THE NAME, ON ITS LINE
        name = box(eth.locator(".name .tk"))
        assert box(mark)["x"] > name["x"] + name["width"] - 1 and abs(box(mark)["y"] - name["y"]) < 4
    else:
        #: ON THE LOGO'S LOWER RIGHT CORNER; THE CLOSE UNDER THE 24H CHANGE
        logo, change = box(eth.locator(".logo")), box(eth.locator(".hwm"))
        m = box(mark)
        assert logo["x"] < m["x"] + m["width"] / 2 < logo["x"] + logo["width"] + 4
        assert logo["y"] + logo["height"] / 2 < m["y"] + m["height"] / 2
        assert box(time_)["y"] > change["y"] and box(time_)["x"] + box(time_)["width"] <= change["x"] + change["width"] + 1
    #: NOTHING MOVES ONCE THE WATCHLIST SHOWS; NOTHING ELSE ON THE HOME FOR SPOTTING
    tops = "[...document.querySelectorAll('#hwl .hwr, #hmk')].map(e => e.getBoundingClientRect().top + scrollY)"
    before = p.evaluate(tops)
    p.wait_for_timeout(300)
    assert p.evaluate(tops) == before
    assert p.locator("main .hemo").count() == 1 and p.locator(".spban, .oi-banner, [data-spotting]").count() == 0
    #: THE ROW OPENS THE ASSET PAGE, AS ANY ROW DOES
    assert eth.get_attribute("href") == ui.asset_href("ETH")


@pytest.mark.parametrize("width, day", ((1280, "quiet"), (400, "quiet"), (1280, "held")))
def test_no_row_is_marked_while_spotting_is_quiet_or_held(browser, home_site, width, day):
    """SP-REQ-74: the same Home on a quiet day, during a held hour: no row marked, no banner."""
    s, base, cookies = home_site
    _live_event(s, "ETH", day=day)
    p = _page(browser, base, width, s.now_ms(), cookies["B"])
    _home(p, base)
    p.wait_for_function("document.querySelectorAll('#hwl .hwr:not(.hsk)').length === 2")
    assert p.locator("#hwl .hemo, #hwl .hevt, #hwl .hevt2").count() == 0
    assert "No alerts" not in p.locator("main").inner_text()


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
    assert list(home) == [v for v, _ in columns.VIEWS] and sum(len(c) for cs in home.values() for c in cs) >= 10, home
    #: EACH CARD'S FIRST THREE ARE MARKETS' FIRST THREE, THEME BY THEME, FOR THE SAME ACCOUNT (its Crypto filter)
    m = _page(browser, base, 1280, s.now_ms(), cookies["B"])
    m.goto(base + "/markets/")
    for view, got in home.items():
        m.click(f'#oithemes [data-view="{view}"]')
        m.wait_for_selector(f'#oithemes [data-view="{view}"].on')
        want = []
        for at in m.eval_on_selector_all('.mls [data-l]:not([data-l="-1"])', "l=>l.map(b=>b.dataset.l)"):
            if m.get_attribute(f'.mls [data-l="{at}"]', "aria-pressed") != "true":      # a tap on the open one is its menu
                m.click(f'.mls [data-l="{at}"]')
            want.append(m.eval_on_selector_all("#oitable tr[data-coin]", "l=>l.slice(0,3).map(r=>r.dataset.coin)"))
        assert got == want, view
    assert "xyz:NVDA" not in json.dumps(home)                  # Crypto only, as B's Markets


@pytest.mark.parametrize("width", (1280, 400))
def test_the_market_banner_is_drawn_twice_and_scrolls_by_itself(browser, home_site, width):
    """Framing 93, lot 4 (Vincent, 2026-12-14: « il faut qu'il soit défilant »): the minute's markets in one line, drawn
    twice so it loops, the copy hidden from assistive technology; a computer says the price, a phone the change only."""
    s, base, _cookies = home_site
    p = _page(browser, base, width, s.now_ms())
    _home(p, base)
    p.wait_for_function("document.querySelectorAll('#oitape .set').length >= 2")
    sets = p.locator("#oitape .set")
    assert sets.nth(1).get_attribute("aria-hidden") == "true"
    #: THE COPIES OUT OF THE KEYBOARD'S WAY (review of 2c3a3314), the line's own links reachable
    assert p.locator('#oitape .set[aria-hidden="true"] a:not([tabindex="-1"])').count() == 0
    assert p.locator('#oitape .set:first-child a[tabindex="-1"]').count() == 0
    names = p.evaluate("[...document.querySelectorAll('#oitape .set:first-child a.it b')].map(b => b.textContent)")
    assert names[:2] == ["SP500", "BTC"] and len(names) == len(set(names)), names         # the references first
    assert p.locator("#oitape .set:first-child .tpx").first.is_visible() == (width == 1280)
    start = p.evaluate("document.querySelector('#oitape .tl').scrollLeft")
    p.wait_for_function(f"document.querySelector('#oitape .tl').scrollLeft > {start} + 8")
    #: ONE LINE FROM PAGE TO PAGE (Vincent, 2026-12-14: « c'est possible de la voir en continu d'une page à l'autre,
    #: puisque là, elle se reset à chaque fois que je change de page »): the next page goes on from where this one left
    p.wait_for_function("document.querySelector('#oitape .tl').scrollLeft > 40")
    left = p.evaluate("document.querySelector('#oitape .tl').scrollLeft")
    p.reload()
    p.wait_for_function("document.querySelectorAll('#oitape .set').length >= 2")
    assert p.evaluate("document.querySelector('#oitape .tl').scrollLeft") >= left - 2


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
    p.locator('#hmkc .hth[data-view="movers"] .hcard[data-col="losers"] .hct').click()
    p.wait_for_selector('#oithemes [data-view="movers"].on')
    p.wait_for_function("document.documentElement.dataset.oiPart !== 'wait'")
    assert p.evaluate("oiColumns.config().scope.types") == ["Crypto"]
    assert p.get_attribute('.mls [aria-pressed="true"]', "data-l") == "1"
    with af.account(B):
        assert columns.load(s.root) == before
    #: USAGE COUNTED (framing 93, lot 5): the theme opened from the Home's card, then one opened on Markets' tabs — B's
    from openinterests.app import usage
    p.click('#oithemes [data-view="trend"]')
    want = {"theme|movers|home": 1, "theme|trend|markets": 1}
    for _ in range(50):
        with af.account(B):
            got = {k: n for d in usage.load(s.root).values() for k, n in d.items()}
        if got == want:
            break
        p.wait_for_timeout(100)
    assert got == want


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
