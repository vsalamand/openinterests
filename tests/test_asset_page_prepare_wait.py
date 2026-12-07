"""A CHANGE OF THE TICKET NOT READ FOR WANT OF THE PAGES' SHARE, IN A REAL BROWSER (framing 67, « États »: a preparation
refused for want of its share answered « ok » alone — the button left unusable until the next change).

The desk keeps the change and answers the wait (`web_decide.PREPARE_WAIT_S`): the page asks its view then — the view says
its own wait if it must —, which draws the ticket; nothing said « Not saved », the button never left frozen. The page is
the validated « asset-prepared » reference, served with its scene's answers (`Served`)."""
from __future__ import annotations

import json
import re
import time

import pytest

from openinterests.market import chart
from openinterests.app import ui
from tests.test_asset_page import browser  # noqa: F401
from tests.test_asset_page_references import states
from tests.test_wiring_frontier import sdk_types  # noqa: F401

pytestmark = [pytest.mark.render, pytest.mark.journey, pytest.mark.part_unwaited]
SITE = "http://oi.test/"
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
#: THE DESK'S ANSWER (`web_decide._pressed`, PREPARE_PATH): the change kept, its ticket not read
NOT_READ = {"ok": True, "rev": 7, "say": "Busy — try again in 60 s", "wait": 1}


class Waiting(Served):
    """The page's answers, a change of its ticket answered NOT_READ; each request asked kept with its instant."""

    def kind(self, url: str) -> "str | None":
        if url[len(SITE):].split("?")[0] == "api/asset/prepare":
            return "prepare"
        if url[len(SITE):].split("?")[0] == "api/strategies/assisted":
            return "assisted"
        return super().kind(url)

    #: WHAT A LATER CHANGE GETS: None, NOT_READ again; « refused », the desk's 500; « lost », no answer
    then = None

    def route(self, r):
        self.at = getattr(self, "at", [])
        self.at.append((self.kind(r.request.url), time.monotonic()))
        if self.kind(r.request.url) == "assisted":
            #: THE PROPOSED PRICES: deferred at first (the editor's `wait`), then answered
            self.asked.append("assisted")
            first = self.asked.count("assisted") == 1
            body = {"unit": "1h", "entry": [], "stop": [], "target": [], **({"wait": 1} if first else {})}
            return r.fulfill(status=200, body=json.dumps(body), content_type="application/json")
        if self.kind(r.request.url) == "prepare":
            self.asked.append("prepare")
            self.bodies = getattr(self, "bodies", []) + [json.loads(r.request.post_data or "{}")]
            if self.then == "queued" and self.asked.count("prepare") == 1:
                self.first = r                              # answered by the test, once a second change is queued
                return None
            if self.then == "drawn":                        # drawn around a read refused, its wait said
                body = dict(self.api["/api/asset/view"], ok=True, wait=1)
                body.pop("ideas", None)
                return r.fulfill(status=200, body=json.dumps(body), content_type="application/json")
            if self.then and self.asked.count("prepare") > 1:
                if self.then == "lost":
                    return r.abort()
                return r.fulfill(status=500, body=json.dumps({"say": "State unreadable (OSError)."}),
                                 content_type="application/json")
            return r.fulfill(status=200, body=json.dumps(NOT_READ), content_type="application/json")
        return super().route(r)


GO = """() => { const b = document.querySelector('#oiprep .go'); return b ? !b.disabled : null; }"""


@pytest.mark.parametrize("then", ("refused", "lost"))
def test_a_later_change_failing_while_its_view_is_asked_never_gives_back_the_former_button(tmp_path, sdk_types, browser,
                                                                                         then):
    """Codex adversarial review of 6ff22e7f: after a change answered with the wait, a later change refused by the desk
    (500) or never answered gave the former quote's button back before any view was drawn. Held until one is."""
    s = Waiting(browser, states(tmp_path)["asset-prepared"], 1280)
    s.then = then
    p = s.p
    p.wait_for_function(f"!({WAITING})", timeout=8000)
    p.wait_for_timeout(300)
    s.hold |= {"view", "ideas"}
    p.click('[data-set="kind"][data-v="market"]')
    for _ in range(30):
        p.wait_for_timeout(100)
        if s.held:
            break
    assert s.held and p.evaluate(GO) is False
    p.click('[data-set="kind"][data-v="limit"]')            # a later change, failing
    for _ in range(30):
        p.wait_for_timeout(100)
        if s.asked.count("prepare") > 1:
            break
    p.wait_for_timeout(400)
    assert s.asked.count("prepare") == 2 and p.evaluate(GO) is False
    s.release("view", "ideas")
    p.wait_for_function("(() => { const b = document.querySelector('#oiprep .go'); return b && !b.disabled; })()",
                        timeout=8000)
