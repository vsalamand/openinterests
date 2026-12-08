"""THE ENTRY CHOSEN AT THE TRADE, IN THE BROWSER (Builder cadrage 42; Vincent, 2026-11-01: « on doit comprendre en 2 s :
Market buy ou Limit buy ; si Limit buy, je peux choisir une option d'entry »): the real page of the four journeys' scene
and its real desk — Market buy · Limit buy on top of the Trade block, the limits' menu with each RR and price, a limit
that cannot live greyed with its reason, the figures following the entry chosen, then Approve and Confirm « Place order »;
« #limit » (Telegram's Define Entry) opens it on Limit buy, its menu open. `SHOTS=<dir>` writes the 400 and 1 280 px
captures. A TEST SCENE: Testnet doubles, no network, no key."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from openinterests.ideas import recommendations as recs
from tests.journey_scene import JourneyScene, serve
from tests.test_entry_choice_desk import OPTIONS
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture
from tests.ports import free_port

pytestmark = pytest.mark.render


def _free() -> int:
    return free_port()


@pytest.fixture
def site(tmp_path, sdk_types):
    js = JourneyScene(tmp_path)
    path = recs.path_of(js.sc.root, js.ids["immediate"])
    r = json.loads(path.read_text())
    r["entry_options"] = {"at_ms": js.sc.t * 1000, "options": OPTIONS}
    path.write_text(json.dumps(r))
    js.render()
    port, api = _free(), _free()
    server = serve(js, port, api)
    page = next(p for p in js.site.rglob("index.html") if f'data-plan="{js.ids["immediate"]}"' in p.read_text())
    yield js, f"http://127.0.0.1:{port}/{page.relative_to(js.site).parent.as_posix()}/"
    server.shutdown()


def _open(pw, url, width):
    b = pw.chromium.launch(**({"executable_path": os.environ["OI_CHROMIUM"]} if os.environ.get("OI_CHROMIUM") else {}))
    p = b.new_page(viewport={"width": width, "height": 900})
    #: THE CHART'S CANDLES ARE HYPERLIQUID'S: none here, the page draws without them
    p.route("**/hyperliquid**", lambda r: r.fulfill(status=200, content_type="application/json", body="[]"))
    p.goto(url)
    p.wait_for_selector('#oidecide button[data-g="approve"]')
    return b, p


def _shot(p, name, width, full=True):
    if os.environ.get("SHOTS"):
        Path(os.environ["SHOTS"]).mkdir(parents=True, exist_ok=True)
        p.screenshot(path=str(Path(os.environ["SHOTS"]) / f"{name}-{width}.png"), full_page=full)


def _row(p, name):
    return p.locator(".tb .hr", has=p.locator(f"span:text-is('{name}')")).locator("b").first.inner_text().strip()


@pytest.mark.parametrize("width", [400, 1280])
def test_market_buy_or_limit_buy_then_a_limit_from_its_menu(site, width):
    playwright = pytest.importorskip("playwright.sync_api")
    js, url = site
    with playwright.sync_playwright() as pw:
        b, p = _open(pw, url, width)
        try:
            side = p.locator("[data-entry-side] button")
            assert side.all_inner_texts() == ["Market buy", "Limit buy"]
            assert side.nth(0).get_attribute("aria-pressed") == "true"
            assert _row(p, "Entry") == "≤ $3.4569" and _row(p, "RR") == "0.6"
            assert p.locator("[data-entry-menu]").is_hidden()
            _shot(p, "b3-market-buy", width)
            side.nth(1).click()
            menu = p.locator("[data-entry-menu]")
            assert menu.is_visible()
            got = {o.get_attribute("data-n"): o for o in menu.locator(".o").all()}
            assert got["Fib 50 %"].inner_text().split("\n") == ["Fib 50 %", "RR 2.7", "$3.3000"]
            assert "off" in got["Fib 61.8 %"].get_attribute("class") and "under the stop" in got["Fib 61.8 %"].inner_text()
            _shot(p, "b3-limit-menu", width)
            got["Fib 50 %"].click()
            p.wait_for_function("document.querySelector('[data-entry-pick]') && !document.querySelector('[data-entry-pick]').hidden")
            assert p.locator("[data-entry-pick]").inner_text().replace("⌄", "").strip() == "Fib 50 % · $3.3000"
            assert side.nth(1).get_attribute("aria-pressed") == "true" and menu.is_hidden()
            p.wait_for_function("document.querySelector('[data-lev]').textContent.indexOf('10') === 0")
            assert (_row(p, "RR"), _row(p, "Leverage"), _row(p, "Target")) == ("2.7", "10× isolated", "$3.6200")
            assert _row(p, "Size").startswith("833 COIND")
            _shot(p, "b3-limit-fib50", width)
            p.click('#oidecide button[data-g="approve"]')
            p.wait_for_selector('#oidecide button[data-g="confirm"]')
            assert p.locator('#oidecide button[data-g="confirm"]').inner_text() == "Place order"
            assert p.locator("[data-entry-side]").is_hidden()
            assert _row(p, "Entry") == "Limit · $3.3000 · Fib 50 %"
            _shot(p, "b3-limit-approved", width)
        finally:
            b.close()


@pytest.mark.journey
def test_define_entry_opens_the_page_on_limit_buy_its_menu_open(site):
    playwright = pytest.importorskip("playwright.sync_api")
    js, url = site
    with playwright.sync_playwright() as pw:
        b, p = _open(pw, url + "#limit", 400)
        try:
            p.wait_for_selector("[data-entry-menu] .o")
            assert p.locator("[data-entry-side] button").nth(1).get_attribute("aria-pressed") == "true"
            assert p.locator("[data-entry-menu]").is_visible()
            #: nothing is chosen by opening it: Market stays the entry until a limit is picked
            assert not [e for e in recs.events_of(js.sc.root, js.ids["immediate"]) if e["kind"] == recs.ENTRY_CHOICE]
            _shot(p, "b3-define-entry", 400)
        finally:
            b.close()


@pytest.mark.parametrize("width", [400, 1280])
@pytest.mark.journey
def test_cancelled_if_under_the_plan_for_a_limit_and_never_at_market(site, width):
    """A version in the new form (R1): the limit's ends in one line under the plan, before Approve; Market has none."""
    playwright = pytest.importorskip("playwright.sync_api")
    js, url = site
    path = recs.path_of(js.sc.root, js.ids["immediate"])
    r = json.loads(path.read_text())
    r["ends"] = {"contract": True, "fails": [{"what": "Confirmation", "unit": "1h", "level": "3.3",
                                              "words": "1H close < 3.3"}]}
    path.write_text(json.dumps(r))
    with playwright.sync_playwright() as pw:
        b, p = _open(pw, url, width)
        try:
            assert p.locator(".tb .hr.ends").is_hidden()
            p.locator("[data-entry-side] button").nth(1).click()
            p.locator('[data-entry-menu] .o[data-n="Fib 50 %"]').click()
            p.wait_for_selector(".tb .hr.ends", state="visible")
            assert p.locator(".tb .hr.ends").inner_text().replace("\n", " ") == \
                "Cancelled if 1H close < 3.3000 · Target or stop first"
            _shot(p, "b4-cancelled-if", width)
        finally:
            b.close()


@pytest.mark.journey
def test_market_buy_after_a_limit_goes_back_to_the_entry_at_once(site):
    playwright = pytest.importorskip("playwright.sync_api")
    js, url = site
    js.desk.press(js.ids["immediate"], "entry_choose", value="Fib 50 %")
    with playwright.sync_playwright() as pw:
        b, p = _open(pw, url, 1280)
        try:
            p.wait_for_function("!document.querySelector('[data-entry-pick]').hidden")
            p.locator("[data-entry-side] button").nth(0).click()
            p.wait_for_function("document.querySelector('[data-entry-pick]').hidden")
            assert [e["name"] for e in recs.events_of(js.sc.root, js.ids["immediate"])
                    if e["kind"] == recs.ENTRY_CHOICE] == ["Fib 50 %", "Market"]
        finally:
            b.close()



@pytest.mark.parametrize("width", [400, 1280])
def test_the_chart_names_the_limit_chosen_at_once_and_draws_the_ema_it_sits_on(site, width):
    """Lot B3's review: the Entry line was named « Limit · Fib 50 % » at the next render only, and the EMA chosen was not
    drawn (maquette j6). Now at the choice itself; back at Market, the line's own name and no curve."""
    playwright = pytest.importorskip("playwright.sync_api")
    js, url = site
    held = "() => [...document.querySelectorAll('.oiheld')].filter(t => !t.hidden).map(t => t.textContent)"
    with playwright.sync_playwright() as pw:
        b, p = _open(pw, url, width)
        try:
            p.wait_for_function("window.oiCharts && window.oiCharts.length && document.querySelector('.oiheld')")
            times = sorted(int(t) for t in p.evaluate("() => Object.keys(window.oiCharts[0].oiBarTimes)"))
            path = recs.path_of(js.sc.root, js.ids["immediate"])
            r = json.loads(path.read_text())
            curve = [[t, 3.25 + i * 0.001] for i, t in enumerate(times[-30:])]
            r["entry_options"]["options"].append({"name": "EMA 50", "price": "3.28", "words": "EMA 50 · Daily",
                                                  "curve": curve})
            path.write_text(json.dumps(r))
            js.render()
            p.goto(url)
            p.wait_for_selector('#oidecide button[data-g="approve"]')
            p.wait_for_function("window.oiCharts && window.oiCharts.length && document.querySelector('.oiheld')")
            p.wait_for_function("(" + held + ")().join() === 'Max buy'")
            p.locator("[data-entry-side] button").nth(1).click()
            p.locator('[data-entry-menu] .o[data-n="Fib 50 %"]').click()
            p.wait_for_function("(" + held + ")().join() === 'Limit · Fib 50 %'")
            assert p.evaluate("() => window.oiCharts.some(c => c.oiEma)") is False
            p.locator("[data-entry-pick]").click()
            p.locator('[data-entry-menu] .o[data-n="EMA 50"]').click()
            p.wait_for_function("(" + held + ")().join() === 'Limit · EMA 50'")
            drawn = p.evaluate("() => window.oiCharts.filter(c => c.oiEma).map(c => c.oiEma.data().length)")
            assert drawn == [30]
            _shot(p, "b6-limit-ema-curve", width)
            p.locator("[data-entry-side] button").nth(0).click()
            p.wait_for_function("(" + held + ")().join() === 'Max buy'")
            assert p.evaluate("() => window.oiCharts.some(c => c.oiEma)") is False
        finally:
            b.close()


def test_no_two_names_on_the_chart_laid_over_each_other(site):
    """A level's name (`oiNamed`) and an order's (`oiHeldNames`) at one height: spaced together, never over each other
    (maquettes: « Limit · Fib 50 % » over « Weekly · Previous low »)."""
    playwright = pytest.importorskip("playwright.sync_api")
    js, url = site
    with playwright.sync_playwright() as pw:
        b, p = _open(pw, url, 1280)
        try:
            p.wait_for_function("document.querySelector('.oiheld') && !document.querySelector('.oiheld').hidden")
            #: TWO LEVELS NAMED AT THE ORDER'S OWN PRICE (`oiNamed`), laid out by the chart's one layout (`oiLayout`)
            tops = p.evaluate("""() => { const c = window.oiCharts.find(x => (x.oiItems || []).some(i => i.kind === 'held' && !i.el.hidden));
              const held = c.oiItems.find(i => i.kind === 'held' && !i.el.hidden);
              oiNamed(c.oiEl, c, c.oiSeries, {named: ['Weekly · Previous low', 'Swing low · 28 Sep']
                .map(t => ({kind: 'level', title: t, price: held.price, tf_s: 1e9}))}, 1);
              c.oiLayout();
              return [...c.oiEl.querySelectorAll('.oiheld,.oinamed')].filter(x => !x.hidden).map(x => {
                const r = x.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }); }""")
            #: NEVER OVER EACH OTHER, wherever each column puts them (C14, framing 88: an order's name at the right edge,
            #: a level's at the left): no two boxes intersect
            over = [(a, b) for i, a in enumerate(tops) for b in tops[i + 1:]
                    if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]]
            assert len(tops) == 3 and not over, (tops, over)
        finally:
            b.close()


def test_the_decision_stays_in_view_when_the_page_scrolls(site):
    """Maquette j3s (Vincent, 2026-11-01: « le menu doit être sticky quand je scroll »): on a desktop the Trade column held
    beside the chart; on a phone, the panel's button out of view, a bar at the bottom repeats Market buy · Limit buy, the
    entry and that button — each press the page's own."""
    playwright = pytest.importorskip("playwright.sync_api")
    js, url = site
    with playwright.sync_playwright() as pw:
        b, p = _open(pw, url, 1280)
        try:
            assert p.evaluate("() => getComputedStyle(document.querySelector('.dside')).position") == "sticky"
            p.set_viewport_size({"width": 1280, "height": 640})
            p.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            #: THE PANEL'S BUTTON STILL IN VIEW at the bottom of the page
            box = p.locator('#oidecide button[data-g="approve"]').bounding_box()
            assert box["y"] >= 0 and box["y"] + box["height"] <= 640, box
            #: a page whose left column is long (many conditions): the Trade column held under the bar, never scrolled away
            p.evaluate("document.querySelector('.dchart').insertAdjacentHTML('beforeend', '<div style=\"height:1600px\"></div>')")
            p.evaluate("window.scrollTo(0, 1200)")
            assert 0 <= p.evaluate("() => document.querySelector('.dside').getBoundingClientRect().top") <= 80
            _shot(p, "b6-sticky", 1280, full=False)
            assert p.evaluate("() => { const d = document.querySelector('[data-dock]');"
                              " return !d || getComputedStyle(d).display === 'none'; }")
        finally:
            b.close()
        b, p = _open(pw, url, 400)
        try:
            #: a phone's height with the panel's button in view at the top (its bottom at 628 px on this scene), so it can
            #: scroll out of view on the scene's short page. At 560 px the button began out of view and the dock rightly
            #: showed: the test passed only when it read the dock before the panel's observer fired (full proof of
            #: 0a1aac1e, run 47908347484). The resize settles two frames before the dock is read.
            p.set_viewport_size({"width": 400, "height": 680})
            p.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
            dock = p.locator("[data-dock]")
            assert dock.is_hidden()
            p.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            p.wait_for_selector("[data-dock]", state="visible")
            assert dock.locator(".dsd button").all_inner_texts() == ["Market buy", "Limit buy"]
            assert dock.locator("[data-dgo]").inner_text() == "Review order"
            assert dock.locator(".deb").inner_text() == "≤ $3.4569"
            _shot(p, "b6-dock-market", 400, full=False)
            dock.locator('[data-side="limit"]').click()
            p.wait_for_selector("[data-entry-menu] .o")
            assert p.locator("[data-entry-menu]").is_visible()
            p.locator('[data-entry-menu] .o[data-n="Fib 50 %"]').click()
            p.wait_for_function("!document.querySelector('[data-entry-pick]').hidden")
            p.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            p.wait_for_function("document.querySelector('[data-dock] [data-dpick]')"
                                " && !document.querySelector('[data-dock]').hidden")
            assert dock.locator("[data-dpick]").inner_text().replace("⌄", "").strip() == "Fib 50 % · $3.3000"
            assert dock.locator('[data-side="limit"]').get_attribute("aria-pressed") == "true"
            _shot(p, "b6-dock-limit", 400, full=False)
            dock.locator("[data-dgo]").click()
            p.wait_for_selector('#oidecide button[data-g="confirm"]')
            p.wait_for_function("document.querySelector('[data-dock] [data-dgo]').textContent === 'Place order'")
            assert dock.locator(".dsd").count() == 0
        finally:
            b.close()


@pytest.mark.parametrize("width", [400, 1280])
def test_a_new_form_trade_says_no_validity_and_no_time_left(site, width):
    """The cycle without duration (Builder cadrage 42, § 2; maquette j2): the header without « valid until » nor « left »."""
    playwright = pytest.importorskip("playwright.sync_api")
    js, url = site
    path = recs.path_of(js.sc.root, js.ids["immediate"])
    r = json.loads(path.read_text())
    r["ends"] = {"contract": True, "fails": [{"what": "Confirmation", "unit": "1h", "level": "3.3",
                                              "words": "1H close < 3.3"}]}
    r["valid_until_ms"], r["valid_until"] = recs.NO_END_MS, "2100-01-01T00:00:00.000Z"
    path.write_text(json.dumps(r))
    js.render()
    with playwright.sync_playwright() as pw:
        b, p = _open(pw, url, width)
        try:
            head = p.locator(".dh").inner_text()
            assert "left" not in head and "valid until" not in head and "2100" not in p.content()
            _shot(p, "b8-no-duration", width, full=False)
        finally:
            b.close()


@pytest.mark.parametrize("width", [400, 1280])
@pytest.mark.journey
def test_a_proposal_withdrawn_past_its_stop_says_why_and_offers_no_approve(site, width):
    """Builder cadrage 42, § 2: the engine withdrew it at its pass — its page says the reason, no Approve."""
    playwright = pytest.importorskip("playwright.sync_api")
    js, url = site
    path = recs.path_of(js.sc.root, js.ids["immediate"])
    r = json.loads(path.read_text())
    r["ends"] = {"contract": True, "fails": []}
    #: THE ENGINE'S OWN WORDS, AT ITS PRICES' DECIMALS (`engine.fails`, `chart.price_decimals`)
    r["events"].append({"kind": recs.FAILED, "why": "the stop was reached before the entry · 1H low 3.1700 ≤ 3.1800"})
    path.write_text(json.dumps(r))
    js.render()
    with playwright.sync_playwright() as pw:
        b = pw.chromium.launch(**({"executable_path": os.environ["OI_CHROMIUM"]} if os.environ.get("OI_CHROMIUM") else {}))
        p = b.new_page(viewport={"width": width, "height": 900})
        p.route("**/hyperliquid**", lambda rt_: rt_.fulfill(status=200, content_type="application/json", body="[]"))
        try:
            p.goto(url)
            p.wait_for_function("document.body.innerText.indexOf('the stop was reached before the entry') >= 0")
            assert p.locator('#oidecide button[data-g="approve"]:not([disabled])').count() == 0
            #: the engine's words alone, and nothing left to choose (the last pass on the Builder)
            assert p.locator("#oistatus").inner_text() == ("Not takeable · the stop was reached before the entry"
                                                          " · 1H low 3.1700 ≤ 3.1800")
            assert not p.locator("[data-entry-side]").is_visible()
            _shot(p, "b9-withdrawn", width, full=False)
        finally:
            b.close()
