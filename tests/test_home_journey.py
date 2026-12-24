"""THE HOME IN A REAL BROWSER (framing `openinterests-reviews/107-app-pages`, mock-ups validated by Vincent on
2026-12-22), through the dashboard, the common pages and the desk's real routes, two accounts and a visitor:

- Trending (framing `109-spotting`, `mock4/final`): the cards at both widths, the detail under the pointer or a finger held,
  the minute's new version, an opening kept for the account;
- an account's watchlist in its order at Markets' own period (`scope.tf`), a star taking a market out; none for a visitor."""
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
    home_scene.write_trending(s.root, home_scene.record(
        now - 8 * 60_000, Crypto=("SOL", "ETH", "BTC", "AERO", "TINY", "ZEC"), TradFi=("xyz:NVDA", "xyz:SP500")))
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
    """The page opened, its account's part in place; a visitor's, answered."""
    with p.expect_response("**/api/home/part") as part:
        p.goto(base + "/home/")
    if part.value.ok:
        p.wait_for_selector("#hwl:not(.hwait) .hwr:not(.hsk)")


def _watched(p) -> list:
    return p.evaluate("[...document.querySelectorAll('#hwl .hwr:not(.hsk)')].map(r => r.dataset.coin)")


def _cards(p, half="Crypto") -> list:
    return p.evaluate("h => [...document.querySelectorAll(`#htr [data-c=${h}] .tcd`)].filter(a => a.offsetWidth).map(a => a.dataset.coin)", half)


# -- trending ----------------------------------------------------------------------------------------------------------

def test_trending_on_a_computer_five_cards_a_list_then_show_more_and_the_detail_beside(browser, home_site):
    s, base, _cookies = home_site
    p = _page(browser, base, 1280, s.now_ms())
    asked = []
    p.on("request", lambda r: asked.append(r.url) if "hyperliquid.xyz/info" in r.url else None)
    _home(p, base)
    assert _cards(p) == ["SOL", "ETH", "BTC", "AERO", "TINY"] and _cards(p, "TradFi") == ["xyz:NVDA", "xyz:SP500"]
    #: EACH ITS CURVE from what the app kept, a market under $5M a day too; nothing asked of Hyperliquid
    assert p.locator('.tcd[data-coin="TINY"] .tcv path').count() >= 1 and not asked
    assert p.locator("#htr [data-more]:visible").count() == 1
    p.get_by_role("button", name="Show more").click()
    assert _cards(p)[5:] == ["ZEC"] and p.get_by_role("button", name="Show less").count() == 1
    sol, eth = (p.locator(f'.tcd[data-coin="{c}"]') for c in ("SOL", "ETH"))
    sol.hover()
    tip, over = p.locator(".tday").bounding_box(), eth.bounding_box()
    assert (tip["x"], tip["width"]) == (over["x"], over["width"])                  # over its neighbour, never on itself
    said = p.locator(".tday").inner_text().split("\n")
    assert "Price" not in said and "Broke Prev week High" in said and "Hour" in said and re.fullmatch(r"\d\d:\d\d to \d\d:\d\d", said[-1])
    p.mouse.move(2, 2)
    assert p.locator(".tday").count() == 0
    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_trending_on_a_phone_a_row_swiped_a_finger_held_says_more_and_a_tap_opens_and_is_kept(browser, home_site):
    from openinterests.app import usage
    s, base, cookies = home_site
    p = _page(browser, base, 400, s.now_ms(), cookies["B"])
    p.clock.resume()
    _home(p, base)
    boxes = [p.locator(f'.tcd[data-coin="{c}"]').bounding_box() for c in ("SOL", "ETH")]
    assert boxes[0]["y"] == boxes[1]["y"] and boxes[0]["width"] == 250 and boxes[1]["x"] < 400 < boxes[1]["x"] + 250
    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
    row = p.locator('#htr [data-c="Crypto"] .tcs')
    row.evaluate("e => { e.scrollLeft = 258; }")
    #: THE MINUTE'S NEW VERSION leaves the row where it was swiped to
    p.evaluate(AGAIN)
    p.wait_for_timeout(100)
    assert row.evaluate("e => e.scrollLeft") > 200
    #: HELD: the sheet, the page still; its button opens the market
    eth = p.locator('.tcd[data-coin="ETH"]')
    eth.hover()
    p.mouse.down()
    p.wait_for_selector(".cpop.sheet .tgo")
    p.mouse.up()
    assert "/home/" in p.url and "RSI" in p.locator(".cpop.sheet").inner_text()
    p.locator(".cpop.sheet .tgo").click()
    p.wait_for_url("**/asset/eth/")
    _home(p, base)
    p.locator('.tcd[data-coin="SOL"]').click()
    p.wait_for_url("**/asset/sol/")
    for _ in range(50):
        with af.account(B):
            path = af.mine(s.root) / usage.OPENS
            kept = [json.loads(x)["coin"] for x in path.read_text().splitlines()] if path.exists() else []
        if len(kept) == 2:
            break
        p.wait_for_timeout(100)
    assert kept == ["ETH", "SOL"]


def test_an_unchanged_minute_touches_no_card_and_asks_nothing(browser, home_site):
    """The page's own minute read (`ui.LIVE_JS`), an account's watchlist and its curves in place."""
    s, base, cookies = home_site
    p = _page(browser, base, 1280, s.now_ms(), cookies["B"])
    p.clock.install(time=s.now_ms() / 1000)
    _home(p, base)
    p.wait_for_function("document.querySelectorAll('#hwl .hsp polyline').length === 2")
    asked = []
    p.on("request", lambda r: asked.append(r.url) if re.search(r"/api/home/|hyperliquid", r.url) else None)
    p.evaluate("document.querySelectorAll('.tcd').forEach(a => { a.kept = 1; })")
    kept = "[...document.querySelectorAll('.tcd')].filter(a => a.kept).length"
    for _ in range(2):
        with p.expect_response("**/home/"):
            p.clock.run_for(61_000)
        p.wait_for_timeout(200)
        assert p.evaluate(kept) == 8 and asked == []
    #: ANOTHER VERSION IS DRAWN, and the one after it is compared to it
    p.route("**/home/", lambda r: r.fulfill(body=re.sub(r'data-served="\w+"', 'data-served="new"', r.fetch().text()),
                                            content_type="text/html"))
    with p.expect_response("**/api/home/part"):
        p.clock.run_for(61_000)
    assert p.evaluate(kept) == 0 and len(_cards(p)) == 5


def test_a_finger_held_on_a_tablet_opens_the_detail_and_a_touch_elsewhere_closes_it(browser, home_site):
    s, base, _cookies = home_site
    p = _page(browser, base, 1000, s.now_ms())
    p.clock.resume()
    _home(p, base)
    touch = """([sel, kind]) => { const e = document.querySelector(sel), b = e.getBoundingClientRect(); e.dispatchEvent(
        new PointerEvent(kind, {bubbles: true, pointerType: 'touch', button: 0, clientX: b.x + 9, clientY: b.y + 9})); }"""
    p.evaluate(touch, ['.tcd[data-coin="ETH"]', "pointerdown"])
    p.wait_for_selector(".tday")
    p.evaluate(touch, ['.tcd[data-coin="ETH"]', "pointerup"])
    assert p.locator(".tday").count() == 1
    p.evaluate(touch, ["#hoi", "pointerdown"])
    assert p.locator(".tday").count() == 0


def test_a_detail_says_no_price_while_the_data_are_delayed(browser, home_site):
    """The account's part says it, the page itself still the last minute's; a detail already open too."""
    s, base, cookies = home_site
    p = _page(browser, base, 1280, s.now_ms(), cookies["B"])
    _home(p, base)
    p.locator('.tcd[data-coin="SOL"]').hover()
    price = lambda c: p.locator(f'.tcd[data-coin="{c}"] .tcx')                                      # noqa: E731
    clear = lambda c: price(c).evaluate("e => getComputedStyle(e).filter") == "none"               # noqa: E731
    assert "$" in price("SOL").inner_text() and clear("SOL") and p.locator(".tday .wt").count() == 0
    _next_part(p, lambda doc: doc["markets"].update(late=True))
    p.evaluate(AGAIN)
    p.wait_for_selector("#hm.late")
    assert p.locator(".tday .wt").count() == 1 and not clear("SOL") and not clear("ETH")
    p.locator('.tcd[data-coin="ETH"]').hover()
    assert p.locator(".tday .wt").count() == 1


def test_under_a_resting_pointer_a_card_never_keeps_an_old_figure(browser, home_site):
    s, base, _cookies = home_site
    p = _page(browser, base, 1280, s.now_ms())
    _home(p, base)
    p.locator('.tcd[data-coin="ETH"]').hover()
    #: SOL LEAVES THE LIST; ETH'S CHANGE IS NEW
    p.evaluate("""() => fetch('/home/').then(r => r.text()).then(t => { const d = new DOMParser().parseFromString(t, 'text/html');
        d.querySelector('.tcd[data-coin="SOL"]').remove(); d.querySelector('.tcd[data-coin="ETH"] .tpc b').textContent = '+55.5%';
        window.oiInPlace(d); })""")
    p.wait_for_function("document.querySelector('.tcd[data-coin=\"ETH\"] .tpc b').textContent === '+55.5%'")
    assert _cards(p)[0] == "SOL" and p.locator('.tcd[data-coin="SOL"] .tpc b .wt').count() == 1
    assert [p.locator(f'.tcd[data-coin="{c}"] .tcx').evaluate("e => getComputedStyle(e).filter") for c in ("SOL", "ETH")] == ["blur(4px)", "none"]
    p.mouse.move(2, 2)
    p.wait_for_function("document.querySelector('#htr .tcd').dataset.coin === 'ETH'")


# -- the watchlist -----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("width", (1280, 400))
def test_the_account_s_part_arrives_blurred_in_its_place_and_nothing_moves(browser, home_site, width):
    """« Nothing jumps »: the watchlist's place held by this browser's count of it until the part."""
    s, base, cookies = home_site
    p = _page(browser, base, width, s.now_ms(), cookies["B"])
    _home(p, base)
    assert p.evaluate("localStorage.getItem('oi.home.w')") == "2"
    held = []
    p.route("**/api/home/part", lambda r: held.append(r))
    p.reload()
    p.wait_for_function("document.querySelectorAll('#hwl .hwr.hsk').length === 2")
    tops = "[...document.querySelectorAll('.tcd, #hwl h2, #hwl .hwr')].map(e => e.getBoundingClientRect().top + scrollY)"
    before = p.evaluate(tops)
    assert p.locator("#hwl.hwait").count() == 1 and held
    p.unroute("**/api/home/part")
    held[0].continue_()
    p.wait_for_function("document.querySelectorAll('#hwl .hwr:not(.hsk)').length === 2")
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
    tops = "[...document.querySelectorAll('#hwl .hwr')].map(e => e.getBoundingClientRect().top + scrollY)"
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


def test_the_account_s_watchlist_in_its_order_with_its_curves(browser, home_site):
    s, base, cookies = home_site
    p = _page(browser, base, 1280, s.now_ms(), cookies["B"])
    _home(p, base)
    assert _watched(p) == ["ETH", "xyz:NVDA"]
    #: NOTHING WITHOUT A SPOT MARKET (NVDA), its curve drawn by the browser
    assert p.locator('#hwl .hwr[data-coin="xyz:NVDA"] .ws').inner_text().strip() == ""
    p.wait_for_function("document.querySelectorAll('#hwl .hsp polyline').length === 2")
    v = _page(browser, base, 1280, s.now_ms())
    _home(v, base)
    assert v.locator("#hwl").is_hidden() and v.locator("main .htf").count() == 0       # a visitor's: none, no period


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
    assert p.locator("#hwl").is_hidden()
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


def test_the_watchlist_s_period_is_markets_own(browser, home_site):
    s, base, cookies = home_site
    p = _page(browser, base, 1280, s.now_ms(), cookies["B"])
    _home(p, base)
    with p.expect_response("**/api/home/part"):
        p.locator('main [data-tf="4h"]:visible').click()
    p.wait_for_selector("#hwl:not(.hwait)")
    with af.account(B):
        assert columns.load(s.root)["scope"]["tf"] == "4h" and columns.load(s.root)["scope"]["types"] == ["Crypto"]
        assert watchlist.load(s.root)["coins"] == ["ETH", "xyz:NVDA"]
    _home(p, base)
    assert p.locator('main [aria-pressed="true"][data-tf]:visible').inner_text() == "4h"


@pytest.mark.parametrize("width, said", ((1280, "N/A"), (400, "Level N/A")))
def test_a_level_not_read_is_named_where_no_head_names_it(browser, width, said):
    """On a phone « N/A » stood beside « APR −2.3% » and read as the APR's; a computer's column has its head."""
    p = opened(browser, home_scene.page("several"), width=width)
    p.evaluate("b => document.querySelector('.page').insertAdjacentHTML('afterbegin', b)",
               home_page.watch_block({}, ["GONE"], "24h"))
    assert p.inner_text('.hwr[data-coin="GONE"] .wlv').strip() == said
    p.close()
