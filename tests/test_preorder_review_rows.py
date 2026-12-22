"""THE PRE-ORDER REVIEW'S ROWS UNDER « PLACE ORDER » (epic-pre-order-review, S1.5; technical design 2.0.0 §4: AT-2,
AT-18; round 27's mock-ups, Vincent 2026-12-18: « Donc en termes de design, ça me va »). The ticket's script asks
`/api/asset/review` after each ticket drawn that holds an entry and draws its rows in `#rv`, directly after the
ticket's button: one request in flight, the last state asked next, an answer for an older revision dropped,
« Checking… » until the current one, `held` 3 s after a new state, `ready` once 3 s after a pending answer, the
`?spot=` alert sent with each. The rows never move « Place order » nor any row above it; every word at weight 400;
the proof in the fact's colour; the same rows at 1280 and 400 px."""
from __future__ import annotations

import json
import re

import pytest

from openinterests.preorder import account as paccount
from openinterests.preorder import catalogue as cm
from openinterests.preorder import review as rv
from openinterests.preorder.select import select
from tests import test_preorder_facts as tf
from tests.test_asset_page import Served, browser, scene  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

ALERT = "0123456789abcdef"
#: A LONG LIMIT AT THE FACTS' WORLD (`test_preorder_facts`, entry $662): its stop just in front of yesterday's low, a
#: high before its intraday target, the 4h trend against it — three families, the stop's red first
TICKET = {"kind": "limit", "entry": "662", "stop": "657", "target": "668"}
THREE = tf.world(levels=[tf.level("PDL", "656.6"), tf.level("PDH", "664")],
                 state={"4h": tf.state("Against 4h trend", "With 4h trend", adx="25"),
                        "1d": tf.state("No 1D trend", "No 1D trend")})


class Maps:
    """The worker's one call a review makes: the map held."""

    def __init__(self, m):
        self.m = m

    def map(self, coin, now_ms=None):
        return self.m


def rows(fid_words) -> str:
    """The route's markup for rows `[(id, left, right, colour)]` (`review.rows_html`)."""
    return rv.rows_html([{"id": i, "left": left, "right": right, "colour": c} for i, left, right, c in fid_words])


ROWS3 = rows([("I2", "Stop likely hit", "6 lows at $656.60", "red"), ("T3", "Wall before target", "$1.1M sell at $669.40",
                                                                         "amber"),
              ("Y1", "4th order today", "\u2212$13.95 today if stopped", "amber")])
NOTHING = rv.rows_html(select([], cm.load())["rows"])


def _served(tmp_path, monkeypatch, world=THREE, answer=None):
    """The asset page on a prepared ticket at $662, its review the desk's own on `world` with every account series
    read; `answer`, a route's own answer instead."""
    s = scene(tmp_path, mark="662")
    assert s.desk.prepare("AVAX", TICKET)["ok"]
    s.desk.preorder = Maps(world)
    monkeypatch.setattr(paccount, "inputs", lambda *a, **k: tf.account())
    review = answer or (lambda body: s.desk.review(body.get("coin"), body))
    return s, Served(s, tmp_path, review=review)


def _page(browser, width):
    phone = width < 900
    p = browser.new_page(viewport={"width": width, "height": 900 if not phone else 1400}, has_touch=phone,
                         is_mobile=phone)
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    return p


class Held:
    """Every review request the page sends, held until the test answers it."""

    def __init__(self, p):
        self.reqs = []
        p.route("**/api/asset/review", lambda route: self.reqs.append(route))

    def body(self, i):
        return json.loads(self.reqs[i].request.post_data)

    def wait(self, p, n, ms=8000):
        for _ in range(ms // 50):
            if len(self.reqs) >= n:
                return
            p.wait_for_timeout(50)
        raise AssertionError(f"{len(self.reqs)} review requests, {n} awaited")

    def answer(self, i, payload):
        self.reqs[i].fulfill(status=200, content_type="application/json", body=json.dumps(payload))


def _texts(p):
    return p.eval_on_selector_all("#rv .rv-row", "rs => rs.map(r => r.innerText.replace(/\\s+/g, ' ').trim())")


def _above(p):
    """Where « Place order » and every row of the ticket above it sit."""
    return p.evaluate("""() => [...document.querySelectorAll('#oiprep .hr, #oiprep .bact .go')]
        .map(e => { const r = e.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; })""")


@pytest.mark.render
@pytest.mark.journey
@pytest.mark.parametrize("width", [1280, 400])
def test_three_rows_under_place_order_nothing_above_moves_every_word_at_400(tmp_path, monkeypatch, sdk_types, browser,
                                                                            width):
    s, srv = _served(tmp_path, monkeypatch)
    p = _page(browser, width)
    rq = Held(p)
    p.goto(srv.url())
    rq.wait(p, 1)
    #: UNTIL THE CURRENT ANSWER, « Checking… » alone (AT-18), under the button
    p.wait_for_selector("#rv .rv-row")
    assert _texts(p) == ["Checking\u2026"]
    before = _above(p)
    gone = 0
    for _ in range(6):
        while gone < len(rq.reqs):
            rq.reqs[gone].continue_()
            gone += 1
        p.wait_for_timeout(300)
    p.wait_for_selector('#rv .rv-row:not([data-id="CHECKING"])')
    got = _texts(p)
    assert len(got) == 3 and got[0].startswith("Stop likely hit"), got
    #: NOTHING ABOVE MOVED: « Place order » and every row of the ticket where they were
    assert _above(p) == before
    assert p.evaluate("document.getElementById('rv').previousElementSibling.classList.contains('bact')")
    #: THE STOP'S DANGER RED, THE OTHERS AMBER; THE CONSEQUENCE WHITE; NOTHING BOLD
    colours = p.eval_on_selector_all("#rv .rv-row", """rs => rs.map(r => [r.className,
        getComputedStyle(r.querySelector('.rv-l')).color, getComputedStyle(r.querySelector('.rv-r')).color])""")
    #: in the asset page's palette (framing 106, DIRECTION §3.1: `--oi-t-text`, `--oi-t-down`, `--oi-t-amber`)
    assert colours[0] == ["rv-row rv-red", "rgb(236, 237, 239)", "rgb(240, 97, 109)"]
    assert all(c[0] == "rv-row rv-amber" and c[2] == "rgb(233, 180, 76)" for c in colours[1:]), colours
    weights = p.eval_on_selector_all("#rv, #rv *", "es => [...new Set(es.map(e => getComputedStyle(e).fontWeight))]")
    assert weights == ["400"]
    #: A PHONE'S ROWS 40 PX, THE COMPUTER'S 34 (round 26)
    heights = p.eval_on_selector_all("#rv .rv-row", "rs => rs.map(r => r.getBoundingClientRect().height)")
    assert min(heights) >= (40 if width < 900 else 34), heights
    srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_checking_ready_held_and_an_answer_for_an_older_revision_dropped(tmp_path, monkeypatch, sdk_types, browser):
    s, srv = _served(tmp_path, monkeypatch)
    p = _page(browser, 1280)
    rq = Held(p)
    p.goto(srv.url() + f"?spot={ALERT}")
    rq.wait(p, 1)
    first = rq.body(0)
    base = first["base"]
    assert first == {"coin": "AVAX", "base": base, "why": "change", "alert": ALERT} and isinstance(base, int)
    #: PENDING: « Checking… »; a `ready` 3 s on, none after the rows it brought
    answered = 0
    for _ in range(100):
        if any(rq.body(i)["why"] == "ready" for i in range(len(rq.reqs))):
            break
        if answered < len(rq.reqs):
            rq.answer(answered, {"base": base, "pending": True})
            answered += 1
        p.wait_for_timeout(100)
    assert _texts(p) == ["Checking\u2026"]
    ready = next(i for i in range(len(rq.reqs)) if rq.body(i)["why"] == "ready")
    assert rq.body(ready)["base"] == base and rq.body(ready)["alert"] == ALERT
    while answered < ready:
        rq.answer(answered, {"base": base, "pending": True})
        answered += 1
    rq.answer(ready, {"base": base, "hash": "a" * 64, "html": ROWS3})
    answered += 1
    p.wait_for_selector('#rv .rv-row[data-id="I2"]')
    assert _texts(p) == ["Stop likely hit 6 lows at $656.60", "Wall before target $1.1M sell at $669.40",
                         "4th order today \u2212$13.95 today if stopped"]
    #: THE SAME STATE STILL SHOWN 3 S LATER: `held`, once
    rq.wait(p, answered + 1, 6000)
    assert rq.body(answered) == {"coin": "AVAX", "base": base, "why": "held", "alert": ALERT}
    rq.answer(answered, {"base": base, "hash": "a" * 64, "html": ROWS3})
    answered += 1
    p.wait_for_timeout(3500)
    assert len(rq.reqs) == answered and not any(rq.body(i)["why"] == "ready" for i in range(ready + 1, answered))
    #: THE TICKET CHANGES: « Checking… » at once; CHANGED AGAIN WHILE ITS REVIEW IS IN FLIGHT, that late answer for the
    #: former revision dropped, the last revision asked next
    def stop(v):
        p.click('[data-menu="stop"]')
        p.fill(".pin", v)
        p.click(".pgo")
        p.wait_for_selector(f'[data-menu="stop"][data-v="{v}"]')
    stop("656")
    assert _texts(p) == ["Checking\u2026"]
    rq.wait(p, answered + 1)
    mid = rq.body(answered)
    assert mid["why"] == "change" and mid["base"] > base
    stop("655")
    rq.answer(answered, {"base": mid["base"], "hash": "b" * 64,
                         "html": rows([("I3", "STALE", "former revision", "amber")])})
    answered += 1
    rq.wait(p, answered + 1)
    now = rq.body(answered)
    assert now["why"] == "change" and now["base"] > mid["base"]
    assert _texts(p) == ["Checking\u2026"]
    #: THE CURRENT ANSWER DRAWN; A TICKET WITH NOTHING AGAINST IT: « ✓ Nothing flagged », its tick drawn
    rq.answer(answered, {"base": now["base"], "hash": "c" * 64, "html": NOTHING})
    p.wait_for_selector('#rv .rv-row[data-id="NOTHING"] svg')
    assert _texts(p) == ["Nothing flagged"]
    srv.server.shutdown()


@pytest.mark.render
def test_nothing_at_all_when_every_flag_was_already_said_or_the_review_fails(tmp_path, monkeypatch, sdk_types, browser):
    """PO-REQ-05, PO-REQ-111: the route's empty answer (its rows when the facts fired were all already said, S1.3's
    selection) draws no row and no tick; a review not answered is said nowhere, the ticket and « Place order » as they
    are."""
    answers = [(200, None), (500, {"say": "Review unavailable (KeyError)."})]

    def answer(body):
        code, a = answers.pop(0) if answers else (200, None)
        return code, a if a is not None else {"base": body["base"], "hash": "d" * 64, "html": ""}
    s, srv = _served(tmp_path, monkeypatch, answer=answer)
    p = _page(browser, 1280)
    p.goto(srv.url())
    for _ in range(160):
        if not answers:
            break
        p.wait_for_timeout(50)
    assert not answers
    p.wait_for_timeout(600)
    assert p.query_selector("#rv") is None
    assert p.is_visible('#oiprep [data-go="place"]')
    srv.server.shutdown()
