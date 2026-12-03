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


def test_from_ideas_is_ignored_the_markets_column_read_apart_as_from_anywhere(tmp_path, sdk_types):
    """Lot H1 (RETRAIT-SURFACES §3): no Ideas list on the left any more."""
    s = scene(tmp_path)
    page = s.desk.asset_page("avax", "ideas")
    assert "data-pane=" in _aside(page) and 'id="oilist"' not in page


@pytest.mark.render
@pytest.mark.journey
def test_the_page_shows_at_once_then_its_column_which_works_as_before(tmp_path, sdk_types, browser):
    from openinterests.app import columns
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
            if columns.view_columns(columns.load(s.root))[0]["order"] == "lowest":
                break
            p.wait_for_timeout(100)
        assert columns.view_columns(columns.load(s.root))[0]["order"] == "lowest"
        p.close()
    finally:
        srv.server.shutdown()


def test_a_builder_market_s_page_reads_its_column_by_its_own_address(tmp_path, sdk_types):
    """Codex's adversarial review: the page sent `xyz:BRENTOIL` and the desk read it as an address — a builder market's
    column (HIP-3) never came. The column is asked and read by the page's own address (`ui.slug`)."""
    from html import unescape
    from openinterests.market import capture
    from openinterests.app.web_decide import Desk, Sessions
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


def _until(p, ms, step=250):
    """The page's clock run, a step at a time, until it reads `ms` (`performance.now()`) — each step's timers fired,
    then a real moment for what they asked."""
    while p.evaluate("performance.now()") < ms:
        p.clock.run_for(step)
        p.wait_for_timeout(40)


FAKE_WS = """
window.__ws = [];
window.WebSocket = function (url) { var me = this; this.url = url; this.sent = []; __ws.push(this);
  setTimeout(function () { me.onopen && me.onopen(); }, 0); };
WebSocket.prototype.send = function (x) { this.sent.push(JSON.parse(x)); };
WebSocket.prototype.close = function () {};
"""


#: THE COLUMN'S ROWS ON THE CAPTURE'S NETWORK, MAINNET, AS MARKETS (audit of 2026-11-21, `asset_page.market_pane`):
#: Testnet's prices beside Mainnet's metrics no longer — the three tests below, written for review 44's D1 (its rows at
#: Testnet's price), now hold the column's Mainnet prices to the same guarantees: their stream started when the column
#: arrives, never withdrawn by the page's 15 s, kept through a redraw
NETS = "__ws.map(function (w) { return /testnet/.test(w.url) ? 'test' : 'main'; })"


@pytest.mark.render
@pytest.mark.journey
def test_a_column_arriving_later_starts_mainnet_s_prices_for_its_rows_never_testnet_s(tmp_path, sdk_types, browser):
    """Codex's adversarial review (the streams opened at load for the networks then on the page): the column, arriving
    later on a Testnet page, brings Mainnet's rows — Mainnet's stream for them, no Testnet stream for it."""
    s = scene(tmp_path)
    _kept_columns(s.root)
    srv = Served(s, tmp_path)
    try:
        p = browser.new_page(viewport={"width": 1280, "height": 900})
        p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
        p.add_init_script(FAKE_WS)
        held = []
        p.route(re.compile(r".*/api/asset/pane\?.*"), lambda r: held.append(r))
        p.goto(srv.url("avax") + "?from=0", wait_until="domcontentloaded")
        p.wait_for_timeout(300)
        before = p.evaluate(NETS)
        held[0].continue_()
        p.wait_for_selector('aside.lp .row[data-net="main"]')
        assert p.locator('aside.lp .row[data-net="test"]').count() == 0
        p.wait_for_function("__ws.some(function (w) { return !/testnet/.test(w.url); })", timeout=3000)
        assert p.evaluate(NETS).count("test") == before.count("test")
        p.close()
    finally:
        srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_a_column_arriving_late_keeps_its_mainnet_prices_and_streams_open_once(tmp_path, sdk_types, browser):
    """Codex's adversarial review: a column put in place at 14 s saw its prices withdrawn a second later; each call of
    `oiLive` added a timer. Testnet's mid not read (the header's skeleton), the column's rows still show Mainnet's price
    at once and keep it past the page's 15 s; each stream opens once."""
    s = scene(tmp_path)
    _kept_columns(s.root)
    s.tn.book.mid_px["AVAX"] = None                   # no Testnet mid: the header waits, the column does not
    srv = Served(s, tmp_path)
    try:
        p = browser.new_page(viewport={"width": 1280, "height": 900})
        p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
        p.add_init_script(FAKE_WS)                                        # no tick ever
        p.clock.install()                                                 # the page's seconds, run in steps (`_until`)
        held = []
        p.route(re.compile(r".*/api/asset/pane\?.*"), lambda r: held.append(r))
        p.goto(srv.url("avax") + "?from=0", wait_until="domcontentloaded")
        t0 = p.evaluate("performance.now()")          # the page's time as it is there
        _until(p, t0 + 13_500)
        assert len(held) == 2                         # the first read ended at 10 s, asked again 1.5 s later
        held[-1].continue_()                          # the column, just before the page's 15 s (the read asked again at 10 s)
        p.wait_for_selector('aside.lp .row[data-net="main"]')
        p.evaluate("oiLive(); oiLive();")
        _until(p, t0 + 16_500)                                            # past the page's own 15 s
        px = "[...document.querySelectorAll('aside.lp .row[data-coin=\"AVAX\"] [data-px]')]"
        assert p.evaluate(f"{px}.map(e => [e.textContent, e.classList.contains('oi-sk')])") == [["$10.500", False]]
        nets = p.evaluate(NETS)
        assert nets.count("test") <= 1 and nets.count("main") == 1
        p.close()
    finally:
        srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_a_column_redrawn_keeps_its_rows_at_mainnet_s_prices(tmp_path, sdk_types, browser):
    """Codex's adversarial review: sorting the column draws its rows again (its script, `columns.data`'s `net`) — on
    Mainnet's prices as the server drew them, never Testnet skeletons, and still there past 15 s."""
    s = scene(tmp_path)
    _kept_columns(s.root)
    s.tn.book.mid_px["AVAX"] = None
    srv = Served(s, tmp_path)
    try:
        p = browser.new_page(viewport={"width": 1280, "height": 900})
        p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
        p.add_init_script(FAKE_WS)                                        # no tick ever
        p.clock.install(time=s.now_ms() / 1000)                           # the scene's time: its capture current
        p.goto(srv.url("avax") + "?from=0")
        p.wait_for_selector('aside.lp .row[data-net="main"]')
        p.clock.fast_forward(3_000)
        p.click('.lp [data-act="order"]')                                # the column drawn again
        p.wait_for_timeout(500)
        rows = "[...document.querySelectorAll('aside.lp .row')]"
        assert p.evaluate(f"{rows}.every(r => r.dataset.net === 'main')")
        p.clock.fast_forward(16_000)
        assert p.evaluate(f"{rows}.map(r => r.querySelector('[data-px]').textContent)").count("—") == 0
        assert p.evaluate("[...document.querySelectorAll('aside.lp .row[data-coin=\"AVAX\"] [data-px]')]"
                          ".map(e => e.textContent)") == ["$10.500"]
        p.close()
    finally:
        srv.server.shutdown()
