"""THE CHART'S UNIT IS THE USER'S, WHATEVER THE ORDER ITS READS COME BACK IN (issue #1345, cause established 2026-11-16 from
the state the nightly lane captured: `tabs ['15m:off', '1h:', '4h:off on']`, `kept '4h'`).

On a Testnet page whose Testnet candles are refused or empty, each read falls back to Mainnet (« A NETWORK WITHOUT
CANDLES FOR THIS MARKET IS NO CHART », ZEC, 2026-10-16). That fallback clicked the tab again: the page's unit listener
took the click for the user's choice and the kept unit became 4h; and a unit whose Testnet read failed after the switch
was never read on Mainnet. A read that comes back late — candles or refusal — never replaces the unit chosen since.
Each test holds the reads and lets them come back in a set order: the order, not a delay, is what decided."""
from __future__ import annotations

import json
import re

import pytest

from tests.test_asset_page import Served, browser, scene  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

TESTNET, MAINNET = "api.hyperliquid-testnet.xyz", "api.hyperliquid.xyz"
SEC = {"15m": 900, "1h": 3600, "4h": 14400, "1d": 86400, "1w": 604800}


def candles(body: dict, close: str = "10.3") -> list:
    """Hyperliquid's `candleSnapshot` answer for the request: one candle per unit up to its end, 160 at most."""
    req = body["req"]
    sec = SEC[req["interval"]]
    end = req["endTime"] // 1000 // sec * sec
    start = max(req["startTime"] // 1000 // sec * sec, end - 159 * sec)
    return [{"t": t * 1000, "T": (t + sec) * 1000 - 1, "s": req["coin"], "i": req["interval"], "o": "10.0", "h": "10.6",
             "l": "9.6", "c": close, "v": "1000", "n": 10} for t in range(start, end + 1, sec)]


class Reads:
    """Every Hyperliquid candle read the page sends: answered (`serve`), refused, or held until the test lets it go."""

    def __init__(self, page, *, serve: bool, hold=(), refuse=(), still=False):
        #: `hold`: the reads held, a key twice for its first two; `refuse`: the hosts whose every read is refused;
        #: `still`: THE READS AHEAD KEPT OUT (the nightly lane, 2026-11-16: on a slower machine the chart's reads ahead,
        #: from 1.2 s, took the place of the reads a test holds) — their first, 15m, never answered: they go one after
        #: the other, so none follows
        self.serve, self.hold, self.held, self.seen, self.refuse = serve, list(hold), {}, [], set(refuse)
        self.still = {(TESTNET, "15m"), (MAINNET, "15m")} if still else set()
        self.closes = {}
        page.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), self._on)

    def _on(self, route):
        req = route.request
        try:
            body = json.loads(req.post_data or "{}")
        except ValueError:
            body = {}
        unit = (body.get("req") or {}).get("interval") if body.get("type") == "candleSnapshot" else None
        if unit is None:
            return route.abort()
        host = req.url.split("/")[2]
        self.seen.append((host, unit))
        key = (host, unit)
        if key in self.still:
            return None
        if key in self.hold:
            self.hold.remove(key)
            self.held.setdefault(key, []).append((route, body))
            return None
        return self._answer(route, body, serve=False if host in self.refuse else None)

    def _answer(self, route, body, *, serve=None):
        if self.serve if serve is None else serve:
            #: EACH NETWORK ITS OWN CLOSE, to tell whose candles a chart draws
            close = "10.3" if TESTNET in route.request.url else "20.3"
            if self.closes:                                                    # each answer its own, in sending order
                close = self.closes.get(id(route), close)
            return route.fulfill(status=200, content_type="application/json", body=json.dumps(candles(body, close)))
        return route.abort()

    def release(self, key, *, serve=None):
        route, body = self.held[key].pop(0)
        if not self.held[key]:
            del self.held[key]
        self._answer(route, body, serve=serve)

    def wait_held(self, page, *keys, count=1):
        for _ in range(100):
            if all(len(self.held.get(k, ())) >= count for k in keys):
                return
            page.wait_for_timeout(50)
        raise AssertionError(f"never sent: {[k for k in keys if k not in self.held]}; sent {self.seen}")


STATE = """() => ({tabs: [...document.querySelectorAll('#oitf [data-tf]')].map(b => b.dataset.tf + ':' + b.className),
  kept: (() => { try { return localStorage.getItem('oi.tf'); } catch (e) { return 'unreadable'; } })(),
  drawn: (document.getElementById('oichart').oiChart || {}).oiTfS || null,
  //: THE NETWORK SAID BY THE FIRST CANDLE: the live price moves the last one (the nightly lane, 2026-11-16: 7.1011)
  close: (() => { const c = document.getElementById('oichart').oiChart, d = c && c.oiSeries.data();
                  return d && d.length ? d[0].close : null; })()})"""


def _page(browser, mobile=False):
    return browser.new_page(viewport={"width": 400, "height": 860} if mobile else {"width": 1280, "height": 900},
                            is_mobile=mobile, has_touch=mobile)


@pytest.mark.parametrize("late", ["candles", "refused"])
def test_a_late_read_never_replaces_the_unit_chosen_since(tmp_path, sdk_types, browser, late):
    """1H chosen, its read slow; 1D chosen meanwhile and drawn. 1H's read coming back — its candles, or a refusal and
    its fallback — leaves 1D chosen and drawn. Before the fix the late candles drew 1H under the 1D tab, and the late
    refusal's fallback clicked 1H again."""
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p = _page(browser)
    reads = Reads(p, serve=True, hold=[(TESTNET, "1h")], still=True)
    p.goto(srv.url())
    p.wait_for_function("() => (document.getElementById('oichart').oiChart || {}).oiTfS === 14400")
    p.click('#oitf [data-tf="1h"]')
    reads.wait_held(p, (TESTNET, "1h"))
    p.click('#oitf [data-tf="1d"]')
    p.wait_for_function("() => (document.getElementById('oichart').oiChart || {}).oiTfS === 86400")
    reads.release((TESTNET, "1h"), serve=late == "candles")
    p.wait_for_timeout(800)
    state = p.evaluate(STATE)
    assert "1d:on" in state["tabs"] and "1h:on" not in state["tabs"], (state, reads.seen)
    assert state["drawn"] == 86400 and state["kept"] == "1d", (state, reads.seen)
    srv.server.shutdown()


def test_a_unit_read_minutes_ago_is_drawn_at_once_its_new_candles_read_after(tmp_path, sdk_types, browser):
    """Vincent, 2026-12-09: « quand je passe d'un time frame à un autre, est-ce que c'est possible que ce soit beaucoup
    plus rapide ? Parce que là, il faut quand même attendre 3, 4 secondes ». A unit read more than five minutes ago was
    read again whole (5,000 candles) before it was drawn: on a page left open, every switch waited for it. Its kept
    candles are drawn at once, as TradingView does; the read of the candles since follows."""
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p = _page(browser)
    reads = Reads(p, serve=True, still=True)
    p.goto(srv.url())
    p.wait_for_function("() => (document.getElementById('oichart').oiChart || {}).oiTfS === 14400")
    p.click('#oitf [data-tf="1h"]')
    p.wait_for_function("() => (document.getElementById('oichart').oiChart || {}).oiTfS === 3600")
    p.click('#oitf [data-tf="4h"]')
    p.wait_for_function("() => (document.getElementById('oichart').oiChart || {}).oiTfS === 14400")
    #: THREE HOURS LATER, Hyperliquid's answers held
    p.evaluate("(() => { const n = Date.now.bind(Date); Date.now = () => n() + 10800000; })()")
    reads.hold += [(TESTNET, "1h")] * 2
    p.click('#oitf [data-tf="1h"]')
    p.wait_for_function("() => (document.getElementById('oichart').oiChart || {}).oiTfS === 3600", timeout=1500)
    reads.wait_held(p, (TESTNET, "1h"))
    #: THEN READ WHOLE AND DRAWN AGAIN (review of 6f83443b): every hour up to the one forming, none missing, in view —
    #: a live price coming while the read is held opens the hour forming, never leaving the hours before it out
    p.evaluate("['test', 'main'].forEach(n => document.dispatchEvent(new CustomEvent('oi-mid',"
               " {detail: {net: n, mids: {AVAX: '10.1'}}})))")
    for key in [k for k in list(reads.held) for _ in reads.held[k]]:
        reads.release(key)
    p.wait_for_function("""() => { const c = document.getElementById('oichart').oiChart, d = c && c.oiSeries.data();
      return d && d.length > 1 && d[d.length - 1].time === Math.floor(Date.now() / 3600000) * 3600
        && d.slice(1).every((k, i) => k.time - d[i].time === 3600); }""", timeout=5000)
    got = p.evaluate("""() => { const c = document.getElementById('oichart').oiChart, d = c.oiSeries.data();
      return {gaps: d.slice(1).filter((k, i) => k.time - d[i].time !== 3600).length,
              x: c.timeScale().logicalToCoordinate(d.length - 1), w: c.timeScale().width()}; }""")
    assert got["gaps"] == 0 and 0 < got["x"] < got["w"], got
    srv.server.shutdown()
