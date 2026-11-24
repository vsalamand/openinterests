"""THE AFTER-GESTURE ROUND OF THE PAGE'S READS, POSTED ON ITS STREAM (Fable's lever W, 2026-11-24): Hyperliquid's HTTP
API answers HTTP/1.1 only and the browser opens six connections a host — the round of N reads after a gesture took
⌈N/6⌉ waves (1.0 s before « Cancelled » on Testnet, a0abf558). The view asked at a gesture's end (`oiFreshView`) posts
each of its reads on the page's own stream (`oiWsPost`, Hyperliquid's WebSocket `post`): one wave whatever N.

Each answer matched by its id, whatever their order; an error answered (« 429 Too Many Requests »): the read refused —
the page's hold, never a fact —; not answered in time, or the socket not open: that read by fetch, as before. Any other
view: fetch only. A page with `ui.LIVE_JS` and a stream double, in Chrome."""
from __future__ import annotations

import json
import re

import pytest

from tests.test_asset_page import browser  # noqa: F401 — the fixture

pytestmark = pytest.mark.render

INFO = "https://api.hyperliquid-testnet.xyz/info"
ORIGIN = "http://oi.test"
READS = [{"type": "clearinghouseState", "user": "0xabc"}, {"type": "frontendOpenOrders", "user": "0xabc"},
         {"type": "userFunding", "user": "0xabc", "startTime": 0}]

#: THE STREAM'S DOUBLE: opened at once; each `post` kept; answered by the test (`window.__ws.answer`), in any order
STREAM = r"""(() => { const S = window.__ws = {posts: [], sock: null};
  window.WebSocket = class { constructor(url) { this.url = url; this.readyState = 0; S.sock = this;
      setTimeout(() => { this.readyState = 1; this.onopen && this.onopen(); }, 10); }
    send(m) { const d = JSON.parse(m); if (d.method === "post") S.posts.push(d); }
    close() {} };
  S.answer = (id, response) => S.sock.onmessage({data: JSON.stringify({channel: "post", data: {id, response}})}); })()"""


def _page(browser, fetched):  # noqa: F811
    from openinterests.app import ui
    p = browser.new_page()
    p.add_init_script(STREAM)
    html = (f'<!doctype html><html><body><b data-net="test" data-coin="AVAX" data-px></b>'
            f'<script>{ui.LIVE_JS}</script></body></html>')
    given = []

    def view(route):
        if route.request.method == "POST":
            given.append(json.loads(route.request.post_data)["reads"])
            return route.fulfill(status=200, content_type="application/json", body='{"ok": true}')
        route.fulfill(status=200, content_type="application/json", body=json.dumps({"reads": READS, "info": INFO}))

    def info(route):
        body = json.loads(route.request.post_data)
        fetched.append(body)
        route.fulfill(status=200, content_type="application/json", body=json.dumps({"by": "fetch", "type": body["type"]}),
                      headers={"Access-Control-Allow-Origin": "*"})
    p.route(f"{ORIGIN}/", lambda r: r.fulfill(status=200, content_type="text/html", body=html))
    p.route(re.compile(re.escape(ORIGIN) + r"/api/asset/view.*"), view)
    p.route(INFO, info)
    p.route(re.compile(r"^(?!" + re.escape(ORIGIN) + r"|" + re.escape(INFO) + r").*"), lambda r: r.abort())
    p.goto(f"{ORIGIN}/")
    p.wait_for_function("() => window.__ws.sock && window.__ws.sock.readyState === 1 && window.__ws.sock.oiOpen")
    return p, given


def _ask(p, fresh: bool):
    p.evaluate("""fresh => { if (fresh) window.oiFreshView = "/api/asset/view";
      window.__done = window.oiOwnRead("/api/asset/view?coin=AVAX", {cache: "no-store"})
        .then(r => r.json()).then(j => window.__end = j, e => window.__end = {error: String(e)}); }""", fresh)


def test_after_a_gesture_every_read_goes_on_the_stream_each_answer_by_its_id(browser):  # noqa: F811
    fetched = []
    p, given = _page(browser, fetched)
    _ask(p, True)
    p.wait_for_function(f"() => window.__ws.posts.length === {len(READS)}")
    posts = p.evaluate("() => window.__ws.posts")
    assert [x["request"]["payload"] for x in posts] == READS and len({x["id"] for x in posts}) == len(READS)
    for x in reversed(posts):                                               # answered in reverse order
        p.evaluate("([id, t]) => window.__ws.answer(id, {type: 'info', payload: {type: t, data: {by: 'ws', id}}})",
                   [x["id"], x["request"]["payload"]["type"]])
    p.wait_for_function("() => window.__end")
    assert fetched == [] and given == [[[x["request"]["payload"], {"by": "ws", "id": x["id"]}] for x in posts]]


def test_a_read_refused_on_the_stream_is_refused_never_drawn(browser):  # noqa: F811
    fetched = []
    p, given = _page(browser, fetched)
    _ask(p, True)
    p.wait_for_function(f"() => window.__ws.posts.length === {len(READS)}")
    for x in p.evaluate("() => window.__ws.posts"):
        p.evaluate("id => window.__ws.answer(id, {type: 'error', payload: '429 Too Many Requests'})", x["id"])
    p.wait_for_function("() => window.__end")
    assert "error" in p.evaluate("() => window.__end") and given == [] and fetched == []
    assert p.evaluate("() => window.oiReadHold()") > 0


def test_a_read_not_answered_on_the_stream_is_made_by_fetch_that_read_alone(browser):  # noqa: F811
    fetched = []
    p, given = _page(browser, fetched)
    _ask(p, True)
    p.wait_for_function(f"() => window.__ws.posts.length === {len(READS)}")
    posts = p.evaluate("() => window.__ws.posts")
    for x in posts[1:]:                                                     # the first one never answered
        p.evaluate("([id, t]) => window.__ws.answer(id, {type: 'info', payload: {type: t, data: {by: 'ws'}}})",
                   [x["id"], x["request"]["payload"]["type"]])
    p.wait_for_function("() => window.__end", timeout=5000)
    assert fetched == [READS[0]]
    assert given == [[[READS[0], {"by": "fetch", "type": READS[0]["type"]}]]
                     + [[x["request"]["payload"], {"by": "ws"}] for x in posts[1:]]]


def test_an_ordinary_view_reads_by_fetch_only(browser):  # noqa: F811
    fetched = []
    p, given = _page(browser, fetched)
    _ask(p, False)
    p.wait_for_function("() => window.__end")
    assert p.evaluate("() => window.__ws.posts") == [] and fetched == READS


def test_a_read_refused_holds_the_others_no_fetch_sent_after_it(browser):  # noqa: F811
    """Codex adversarial review of 9892fb9c: one read refused (429) on the stream, the others late — their fetch sent all
    the same during the page's hold. The hold first: no fetch sent while it lasts."""
    fetched = []
    p, given = _page(browser, fetched)
    _ask(p, True)
    p.wait_for_function(f"() => window.__ws.posts.length === {len(READS)}")
    first = p.evaluate("() => window.__ws.posts")[0]
    p.evaluate("id => window.__ws.answer(id, {type: 'error', payload: '429 Too Many Requests'})", first["id"])
    p.wait_for_function("() => window.__end")
    p.wait_for_timeout(1500)                                                # the others past WS_MS
    assert fetched == [] and given == [] and "error" in p.evaluate("() => window.__end")
