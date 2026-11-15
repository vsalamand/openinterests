"""AFTER THE FILL, THE POSITION REPLACES THE TRADE CARD — AND NO HTML IS EVER A REASON (Vincent, 2026-10-16, NIL
pullback-trend-long, Approve + Confirm + fill on Testnet: the trade page's status line read « Not takeable · <div
class="held loss" data-net="test" … <script> … » as text, and the card never became the position's).

The desk answered the position's HTML under `block` — the key that also carries the decision header's status reason
(v6, 2026-10-13) — and the page wrote it as the reason; its in-place swap looked for the former trade block
(`.held`), not the v6 trade card (`.tb`). Now: the position's HTML under its own key (`position`), rendered by the
renderer of the page it replaces (the v6 position card on a v6 page), its status (« Open · #n ») under `head`; every
text field of the answer is text. Long and Short, end to end on the strict Testnet double."""
from __future__ import annotations

import json
import re

import pytest

from openinterests.research.momentum_breakout.web_decide import Desk, Sessions
from tests.test_recommendations_trader import RecTN, ShortTN
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

#: THE ANSWER'S TEXT FIELDS, written by the page with textContent: never HTML
TEXTS = ("say", "short", "block", "refusal", "again_why", "again_said")


def filled(tmp_path, side):
    s = (RecTN if side == "long" else ShortTN)(tmp_path)
    s.confirm()
    s.tn.cycle(dt=2)                                    # the entry, filled
    s.tn.cycle(dt=11)                                   # the stop and the Target sale, resting
    return s, Desk(s.tn.sc.service, Sessions(tmp_path / "sessions.json", clock=lambda: s.tn.sc.t))


@pytest.mark.parametrize("side", ["long", "short"])
def test_once_protected_the_desk_answers_the_position_card_apart_from_any_reason(tmp_path, sdk_types, side):
    s, d = filled(tmp_path, side)
    st = d.state(s.r["id"])
    assert st["panel"] == "filled" and st["steps"]["protected"]
    for k in TEXTS:
        assert "<" not in str(st.get(k) or ""), (k, st.get(k))
    #: the v6 position card — the one the position's page renders (`trade_view.position_card`) — under its own key
    assert st["position"].startswith('<div class="tb" data-net="test"') and 'data-kind="held"' in st["position"]
    assert ('data-size="-' in st["position"]) is (side == "short")
    n = s.proposal()["intention_id"].split("-")[2]
    assert re.sub(r"<[^>]+>", "", st["head"]).startswith(f"Open · #{int(n)}")
    assert [l["title"] for l in st["lines"]] == ["Entry", "Stop", "Target"]


@pytest.mark.parametrize("side", ["long", "short"])
def test_at_every_moment_from_approve_to_the_position_no_text_field_holds_html(tmp_path, sdk_types, side):
    s = (RecTN if side == "long" else ShortTN)(tmp_path)
    d = Desk(s.tn.sc.service, Sessions(tmp_path / "sessions.json", clock=lambda: s.tn.sc.t))
    rid = s.r["id"]
    seen = [d.state(rid), d.press(rid, "approve")["state"]]
    seen.append(d.press(rid, "confirm", quote_at=seen[-1]["quote"]["id"])["state"])
    for dt in (2, 11, 11):
        s.tn.cycle(dt=dt)
        seen.append(d.state(rid))
    assert [x["panel"] for x in seen][:3] == ["to_decide", "confirming", "approved"] and seen[-1]["panel"] == "filled"
    for st in seen:
        json.dumps(st)                                  # the answer is the page's JSON
        for k in TEXTS:
            assert "<" not in str(st.get(k) or ""), (st["panel"], k, st.get(k))
        if st["panel"] == "filled" and not st["steps"]["protected"]:
            assert "position" not in st                 # the position's card once both protections rest only


# -- the page itself, in a real browser: the desk's real answers, the trade page as rendered before the fill -------

SITE = "http://oi.test/"
KINDS = {".js": "application/javascript", ".css": "text/css"}


def serve(files, answer):
    """The site's files, and /api/state answered by the desk now."""
    def site(route):
        path = route.request.url[len(SITE):]
        if path.startswith("api/state"):
            return route.fulfill(status=200, content_type="application/json", body=json.dumps(answer()))
        body = files.get(path + "index.html" if path.endswith("/") else path)
        if body is None:
            return route.fulfill(status=404, body="")
        route.fulfill(status=200, content_type=KINDS.get(path[path.rfind("."):], "text/html"), body=body)
    return site


SEEN = """() => ({plan: !!document.querySelector('[data-kind="plan"]'),
  status: document.querySelector('.dh .st').textContent,
  reasons: document.querySelectorAll('.ost').length,
  html: [...document.querySelectorAll('body *:not(script):not(style)')].filter(e => e.children.length === 0
                                                                  && /<(div|script)\\b/.test(e.textContent)).map(e => e.id || e.tagName),
  buttons: [...document.querySelectorAll('#oidecide button')].map(x => x.textContent)})"""


@pytest.mark.render
@pytest.mark.journey
def test_on_the_trade_page_the_position_card_replaces_the_trade_card_and_the_status_says_open(tmp_path, sdk_types):
    playwright = pytest.importorskip("playwright.sync_api")
    from openinterests.research.momentum_breakout import ui
    from tests.test_parcours_common import Path_
    s = Path_(tmp_path)
    r = s.recs["other"]
    s.propose()
    files = s.site()                                    # the page Vincent had open: rendered before the fill
    n = int(s.proposal(r["id"])["intention_id"].split("-")[2])
    key = ui.file_of(ui.trade_href(r["instrument"], n))
    assert 'data-kind="plan"' in files[key] and 'id="oistatus"' in files[key]
    d = s.desk()
    d.press(r["id"], "approve")
    d.press(r["id"], "confirm", quote_at=d.state(r["id"])["quote"]["id"])
    s.tn.cycle(dt=2)
    s.tn.cycle(dt=11)
    with playwright.sync_playwright() as pw:
        b = pw.chromium.launch()
        try:
            p = b.new_page(viewport={"width": 400, "height": 1400})
            p.route(SITE + "**", serve(files, lambda: d.state(r["id"])))
            p.route(re.compile(r"https://.*"), lambda q: q.abort())
            p.route_web_socket(re.compile(r"wss://.*"), lambda ws: None)
            p.goto(SITE + key[:-len("index.html")])
            p.wait_for_function("document.querySelector('#oidecide button, #oidecide .steps') !== null")
            p.wait_for_timeout(600)
            got = p.evaluate(SEEN)
        finally:
            b.close()
    assert got["html"] == [], got
    assert not got["plan"] and got["status"].startswith(f"Open · #{n}"), got
    #: THE REASON UNDER APPROVE (#987) LEAVES WITH THE TRADE CARD: the header's line says Open, as the position's page
    assert got["reasons"] == 0, got
    #: THE GESTURES ON THE POSITION beside Close (swing trader experience mandate, lot 4)
    assert got["buttons"] == ["Move stop", "Move Target", "Reduce", "Close position"], got
