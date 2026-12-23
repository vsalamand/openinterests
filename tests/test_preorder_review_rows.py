"""THE PRE-ORDER REVIEW'S ROWS UNDER « PLACE ORDER » (epic-pre-order-review, S1.5; technical design 2.0.0 §4: AT-2,
AT-18; round 27's mock-ups, Vincent 2026-12-18: « Donc en termes de design, ça me va »). The ticket's script asks
`/api/asset/review` after each ticket drawn that holds an entry and draws its rows in `#rv`, directly after the
ticket's button: one request in flight, the last state asked next, an answer for an older revision dropped,
« Checking… » until the current one, `held` 3 s after a new state, `ready` 250 ms after a pending or partial answer then twice as long each time (3 s at most), the
`?spot=` alert sent with each. The rows never move « Place order » nor any row above it; every word at weight 400;
the proof in the fact's colour; the same rows at 1280 and 400 px."""
from __future__ import annotations

import json
import re
import time

import pytest

from openinterests.preorder import account as paccount
from openinterests.preorder import catalogue as cm
from openinterests.preorder import facts as fx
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
def test_checking_never_stays_the_page_asks_until_the_whole_review_is_there(tmp_path, monkeypatch, sdk_types, browser):
    """Mainnet, 2026-12-23 12:27 UTC, BTC: the page asked twice, 3 s apart, and « Checking… » stayed on a ticket whose
    review was ready two minutes later. It asks until it is answered, then until what a first review lacked is read."""
    s, srv = _served(tmp_path, monkeypatch)
    p = _page(browser, 1280)
    rq = Held(p)
    p.goto(srv.url())
    rq.wait(p, 1)
    base, i, ready, first, soon = rq.body(0)["base"], 0, 0, None, None
    while ready < 3:                                    # three « ready » in a row still pending
        rq.wait(p, i + 1)
        ready += rq.body(i)["why"] == "ready"
        rq.answer(i, {"base": base, "pending": True})
        i += 1
        first = first or time.monotonic()
        if ready == 1 and not soon:                     # AT ONCE: far under the 3 s of before, a slow machine allowed
            soon = time.monotonic() - first
            assert soon < 2, soon
    p.wait_for_timeout(200)
    assert _texts(p) == ["Checking\u2026"]
    #: ONE THAT FAILS (the service restarting) leaves what is shown and is asked again
    rq.wait(p, i + 1)
    rq.reqs[i].fulfill(status=502, body="")
    i += 1
    rq.wait(p, i + 1)
    assert _texts(p) == ["Checking\u2026"]
    #: A FIRST REVIEW, its fine candles still awaited (`review.MORE`): its rows at once, asked again
    rq.answer(i, {"base": base, "hash": "a" * 64, "html": rv.MORE + ROWS3})
    i += 1
    p.wait_for_selector('#rv .rv-row[data-id="I2"]')
    assert len(_texts(p)) == 3
    html = rows([("I2", "Stop likely hit", "7 lows at $656.60", "red")])
    whole = False
    while not whole:
        rq.wait(p, i + 1)
        whole = rq.body(i)["why"] == "ready"
        rq.answer(i, {"base": base, "hash": ("b" if whole else "a") * 64, "html": html if whole else rv.MORE + ROWS3})
        i += 1
    p.wait_for_function("document.getElementById('rv').innerText.includes('7 lows')")
    #: WHOLE: its own `held`, then nothing asked any more
    rq.wait(p, i + 1)
    assert rq.body(i)["why"] == "held"
    rq.answer(i, {"base": base, "hash": "b" * 64, "html": html})
    p.wait_for_timeout(3500)
    assert len(rq.reqs) == i + 1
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
    #: THE CURRENT ANSWER DRAWN; A TICKET WITH NOTHING AGAINST IT: « ✓ Nothing against your long » (round 29), its
    #: tick drawn
    rq.answer(answered, {"base": now["base"], "hash": "c" * 64, "html": NOTHING})
    p.wait_for_selector('#rv .rv-row[data-id="NOTHING"] svg')
    assert _texts(p) == ["Nothing against your long"]
    srv.server.shutdown()


#: -- S8 (design 2.9.0, AD-123, AT-65, AT-66; round 29): G14 and G13 amber rows of the validated form, C1 white, last ------


def _momentum(order, m, h, said=None) -> dict:
    """The selection of G14 and C1 alone (v0006), as the review draws them for `order`."""
    facts = list(tf.momentum_of(order, m, h).values())
    return select(facts, tf.V6, side=order["side"], said=said), facts


def test_round_29_c1_under_the_tick_that_names_its_scope_long_and_short():
    """Round 29 (Vincent's « ok », 2026-12-22; PRD 4.7 rules 2 and 5): nothing against the order, the tick says what it
    checked, « ✓ Nothing against your long » (« your short »), and C1, white, is the last row under it."""
    m = tf.diverging(**{"4h": tf.standing("bullish", "612.62")})
    got, facts = _momentum(tf.ticket(target=tf.ID_TARGET), m, tf.ID_H)
    c1 = next(f for f in facts if f["id"] == "C1")
    assert c1["fired"] and c1["figures"] == {"unit": "4h", "price": "$612.62"}
    assert [(r["id"], r["left"], r["right"], r["colour"]) for r in got["rows"]] == [
        (cm.NOTHING, "✓ Nothing against your long", "", "white"),
        ("C1", "Bullish RSI div 4h", "Lower low $612.62", "white")]
    assert got["dropped"] == []
    short = tf.ticket(side="short", stop="674", target="656")
    got, _f = _momentum(short, tf.diverging(**{"4h": tf.standing("bearish", "655.76")}), tf.ID_H)
    assert [(r["id"], r["left"], r["right"], r["colour"]) for r in got["rows"]] == [
        (cm.NOTHING, "✓ Nothing against your short", "", "white"),
        ("C1", "Bearish RSI div 4h", "Higher high $655.76", "white")]
    #: NO READING: THE TICK ALONE, IN ITS SCOPED WORDS
    got, _f = _momentum(short, tf.diverging(), tf.ID_H)
    assert got["rows"] == [{"id": cm.NOTHING, "left": "✓ Nothing against your short", "right": "", "colour": "white"}]


def _flag(fid: str, colour: str = "amber", **more) -> dict:
    """A fired fact of v0006 intraday, as `facts.evaluate` writes one, its figures not needed by the selection."""
    return {"id": fid, "fired": True, "colour": colour, "horizon": "intraday", "applicable": True, "unread": [],
            "figures": {}, "levels": [], **more}


def test_round_29_c1_is_last_after_not_read_and_no_target_and_never_alone():
    """PRD 4.7 rules 3 and 4: the free slot goes to « Not read », then « No target », then C1; C1 never stands alone:
    every flag already said, no tick shown, it is recorded only (its fact kept, no row, no step)."""
    m = tf.diverging(**{"4h": tf.standing("bullish", "612.62")})
    order = tf.ticket(target=tf.ID_TARGET)
    momentum = list(tf.momentum_of(order, m, tf.ID_H).values())
    no_target = _flag(cm.NO_TARGET, "white")
    unread = _flag("D1", colour=None, fired=False, unread=["Flows"])
    #: A FLAG AND « NO TARGET »: C1 THIRD
    got = select([_flag("I3")] + momentum + [no_target], tf.V6, side="long")
    assert [(r["id"], r["colour"]) for r in got["rows"]] == [("I3", "amber"), (cm.NO_TARGET, "white"), ("C1", "white")]
    #: « NOT READ » AND « NO TARGET » TAKE THE FREE SLOTS FIRST: NO ROOM LEFT, C1 RECORDED ONLY, NEVER A CUT FLAG
    got = select([_flag("I3")] + momentum + [unread, no_target], tf.V6, side="long")
    assert [r["id"] for r in got["rows"]] == ["I3", cm.NOT_READ, cm.NO_TARGET]
    assert got["dropped"] == []
    #: THREE FLAGS: NO ROOM, C1 STILL OUT OF `dropped`
    got = select([_flag("I3"), _flag("D7"), _flag("D3")] + momentum, tf.V6, side="long")
    assert len(got["rows"]) == 3 and "C1" not in [r["id"] for r in got["rows"]]
    assert "C1" not in [d["id"] for d in got["dropped"]]
    #: STATUS ROWS ALONE, NO FLAG AND NO TICK (« No target », « Not read »): C1 RECORDED ONLY, NEVER IN `dropped`
    for status in ([no_target], [unread], [unread, no_target]):
        got = select(momentum + status, tf.V6, side="long")
        assert "C1" not in [r["id"] for r in got["rows"]] and got["dropped"] == [], status
    assert [r["id"] for r in select(momentum + [no_target], tf.V6, side="long")["rows"]] == [cm.NO_TARGET]
    #: EVERY FLAG ALREADY SAID: NO ROW, NO TICK, C1 NEVER ALONE
    i3 = _flag("I3")
    said = [dict(select([i3], tf.V6, side="long")["rows"][0], side="long")]
    got = select([i3] + momentum, tf.V6, side="long", said=said)
    assert got == {"rows": [], "dropped": [{"id": "I3", "step": "already said"}]}


def test_at65_g14_said_today_on_the_same_pivot_is_already_said_a_new_second_pivot_is_shown():
    """PO-REQ-117: G14's novelty keyed on its unit and second pivot's time."""
    order = tf.ticket(target=tf.ID_TARGET)
    first, _f = _momentum(order, tf.diverging(**{"4h": tf.standing("bearish", "668.40")}), tf.ID_H)
    assert [(r["id"], r["left"], r["right"], r["colour"]) for r in first["rows"]] == [
        ("G14", "Bearish RSI div 4h", "Higher high $668.40", "amber")]
    said = [dict(r, side="long") for r in first["rows"]]
    again, _f = _momentum(order, tf.diverging(**{"4h": tf.standing("bearish", "668.40")}), tf.ID_H, said=said)
    assert again == {"rows": [], "dropped": [{"id": "G14", "step": "already said"}]}
    newer = tf.diverging(**{"4h": tf.standing("bearish", "669.90", t=tf.CLOSE - 4 * tf.H)})
    later, _f = _momentum(order, newer, tf.ID_H, said=said)
    assert [(r["id"], r["right"]) for r in later["rows"]] == [("G14", "Higher high $669.90")]


def _crowded(**over):
    """A swing long's world where the accounts are at a 30-day long extreme (G13); `over`, more of the world."""
    from tests import test_preorder_v0005 as t5
    m = t5.with_ratio(t5.ratio_doc("2.40"))
    m.update(over)
    return m


def test_at66_g13_alone_is_an_amber_row_g4_and_g13_draw_g4_and_drop_g13_combined():
    """PO-REQ-75, PO-REQ-120: G13 shown amber from v0006 (Vincent, 2026-12-22, the standards rule), and dropped under G4,
    which carries the crowd with money."""
    order = tf.ticket()
    alone = select(tf.evaluate(order, _crowded(), tf.account(), tf.SW_H, tf.V6), tf.V6, side="long")
    g13 = [r for r in alone["rows"] if r["id"] == "G13"]
    assert g13 == [{"id": "G13", "left": "Most accounts long", "right": "Top 10% of 30 days", "colour": "amber",
                    "horizon": "swing", "levels": []}]
    both = _crowded(oi=tf.oi(w24h=("4.0", "9800000")), funding_mean_24h="0.00005")
    got = select(tf.evaluate(order, both, tf.account(), tf.SW_H, tf.V6), tf.V6, side="long")
    assert "G4" in [r["id"] for r in got["rows"]] and "G13" not in [r["id"] for r in got["rows"]]
    assert {"id": "G13", "step": "combined"} in got["dropped"]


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


@pytest.mark.parametrize("style,said", [("swing", cm.NOTHING), ("intraday", cm.NOT_READ)])
def test_a_series_only_recorded_facts_lack_is_no_not_read_and_keeps_the_tick(style, said):
    """The team's review of 2026-12-23: on a swing order only I6 and T6, recorded and never shown at v0006, read the
    profile; « Not read | Profile » stood two minutes for a check that could show nothing, the tick withheld. Intraday,
    T1 and T2 show what they read there: said not read."""
    m = tf.world(profiles=None)
    m["inputs"] = dict(m["inputs"], Profile={"state": "not_read", "age_s": None, "why": "no room"})
    order, h = ((tf.ticket(target=tf.QUIET_TARGET), tf.SW_H) if style == "swing" else
                (tf.ticket(target=tf.ID_TARGET), tf.ID_H))
    facts = fx.evaluate(order, m, tf.account(), h, tf.V6)
    assert any("Profile" in f["unread"] for f in facts if f["applicable"])          # the record keeps what it lacked
    [row] = select([f for f in facts if not f["fired"]], tf.V6)["rows"]
    assert row["id"] == said and ("Profile" in row["right"]) == (style == "intraday")


def test_a_series_still_being_read_is_checking_a_read_that_failed_is_not_read():
    """The team's review of 2026-12-23: « Not read » says it gave up, while the page was still reading it."""
    row = [{"id": cm.NOT_READ, "left": "Not read", "right": "Profile", "colour": "white"}]
    assert ">Checking\u2026<" in rv.rows_html(row, True) and "Not read" not in rv.rows_html(row, True)
    assert ">Not read<" in rv.rows_html(row) and row[0]["left"] == "Not read"


@pytest.mark.render
def test_on_a_phone_place_order_never_moves_whatever_the_review_shows(tmp_path, monkeypatch, sdk_types, browser):
    """The team's review of 2026-12-23: the sheet stands on its foot, and each row pushed « Place order » up by 40 px,
    80 from « Checking… » to three rows, under the thumb."""
    s, srv = _served(tmp_path, monkeypatch)
    p = _page(browser, 400)
    p.set_viewport_size({"width": 400, "height": 844})
    rq = Held(p)
    p.goto(srv.url())
    rq.wait(p, 1)
    p.wait_for_selector(".pbar:not([hidden]) button")
    p.locator(".pbar button").first.click()
    p.wait_for_function("document.documentElement.classList.contains('oisheet')")
    p.wait_for_timeout(500)                                     # the sheet opened takes no press for 400 ms
    where = "Math.round(document.querySelector('.bact .go').getBoundingClientRect().top)"
    assert _texts(p) == ["Checking\u2026"]
    tops = [p.evaluate(where)]
    #: EACH ANSWER PARTIAL, SO THAT THE PAGE ASKS AGAIN
    for i, html in enumerate((ROWS3, rows([("Y1", "4th order today", "x", "amber")]), NOTHING, "")):
        rq.wait(p, i + 1)
        rq.answer(i, {"base": rq.body(i)["base"], "hash": str(i) * 64, "html": rv.MORE + html})
        p.wait_for_function("n => document.querySelectorAll('#rv .rv-row').length === n && "
                            "!document.querySelector('#rv [data-id=CHECKING]')", arg=html.count("rv-row"))
        tops.append(p.evaluate(where))
    assert len(set(tops)) == 1 and 0 < tops[0] < 844, tops
    srv.server.shutdown()
