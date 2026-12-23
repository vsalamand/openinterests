"""THE REVIEW'S CANDLES READ BY THE ACCOUNT'S OWN PAGE (Vincent, 2026-12-23: « Normalement les données sont déjà dispo
puisqu'elles sont affichées dans la page »): the second coin opened waited 18 to 39 s for its profile behind the
server's own readers. Named by the desk, read by the browser on its own minute, given back: the same map as the
server's reads make, nothing spent, nothing written, no other account's."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D

import pytest

from openinterests.market import candles as cd, daily_cache, kept_candles
from openinterests.preorder import given as gv
from openinterests.preorder import map as pm
from openinterests.preorder import worker as wk
from tests.test_account_routes import POST, _call, desk_scene  # noqa: F401 — the signed scene
from tests.test_asset_page import browser  # noqa: F401 — the fixture
from tests.test_preorder_map import CLOSE, walk
from tests.test_preorder_worker import NOW, Clock, Venue
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

H, H4, DAY, M5 = pm.H, pm.H4, pm.DAY, 300_000
WHO, COIN = "0xAb", "xyz:GOOGL"


def _market(root, coin, seed, *, behind=1) -> dict:
    """A market whose hours, 4h and days are its 5m candles', its kept files `behind` hours before the close."""
    fine = walk(31 * 288, M5, CLOSE, seed=seed)
    whole = lambda step: gv._grouped(fine, step, -(-fine[0]["t"] // step) * step, CLOSE)      # noqa: E731
    truth = {(coin, "5m"): fine, (coin, "15m"): whole(900_000), (coin, "1h"): whole(H), (coin, "4h"): whole(H4), (coin, "1d"): whole(DAY)}
    since = CLOSE - behind * H
    old = lambda iv, step: [k for k in truth[(coin, iv)] if k["t"] + step <= since]             # noqa: E731
    for iv, step in (("1h", H), ("4h", H4)):
        kept_candles._save(root, coin, iv, old(iv, step), NOW - DAY)
    days, end = old("1d", DAY), since // DAY
    daily_cache._save(root, coin, from_day=end - 800, to_day=end, full_day=end, rows=days)
    return truth


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    #: AT A 4H CLOSE, BTC one hour behind too: what GOOGL-USD met at 20:00 UTC
    truth = {**_market(tmp_path, COIN, 7), **_market(tmp_path, "BTC", 8)}
    return tmp_path, truth


def _refused(*_a, **_k):
    raise AssertionError("the server read outside its files")


def _outside(_url):
    raise OSError("no outside read in this test")


def _worker(root, clock, post=_refused):
    w = wk.Worker(root, clock=clock, sleep=clock.sleep)
    for r in (w.reads, w.days, w.weeks, w.files):
        r._get = _outside
    for name in ("reads", "days", "weeks"):
        setattr(w, name, wk.Reads(root, clock=clock, sleep=clock.sleep, post=post, get=_outside))
    return w


def _page(venue, bodies):
    """The browser: each request posted to Hyperliquid, its rows as `ui.LIVE_JS` sends them."""
    return json.loads(json.dumps([[b, [[k["t"], *(k[f] for f in "ohlcv")] for k in venue(b)]] for b in bodies]))


def _built(w):
    import time
    for _ in range(200):                                # the ratio's thread ended, its map built again
        w.run_firsts()
        page = next(iter(w._given.values()))
        if page.map is not None and not page.map["partial"]:
            return
        time.sleep(0.01)


def _files(root):
    return {p: p.read_bytes() for p in root.rglob("*") if p.is_file() and p.parts[-2] != "outside"}


def test_the_page_s_candles_make_the_map_the_server_s_own_reads_make_and_the_server_reads_nothing(world):
    root, truth = world
    clock, venue = Clock(NOW), Venue(truth)
    w = _worker(root, clock)
    bodies = w.needs(WHO, COIN)
    assert [(b["req"]["coin"], b["req"]["interval"]) for b in bodies] == [
        (COIN, "5m"), (COIN, "15m"), ("BTC", "1h")]
    #: A REVIEW MEANWHILE: nothing queued for the server to read
    w.map(COIN, who=WHO)
    assert w.status()["queue"] == 0
    w.run_firsts()                                      # the first map of the kept hours, its levels judged to them
    before = _files(root)
    assert w.take(WHO, COIN, _page(venue, bodies))
    _built(w)
    mine = w.map(COIN, who=WHO)
    assert mine["close_ms"] == CLOSE and not mine["partial"] and set(mine["profiles"]) == {"day", "week"}
    assert w.status()["queue"] == 0 and w.needs(WHO, COIN) == [] and _files(root) == before
    theirs = _worker(root, clock, post=venue).build(COIN, CLOSE)
    assert {k: v for k, v in mine.items() if k not in ("built_ms", "partial")} == \
        {k: v for k, v in theirs.items() if k != "built_ms"}


def test_another_account_never_sees_them(world):
    root, truth = world
    w = _worker(root, Clock(NOW))
    w.take(WHO, COIN, _page(Venue(truth), w.needs(WHO, COIN)))
    _built(w)
    w.run_firsts()
    for who in ("0xcd", None):
        got = w.map(COIN, who=who)
        assert got is None or got["close_ms"] < CLOSE and not got["profiles"]
    assert not w.take("0xcd", COIN, _page(Venue(truth), next(iter(w._given.values())).asked[2]))


def test_two_windows_giving_the_same_tail_never_cut_the_two_weeks_short(world):
    """Adversarial review of 72c37dea, N1."""
    root, truth = world
    clock, venue = Clock(NOW - H), Venue(truth)
    w = _worker(root, clock)
    w.take(WHO, COIN, _page(venue, w.needs(WHO, COIN)))
    clock.t += 3600
    tails = _page(venue, w.needs(WHO, COIN))
    page = next(iter(w._given.values()))
    before = {iv: len(cs) for iv, cs in page.rows.items()}
    parsed = gv.parsed
    try:                                                # the second window answers while the first one's is parsed
        def meanwhile(*a):
            gv.parsed = parsed
            assert w.take(WHO, COIN, tails)
            return parsed(*a)
        gv.parsed = meanwhile
        w.take(WHO, COIN, tails)
    finally:
        gv.parsed = parsed
    assert page.rows["5m"][-1]["t"] == CLOSE - M5 and len(page.rows["5m"]) == before["5m"] + 12


def test_btc_s_hour_not_given_or_a_series_no_file_holds_leaves_the_review_to_the_server(world):
    """N3 and N4 of the same review: BTC's state a 4h candle late, or the Daily missing, never served as whole."""
    root, truth = world
    w = _worker(root, Clock(NOW))
    got = _page(Venue(truth), w.needs(WHO, COIN))
    w.take(WHO, COIN, got[:-1])
    w.run_firsts()
    page = next(iter(w._given.values()))
    assert page.map is None and [b["req"]["coin"] for b in w.needs(WHO, COIN)] == ["BTC"]
    daily_cache._path(root, COIN).unlink()
    w.take(WHO, COIN, got[-1:])
    w.run_firsts()
    assert page.map is None and page.failed == CLOSE and page.rows == {}
    w.map(COIN, who=WHO)
    assert w.status()["queue"] == 1


@pytest.mark.parametrize("wrong", ("an hour differs", "not a figure", "not asked", "a hole", "cut short"))
def test_candles_that_are_not_the_market_s_are_refused_and_the_server_reads(world, wrong):
    root, truth = world
    w = _worker(root, Clock(NOW))
    got = _page(Venue(truth), w.needs(WHO, COIN))
    if wrong == "an hour differs":
        got[0][1][-20][5] = str(D(got[0][1][-20][5]) * 2 + 1)
    elif wrong == "not a figure":
        got[0][1][-20][1] = "NaN"
    elif wrong == "a hole":
        del got[0][1][-20]
    elif wrong == "cut short":
        del got[0][1][:-24]
    else:
        got[0][0]["req"]["startTime"] += M5
    w.take(WHO, COIN, got)
    w.run_firsts()
    assert next(iter(w._given.values())).map is None
    w.clock.t += gv.ANSWER_S + 1
    w.map(COIN, who=WHO)
    assert w.status()["queue"] == 1


def test_an_hour_later_the_page_reads_the_tail_alone_and_the_former_map_serves_meanwhile(world):
    root, truth = world
    clock, venue = Clock(NOW - H), Venue(truth)
    w = _worker(root, clock)
    w.take(WHO, COIN, _page(venue, w.needs(WHO, COIN)))
    _built(w)
    clock.t += 3600 - 60                                # half a minute after the close, before the page's next view
    got = w.map(COIN, who=WHO)
    assert got["close_ms"] == CLOSE - H and got["partial"] and w.status()["queue"] == 0
    tails = w.needs(WHO, COIN)
    assert len(tails) == 3 and {b["req"]["startTime"] for b in tails} == {CLOSE - H}
    w.take(WHO, COIN, _page(venue, tails))
    w.run_firsts()
    assert w.map(COIN, who=WHO)["close_ms"] == CLOSE


def test_a_browser_that_does_not_answer_leaves_the_day_to_the_server(world):
    root, _truth = world
    clock = Clock(NOW)
    w = _worker(root, clock)
    w.needs(WHO, COIN)
    assert w._opened is None
    clock.t += gv.ANSWER_S + 1
    w.needs(WHO, COIN)
    assert w._opened == (COIN, CLOSE)


@pytest.mark.real_account
def test_the_view_names_them_and_the_route_takes_two_weeks_of_them(desk_scene, monkeypatch):  # noqa: F811
    from openinterests.app import web_decide as W
    s = desk_scene
    desk, took = s.tn.sc.service.web, []

    class Maps:
        def needs(self, who, coin):
            return [gv.body(coin, "5m", 0, H)]

        def take(self, who, coin, answers):
            took.append((who.lower(), coin, len(answers[0][1])))
            return True
    desk.preorder = Maps()
    monkeypatch.setattr(desk, "_asset_view", lambda coin, **k: {"panes": {}, "counts": {}})
    status, text = _call(s.port, "GET", W.ASSET_VIEW_PATH + "?coin=COINA", cookie=s.cookies["B"])
    [named] = json.loads(text)["candles"]
    rows = [[t * M5, "100.123", "100.456", "100.001", "100.2", "12345.678"] for t in range(4032)]
    status, text = _call(s.port, POST, W.REVIEW_PATH, cookie=s.cookies["B"],
                         body={"coin": "COINA", "candles": [[named, rows]]})
    from tests.test_account_routes import B
    assert status == 200 and json.loads(text) == {"taken": True} and took == [(B.lower(), "COINA", 4032)]


@pytest.mark.render
def test_the_page_reads_what_is_named_once_on_mainnet_and_gives_it_with_its_coin(browser):  # noqa: F811
    from openinterests.app import ui
    origin, info, p = "http://oi.test", "https://api.hyperliquid.xyz/info", browser.new_page()
    named, asked, given = [gv.body(COIN, "5m", 0, H)], [], []
    row = {"t": 0, "T": M5 - 1, "s": COIN, "i": "5m", "o": "1", "h": "2", "l": "1", "c": "2", "v": "3", "n": 4}
    p.route(re.compile(r"^(?!" + re.escape(origin) + r").*"), lambda r: r.abort())
    p.route(f"{origin}/", lambda r: r.fulfill(status=200, content_type="text/html", body=(
        f'<!doctype html><html><body><script>{ui.LIVE_JS}</script></body></html>')))
    p.route(re.compile(re.escape(origin) + "/api/asset/view.*"), lambda r: r.fulfill(
        status=200, content_type="application/json", body=json.dumps({"candles": named})))

    def post(r):
        given.append(json.loads(r.request.post_data))
        r.fulfill(status=200, content_type="application/json", body='{"taken": true}')

    def hl(r):
        asked.append(json.loads(r.request.post_data))
        r.fulfill(status=200, content_type="application/json", body=json.dumps([row]),
                  headers={"Access-Control-Allow-Origin": "*"})
    p.route(f"{origin}/api/asset/review", post)
    p.route(info, hl)
    p.goto(f"{origin}/")
    p.evaluate("() => localStorage.clear()")
    for _ in range(2):                                  # the view asked again: read once
        with p.expect_response(re.compile("asset/view")):
            p.evaluate("u => { window.oiOwnRead(u, {}); }", "/api/asset/view?coin=xyz%3AGOOGL&ideas=1")
    p.wait_for_timeout(300)
    assert [a for a in asked if a["type"] == "candleSnapshot"] == named
    assert given == [{"coin": COIN, "candles": [[named[0], [[0, "1", "2", "1", "2", "3"]]]]}]


@pytest.mark.render
@pytest.mark.parametrize("why", ("refused", "no room"))
def test_a_refusal_or_a_full_minute_never_holds_the_account_s_own_reads(browser, why):  # noqa: F811
    """Adversarial review of 72c37dea, B1: a 429 on these candles held every read of the account 10 s, its position's lines
    greyed, a stop's Confirm withheld."""
    from openinterests.app import ui
    from openinterests.market import chart
    #: THE CHART'S OWN COUNT, by its own code (`oiCandleSpend`)
    store = chart.DRAW_JS[chart.DRAW_JS.index("var OI_STORE ="):]
    store = store[:store.index("window.oiStoreSet = oiStoreSet;") + len("window.oiStoreSet = oiStoreSet;")]
    spend = chart.SWITCH_JS[chart.SWITCH_JS.index("var OI_CANDLE_SHARE"):chart.SWITCH_JS.index("function oiTimeframes")]
    origin, p = "http://oi.test", browser.new_page()
    main, account, asked, views = "https://api.hyperliquid.xyz/info", {"type": "clearinghouseState", "user": "0xabc"}, [], []
    p.route(re.compile(r"^(?!" + re.escape(origin) + r").*"), lambda r: r.abort())
    p.route(f"{origin}/", lambda r: r.fulfill(status=200, content_type="text/html", body=(
        f"<!doctype html><html><body><script>var OI_CANDLES_ALL = 5000;{store}{spend}</script>"
        f"<script>{ui.LIVE_JS}</script></body></html>")))

    def view(r):
        given = r.request.method == "POST"
        views.append(given)
        r.fulfill(status=200, content_type="application/json", body=json.dumps(
            {"candles": [gv.body(COIN, "5m", 0, H)]} if given else {"reads": [account], "info": main}))

    def hl(r):
        body = json.loads(r.request.post_data)
        asked.append(body["type"])
        r.fulfill(status=429 if body["type"] == "candleSnapshot" else 200, content_type="application/json", body="{}",
                  headers={"Access-Control-Allow-Origin": "*"})
    p.route(re.compile(re.escape(origin) + "/api/asset/view.*"), view)
    p.route(main, hl)
    p.goto(f"{origin}/")
    p.evaluate("w => { if (w) oiCandleSpend(890); }",
               why == "no room")
    for _ in range(2):
        p.evaluate("() => window.oiOwnRead('/api/asset/view?coin=AVAX', {}).then(r => r.json())")
        p.wait_for_timeout(200)
    assert views == [False, True, False, True] and asked.count("clearinghouseState") == 2
    assert asked.count("candleSnapshot") == (1 if why == "refused" else 0)
