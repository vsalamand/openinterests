"""AN ASSET'S PAGE WAITING FOR ITS ACCOUNT'S VIEW, IN A REAL BROWSER (plan A3, lot 3; independent review of be330711,
findings 1 and 2 — « chargement flou par défaut », « un message ne déplace jamais un élément »).

The ticket first: the page's first `/api/asset/view` asks no ideas (the slow part of a view, 1.1 - 1.8 s measured), the
ticket, the tabs, the chip and the header's word come from it; the ideas are asked next, theirs blurred and inert until
they answer. And while it waits the page pretends no state: the ticket's place is a neutral blurred card, never a
preparation's « Place order » before a position; and nothing it shows moves when the view fills it, at 400 and 1280 px,
for each validated state — a page opened on a closed trade keeps its order (its History first on a phone).

Each page is rendered now as its validated reference is (`test_asset_page_references.states`: the bytes everybody gets)
and served with its scene's answers, as the pixel proof serves them (`scripts/capture_screens.py refs`), its chart
library too."""
from __future__ import annotations

import json
import re

import pytest

from openinterests.research.momentum_breakout import chart
from openinterests.app import ui
from tests.test_asset_page import browser  # noqa: F401
from tests.test_asset_page_references import states
from tests.test_wiring_frontier import sdk_types  # noqa: F401

pytestmark = [pytest.mark.render, pytest.mark.journey, pytest.mark.part_unwaited]
SITE = "http://oi.test/"
STATES = ("asset-empty", "asset-prepared", "asset-confirm", "asset-order-on-the-book", "asset-position", "asset-history")
#: WHAT THE PAGE SHOWS, BLOCK BY BLOCK: the bar, the left column, the header and chart, the ticket's column, the tabs
BLOCKS = (".top", "aside.lp", ".dchart", ".dside", ".dpos")
#: A STATE'S WORDS: none of them on the ticket's place before the account's view says which is the account's
STATE_WORDS = ("Place order", "Long", "Short", "Market", "Limit", "Close position", "Cancel order", "Confirm", "Reduce",
               "Review order")
#: WHERE EACH BLOCK STANDS, displayed only (a block not laid out has no place yet), to the pixel
WHERE = """(B) => B.map(s => { const e = document.querySelector(s);
  if (!e || getComputedStyle(e).display === 'none' || !e.getClientRects().length) return null;
  const r = e.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top + scrollY)]; })"""
WAITING = "document.documentElement.getAttribute('data-oi-part')==='wait'"


class Served:
    """A pinned asset page and its scene's answers; `hold` names what is not answered until `release`: the first view
    (`view`, asked without ideas), the ideas' (`ideas`), the Markets column (`pane`)."""

    def __init__(self, browser, page, width, *, hold=(), ideas=None, fail_once=()):
        self.html, self.api = page
        self.fail_once = set(fail_once)                         # answered 500 the first time asked
        self.assets = {**ui.assets(), "lwc.js": chart.library()}
        self.hold, self.held, self.asked, self.ideas = set(hold), [], [], ideas
        self.p = browser.new_page(viewport={"width": width, "height": 900}, reduced_motion="reduce")
        self.p.route(SITE + "**", self.route)
        self.p.route(re.compile(r"https?://(?!oi\.test).*"), lambda r: r.abort())
        self.p.route_web_socket(re.compile(r"wss://.*"), lambda ws: None)
        self.p.goto(SITE)

    def kind(self, url: str) -> "str | None":
        path = url[len(SITE):].split("?")[0]
        if path == "api/asset/view":
            return "ideas" if re.search(r"[?&]ideas=1", url) else "view"
        return "pane" if path == "api/asset/pane" else None

    def answer(self, r):
        kind, path = self.kind(r.request.url), r.request.url[len(SITE):].split("?")[0]
        if kind in ("view", "ideas"):
            body = dict(self.api["/api/asset/view"])
            if kind == "view":
                body.pop("ideas", None)                     # a view asked without ideas answers none
            elif self.ideas is not None:
                body["ideas"] = self.ideas
            return r.fulfill(status=200, body=json.dumps(body), content_type="application/json")
        if path.startswith("api/"):
            got = self.api.get("/" + path)
            return r.fulfill(status=200 if got is not None else 404, body=json.dumps(got) if got is not None else "",
                             content_type="application/json")
        if path in ("", "index.html"):
            return r.fulfill(status=200, body=self.html, content_type="text/html")
        body = self.assets.get(path.split("/")[-1])
        kind_ = "text/css" if path.endswith(".css") else "application/javascript"
        r.fulfill(status=200 if body is not None else 404, body=body or "", content_type=kind_)

    def route(self, r):
        kind = self.kind(r.request.url)
        if kind:
            self.asked.append(kind)
        if kind in self.fail_once:
            self.fail_once.discard(kind)
            return r.fulfill(status=500, body='{"say":"State unreadable."}', content_type="application/json")
        if kind in self.hold:
            return self.held.append(r)
        self.answer(r)

    def release(self, *kinds):
        for k in kinds:
            self.hold.discard(k)
        keep = []
        for r in self.held:
            (self.answer(r) if self.kind(r.request.url) in kinds else keep.append(r))
        self.held = keep

    def where(self):
        return dict(zip(BLOCKS, self.p.evaluate(WHERE, list(BLOCKS))))


@pytest.mark.parametrize("width", [400, 1280])
@pytest.mark.parametrize("state", STATES)
def test_while_it_waits_the_page_pretends_no_state_and_nothing_it_shows_moves_once_filled(tmp_path, sdk_types, browser,
                                                                                          state, width):
    """Tolerance: 0 px, each block's place rounded to the pixel. A block not laid out while the page waits (on a phone,
    what follows the ticket's place: it would move with the ticket's height, which only the view knows) has no place to
    keep; it is laid out once, where it stays."""
    s = Served(browser, states(tmp_path)[state], width, hold=("view", "ideas", "pane"))
    p = s.p
    p.wait_for_timeout(300)
    assert p.evaluate(WAITING)
    ticket = p.inner_text("#oiprep")
    assert not [w for w in STATE_WORDS if w in ticket], (state, width, ticket)
    assert not p.query_selector("#oiprep button, #oiprep [data-menu], #oiprep .go")       # nothing to press
    before = s.where()
    s.release("view", "ideas", "pane")
    p.wait_for_function(f"!({WAITING})", timeout=8000)
    p.wait_for_timeout(200)
    after = s.where()
    moved = {b: (before[b], after[b]) for b in BLOCKS if before[b] and after[b] and before[b] != after[b]}
    assert moved == {}, (state, width, moved)
    assert [b for b in BLOCKS if before[b] and not after[b]] == [], (state, width)   # nothing shown then taken away


def test_the_ticket_comes_from_a_first_view_without_ideas_the_ideas_after_theirs_blurred_until_then(tmp_path, sdk_types,
                                                                                                    browser):
    """The asset's ideas as everybody's page holds them (the market's), blurred and inert after the ticket is filled,
    until the ideas' own view answers — within the page's 3 s, its part waited for until then."""
    idea = ('<div class="ideas{}" id="oiideas" data-sig="s1"><div class="idea shut"><button type="button" class="ih">'
            'Breakout · AVAX</button></div></div>')
    html, api = states(tmp_path)["asset-position"]
    html = re.sub(r'(<div class="dside[^>]*>)', lambda m: m.group(1) + idea.format(' oi-ideas" aria-busy="true" inert="'),
                  html, count=1)
    s = Served(browser, (html, api), 1280, hold=("ideas",), ideas={"html": idea.format(""), "sig": "s1"})
    p = s.p
    #: THE TICKET FILLED WHILE THE IDEAS' VIEW IS NOT ANSWERED
    p.wait_for_function("!document.querySelector('.dside.oi-view')", timeout=2000)
    assert [k for k in s.asked if k != "pane"][:1] == ["view"] and "Close position" in p.inner_text("#oiprep")
    assert p.query_selector(".top .achip") and p.inner_text(".dh .name .pill").strip().lower() == "long"
    p.wait_for_timeout(200)
    assert "ideas" in s.asked and s.held and p.evaluate(WAITING)                # asked, not answered: still waiting
    assert p.get_attribute("#oiideas", "inert") is not None and "oi-ideas" in p.get_attribute("#oiideas", "class")
    s.release("ideas")
    p.wait_for_function(f"!({WAITING})", timeout=1500)
    assert p.inner_text("#oiideas").strip() == "Breakout · AVAX"
    assert not p.query_selector(".oi-ideas, [inert]")


def test_the_ideas_view_failing_once_is_asked_again_soon_not_a_minute_later(tmp_path, sdk_types, browser):
    """Codex on bd9e655c: the ideas' view failing after the ticket is filled is asked again as the first view is (1.5 s),
    never left blurred until the minute's read."""
    html, api = states(tmp_path)["asset-position"]
    html = re.sub(r'(<div class="dside[^>]*>)', lambda m: m.group(1) + '<div class="ideas oi-ideas" aria-busy="true" '
                  'inert="" id="oiideas" data-sig="s1"></div>', html, count=1)
    s = Served(browser, (html, api), 1280, ideas={"html": "", "sig": "s0"}, fail_once={"ideas"})
    s.p.wait_for_function("!document.querySelector('.oi-ideas')", timeout=4000)
    assert s.asked.count("ideas") == 2
