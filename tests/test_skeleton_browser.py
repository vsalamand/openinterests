"""THE SKELETON IN THE BROWSER (2026-10-14, `tests/test_skeleton.py` for the server): ZRO's trade page to decide, its spot
values absent from the cache, served to a headless browser whose public reads are answered by a recorded sample —

- Positioning: CVD 24h and OB depth ±5 % wait as skeletons, then show EXACTLY the server's figures for the same
  sample (`spot.live`, `trade_view.context`); a venue unreachable: « — not read », as the server says it;
- the decision panel: the status line, the leverage and the panel wait as skeletons until the desk answers;
- the CVD pane: a block of its height until its candles arrive, then the line — never an empty pane.

`SHOTS=<dir>` also writes the 400 px sequence (skeleton, then filled) of the three."""
from __future__ import annotations

import json
import os
import random
import re
import time
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.market import chart
from openinterests.app import trade_view as tv
from openinterests.app import ui
from openinterests.market.spot import live

pytestmark = pytest.mark.render
H4 = 14_400_000
SITE = "http://oi.test/"


def sample(now_ms: int) -> dict:
    """A recorded-shape sample: Binance's 4h klines (the last forming), Binance's and Coinbase's books."""
    rnd = random.Random(11)
    last = now_ms // H4 * H4
    klines = []
    for i in range(9):
        t = last - (8 - i) * H4
        q = rnd.uniform(400_000, 900_000)
        klines.append([t, "2.01", "2.09", "1.98", "2.04", "300000", t + H4 - 1, f"{q:.8f}", 1200,
                       "150000", f"{q * rnd.uniform(0.35, 0.62):.8f}", "0"])

    def book(mid, n, step, extra=()):
        bids = [[f"{mid * (1 - step * (k + 1)):.4f}", f"{rnd.uniform(5, 4000):.2f}", *extra] for k in range(n)]
        asks = [[f"{mid * (1 + step * (k + 1)):.4f}", f"{rnd.uniform(5, 4000):.2f}", *extra] for k in range(n)]
        return {"bids": bids, "asks": asks}
    return {"klines": klines, "binance": book(2.0462, 1000, 0.0001), "coinbase": book(2.0458, 600, 0.0002, (1,))}


def answer(s, url):
    if "klines" in url:
        return s["klines"] if "limit=8" in url else [k for k in s["klines"]]
    return s["binance"] if "api/v3/depth" in url else s["coinbase"]


def server_cells(s, now_ms):
    """The server's own CVD and OB cells for the same sample (`spot.live` read, then `trade_view.context`)."""
    got = live.read("/nonexistent", ["ZRO"], now_ms=now_ms, get=lambda u: answer(s, u), cache=False)["ZRO"]
    html = tv.context(got, None, venues="Binance, Coinbase", at_ms=now_ms, now_ms=now_ms)
    cells = re.findall(r"<span>([^<]+)</span><b class=\"([^\"]*)\">(.*?)</b></div>", html)
    return {name: (cls, inner) for name, cls, inner in cells}


class Site:
    def __init__(self, pw, tmp_path, *, hold=(), fail=()):
        from tests.test_trade_page_conditions_reference import LAST, _scene
        #: ZRO's kept 4h candles to the last close: the chart, and its CVD pane under it
        bars = [{"t": LAST - (60 - i) * H4, "o": "2.0", "h": "2.1", "l": "1.95", "c": str(D("2.0") + D(i) / 1000)}
                for i in range(60)]
        chart.save_candles(tmp_path, {"ZRO": bars}, close_ms=LAST)
        self.page_html = _scene(tmp_path)
        self.now_ms = int(time.time() * 1000)
        self.s = sample(self.now_ms)
        self.held, self.hold, self.fail = [], hold, fail
        self.b = pw.chromium.launch()
        self.p = self.b.new_page(viewport={"width": 400, "height": 1400})
        files = {"market/zro/": self.page_html, "oi.js": ui.LIVE_JS, "oi.css": ui.assets()[ui.STYLE_FILE],
                 "lwc.js": chart.library()}
        kinds = {"oi.js": "application/javascript", "lwc.js": "application/javascript", "oi.css": "text/css"}

        def site(route):
            path = route.request.url[len(SITE):]
            if path.startswith("api/state"):
                return self._maybe("state", route)
            body = files.get(path)
            if body is None:
                return route.fulfill(status=404, body="")
            route.fulfill(status=200, content_type=kinds.get(path, "text/html"), body=body)
        self.p.route(SITE + "**", site)
        self.p.route(re.compile(r"https://(data-api\.binance\.vision|api\.exchange\.coinbase\.com)/.*"),
                     lambda r: self._maybe("spot", r))
        self.p.route(re.compile(r"https://(fonts|app\.hyperliquid).*"), lambda r: r.abort())
        self.p.route_web_socket(re.compile(r"wss://.*"), lambda ws: None)            # no tick: a sealed stream

    def _maybe(self, kind, route):
        if kind in self.hold:
            self.held.append((kind, route))
        else:
            self._answer(kind, route)

    def _answer(self, kind, route):
        url = route.request.url
        if kind in self.fail:
            return route.fulfill(status=503, body="down")
        if kind == "state":
            return route.fulfill(status=200, content_type="application/json",
                                 body=json.dumps({"panel": "to_decide", "lev": "5", "quote": {"id": "q1"}}))
        route.fulfill(status=200, content_type="application/json", headers={"Access-Control-Allow-Origin": "*"},
                      body=json.dumps(answer(self.s, url)))

    def release(self):
        self.hold = ()
        for kind, route in self.held:
            self._answer(kind, route)
        self.held = []

    def open(self):
        self.p.goto(SITE + "market/zro/")
        self.p.wait_for_timeout(300)
        return self.p

    def shot(self, name, selector):
        out = os.environ.get("SHOTS")
        if out:
            Path(out).mkdir(parents=True, exist_ok=True)
            self.p.locator(selector).first.screenshot(path=str(Path(out) / f"{name}.png"))

    def close(self):
        self.b.close()


def _cell(p, label):
    return p.evaluate("""(l) => { const s = [...document.querySelectorAll('.ctx .row4 > div > span')]
        .find(x => x.textContent === l); const b = s.nextElementSibling;
        return [b.className, b.innerHTML, b.getAttribute('aria-busy')]; }""", label)


@pytest.mark.journey
def test_positioning_waits_then_shows_the_server_s_figures(tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as pw:
        site = Site(pw, tmp_path, hold=("spot", "state"))
        p = site.open()
        assert _cell(p, "CVD 24h") == ["oi-sk", "", "true"] and _cell(p, "OB depth ±5%") == ["oi-sk", "", "true"]
        assert p.evaluate("getComputedStyle(document.querySelector('.ctx .oi-sk')).animationName") == "oisk"
        p.wait_for_timeout(500)
        site.shot("1-positioning-skeleton", ".ctx")
        site.release()
        p.wait_for_function("!document.querySelector('.ctx .oi-sk')")
        cvd, book = _cell(p, "CVD 24h"), _cell(p, "OB depth ±5%")
        site.shot("2-positioning-filled", ".ctx")
        site.close()
    want = server_cells(site.s, site.now_ms)
    assert (cvd[0], cvd[1]) == want["CVD 24h"] and cvd[2] is None
    assert (book[0], book[1]) == want["OB depth ±5%"]


def test_a_venue_down_says_not_read_as_the_server_does(tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as pw:
        site = Site(pw, tmp_path, fail=("spot",))
        p = site.open()
        p.wait_for_function("!document.querySelector('.ctx .oi-sk')")
        assert _cell(p, "CVD 24h")[:2] == ["abs", "— not read"] and _cell(p, "OB depth ±5%")[:2] == ["abs", "— not read"]
        p.wait_for_function("document.getElementById('oicvd').hidden")             # the pane hidden, as before
        assert not p.evaluate("document.getElementById('oicvd').classList.contains('oi-sk')")
        site.close()


def test_the_decision_panel_waits_as_a_skeleton_until_the_desk_answers(tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as pw:
        site = Site(pw, tmp_path, hold=("state",))
        p = site.open()
        assert p.evaluate("document.getElementById('oistatus').classList.contains('oi-sk')")
        assert p.evaluate("document.querySelector('[data-lev]').classList.contains('oi-sk')")
        assert p.evaluate("!!document.querySelector('#oidecide .oi-sk')")
        assert "Reading" not in p.inner_text(".v6")
        site.shot("3-decision-skeleton", ".v6 .dside")
        site.shot("3a-status-skeleton", ".v6 .dh")
        site.release()
        p.wait_for_function("!document.querySelector('.v6 .tb .oi-sk, #oistatus.oi-sk')")
        assert p.inner_text("#oistatus") == "" and p.inner_text("[data-lev]") == "5× isolated"
        assert p.inner_text("#oidecide button") == "Review order"
        site.shot("4-decision-filled", ".v6 .dside")
        site.shot("4a-status-filled", ".v6 .dh")
        site.close()


def test_the_decision_panel_s_failure_is_said_never_a_skeleton_left(tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as pw:
        site = Site(pw, tmp_path, fail=("state",))
        p = site.open()
        p.wait_for_function("!document.querySelector('.v6 .tb .oi-sk, #oistatus.oi-sk')")
        assert p.inner_text("[data-lev]") == "—"
        assert "unavailable" in p.inner_text("#oistatus")
        site.close()


def test_the_cvd_pane_waits_as_a_block_of_its_height_then_draws(tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as pw:
        site = Site(pw, tmp_path, hold=("spot",))
        p = site.open()
        assert p.evaluate("(() => { const e = document.getElementById('oicvd');"
                          " return e.classList.contains('oi-sk') && !e.hidden && e.offsetHeight >= 80; })()")
        site.shot("5-cvd-pane-skeleton", ".dchart")
        #: THE SPOT SAMPLE ON THE CHART'S OWN GRID: the pane draws only the CVD points under the price chart's bars (they
        #: share their times since the chart reads its kept candles, framed on LAST) — a sample built on the wall clock
        #: shares none, and the pane rightly stays hidden. The guarantee is unchanged: a block of its height, then a draw.
        from tests.test_trade_page_conditions_reference import LAST
        site.s = sample(LAST)
        site.release()
        p.wait_for_function("(() => { const e = document.getElementById('oicvd');"
                            " return !e.classList.contains('oi-sk') && !!e.querySelector('canvas'); })()")
        p.wait_for_timeout(300)
        site.shot("6-cvd-pane-filled", ".dchart")
        site.close()


def test_the_browser_s_formula_is_the_server_s_on_edge_samples():
    """The figures the page computes (`oiSpot`) against the server's, on samples whose rounding sits near a half."""
    playwright = pytest.importorskip("playwright.sync_api")
    from openinterests.app.market_page import money_signed
    xs = ["-6000000", "349749.99", "812.4", "999.5", "-1234567.8", "0", "1049999"]
    with playwright.sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page()
        p.set_content(f"<script>{ui.LIVE_JS}</script>")
        got = p.evaluate("(xs) => xs.map(x => oiSpot.msig(+x))", xs)
        b.close()
    assert got == [money_signed(D(x)) for x in xs]
