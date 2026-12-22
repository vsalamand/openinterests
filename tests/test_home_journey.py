"""THE HOME IN A REAL BROWSER (framing `openinterests-reviews/107-app-pages`, mock-ups validated by Vincent on
2026-12-22), through the dashboard, the common pages and the desk's real routes, two accounts and a visitor:

- one period for the page, an account's being Markets' own (`scope.tf`);
- an account's watchlist in its order, a star taking a market out; none for a visitor;
- each list's first rows are those Markets draws for the same account (its themes, its scope, its filters); the list
  chosen kept on the device, never a value the page does not know;
- an arrow opens Markets on its list with the account's types, nothing of its setting saved."""
from __future__ import annotations

import functools
import json
import re
import threading
from http.server import ThreadingHTTPServer

import pytest

from openinterests.account import files as af
from openinterests.app import columns, home_page, pages, ui, watchlist, web_decide
from openinterests.market import capture, chart
from tests import home_scene
from tests.price_scene import priced
from tests.test_account_routes import A, B, ORIGIN, TableSignIn, _dashboard_module, _sessions
from tests.test_asset_page import browser, scene  # noqa: F401
from tests.test_markets_themes import BASES, CAP, FACTS, mk
from tests.test_trade_journal_page import opened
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
    #: ONE MORE HOUR'S FIRST CAPTURE between them, 3 % higher: a curve of the last four hours has a point of its own
    capture.append(s.root, {"t_ms": (cap["t_ms"] - 1_800_000) // 3_600_000 * 3_600_000 + 60_000, "ctx": {
        c: [v[0], str(float(v[1]) * 1.03), *v[2:]] for c, v in cap["ctx"].items()}})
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
    for _ in range(9):                                      # one day of captures a call (`kept_series.marks`)
        drawn = pages._curves(s.root, cap, bases)
    files[ui.HOME_FILE] = pages.home(s.root, cap, bases, dict(facts, curves=drawn), now_ms=now)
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
    p.wait_for_selector("#hmkc:not(.hwait)")


def _lists(p) -> dict:
    """{theme: {list: [coin, …]}}, every list of the page: the one open and those behind its title."""
    return p.evaluate("""() => Object.fromEntries([...document.querySelectorAll('#hmkc .hth')].map(t => [t.dataset.view,
        Object.fromEntries([...t.querySelectorAll('[data-l]')].map(l => [l.dataset.l,
            [...(l.content || l).querySelectorAll('.hr')].map(r => r.dataset.coin)]))]))""")


def _open(p, view) -> str:
    return p.locator(f'#hmkc .hth[data-view="{view}"] .hl').get_attribute("data-l")


def _choose(p, view, key):
    p.locator(f'#hmkc .hth[data-view="{view}"] .httl').click()
    p.locator(f'.cpop [data-l="{key}"]').click()


def _watched(p) -> list:
    return p.evaluate("[...document.querySelectorAll('#hwl .hwr:not(.hsk)')].map(r => r.dataset.coin)")


@pytest.mark.parametrize("width", (1280, 400))
def test_one_group_of_periods_shows_and_the_strip_follows_it(browser, home_site, width):
    s, base, _cookies = home_site
    p = _page(browser, base, width, s.now_ms())
    _home(p, base)
    assert re.fullmatch(r"\$\d+\.\d\dB", p.locator("#hoi .tot").inner_text())
    assert p.locator("main .htf:visible").count() == 1
    seven = p.locator('main [data-tf="7d"]:visible')
    with p.expect_response("**/api/home/markets?tf=7d"):
        seven.click()
    p.wait_for_selector("#hmkc:not(.hwait)")
    assert seven.get_attribute("aria-pressed") == "true"
    assert p.locator("#hoi em:visible").get_attribute("data-w") == "7d"
    assert "7d" in p.locator('#hmkc [data-view="levels"] .hl .fh').inner_text()
    #: NOTHING WIDER THAN THE SCREEN
    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")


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
    tops = "[...document.querySelectorAll('#hmk, #hmk .hth')].filter(e => e.offsetHeight).map(e => e.getBoundingClientRect().top + scrollY)"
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
    reads 🧹 and its close after its name (framing 107: at every width), named « Swept Prev day Low »; NVDA unmarked; both rows the same height; nothing moves once the
    watchlist shows; the marked row opens its asset page; nothing else for spotting on the Home."""
    from openinterests.spotting import texts
    s, base, cookies = home_site
    close = _live_event(s, "ETH")
    p = _page(browser, base, width, s.now_ms(), cookies["B"])
    _home(p, base)
    p.wait_for_function("document.querySelectorAll('#hwl .hwr:not(.hsk)').length === 2")
    eth, nvda = p.locator('#hwl .hwr[data-coin="ETH"]'), p.locator('#hwl .hwr[data-coin="xyz:NVDA"]')
    mark = eth.get_by_role("button", name=f"Swept Prev day Low, {texts.close_time(close)}")
    assert mark.is_visible() and mark.text_content() == texts.EMOJI["reclaim"] + texts.close_time(close)
    assert nvda.locator(".hev").count() == 0
    box = lambda loc: loc.bounding_box()                                             # noqa: E731
    assert box(eth)["height"] == box(nvda)["height"]
    #: AFTER THE NAME, ON ITS LINE
    name, m = box(eth.locator(".tk")), box(mark)
    assert m["x"] > name["x"] + name["width"] - 1 and abs(m["y"] + m["height"] / 2 - name["y"] - name["height"] / 2) < 4
    #: ITS WORDS AT A TAP, on the page still
    mark.click()
    assert p.get_by_role("tooltip").inner_text() == "Swept Prev day Low" and "/home/" in p.url
    #: NOTHING MOVES ONCE THE WATCHLIST SHOWS; NOTHING ELSE ON THE HOME FOR SPOTTING
    tops = "[...document.querySelectorAll('#hwl .hwr, #hmk')].map(e => e.getBoundingClientRect().top + scrollY)"
    before = p.evaluate(tops)
    p.wait_for_timeout(300)
    assert p.evaluate(tops) == before
    assert p.locator("main .hev").count() == 1 and p.locator(".spban, .oi-banner, [data-spotting]").count() == 0
    #: THE ROW OPENS THE ASSET PAGE, AS ANY ROW DOES
    assert eth.locator("a").get_attribute("href") == ui.asset_href("ETH")


@pytest.mark.parametrize("width, day", ((1280, "quiet"), (400, "quiet"), (1280, "held")))
def test_no_row_is_marked_while_spotting_is_quiet_or_held(browser, home_site, width, day):
    """SP-REQ-74: the same Home on a quiet day, during a held hour: no row marked, no banner."""
    s, base, cookies = home_site
    _live_event(s, "ETH", day=day)
    p = _page(browser, base, width, s.now_ms(), cookies["B"])
    _home(p, base)
    p.wait_for_function("document.querySelectorAll('#hwl .hwr:not(.hsk)').length === 2")
    assert p.locator("#hwl .hev").count() == 0
    assert "No alerts" not in p.locator("main").inner_text()


def test_the_account_s_watchlist_and_lists_are_markets_own(browser, home_site):
    s, base, cookies = home_site
    p = _page(browser, base, 1280, s.now_ms(), cookies["B"])
    _home(p, base)
    assert _watched(p) == ["ETH", "xyz:NVDA"]
    #: NOTHING WITHOUT A SPOT MARKET (NVDA), its curve drawn by the browser
    assert p.locator('#hwl .hwr[data-coin="xyz:NVDA"] .ws').inner_text().strip() == ""
    p.wait_for_function("document.querySelectorAll('#hwl .hsp polyline').length === 2")
    home = {v: [c for k, c in ls.items() if k != "all"] for v, ls in _lists(p).items()}
    assert list(home) == [v for v, _ in columns.VIEWS] and sum(len(c) for cs in home.values() for c in cs) >= 10, home
    #: EACH LIST IS MARKETS' OWN, THEME BY THEME, FOR THE SAME ACCOUNT (its Crypto filter)
    m = _page(browser, base, 1280, s.now_ms(), cookies["B"])
    m.goto(base + "/markets/")
    for view, got in home.items():
        m.click(f'#oithemes [data-view="{view}"]')
        m.wait_for_selector(f'#oithemes [data-view="{view}"].on')
        want = []
        for at in m.eval_on_selector_all('.mls [data-l]:not([data-l="-1"])', "l=>l.map(b=>b.dataset.l)"):
            if m.get_attribute(f'.mls [data-l="{at}"]', "aria-pressed") != "true":      # a tap on the open one is its menu
                m.click(f'.mls [data-l="{at}"]')
            want.append(m.eval_on_selector_all("#oitable tr[data-coin]", "l=>l.slice(0,7).map(r=>r.dataset.coin)"))
        assert got == want, view
    assert "xyz:NVDA" not in json.dumps(home)                  # Crypto only, as B's Markets


def test_back_from_the_browser_s_cache_the_curves_are_read_with_the_figures(browser, home_site):
    s, base, cookies = home_site
    p = _page(browser, base, 400, s.now_ms(), cookies["B"])
    _home(p, base)
    p.get_by_role("tab", name="Movers").click()
    one = "document.querySelector('#hmkc [data-view=movers] .hl .md polyline')?.getAttribute('points')"
    was = p.evaluate(one)
    assert was
    back = "window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))"
    page = p.request.get(base + "/home/").text()
    new = re.sub(r'(<template id="hcv">)(.*?)(</template>)', lambda m: m[1] + re.sub(r"(?<=&quot;)[0-9A-Za-z]{2,}(?=&quot;[,\]])", "0z0z", m[2]) + m[3], page)
    p.route(base + "/home/", lambda r: r.fulfill(body=new, content_type="text/html"))
    p.evaluate(back)
    p.wait_for_function(f"({one} || '').split(' ').length === 4")
    #: NOT READ: no curve older than its figures
    p.route(base + "/home/", lambda r: r.abort())
    p.evaluate(back)
    p.wait_for_function(f"!document.querySelector('#hmkc.hwait') && !({one})")
    assert p.locator('#hmkc [data-view="movers"] .hl .hr').count() > 0


@pytest.mark.parametrize("width", (1280, 400))
def test_a_watched_row_s_cells_stand_on_its_line(browser, home_site, width):
    """A class of the Home met by another page's style (Markets' `.mk`) put a name under its row."""
    s, base, cookies = home_site
    p = _page(browser, base, width, s.now_ms(), cookies["B"])
    _home(p, base)
    out = p.evaluate("""() => [...document.querySelectorAll('#hwl .hwr')].flatMap(r => { const b = r.getBoundingClientRect();
        return [...r.querySelectorAll('.tk,.wp,.wc,.wd,.wf')].filter(e => { const c = e.getBoundingClientRect();
            return c.top < b.top - 1 || c.bottom > b.bottom + 1; }).map(e => r.dataset.coin + ' ' + e.className); })""")
    assert out == []
    if width == 1280:
        lefts = p.evaluate("[...document.querySelectorAll('#hwl .hwr .logo')].map(e => Math.round(e.getBoundingClientRect().left))")
        assert len(set(lefts)) == 1, lefts


def test_no_curve_is_asked_where_none_is_drawn(browser, home_site):
    s, base, cookies = home_site
    p = _page(browser, base, 400, s.now_ms(), cookies["B"])
    asked = []
    p.on("request", lambda r: asked.append(r.url) if "hyperliquid.xyz/info" in r.url else None)
    _home(p, base)
    p.wait_for_timeout(300)
    assert _watched(p) and not asked


@pytest.mark.parametrize("width", (1280, 400))
def test_a_star_takes_its_market_out_and_the_last_one_takes_the_block(browser, home_site, width):
    s, base, cookies = home_site
    p = _page(browser, base, width, s.now_ms(), cookies["B"])
    _home(p, base)
    if width == 400:
        #: A PHONE'S ROW CARRIES NO STAR (the drawing): the asset page's
        assert p.locator("#hwl .hst:visible").count() == 0
        return
    #: TWO IN A ROW, FASTER THAN THE SERVER ANSWERS: each saved on the version the last returned
    p.locator('#hwl [data-star="ETH"]').click()
    assert _watched(p) == ["xyz:NVDA"] and p.evaluate("document.activeElement.dataset.star") == "xyz:NVDA"
    p.keyboard.press("Enter")
    assert p.locator("#hwl").is_hidden() and p.evaluate("document.querySelector('#hm.w')") is None
    for _ in range(50):
        with af.account(B):
            kept = watchlist.load(s.root)["coins"]
        if not kept:
            break
        p.wait_for_timeout(100)
    assert kept == []


def test_a_star_refused_puts_the_list_back_as_kept_and_says_so(browser, home_site):
    s, base, cookies = home_site
    p = _page(browser, base, 1280, s.now_ms(), cookies["B"])
    _home(p, base)
    p.route("**/api/watchlist", lambda r: r.fulfill(status=503, json={"ok": False, "say": "Not saved"}))
    with p.expect_response("**/api/home/part"):
        p.locator('#hwl [data-star="ETH"]').click()
    p.wait_for_function("document.querySelectorAll('#hwl .hwr').length === 2")
    assert _watched(p) == ["ETH", "xyz:NVDA"] and p.get_by_text("Not saved").count() == 1


def test_a_list_chosen_is_kept_on_the_device_and_no_unknown_value_is_taken(browser, home_site):
    s, base, _cookies = home_site
    p = _page(browser, base, 1280, s.now_ms())
    _home(p, base)
    first = _open(p, "positioning")
    _choose(p, "positioning", "shorts-pay")
    assert _open(p, "positioning") == "shorts-pay" and p.locator(".cpop").count() == 0
    assert p.evaluate("document.activeElement.textContent") == "Shorts pay"
    p.reload()
    p.wait_for_selector("#hmkc:not(.hwait)")
    assert _open(p, "positioning") == "shorts-pay"
    #: ITS ARROW FOLLOWS IT
    assert "col=shorts-pay" in p.locator('#hmkc [data-view="positioning"] .hl .hct').get_attribute("href")
    #: A VALUE THE PAGE DOES NOT HOLD, ANOTHER SESSION'S: the page's own list, no error
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    for kept in ('{"g":"v","l":{"positioning":"\\"><img src=x>","nope":"x","levels":7}}', '{"g":"other","l":{"positioning":"shorts-pay"}}',
                 '{"g":"v","l":null}', "[", "7"):
        p.evaluate("k => { localStorage.setItem('oi.home.l', k); sessionStorage.setItem('oi.home.t', k); }", kept)
        p.reload()
        p.wait_for_selector("#hmkc:not(.hwait)")
        assert _open(p, "positioning") == first, kept
        assert p.locator("#hmkc").get_attribute("data-t") == "levels"
    assert not errors


#: THE MINUTE'S NEW VERSION, as the shell hands it over
AGAIN = "() => fetch('/home/').then(r => r.text()).then(t => window.oiInPlace(new DOMParser().parseFromString(t, 'text/html')))"


def _next_part(p, change):
    """The account's next part, as `change(doc)` makes it."""
    def answer(route):
        doc = route.fetch().json()
        change(doc)
        route.fulfill(json=doc)
    p.route("**/api/home/part", answer)


def _swap(html, one, two):
    """Two rows of a table exchanged."""
    rows = re.findall(r'<div class="hwr".*?</div>', html, re.S)
    a, b = (next(r for r in rows if f'data-coin="{c}"' in r) for c in (one, two))
    return html.replace(a, "@").replace(b, a).replace("@", b)


def test_under_a_resting_pointer_figures_are_new_at_once_and_only_the_order_waits(browser, home_site):
    s, base, cookies = home_site
    _live_event(s, "ETH")
    p = _page(browser, base, 1280, s.now_ms(), cookies["B"])
    _home(p, base)
    _choose(p, "flows", "spot-selling")
    assert p.locator("#hwl .hev").count() == 1
    p.locator("#hwl .hwr").first.hover()

    def change(doc):
        #: ITS EVENT ENDED, ITS PRICE NEW, ITS ROW SECOND
        html = re.sub(r'<button type="button" class="hev".*?</button>', "", doc["watch"]["html"])
        html = re.sub(r'(data-coin="ETH".*?<span class="wp" role="cell">)[^<]*', r"\g<1>$7,777.7", html, flags=re.S)
        doc["watch"]["html"] = _swap(html, "ETH", "xyz:NVDA")
    _next_part(p, change)
    with p.expect_response("**/api/home/part"):
        assert p.evaluate(AGAIN) is True
    p.wait_for_function("document.querySelector('#hwl [data-coin=\"ETH\"] .wp').textContent === '$7,777.7'")
    assert p.locator("#hwl .hev").count() == 0
    assert _watched(p) == ["ETH", "xyz:NVDA"] and p.locator("#hwl .hsp polyline").count() == 2
    p.mouse.move(2, 2)
    p.wait_for_function("document.querySelector('#hwl .hwr').dataset.coin === 'xyz:NVDA'")
    assert _open(p, "flows") == "spot-selling"


def test_under_a_resting_pointer_a_list_never_keeps_an_old_figure(browser, home_site):
    s, base, cookies = home_site
    p = _page(browser, base, 1280, s.now_ms(), cookies["B"])
    _home(p, base)
    rows = p.locator('#hmkc [data-view="movers"] .hl .hr')
    first, second = rows.nth(0).get_attribute("data-coin"), rows.nth(1).get_attribute("data-coin")
    rows.nth(1).hover()

    def change(doc):
        #: THE FIRST LEAVES THE LIST; THE SECOND'S FIGURE IS NEW
        def th(m):
            t = re.sub(rf'<a class="hr"[^>]*data-coin="{first}".*?</a>', "", m.group(0), flags=re.S)
            return re.sub(rf'(data-coin="{second}".*?<span class="fg[^"]*">)[^<]*', r"\g<1>+55.5%", t, flags=re.S)
        doc["markets"]["html"] = re.sub(r'<section class="hth" data-view="movers".*?</section>', th, doc["markets"]["html"], flags=re.S)
    _next_part(p, change)
    old = rows.nth(0).locator(".fg").inner_text()
    p.evaluate(AGAIN)
    p.wait_for_function("[...document.querySelectorAll('#hmkc [data-view=\"movers\"] .hl .fg')].some(e => e.textContent === '+55.5%')")
    #: NOTHING MOVED; the one that left has no figure any more
    assert rows.nth(0).get_attribute("data-coin") == first and rows.nth(1).get_attribute("data-coin") == second
    assert rows.nth(0).locator(".fg .wt").count() == 1 and old not in rows.nth(0).inner_text()
    p.mouse.move(2, 2)
    p.wait_for_function(f"document.querySelector('#hmkc [data-view=\"movers\"] .hl .hr').dataset.coin === '{second}'")


def test_data_delayed_is_said_at_once_under_a_resting_pointer(browser, home_site):
    s, base, cookies = home_site
    p = _page(browser, base, 1280, s.now_ms(), cookies["B"])
    _home(p, base)
    p.locator("#hwl .hwr").first.hover()
    _next_part(p, lambda doc: doc["markets"].update(late=True))
    p.evaluate(AGAIN)
    p.wait_for_selector("#hm.late")
    assert p.get_by_text("Data delayed").locator("visible=true").count() == 1
    #: THE STRIP'S FIGURES TOO
    assert p.evaluate("getComputedStyle(document.querySelector('#hoi .tot')).filter") == "blur(4px)"


@pytest.mark.parametrize("who", ("account", "visitor"))
def test_a_period_chosen_before_the_part_is_held_then_applied(browser, home_site, who):
    s, base, cookies = home_site
    p = _page(browser, base, 1280, s.now_ms(), cookies["B"] if who == "account" else None)
    held, asked = [], []
    p.route("**/api/home/part", lambda r: held.append(r))
    p.on("request", lambda r: asked.append(r.url) if "/api/home/markets" in r.url or "/api/markets/scope" in r.url else None)
    p.goto(base + "/home/")
    p.locator('#hoi [data-tf="4h"]').click()
    p.wait_for_timeout(300)
    #: HIS CHOICE SHOWN, NOTHING ASKED FOR ANYONE YET
    assert p.locator('#hoi [data-tf="4h"]').get_attribute("aria-pressed") == "true" and not asked and len(held) == 1
    p.unroute("**/api/home/part")
    held[0].continue_()
    p.wait_for_selector("#hmkc:not(.hwait)")
    p.wait_for_function("document.querySelector('#hmkc [data-view=\"movers\"] .fh').textContent.includes(' 4h')")
    assert p.locator('#hoi [data-tf="4h"]').get_attribute("aria-pressed") == "true"
    if who == "account":
        assert _watched(p) == ["ETH", "xyz:NVDA"] and "xyz:NVDA" not in json.dumps(_lists(p))
        with af.account(B):
            assert columns.load(s.root)["scope"]["tf"] == "4h" and columns.load(s.root)["scope"]["types"] == ["Crypto"]
    else:
        assert all("/api/home/markets" in u for u in asked) and p.locator("#hwl").is_hidden()


@pytest.mark.parametrize("status", (500, 0))
def test_a_period_chosen_after_the_part_failed_asks_again(browser, home_site, status):
    s, base, cookies = home_site
    p = _page(browser, base, 1280, s.now_ms(), cookies["B"])
    p.route("**/api/home/part", lambda r: r.fulfill(status=status, body="") if status else r.abort())
    p.goto(base + "/home/")
    p.wait_for_selector("#hmkc:not(.hwait)")
    p.unroute("**/api/home/part")
    p.locator('#hoi [data-tf="4h"]').click()
    p.wait_for_function("document.querySelector('#hmkc:not(.hwait) [data-view=\"movers\"] .hl .fh')?.textContent.includes(' 4h')")
    assert _watched(p) == ["ETH", "xyz:NVDA"]


def test_under_a_resting_pointer_a_list_s_head_changes_with_its_figures(browser, home_site):
    """The period changed elsewhere (another page, the phone): never « 24h » over figures of 4 hours."""
    s, base, cookies = home_site
    p = _page(browser, base, 1280, s.now_ms(), cookies["B"])
    _home(p, base)
    p.locator('#hmkc [data-view="movers"] .hl .hr').first.hover()
    with af.account(B):
        columns.save_scope(s.root, {"tf": "4h", "types": ["Crypto"], "where": [columns.FLOOR],
                                    "v": columns.load(s.root).get("scope_v")}, at_ms=s.now_ms() + 5)
    p.evaluate(AGAIN)
    p.wait_for_function("document.querySelector('#hmkc [data-view=\"movers\"] .hl .fh').textContent.includes(' 4h')")
    assert "tf=4h" in p.locator('#hmkc [data-view="movers"] .hl .hct').get_attribute("href")
    #: THE OPEN LIST TAKEN OUT ELSEWHERE: another opens, drawn whole
    _choose(p, "movers", "losers")
    p.locator('#hmkc [data-view="movers"] .hl .hr').first.hover()

    def change(doc):
        doc["markets"]["html"] = re.sub(r'<template data-l="losers">.*?</template>', "", doc["markets"]["html"], flags=re.S)
    _next_part(p, change)
    p.evaluate(AGAIN)
    p.wait_for_function("document.querySelector('#hmkc [data-view=\"movers\"] .hl').dataset.l === 'all'")
    assert p.locator('#hmkc [data-view="movers"] .hl .fg .wt').count() == 0


@pytest.mark.parametrize("width", (1280, 400))
@pytest.mark.parametrize("who", ("account", "visitor"))
def test_an_arrow_opens_the_same_list_the_same_period_and_the_same_rows(browser, home_site, who, width):
    s, base, cookies = home_site
    p = _page(browser, base, width, s.now_ms(), cookies["B"] if who == "account" else None)
    _home(p, base)
    p.locator('main [data-tf="4h"]:visible').click()
    p.wait_for_function("document.querySelector('#hmkc:not(.hwait) [data-view=\"movers\"] .hl .fh')?.textContent.includes(' 4h')")
    seen = 0
    for view, key in (("levels", "all"), ("movers", "all"), ("movers", "losers"), ("trend", "downtrend"),
                      ("positioning", "shorts-pay"), ("flows", "spot-selling")):
        p.goto(base + "/home/")
        p.wait_for_selector("#hmkc:not(.hwait)")
        if who == "visitor":                                    # the visit's own period, chosen again
            p.locator('main [data-tf="4h"]:visible').click()
            p.wait_for_function("document.querySelector('#hmkc:not(.hwait) [data-view=\"movers\"] .hl .fh')?.textContent.includes(' 4h')")
        if width == 400:
            p.locator(f'.htabs [data-t="{view}"]').click()
        if _open(p, view) != key:
            _choose(p, view, key)
        coins = _lists(p)[view][key]
        name = p.locator(f'#hl-{view}').evaluate(f"(t) => t.content.querySelector('[data-l=\"{key}\"] span').textContent")
        p.locator(f'#hmkc [data-view="{view}"] .hl .hct').click()
        p.wait_for_selector(f'#oithemes [data-view="{view}"].on')
        p.wait_for_function("document.documentElement.dataset.oiPart !== 'wait'")
        got = p.evaluate("""() => [document.querySelector('.mls [aria-pressed="true"] span').textContent,
            [...document.querySelectorAll('#oitable tr[data-coin]')].map(r => r.dataset.coin)]""")
        assert got[0] == name and got[1][:len(coins)] == coins, (view, key, got, coins)
        if view != "trend":
            assert p.locator('.mtf [aria-pressed="true"]').first.get_attribute("data-tf") == "4h"
        assert p.evaluate("oiColumns.config().scope.types") == (["Crypto"] if who == "account" else [])
        seen += len(coins)
    assert seen >= 8


@pytest.mark.parametrize("who", ("account", "visitor"))
def test_a_phone_s_movers_and_positioning_carry_the_kept_curve(browser, home_site, who):
    """From the marks this app kept (`columns.curves`), at the page's period; no read of Hyperliquid."""
    s, base, cookies = home_site
    p = _page(browser, base, 400, s.now_ms(), cookies["B"] if who == "account" else None)
    asked = []
    p.on("request", lambda r: asked.append(r.url) if "hyperliquid.xyz/info" in r.url else None)
    _home(p, base)
    drawn = """v => [...document.querySelectorAll('#hmkc [data-view="' + v + '"] .hl .hr')].map(r =>
        [r.dataset.coin, r.querySelector('.md polyline')?.getAttribute('points') || null])"""
    p.get_by_role("tab", name="Movers").click()
    day = dict(p.evaluate(drawn, "movers"))
    assert sum(1 for x in day.values() if x) >= 2, day
    assert p.locator('#hmkc [data-view="movers"] .hl .md svg').first.bounding_box()["width"] == 60
    p.get_by_role("tab", name="Positioning").click()
    assert any(x for _c, x in p.evaluate(drawn, "positioning")), (p.evaluate(drawn, "positioning"), p.evaluate("document.querySelector('#hcv').content.textContent"))
    #: THE PERIOD'S OWN
    p.locator('main [data-tf="4h"]:visible').click()
    p.wait_for_function("document.querySelector('#hmkc:not(.hwait) [data-view=\"movers\"] .hl .fh')?.textContent.includes(' 4h')")
    now = dict(p.evaluate(drawn, "movers"))
    assert any(now.get(c) and x and now[c] != x for c, x in day.items()), (day, now)
    assert not asked


def test_a_phone_shows_one_theme_at_a_time(browser, home_site):
    s, base, _cookies = home_site
    p = _page(browser, base, 400, s.now_ms())
    _home(p, base)
    assert p.locator("#hmkc .hth:visible").count() == 1
    p.get_by_role("tab", name="Flows").click()
    assert p.locator("#hmkc .hth:visible").get_attribute("data-view") == "flows"
    p.reload()
    p.wait_for_selector("#hmkc:not(.hwait)")
    assert p.get_by_role("tab", name="Flows").get_attribute("aria-selected") == "true"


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
    assert "xyz:NVDA" in json.dumps(_lists(p))                 # every type, the product's setting


def test_an_arrow_opens_markets_on_its_list_with_the_account_s_types(browser, home_site):
    s, base, cookies = home_site
    with af.account(B):
        before = columns.load(s.root)
    p = _page(browser, base, 400, s.now_ms(), cookies["B"])
    _home(p, base)
    p.get_by_role("tab", name="Movers").click()
    _choose(p, "movers", "losers")
    p.locator('#hmkc .hth[data-view="movers"] .hl .hct').click()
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


def test_an_account_s_period_is_markets_own_for_the_whole_page(browser, home_site):
    s, base, cookies = home_site
    p = _page(browser, base, 1280, s.now_ms(), cookies["B"])
    _home(p, base)
    with p.expect_response("**/api/home/part"):
        p.locator('main [data-tf="4h"]:visible').click()
    p.wait_for_selector("#hmkc:not(.hwait)")
    with af.account(B):
        assert columns.load(s.root)["scope"]["tf"] == "4h" and columns.load(s.root)["scope"]["types"] == ["Crypto"]
        assert watchlist.load(s.root)["coins"] == ["ETH", "xyz:NVDA"]
    p.reload()
    p.wait_for_selector("#hmkc:not(.hwait)")
    assert p.locator('main [aria-pressed="true"][data-tf]:visible').inner_text() == "4h"
    assert " 4h" in p.locator('#hmkc [data-view="movers"] .hl .fh').inner_text()


@pytest.mark.parametrize("width, said", ((1280, "N/A"), (400, "Level N/A")))
def test_a_level_not_read_is_named_where_no_head_names_it(browser, width, said):
    """On a phone « N/A » stood beside « APR −2.3% » and read as the APR's; a computer's column has its head."""
    p = opened(browser, home_scene.page("several"), width=width)
    p.evaluate("b => document.querySelector('.page').insertAdjacentHTML('afterbegin', b)",
               home_page.watch_block({}, ["GONE"], "24h"))
    assert p.inner_text('.hwr[data-coin="GONE"] .wlv').strip() == said
    p.close()
