"""A COMMON PAGE TAKES ITS ACCOUNT'S PART IN A REAL BROWSER (plan A3, lot 2, §5): Markets and Ideas — everybody's bytes,
blurred at the product's setting — become, once `/api/account/part` answers, what the account's own render drew: its
view, its columns and its words, its follows, its taken ideas gone; nothing moves on the way (no layout shift); each of
the minute's swaps puts the part back before anything is painted; no session (401, 403): a visitor's page, no chip, no
Portfolio tab; no answer within 3 s: the product's setting, unblurred, asked again a minute later. Nothing of the part in
the browser's storage."""
from __future__ import annotations

import json
import re

import pytest

from openinterests.market import capture
from openinterests.app import columns
from openinterests.app import ui
from openinterests.app import strategy_pages as spages
from tests.test_asset_page import browser  # noqa: F401
from tests.test_strategies_ideas_page import NOW, REAL, SHORT, real_day

pytestmark = [pytest.mark.render, pytest.mark.journey, pytest.mark.part_unwaited]
SITE = "http://oi.test/"
ADDR = "0x" + "a1" * 20
#: THE ACCOUNT'S SETTING: Positioning, changed to its own columns — 24h change, then open interest —, no filter, Overview
#: never (M2: « My columns » retired, a theme the user changed in its place)
MINE = dict(columns.default(), view="positioning", v=7, scope_v=7, views_v=7,
            #: FOUR COLUMNS, AS EVERY THEME: the phone's chips the same two rows as the product's
            custom={"positioning": {"columns": [{"metric": "price_change", "order": "highest", "window": "24h"},
                                                {"metric": "oi", "order": "highest", "type": "All"},
                                                {"metric": "volume_usd", "order": "highest", "window": "24h"},
                                                {"metric": "funding", "order": "lowest", "window": "%/yr"}]}},
            scope={"tf": "24h", "types": [], "where": []})
TAKEN = f"{SHORT}-BNB-1794628800000"
CHIP = ('<button type="button" class="achip" data-sheet="oiacct" aria-haspopup="dialog" aria-label="Account">'
        '0xa1a1…a1a1' + ui.ICON_DOWN + '</button><template id="oiacct" data-title="Account"><div class="srow">x</div>'
        '</template>')
PART = {"account": ADDR, "chip": CHIP, "steps": 3,
        "markets": {"config": MINE, "states": {"ARB": "Long", "XRP": "Short"}, "hrefs": {"ARB": "/trade/3"}},
        "ideas": {"taken": [TAKEN]}, "strategies": {"followed": [SHORT], "mine": [SHORT]}}
#: NOTHING MOVES BUT THE SEARCH FIELD BESIDE THE CHIP (its place a short address's median width: the difference only)
def _still(p):
    moved = p.evaluate("window.__moved || []")
    assert moved == [], p.evaluate("window.__shifts")


#: WHAT A SCREEN SAYS OF THE COMMON STATE: a market's word missing, a taken idea listed, the product's view
COMMON_SEEN = r"""() => { const bad = [];
  const arb = document.querySelector('.board .row[data-coin="ARB"]');
  if (arb && !arb.querySelector('.pill')) bad.push('markets: ARB without its word');
  const v = document.querySelector('#oithemes .on');
  if (v && v.dataset.view !== 'positioning') bad.push('markets: view ' + v.dataset.view);
  if (document.querySelector('.irow[data-idea="TAKEN"],.erow[data-idea="TAKEN"]')) bad.push('ideas: the taken idea listed');
  const ai = document.querySelector('.irow[data-coin="ARB"]');
  if (ai && !ai.querySelector('.pill')) bad.push('ideas: ARB without its word');
  return bad; }""".replace("TAKEN", TAKEN)
WATCH = """(() => { window.__cls = 0; window.__seen = []; window.__shifts = [];
  new PerformanceObserver(l => l.getEntries().forEach(e => { window.__cls += e.value;
    //: the search field or anything in it — its ⌘K key, reported alone where the fonts make it the shifted node (CI)
    const el = x => x.node && (x.node.nodeType === 1 ? x.node : x.node.parentElement);
    window.__moved = (window.__moved || []).concat((e.sources || []).filter(x => !(el(x) && el(x).closest
      && el(x).closest('.sfind'))).map(x => x.node && (x.node.className || x.node.nodeName)));
    window.__shifts.push((e.sources || []).map(x => (x.node && (x.node.className || x.node.nodeName)) + ' '
      + Math.round(x.previousRect.x) + ',' + Math.round(x.previousRect.y) + '>' + Math.round(x.currentRect.x) + ','
      + Math.round(x.currentRect.y)).join(' | ')); }))
    .observe({type: 'layout-shift', buffered: true});
  document.addEventListener('DOMContentLoaded', () => new MutationObserver(() => {
    if (document.documentElement.getAttribute('data-oi-part') === 'wait') return;
    const bad = (COMMON_SEEN)(); if (bad.length) window.__seen.push(bad.join('; '));
  }).observe(document.documentElement, {subtree: true, childList: true, attributes: true, characterData: true}));
})();""".replace("COMMON_SEEN", COMMON_SEEN)


class Scene:
    """The day of 2026-11-14 (Ideas' scene), its capture; the common pages as the minute renders them, `answer` the
    part's route's answer: a status and a body, or None to hold it."""

    def __init__(self, tmp_path):
        self.root = real_day(tmp_path / "day")
        self.now, self.answer, self.asked = NOW, (200, PART), 0
        self.catalogue, self.hold_part, self.hold_catalogue, self.held, self.columns = None, False, False, [], None
        self.render()

    def release(self):
        """The held answers, in the order they were asked."""
        for r in self.held:
            path_ = r.request.url[len(SITE):].split("?")[0]
            status, body = self.answer if path_ == "api/account/part" else (200, self.catalogue)
            r.fulfill(status=status, body=json.dumps(body), content_type="application/json")
        self.held = []

    def cap(self):
        """THE CAPTURE WITH HYPERLIQUID'S CATEGORIES READ, as the service reads them every capture: the opening's
        « Crypto » (2026-11-21) judges its markets — unread, it would judge none (`columns.admit`)."""
        cap = capture.latest(self.root, now_ms=self.now)
        return dict(cap, categories=cap.get("categories") or {"xyz:GOLD": "commodities"})

    def render(self):
        from openinterests.account import files as account_files
        cap = self.cap()
        with account_files.common():
            self.files = {**ui.pages([], capture=cap, now_ms=self.now, held={}, config=columns.default(), common=True),
                          **spages.render(self.root, now_ms=self.now)}

    def account_render(self) -> dict:
        """MARKETS AS THE ACCOUNT'S OWN RENDER DREW IT before (no common page): its setting, its words."""
        cap = self.cap()
        return ui.pages([], capture=cap, now_ms=self.now, held={"ARB": {"size": "1"}, "XRP": {"size": "-1"}}, config=MINE)

    def open(self, browser, path="markets/", width=1280, clock=False, watch=True, until="load", paused=False):
        """`clock`: the page's timers faked, time flowing as the runner's; `paused`: still, from before the page loads —
        the page's timers move only by `clock.run_for`, whatever the runner's speed."""
        p = browser.new_page(viewport={"width": width, "height": 900})
        if clock or paused:
            p.clock.install(time=self.now)
        if paused:
            p.clock.pause_at(self.now)
        if watch:
            p.add_init_script(WATCH)

        def route(r):
            path_ = r.request.url[len(SITE):].split("?")[0]
            if path_ == "api/account/part":
                self.asked += 1
                if self.answer is None:
                    return                                  # held: never answered
                if self.hold_part:                          # answered when released (`release`)
                    return self.held.append(r)
                status, body = self.answer
                return r.fulfill(status=status, body=json.dumps(body), content_type="application/json")
            if path_ == "oi.js" and getattr(self, "hold_js", False):
                return None                                 # the page's script never served: its inline ones only
            if path_ == "api/markets/columns" and self.columns is not None:
                return r.fulfill(status=200, body=json.dumps(self.columns), content_type="application/json")
            if path_ == "api/strategies" and self.catalogue is not None:
                if self.hold_catalogue:
                    return self.held.append(r)
                return r.fulfill(status=200, body=json.dumps(self.catalogue), content_type="application/json")
            body = self.files.get(path_ + "index.html" if path_.endswith("/") or not path_ else path_)
            kind = "text/css" if path_.endswith(".css") else "application/javascript" if path_.endswith(".js") else "text/html"
            r.fulfill(status=200 if body is not None else 404, body=body or "", content_type=kind)
        p.route(SITE + "**", route)
        p.route(re.compile(r"https?://(?!oi\.test).*"), lambda q: q.abort())
        p.route_web_socket(re.compile(r"wss://.*"), lambda ws: None)
        p.goto(SITE + path, wait_until=until)
        return p


def _filled(p, timeout=5000):
    p.wait_for_function("document.documentElement.getAttribute('data-oi-part')!=='wait'", timeout=timeout)


@pytest.mark.parametrize("width", [1280, 400])
def test_markets_becomes_the_account_s_render_and_nothing_moves(tmp_path, browser, width):
    s = Scene(tmp_path)
    p = s.open(browser, width=width)
    _filled(p)
    assert not p.query_selector(".oi-part")
    _still(p)
    s.files = s.account_render()                            # the account's own render, as the minute wrote it before
    q = s.open(browser, width=width, watch=False)
    for sel in ("#oifilters", ".board", "#oiempty"):
        assert p.inner_text(sel) == q.inner_text(sel), sel
    #: THE CHIP IN ITS PLACE, ITS MENU WITH IT; MARKETS' ROWS OPEN THEIR ASSET, never a trade (as the account's render)
    assert p.query_selector(".top .achip") and p.query_selector("template#oiacct") and not p.query_selector("[data-oi-chip]")
    assert p.get_attribute('.board .row[data-coin="ARB"]', "href").startswith("/asset/arb/")
    assert p.evaluate("Object.keys(localStorage).concat(Object.keys(sessionStorage)).join(' ')").find(ADDR) < 0
    assert ADDR not in p.evaluate("JSON.stringify(Object.assign({}, localStorage, sessionStorage))")


def test_mobile_tabs_stay_in_place_if_the_last_link_arrives_after_the_first_paint(tmp_path, browser):
    s = Scene(tmp_path)
    html = s.files[ui.MARKETS_FILE]
    start = html.index('<a class="" href="portfolio/">', html.index('<nav class="tabs">'))
    end = html.index("</a>", start) + len("</a>")
    # Paint the parsed prefix of the tab bar before the last link arrives. Keep the account response pending.
    s.files[ui.MARKETS_FILE] = html[:start] + html[end:]
    s.hold_part = True
    p = s.open(browser, width=400)
    p.wait_for_function("performance.getEntriesByName('first-contentful-paint').length > 0")
    tabs = p.locator("nav.tabs")
    markets = tabs.locator('a[href="markets/"]')
    before = markets.bounding_box()
    tabs.evaluate("(nav, html) => nav.insertAdjacentHTML('beforeend', html)", html[start:end])
    assert markets.bounding_box() == before
    s.release()
    _filled(p)
    _still(p)


def test_ideas_takes_its_follows_its_words_and_loses_its_taken_ideas_nothing_moving(tmp_path, browser):
    s = Scene(tmp_path)
    assert TAKEN in s.files["watchlist/index.html"]                        # everybody's page lists it
    p = s.open(browser, path="watchlist/")
    _filled(p)
    assert not p.query_selector(".oi-part")
    _still(p)
    assert not p.query_selector(f'[data-idea="{TAKEN}"]')
    assert p.text_content('.irow[data-coin="ARB"] .inm').split() == ["ARBLong"]
    assert p.evaluate(COMMON_SEEN) == [] and p.evaluate("window.__seen") == []


@pytest.mark.parametrize("status", [401, 403])
def test_without_a_session_a_visitor_s_page_no_chip_no_portfolio_tab(tmp_path, browser, status):
    s = Scene(tmp_path)
    s.answer = (status, {"say": "Not signed in."})
    for path in ("markets/", "watchlist/", "watchlist/library/", "search.html"):
        p = s.open(browser, path=path, width=400 if path == "search.html" else 1280)
        _filled(p)
        #: A VISITOR'S CHIP IS « Connect » (plan A5 L2, mockup 00), never the account's
        assert not p.query_selector("[data-oi-chip]") and not p.query_selector(".achip:not(.aconn)"), path
        assert p.inner_text(".top [data-oi-connect]") == "Connect", path
        assert "Portfolio" not in p.inner_text("nav.desk") + p.inner_text("nav.tabs"), path
        assert not p.query_selector(".oi-part"), path


def test_no_answer_in_3_s_the_product_s_setting_then_the_account_s_a_minute_later(tmp_path, browser):
    """The page's clock still from before it loads: the 3 s counted by the page's time alone, never the runner's (a slow
    runner's real milliseconds once spent the 3 s before the test looked)."""
    s = Scene(tmp_path)
    s.answer = None
    p = s.open(browser, paused=True, watch=False)
    p.wait_for_function("document.readyState==='complete'")
    assert s.asked == 1                                                        # the part asked, unanswered
    p.clock.run_for(2_900)
    assert p.get_attribute("html", "data-oi-part") == "wait"
    p.clock.run_for(200)
    _filled(p)
    assert not p.query_selector(".oi-part") and "Portfolio" in p.inner_text("nav.desk")
    assert p.evaluate("getComputedStyle(document.querySelector('[data-oi-chip]')).visibility") == "hidden"
    assert p.get_attribute("#oithemes .on", "data-view") == "overview"                 # the product's setting
    s.answer = (200, PART)
    p.clock.run_for(60_000)
    p.wait_for_function("document.querySelector('#oithemes .on').dataset.view==='positioning'", timeout=5000)
    assert p.query_selector(".top .achip") and not p.query_selector("[data-oi-chip]")


@pytest.mark.parametrize("path", ["markets/", "watchlist/"])
def test_the_minute_s_swaps_never_show_the_common_state(tmp_path, browser, path):
    """Two of the minute's swaps: the page everybody's swapped in place, the part put back in the same task — no
    screen between where a word is missing, the product's view shows or a taken idea is listed; nothing moves."""
    s = Scene(tmp_path)
    p = s.open(browser, path=path, clock=True)
    _filled(p)
    asked = s.asked
    for k in (1, 2):
        s.now += 60_000 * k
        s.render()
        p.clock.run_for(61_000)
        p.wait_for_timeout(500)
    assert s.asked > asked                                                     # read again with each minute
    assert p.evaluate("window.__seen") == [] and p.evaluate(COMMON_SEEN) == []


def test_a_session_ended_after_its_part_leaves_nothing_of_the_account(tmp_path, browser):
    """Codex on cda38df1: a part put in place, then 401 — the chip, the words, the account's setting never stay."""
    s = Scene(tmp_path)
    p = s.open(browser, clock=True, watch=False)
    _filled(p)
    assert p.query_selector(".top .achip") and p.query_selector('.board .row[data-coin="ARB"] .pill')
    s.answer = (401, {"say": "Not signed in."})
    p.clock.run_for(61_000)
    p.wait_for_function("!document.querySelector('.top .achip:not(.aconn)')&&!document.querySelector('[data-oi-chip]')",
                        timeout=8000)
    assert p.query_selector(".top [data-oi-connect]")                       # the visitor's « Connect » in its place
    _filled(p)
    assert not p.query_selector(".board .row .pill") and "Portfolio" not in p.inner_text("nav.desk")
    assert p.get_attribute("#oithemes .on", "data-view") == "overview"


@pytest.mark.parametrize("first", ["part", "catalogue"])
def test_library_keeps_the_editor_s_corrections_whichever_answers_first(tmp_path, browser, first):
    """Codex on cda38df1: a strategy the editor says archived since the page was written leaves the library, whether the
    account's part or the editor's states answer first."""
    s = Scene(tmp_path)
    lib = s.files["watchlist/library/index.html"]
    ids = re.findall(r'<div class="slr[^"]*" data-sid="([^"]+)"', lib.split('data-list="archived"')[0])
    gone = next(i for i in ids if i != SHORT)
    s.catalogue = {"strategies": [], "library": {i: {"followed": i == SHORT, "archived": i == gone} for i in ids}}
    s.hold_part, s.hold_catalogue = first == "catalogue", first == "part"
    p = s.open(browser, path="watchlist/library/", watch=False)
    p.wait_for_timeout(500)
    s.hold_part = s.hold_catalogue = False
    s.release()
    _filled(p)
    p.wait_for_timeout(300)
    assert not p.is_visible(f'.slib[data-list="library"] .slr[data-sid="{gone}"]')
    assert p.get_attribute(f'.slr[data-sid="{SHORT}"]', "data-followed") == "1"


def test_a_visitor_signed_in_meanwhile_gets_its_page_at_the_next_minute(tmp_path, browser):
    """Codex on 87f2e196: a 401, then the account signed in from another tab — the page everybody's unchanged — takes
    its part at the next minute, its Portfolio tab with it."""
    s = Scene(tmp_path)
    s.answer = (401, {"say": "Not signed in."})
    p = s.open(browser, clock=True, watch=False)
    _filled(p)
    assert not p.query_selector(".achip:not(.aconn)") and "Portfolio" not in p.inner_text("nav.desk")
    s.answer = (200, PART)
    p.clock.run_for(61_000)
    p.wait_for_function("!!document.querySelector('.top .achip:not(.aconn)')", timeout=8000)
    _filled(p)
    assert "Portfolio" in p.inner_text("nav.desk") and p.get_attribute("#oithemes .on", "data-view") == "positioning"


def test_library_follows_are_the_latest_part_s_never_the_first_catalogue_s(tmp_path, browser):
    """Codex on 87f2e196: a follow made since the editor's first answer, said by the part read at the next minute, is
    never painted back by that first answer."""
    s = Scene(tmp_path)
    lib = s.files["watchlist/library/index.html"]
    ids = re.findall(r'<div class="slr[^"]*" data-sid="([^"]+)"', lib.split('data-list="archived"')[0])
    other = next(i for i in ids if i != SHORT)
    s.catalogue = {"strategies": [], "library": {i: {"followed": i == SHORT, "archived": False} for i in ids}}
    p = s.open(browser, path="watchlist/library/", clock=True, watch=False)
    _filled(p)
    p.wait_for_timeout(300)
    assert p.get_attribute(f'.slr[data-sid="{other}"]', "data-followed") == "0"
    s.answer = (200, dict(PART, strategies={"followed": [SHORT, other], "mine": [SHORT]}))
    p.clock.run_for(61_000)
    p.wait_for_function(f"document.querySelector('.slr[data-sid=\"{other}\"]').dataset.followed==='1'", timeout=8000)
    p.wait_for_timeout(300)
    assert p.get_attribute(f'.slr[data-sid="{other}"] [data-follow]', "aria-pressed") == "true"


#: AN OWNER'S STRATEGY NEVER SAVED, ITS ROW AS THE EDITOR GIVES IT TO ITS OWNER (`library.own_rows`)
UNSAVED_ROW = ('<div class="slr" data-sid="zz-own" data-followed="0" data-mine="1" data-href="watchlist/zz-own/">'
               '<span class="sln"><a href="watchlist/zz-own/">Zz owner only</a></span></div>')


@pytest.mark.parametrize("first", ["part", "catalogue"])
def test_another_account_never_gets_the_owner_s_rows_whatever_answers_first(tmp_path, browser, first):
    """Codex on 3611a104: the editor answered for the owner, the part for another account (a sign-in between the two
    requests): the owner's rows never shown to it."""
    s = Scene(tmp_path)
    s.catalogue = {"strategies": [], "library": {}, "rows": {"library": UNSAVED_ROW}, "account": "0x" + "ee" * 20}
    s.hold_part, s.hold_catalogue = first == "catalogue", first == "part"
    p = s.open(browser, path="watchlist/library/", watch=False)
    p.wait_for_timeout(500)
    s.hold_part = s.hold_catalogue = False
    s.release()
    _filled(p)
    p.wait_for_timeout(300)
    assert "Zz owner only" not in p.content()


def test_another_account_s_part_between_two_minutes_reads_the_page_anew(tmp_path, browser):
    """Codex on 3611a104: A's part in place, B's at the next minute (signed in from another tab): never B's part over
    what A's page holds — the page read anew."""
    s = Scene(tmp_path)
    s.catalogue = {"strategies": [], "library": {}, "rows": {"library": UNSAVED_ROW}, "account": ADDR}
    p = s.open(browser, path="watchlist/library/", clock=True, watch=False)
    _filled(p)
    p.wait_for_timeout(300)
    assert "Zz owner only" in p.content()
    p.evaluate("window.__kept = 1")
    s.catalogue = {"strategies": [], "library": {}, "account": "0x" + "b7" * 20}
    s.answer = (200, dict(PART, account="0x" + "b7" * 20))
    p.clock.run_for(61_000)
    p.wait_for_function("window.__kept === undefined", timeout=8000)
    _filled(p)
    p.wait_for_timeout(300)
    assert "Zz owner only" not in p.content()


@pytest.mark.parametrize("first", ["part", "catalogue"])
def test_a_visitor_never_gets_the_owner_s_rows_whatever_answers_first(tmp_path, browser, first):
    """Codex on 62c58e7c: the editor answered for the owner, the session ended before the part said 401: none of the
    owner's rows on the visitor's page."""
    s = Scene(tmp_path)
    s.catalogue = {"strategies": [], "library": {}, "rows": {"library": UNSAVED_ROW}, "account": ADDR}
    s.answer = (401, {"say": "Not signed in."})
    s.hold_part, s.hold_catalogue = first == "catalogue", first == "part"
    p = s.open(browser, path="watchlist/library/", watch=False)
    p.wait_for_timeout(500)
    s.hold_part = s.hold_catalogue = False
    s.release()
    _filled(p)
    p.wait_for_timeout(300)
    assert "Zz owner only" not in p.content()


@pytest.mark.parametrize("first", ["part", "columns"])
def test_markets_takes_its_setting_from_the_part_only(tmp_path, browser, first):
    """Codex on 0f8a8f43: Markets' own read of the setting (`/api/markets/columns`, another account's, newer) never stands
    over the part's, whichever answers first."""
    s = Scene(tmp_path)
    s.columns = {"ok": True, **dict(MINE, v=99, scope_v=99, views_v=99, view="overview")}
    s.hold_part = first == "columns"
    p = s.open(browser, watch=False)
    p.wait_for_timeout(500)
    s.hold_part = False
    s.release()
    _filled(p)
    p.wait_for_timeout(300)
    assert p.get_attribute("#oithemes .on", "data-view") == "positioning"


def test_ideas_takes_its_follows_from_the_part_only(tmp_path, browser):
    """Codex on 0f8a8f43: the editor's follows (another account's, late) never stand over the part's."""
    s = Scene(tmp_path)
    s.answer = (200, dict(PART, strategies={"followed": [], "mine": []}))
    s.catalogue = {"strategies": [], "library": {SHORT: {"followed": True, "archived": False}}, "account": "0x" + "ee" * 20}
    s.hold_catalogue = True
    p = s.open(browser, path="watchlist/", watch=False)
    _filled(p)
    s.hold_catalogue = False
    s.release()
    p.wait_for_timeout(500)
    assert p.is_visible('[data-state="none"]')


def test_library_s_minute_swaps_in_place_its_part_kept_even_unanswered(tmp_path, browser):
    """Codex on 6b309af5: Library's new version swapped in place, the part put back at once — never a reload that loses it
    when the next read fails."""
    s = Scene(tmp_path)
    p = s.open(browser, path="watchlist/library/", clock=True, watch=False)
    _filled(p)
    assert p.get_attribute(f'.slr[data-sid="{SHORT}"]', "data-followed") == "1"
    p.evaluate("window.__kept = 1")
    lib = s.files["watchlist/library/index.html"]
    s.files["watchlist/library/index.html"] = lib.replace('data-none="No strategy archived"', 'data-none="No strategy archived "', 1)
    s.answer = None                                         # the next read never answered
    p.clock.run_for(61_000)
    p.wait_for_function("document.querySelector('.slnone[data-none]') && "
                        "[].some.call(document.querySelectorAll('.slnone'),function(e){return / $/.test(e.dataset.none);})",
                        timeout=8000)
    assert p.evaluate("window.__kept") == 1
    assert p.get_attribute(f'.slr[data-sid="{SHORT}"]', "data-followed") == "1"
    #: NEVER BLURRED AGAIN, ITS CONTROLS ANSWERING (Codex on 702ffd4c)
    assert not p.query_selector(".oi-part")
    p.click('[data-lf="followed"]')
    assert p.get_attribute('[data-lf="followed"]', "aria-pressed") == "true"


def test_library_s_swap_reads_the_editor_again_never_its_opening_answer(tmp_path, browser):
    """Codex on e6498d04: a strategy restored in another tab, in the minute's new version, never hidden by the editor's
    answer of the opening."""
    s = Scene(tmp_path)
    lib = s.files["watchlist/library/index.html"]
    ids = re.findall(r'<div class="slr[^"]*" data-sid="([^"]+)"', lib.split('data-list="archived"')[0])
    back = next(i for i in ids if i != SHORT)
    s.catalogue = {"strategies": [], "library": {i: {"followed": i == SHORT, "archived": i == back} for i in ids},
                   "account": ADDR}
    p = s.open(browser, path="watchlist/library/", clock=True, watch=False)
    _filled(p)
    p.wait_for_timeout(300)
    assert not p.is_visible(f'.slib[data-list="library"] .slr[data-sid="{back}"]')
    s.catalogue = {"strategies": [], "library": {i: {"followed": i == SHORT, "archived": False} for i in ids}, "account": ADDR}
    s.files["watchlist/library/index.html"] = lib.replace('data-none="No strategy archived"',
                                                          'data-none="No strategy archived "', 1)
    p.clock.run_for(61_000)
    p.wait_for_function(f"!!document.querySelector('.slib[data-list=\"library\"] .slr[data-sid=\"{back}\"]')"
                        f"&&document.querySelector('.slib[data-list=\"library\"] .slr[data-sid=\"{back}\"]').offsetParent", timeout=8000)


def test_ideas_recovering_from_a_failed_part_keeps_the_minute_s_newer_version(tmp_path, browser):
    """Codex on 3c86ba40: a part failed at the opening, the minute's new version swapped, then the part answers — the
    newer version kept, never the opening's."""
    s = Scene(tmp_path)
    s.answer = None
    p = s.open(browser, path="watchlist/", clock=True, watch=False)
    p.clock.run_for(3_100)
    _filled(p)
    s.files["watchlist/index.html"] = s.files["watchlist/index.html"].replace(">Browse Library<", ">Browse Library <", 1)
    s.answer = (200, PART)
    p.clock.run_for(61_000)
    #: THE PAGE'S CLOCK DRIVEN UNTIL IT SHOWS (the CI's journeys, 2026-11-26/27, red twice under load): the minute's
    #: read answers in real time, then its follow-up waits on the page's own timers — paused here unless driven
    want = ("document.getElementById('sideas').innerHTML.indexOf('Browse Library <')>=0"
            "&&!document.querySelector('[data-idea=\"" + TAKEN + "\"]')")
    for _ in range(300):
        if p.evaluate(want):
            break
        p.clock.run_for(1_000)
        p.wait_for_timeout(50)
    assert p.evaluate(want)


#: A CHANGE MADE HERE BEFORE ANY PART: a filter saved, a filter's save under way then saved or refused, views chosen
#: (back to the opening's included) — each made while the minute's retry of the part is held
CHANGES = {"filter-saved": "save", "filter-saving-then-saved": "saving-ok", "filter-saving-then-refused": "saving-no",
           "filter-saving-never-answered": "saving-hung", "view": ("trend",), "view-and-back": ("trend", "overview")}


def _reloaded(p):
    """The page read anew: the marker set before it gone, its part in place again."""
    p.wait_for_function("!window.__before", timeout=5000)
    _filled(p)


@pytest.mark.parametrize("change", sorted(CHANGES))
@pytest.mark.parametrize("who", ["same", "another"])
def test_a_setting_changed_before_any_part_is_never_merged_the_page_read_anew(tmp_path, browser, change, who):
    """Codex on 3c0f8eb0, 657d96ea, 0ce42bdc, 53d53abf, 442ef8c5: the opening's part unanswered (the product's setting,
    editable), a change made here while the minute's retry is under way — then the retry answers, for the same account
    or for another signed in meanwhile. The account that made the change is unknown: never merged with the part, never
    a rolled-back choice — the page read anew (after a save under way settles), its setting and its part read then."""
    s = Scene(tmp_path)
    s.answer = None
    p = s.open(browser, width=400, clock=True, watch=False)
    p.clock.run_for(3_100)
    _filled(p)
    posts = []
    p.route(SITE + "api/markets/columns", lambda r: r.fulfill(status=200, body="{}", content_type="application/json")
            if r.request.method == "POST" else r.fallback())
    p.route(SITE + "api/markets/scope", lambda r: posts.append(r))
    s.answer, s.hold_part = (200, PART if who == "same" else dict(PART, account="0x" + "b2" * 20)), True
    p.clock.run_for(57_000)                                     # the minute's retry asked, its answer held
    p.wait_for_timeout(300)
    assert s.held
    what = CHANGES[change]
    if isinstance(what, tuple):
        for v in what:
            p.evaluate(f"window.oiColumns.setView('{v}')")
    else:
        p.evaluate("window.oiFilters.tfMenu()")
        p.click('.cpop [data-tf="1h"]')
        for _ in range(40):
            if posts:
                break
            p.wait_for_timeout(50)
        assert posts
        if what == "save":
            posts.pop().fulfill(status=200, body=json.dumps({"ok": True, "scope": {"tf": "1h", "types": [], "where": []},
                                                             "scope_v": 50}), content_type="application/json")
            p.wait_for_timeout(200)
    p.evaluate("window.__before = 1")
    s.hold_part = False
    s.release()
    p.wait_for_timeout(300)
    if str(what).startswith("saving"):
        #: NOTHING OF THE PART PUT IN PLACE WHILE THE SAVE IS UNDER WAY (Codex on 3dbab7eb): no chip, no word, the product's
        #: setting — a minute's swap included; once the save is answered (or after 10 s), the page read anew
        s.now += 60_000
        s.render()
        p.clock.run_for(5_000)
        p.wait_for_timeout(300)
        assert p.evaluate("window.__before") == 1
        assert p.evaluate("window.oiColumns.config().view") == "overview"
        assert not p.query_selector(".top .achip") and p.evaluate("window.oiColumns.ctx().D.states.ARB") is None
        if what == "saving-hung":
            p.clock.run_for(6_000)
        else:
            posts.pop().fulfill(status=200, content_type="application/json", body=json.dumps(
                {"ok": True, "scope": {"tf": "1h", "types": [], "where": []}, "scope_v": 50} if what == "saving-ok"
                else {"ok": False, "say": "Not saved"}))
            p.wait_for_timeout(200)
            p.clock.run_for(1_000)
    _reloaded(p)
    #: READ ANEW: the part's setting as the server keeps it now, nothing of the page before
    assert p.evaluate("(()=>{const C=window.oiColumns.config();return [C.view,C.v,C.scope.tf];})()") == ["positioning", 7, "24h"]


def test_a_view_chosen_is_kept_by_the_server_before_the_page_is_read_anew(tmp_path, browser):
    """Codex on 2e0d2770: a view chosen after a failed opening is sent unwatched by the page's saves — the retry's part
    answering before that send is answered never reads the page anew yet; once answered, the page read anew takes the
    view the server now keeps."""
    s = Scene(tmp_path)
    s.answer = None
    p = s.open(browser, clock=True, watch=False)
    p.clock.run_for(3_100)
    _filled(p)
    sent = []
    p.route(SITE + "api/markets/columns", lambda r: sent.append(r) if r.request.method == "POST" else r.fallback())
    s.answer, s.hold_part = (200, PART), True
    p.clock.run_for(57_000)                                     # the minute's retry asked, its answer held
    p.wait_for_timeout(300)
    assert s.held
    p.evaluate("window.oiColumns.setView('overview')")
    for _ in range(40):
        if sent:
            break
        p.wait_for_timeout(50)
    assert sent                                                 # the view's send, unanswered
    p.evaluate("window.__before = 1")
    s.hold_part = False
    s.release()
    p.wait_for_timeout(300)
    p.clock.run_for(1_000)
    p.wait_for_timeout(300)
    assert p.evaluate("window.__before") == 1                   # never read anew while the send is unanswered
    #: THE SERVER KEEPS THE VIEW CHOSEN: the part read after it says so
    s.answer = (200, dict(PART, markets=dict(PART["markets"], config=dict(MINE, view="overview"))))
    sent.pop().fulfill(status=200, body="{}", content_type="application/json")
    p.wait_for_timeout(200)
    p.clock.run_for(1_000)
    _reloaded(p)
    assert p.evaluate("window.oiColumns.config().view") == "overview"


def test_while_its_part_is_waited_for_no_key_reaches_the_blurred_setting(tmp_path, browser):
    """Codex on 8f0bf92b and d407a711 (lot 3, the same family here): blurred is inert to the keyboard too, from the
    first bytes — before the page's script is even served —: a filter's chip focused and Enter pressed while the part is
    waited for opens nothing, saves nothing."""
    s = Scene(tmp_path)
    s.answer, s.hold_js = None, True
    p = s.open(browser, clock=True, watch=False, until="commit")
    p.wait_for_selector("#oifilters [data-g='tf']")
    sent = []
    p.on("request", lambda q: sent.append(q.url) if q.method == "POST" else None)
    p.evaluate("document.querySelector('#oifilters [data-g=\"tf\"]').focus()")
    p.keyboard.press("Enter")
    #: THE NEXT KEY'S FOCUS NEVER INSIDE THE BLURRED SETTING (the bar's first tab is the Home since lot H1: an Enter there
    #: would leave the page, which says nothing of the setting)
    p.keyboard.press("Tab")
    assert p.evaluate("!(document.activeElement && document.activeElement.closest('#oifilters,.oi-part'))")
    p.wait_for_timeout(300)
    assert p.get_attribute("html", "data-oi-part") == "wait"
    assert not p.query_selector(".cpop") and sent == []


def test_a_first_part_with_nothing_changed_here_is_taken_in_place(tmp_path, browser):
    """The opening's part unanswered, then answered a minute later with nothing changed meanwhile: taken in place — no
    reload — the account's view, columns and words."""
    s = Scene(tmp_path)
    s.answer = None
    p = s.open(browser, clock=True, watch=False)
    p.clock.run_for(3_100)
    _filled(p)
    p.evaluate("window.__before = 1")
    s.answer = (200, PART)
    p.clock.run_for(57_000)
    p.wait_for_function("document.querySelector('#oithemes .on').dataset.view==='positioning'", timeout=5000)
    assert p.evaluate("window.__before") == 1
    assert p.evaluate("window.oiColumns.ctx().D.states.ARB") == "Long"


def test_the_owner_s_archived_never_saved_strategy_stays_in_its_archived_list(tmp_path, browser):
    """Codex on 68a5b9aa: archived before ever being saved, its owner still finds it under « Archived »."""
    s = Scene(tmp_path)
    s.catalogue = {"strategies": [], "library": {"zz-own": {"followed": False, "archived": True}},
                   "rows": {"archived": UNSAVED_ROW}, "account": ADDR}
    p = s.open(browser, path="watchlist/library/?archived=1", watch=False)
    _filled(p)
    p.wait_for_function("!!document.querySelector('.slib[data-list=\"archived\"] .slr[data-sid=\"zz-own\"]')", timeout=5000)
    assert p.is_visible('.slib[data-list="archived"] .slr[data-sid="zz-own"]')


def test_library_s_swap_keeps_the_owner_s_rows_while_the_editor_is_down(tmp_path, browser):
    """Codex's twelfth pass: the minute swapped, the editor not answering — the owner's rows stay until it answers."""
    s = Scene(tmp_path)
    s.catalogue = {"strategies": [], "library": {"zz-own": {"followed": False, "archived": False}},
                   "rows": {"library": UNSAVED_ROW}, "account": ADDR}
    p = s.open(browser, path="watchlist/library/", clock=True, watch=False)
    _filled(p)
    p.wait_for_function("!!document.querySelector('.slr[data-sid=\"zz-own\"]')", timeout=5000)
    s.hold_catalogue = True                                  # the editor down: never answered
    lib = s.files["watchlist/library/index.html"]
    s.files["watchlist/library/index.html"] = lib.replace('data-none="No strategy archived"',
                                                          'data-none="No strategy archived "', 1)
    p.clock.run_for(61_000)
    p.wait_for_function("[].some.call(document.querySelectorAll('.slnone'),function(e){return / $/.test(e.dataset.none);})",
                        timeout=8000)
    assert p.query_selector('.slib[data-list="library"] .slr[data-sid="zz-own"]')


@pytest.mark.parametrize("width", [1280, 400])
def test_a_visitor_s_ideas_are_all_the_published_strategies_never_an_empty_page(tmp_path, browser, width):
    """Beta Mainnet mandate, amendment 3.2 §1 (ratified): « Strategies › Ideas reste à un geste dans la navigation, « All »
    par défaut pour un visiteur, « Followed » pour un compte ». The whole-product review of 2026-11-21 found a visitor's
    Ideas always « You follow no strategy », while the same visitor saw a live idea on BTC's page."""
    s = Scene(tmp_path)
    s.answer = (401, {"say": "Not signed in."})
    p = s.open(browser, path="watchlist/", width=width, watch=False)
    _filled(p)
    shown = p.evaluate("[].filter.call(document.querySelectorAll('#sideas .irow'), function (r) { return !r.hidden; }).length")
    assert shown > 0, "a visitor's Ideas list is empty"
    assert p.is_hidden('#sideas [data-state="none"]')
    assert p.evaluate("[].map.call(document.querySelectorAll('#sideas [data-said]'), function (e) { return e.textContent; })") \
        == ["All", "All"]
    #: AN ACCOUNT KEEPS « Followed », its own follows only
    s.answer = (200, PART)
    q = s.open(browser, path="watchlist/", width=width, watch=False)
    _filled(q)
    assert set(q.evaluate("[].map.call(document.querySelectorAll('#sideas [data-said]'), function (e) { return e.textContent; })")) \
        == {"Followed"}
def test_a_visitor_s_new_strategy_opens_connect_never_a_page_that_bounces_back(tmp_path, browser):
    """The whole-product review of 2026-11-21: « + New strategy » led a visitor to `watchlist/new/`, answered 404 and
    sent back to Library. For a visitor it opens the Connect window, as « Connect to follow »."""
    s = Scene(tmp_path)
    s.answer = (401, {"say": "Not signed in."})
    p = s.open(browser, path="watchlist/library/", watch=False)
    _filled(p)
    p.evaluate("window.__connect = 0; window.oiWalletLoad = function (f) { window.__connect++; }")
    p.click(".snew")
    p.wait_for_timeout(300)
    assert p.url.endswith("/watchlist/library/") and p.evaluate("window.__connect") >= 1   # the window opens once (`open`)
def _portfolio_shown(p) -> list:
    """The Portfolio tabs a reader sees: in the page and displayed."""
    return p.evaluate("[].filter.call(document.querySelectorAll('nav.desk a,nav.tabs a'), function (a) {"
                      " return a.textContent.trim() === 'Portfolio' && getComputedStyle(a).display !== 'none'; }).length")


@pytest.mark.parametrize("width", [1280, 400])
def test_a_visitor_s_next_page_never_shows_the_portfolio_tab_even_for_an_instant(tmp_path, browser, width):
    """Vincent, 2026-11-21: « Quand j'utilise l'app en déconnecté, j'ai vu que l'onglet portfolio s'affiche brièvement à
    chaque clic sur une page. » A browser told once it is a visitor (its part answered 401) hides the tab from its next
    page's first paint — its part not answered yet —; signed in again, the tab is back and the browser no longer a
    visitor. Nothing of an account in its storage: one word, « visitor »."""
    s = Scene(tmp_path)
    s.answer = (401, {"say": "Not signed in."})
    p = s.open(browser, width=width, watch=False)
    _filled(p)
    assert _portfolio_shown(p) == 0
    #: THE NEXT PAGE, ITS PART HELD: hidden from its first paint — before any answer
    s.answer = None
    p.goto(SITE + "watchlist/", wait_until="domcontentloaded")
    assert p.evaluate("document.querySelectorAll('nav.desk a,nav.tabs a').length") >= 2
    assert _portfolio_shown(p) == 0 and p.get_attribute("html", "data-oi-part") == "wait"
    assert p.evaluate("localStorage.getItem('oi.visitor')") == "1"                      # one word, no account
    #: SIGNED IN: its part a session's — the tab shown, the browser no longer a visitor
    s.answer = (200, PART)
    p.goto(SITE + "markets/")
    _filled(p)
    p.wait_for_function("!!document.querySelector('.top .achip:not(.aconn)')", timeout=8000)
    assert _portfolio_shown(p) == 2 and p.evaluate("localStorage.getItem('oi.visitor')") is None   # the bar, the phone's
    s.answer = None
    p.goto(SITE + "watchlist/", wait_until="domcontentloaded")
    assert _portfolio_shown(p) == 2


def test_a_visitor_back_on_markets_finds_the_theme_and_the_place_left(tmp_path, browser):
    """M2, product review of 417617ff (IMPORTANT 2): a visitor's theme is kept nowhere on the server — the session keeps
    it; back on Markets (the common page, read anew), its 401 answered, the theme left, at its place."""
    s = Scene(tmp_path)
    s.answer = (401, {"say": "Not signed in."})
    p = s.open(browser, width=400, watch=False)
    p.wait_for_selector(".top [data-oi-connect]")
    p.click('#oithemes [data-view="positioning"]')
    p.wait_for_selector('#oithemes .on[data-view="positioning"]')
    p.evaluate("window.scrollTo(0,40)")
    p.wait_for_timeout(400)
    p.reload()
    p.wait_for_selector(".top [data-oi-connect]")
    p.wait_for_selector('#oithemes .on[data-view="positioning"]')


def test_an_account_without_a_session_back_on_markets_finds_its_place(tmp_path, browser):
    """M2, code review of 8f8ee15a: Testnet's single account answers its part without a session — its record of the
    session applied all the same, once the part says the page is its."""
    s = Scene(tmp_path)
    s.answer = (200, PART)
    p = s.open(browser, width=400, watch=False)
    p.set_viewport_size({"width": 400, "height": 420})
    _filled(p)
    p.wait_for_selector('#oithemes .on[data-view="positioning"]')
    p.evaluate("window.scrollTo(0,60)")
    p.wait_for_timeout(400)
    y = p.evaluate("window.scrollY")
    assert y > 20
    p.reload()
    _filled(p)
    p.wait_for_function(f"Math.abs(window.scrollY-{y})<4", timeout=5000)


def test_a_record_waiting_for_a_late_part_never_moves_the_page(tmp_path, browser):
    """M2, code review of 8f8ee15a: a part answered after the page gave up waiting never moves the page to the record."""
    s = Scene(tmp_path)
    s.answer = None                                          # a visitor's page: its part never answered
    p = s.open(browser, width=400, watch=False)
    p.set_viewport_size({"width": 400, "height": 420})
    p.evaluate("window.scrollTo(0,60)")
    p.wait_for_timeout(400)
    p.reload()
    p.evaluate("window.scrollTo(0,0)")
    p.wait_for_timeout(5500)
    p.evaluate("window.oiColumns.owner('')")                 # the part, late
    assert p.evaluate("window.scrollY") < 10
