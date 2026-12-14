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
#: THE ACCOUNT'S SETTING: Positioning, changed to its own columns — 24h change, then open interest —, no filter, the
#: opening theme (Levels) never (M2: « My columns » retired, a theme the user changed in its place)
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
    assert p.get_attribute("#oithemes .on", "data-view") == "levels"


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
