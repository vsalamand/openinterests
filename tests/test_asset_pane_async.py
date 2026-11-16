"""AN ASSET'S PAGE OPENS WITHOUT WAITING FOR ITS MARKETS COLUMN (Vincent, 2026-11-15: « Pour la page actif, c'est pas
possible de charger la colonne de gauche en asynchrone, histoire de pouvoir ouvrir la page le plus rapidement
possible » — « Oui mais pas besoin de montrer les écrans »). Measured on the served page: the column's own figures
(`columns.per_market`, 350 markets × 57 metrics), its rows and its data were computed before the page left the desk,
at the first page of each minute. The page now leaves without them when they are not ready — the column's place blurred
— and the browser reads the column at once (`/api/asset/pane`); ready (the same minute), it comes with the page."""
from __future__ import annotations

import re

import pytest

from tests.test_asset_page import Served, browser, scene  # noqa: F401 — the fixture
from tests.test_parcours_common import _kept_columns
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _aside(page: str) -> str:
    return page.split('<aside class="lp"', 1)[1].split("</aside>", 1)[0]


def test_a_page_whose_column_is_not_ready_leaves_without_it_and_says_where_to_read_it(tmp_path, sdk_types):
    s = scene(tmp_path)
    _kept_columns(s.root)
    page = s.desk.asset_page("avax", "0")
    aside = _aside(page)
    assert 'data-pane="/api/asset/pane?coin=avax&amp;from=0"' in aside and 'id="oidata"' not in aside and "oi-sk" in aside
    #: the column itself, read apart: its rows, its row marked, its data
    pane = s.desk.asset_pane("avax", "0")["html"]
    assert pane.startswith('<aside class="lp">') and 'id="oidata"' in pane
    assert re.search(r'<a class="row cr here" href="/asset/avax/\?from=0"[^>]*data-coin="AVAX"', pane)


def test_a_column_ready_in_the_same_minute_comes_with_the_page(tmp_path, sdk_types):
    s = scene(tmp_path)
    _kept_columns(s.root)
    s.desk.asset_pane("avax", "0")                                  # its figures computed for this minute
    aside = _aside(s.desk.asset_page("avax", "0"))
    assert "data-pane=" not in aside and 'id="oidata"' in aside


def test_the_column_read_apart_is_the_one_the_page_would_have_carried(tmp_path, sdk_types):
    s = scene(tmp_path)
    _kept_columns(s.root)
    pane = s.desk.asset_pane("avax", "0")["html"]
    inline = '<aside class="lp"' + _aside(s.desk.asset_page("avax", "0")) + "</aside>"
    assert pane == inline


def test_from_ideas_the_list_comes_with_the_page_as_before(tmp_path, sdk_types):
    s = scene(tmp_path)
    page = s.desk.asset_page("avax", "ideas")
    assert "data-pane=" not in _aside(page)


@pytest.mark.render
@pytest.mark.journey
def test_the_page_shows_at_once_then_its_column_which_works_as_before(tmp_path, sdk_types, browser):
    from openinterests.research.momentum_breakout import columns
    s = scene(tmp_path)
    _kept_columns(s.root)
    srv = Served(s, tmp_path)
    try:
        p = browser.new_page(viewport={"width": 1280, "height": 900})
        p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())

        held = []
        p.route(re.compile(r".*/api/asset/pane\?.*"), lambda r: held.append(r))   # the column held back
        p.goto(srv.url() + "?from=0", wait_until="domcontentloaded")
        p.wait_for_function("document.querySelector('aside.lp[data-pane]') !== null")
        #: the page there — its ticket —, the column's place blurred
        assert p.locator("#oiprep").count() == 1 and p.locator("aside.lp[data-pane] .oi-sk").count() >= 1
        p.wait_for_timeout(200)
        assert len(held) == 1
        held[0].continue_()
        p.wait_for_selector("aside.lp .row.here")
        assert p.locator("aside.lp[data-pane]").count() == 0
        #: its script runs: the order flipped, saved
        first = p.evaluate("[...document.querySelectorAll('.lp .row')].map(r => r.dataset.coin)")
        p.click('.lp [data-act="order"]')
        p.wait_for_function(f"() => document.querySelector('.lp .row').dataset.coin !== {first[0]!r}")
        #: SAVED, NOT ONLY DRAWN (the nightly lane, 2026-11-16: read before the save had landed — « highest »): the
        #: setting read until it holds, 5 s at most
        for _ in range(50):
            if columns.load(s.root)["columns"][0]["order"] == "lowest":
                break
            p.wait_for_timeout(100)
        assert columns.load(s.root)["columns"][0]["order"] == "lowest"
        p.close()
    finally:
        srv.server.shutdown()


def test_a_builder_market_s_page_reads_its_column_by_its_own_address(tmp_path, sdk_types):
    """Codex's adversarial review: the page sent `xyz:BRENTOIL` and the desk read it as an address — a builder market's
    column (HIP-3) never came. The column is asked and read by the page's own address (`ui.slug`)."""
    from html import unescape
    from openinterests.research.momentum_breakout import capture
    from openinterests.research.momentum_breakout.web_decide import Desk, Sessions
    s = scene(tmp_path)
    _kept_columns(s.root)
    t = s.now_ms()
    capture.append(s.root, {"t_ms": t - 30_000, "ctx": {"AVAX": ["2000000", "10.5", "10.5", "-0.00001", "50000000"],
                                                       "xyz:BRENTOIL": ["1000", "70", "70", "0.00001", "2e6"]},
                            "prev_day": {"AVAX": "10", "xyz:BRENTOIL": "69"}})
    s.desk = Desk(s.tn.sc.service, Sessions(s.root / "sessions.json", clock=lambda: s.tn.sc.t))
    page = s.desk.asset_page("xyz-brentoil", "0")
    url = unescape(re.search(r'data-pane="([^"]+)"', page).group(1))
    q = dict(x.split("=") for x in url.split("?", 1)[1].split("&"))
    pane = s.desk.asset_pane(q["coin"], q["from"])["html"]
    assert pane and pane == '<aside class="lp"' + _aside(s.desk.asset_page("xyz-brentoil", "0")) + "</aside>"


@pytest.mark.render
@pytest.mark.journey
def test_a_column_read_that_stalls_is_asked_again(tmp_path, sdk_types, browser):
    """Codex's adversarial review: a read held open without answer left the column's place blurred for ever. It ends at
    10 s and is asked again."""
    s = scene(tmp_path)
    _kept_columns(s.root)
    srv = Served(s, tmp_path)
    try:
        p = browser.new_page(viewport={"width": 1280, "height": 900})
        p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
        held = []
        p.route(re.compile(r".*/api/asset/pane\?.*"), lambda r: held.append(r) if not held else r.continue_())
        p.goto(srv.url() + "?from=0", wait_until="domcontentloaded")
        p.wait_for_selector("aside.lp .row.here", timeout=15_000)   # the first read never answered: the second did
        assert len(held) == 1
        p.close()
    finally:
        srv.server.shutdown()


FAKE_WS = """
window.__ws = [];
window.WebSocket = function (url) { var me = this; this.url = url; this.sent = []; __ws.push(this);
  setTimeout(function () { me.onopen && me.onopen(); }, 0); };
WebSocket.prototype.send = function (x) { this.sent.push(JSON.parse(x)); };
WebSocket.prototype.close = function () {};
"""


@pytest.mark.render
@pytest.mark.journey
def test_a_column_bringing_another_network_s_rows_starts_that_network_s_prices(tmp_path, sdk_types, browser):
    """Codex's adversarial review: the streams opened at load for the networks then on the page — a market Testnet does
    not trade (BTC here) shows Mainnet's, and its column, arriving later, brought Testnet's rows with no stream."""
    s = scene(tmp_path)
    _kept_columns(s.root)
    srv = Served(s, tmp_path)
    try:
        p = browser.new_page(viewport={"width": 1280, "height": 900})
        p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
        p.add_init_script(FAKE_WS)
        held = []
        p.route(re.compile(r".*/api/asset/pane\?.*"), lambda r: held.append(r))
        p.goto(srv.url("btc") + "?from=0", wait_until="domcontentloaded")
        p.wait_for_timeout(300)
        nets = lambda: p.evaluate("__ws.map(function (w) { return /testnet/.test(w.url) ? 'test' : 'main'; })")
        assert "test" not in nets()                                       # nothing of Testnet's on the page yet
        held[0].continue_()
        p.wait_for_selector('aside.lp .row[data-net="test"]')
        p.wait_for_function("__ws.some(function (w) { return /testnet/.test(w.url); })", timeout=3000)
        p.close()
    finally:
        srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_a_column_arriving_late_gives_its_prices_their_own_15_s_and_streams_open_once(tmp_path, sdk_types, browser):
    """Codex's adversarial review: the page's 15 s timer read the page when it fired — a column put in place at 14 s saw
    its prices withdrawn a second later; each call of `oiLive` added a timer. Each price waits its own 15 s, each stream
    opens once."""
    s = scene(tmp_path)
    _kept_columns(s.root)
    s.tn.book.mid_px["AVAX"] = None                   # no mid read: its row's price a skeleton, no served price
    srv = Served(s, tmp_path)
    try:
        p = browser.new_page(viewport={"width": 1280, "height": 900})
        p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
        p.add_init_script(FAKE_WS)                                        # no tick ever: prices stay to be read
        held = []
        p.route(re.compile(r".*/api/asset/pane\?.*"), lambda r: held.append(r))
        p.goto(srv.url("btc") + "?from=0", wait_until="domcontentloaded")
        p.wait_for_timeout(13_500)
        held[-1].continue_()                          # the column, just before the page's 15 s (the read asked again at 10 s)
        p.wait_for_selector('aside.lp .row[data-net="test"]')
        p.evaluate("oiLive(); oiLive();")
        p.wait_for_timeout(3_000)                                         # past the page's own 15 s
        assert p.evaluate("[...document.querySelectorAll('aside.lp .row[data-net=\"test\"] [data-px]')].every(e => e.classList.contains('oi-sk'))")
        assert p.evaluate("__ws.filter(function (w) { return /testnet/.test(w.url); }).length") == 1
        p.close()
    finally:
        srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_a_column_redrawn_gives_its_new_price_skeletons_their_own_15_s(tmp_path, sdk_types, browser):
    """Codex's adversarial review: sorting the column draws its rows again — their price skeletons, new, had no timer and
    shimmered for ever without a stream. Every skeleton the page comes to hold waits its own 15 s, then « — »."""
    s = scene(tmp_path)
    _kept_columns(s.root)
    s.tn.book.mid_px["AVAX"] = None                   # no mid read: its row's price a skeleton, no served price
    srv = Served(s, tmp_path)
    try:
        p = browser.new_page(viewport={"width": 1280, "height": 900})
        p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
        p.add_init_script(FAKE_WS)                                        # no tick ever
        p.clock.install(time=s.now_ms() / 1000)                           # the scene's time: its capture current
        p.goto(srv.url("btc") + "?from=0")
        p.wait_for_selector('aside.lp .row[data-net="test"]')
        p.clock.fast_forward(3_000)
        p.click('.lp [data-act="order"]')                                # the column drawn again
        p.wait_for_timeout(500)
        assert p.evaluate("[...document.querySelectorAll('aside.lp .row[data-net=\"test\"] [data-px]')].every(e => e.classList.contains('oi-sk'))")
        p.clock.fast_forward(13_000)                                      # 13.5 s after its redraw: still waiting
        assert p.evaluate("[...document.querySelectorAll('aside.lp .row[data-net=\"test\"] [data-px]')].every(e => e.classList.contains('oi-sk'))")
        p.clock.fast_forward(3_000)                                       # 16.5 s after it: « — »
        assert p.evaluate("[...document.querySelectorAll('aside.lp .row[data-net=\"test\"] [data-px]')].map(e => e.textContent)") == ["—"]
        p.close()
    finally:
        srv.server.shutdown()
