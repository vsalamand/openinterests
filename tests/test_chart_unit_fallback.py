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


@pytest.mark.parametrize("first", ["4h", "15m"])
def test_the_fallback_to_mainnet_never_takes_the_kept_unit(tmp_path, sdk_types, browser, first):
    """The kept 15m opened on a Testnet page whose candles are refused: whichever refused Testnet read comes back first,
    the kept unit stays 15m and 15m is read on Mainnet. Failed before the fix when 4h came back first (the nightly's
    state, exactly)."""
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p = _page(browser)
    reads = Reads(p, serve=False, hold=[(TESTNET, "4h"), (TESTNET, "15m")])
    p.add_init_script("try{localStorage.setItem('oi.tf','15m')}catch(e){}")
    p.goto(srv.url())
    reads.wait_held(p, (TESTNET, "4h"), (TESTNET, "15m"))
    reads.release((TESTNET, first))
    p.wait_for_timeout(400)
    reads.release((TESTNET, "15m" if first == "4h" else "4h"))
    p.wait_for_timeout(600)
    state = p.evaluate(STATE)
    assert state["kept"] == "15m", (state, reads.seen)
    assert (MAINNET, "15m") in reads.seen, (state, reads.seen)
    srv.server.shutdown()


def test_the_fallback_s_unit_is_drawn_when_mainnet_answers(tmp_path, sdk_types, browser):
    """The same page, Mainnet answering: the kept 15m is drawn from Mainnet's candles, its tab on — whichever order."""
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p = _page(browser)
    reads = Reads(p, serve=True, hold=[(TESTNET, "4h"), (TESTNET, "15m")])
    p.add_init_script("try{localStorage.setItem('oi.tf','15m')}catch(e){}")
    p.goto(srv.url())
    reads.wait_held(p, (TESTNET, "4h"), (TESTNET, "15m"))
    reads.release((TESTNET, "4h"), serve=False)
    p.wait_for_timeout(400)
    reads.release((TESTNET, "15m"), serve=False)
    p.wait_for_function("() => (document.getElementById('oichart').oiChart || {}).oiTfS === 900")
    state = p.evaluate(STATE)
    assert "15m:on" in state["tabs"] and state["kept"] == "15m", (state, reads.seen)
    srv.server.shutdown()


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


def test_a_late_refusal_makes_the_whole_chart_mainnet_s(tmp_path, sdk_types, browser):
    """Codex's adversarial review of 781223a9: 1H chosen, its Testnet read slow; 1D chosen and drawn from Testnet; 1H's
    read then refused. A refused Testnet read makes the chart Mainnet's (ZEC, 2026-10-16) — the unit shown is read
    again on Mainnet at once, never Testnet's candles left under Mainnet's minute and prices."""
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
    assert p.evaluate(STATE)["close"] == 10.3                                     # Testnet's, drawn
    reads.release((TESTNET, "1h"), serve=False)
    p.wait_for_timeout(800)
    state = p.evaluate(STATE)
    assert state["drawn"] == 86400 and "1d:on" in state["tabs"] and state["close"] == 20.3, (state, reads.seen)
    assert (MAINNET, "1d") in reads.seen, reads.seen
    srv.server.shutdown()


def test_the_testnet_chart_is_retired_at_the_switch_even_if_mainnet_never_answers(tmp_path, sdk_types, browser):
    """Codex's adversarial review of 16a1aba0: at the switch to Mainnet the Testnet chart stayed drawn until Mainnet
    answered — for ever if Mainnet hung or refused, its minute refresh and prices Mainnet's. It is retired at once."""
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p = _page(browser)
    reads = Reads(p, serve=True, hold=[(TESTNET, "1h"), (MAINNET, "1d")], still=True)
    p.goto(srv.url())
    p.wait_for_function("() => (document.getElementById('oichart').oiChart || {}).oiTfS === 14400")
    p.click('#oitf [data-tf="1h"]')
    reads.wait_held(p, (TESTNET, "1h"))
    p.click('#oitf [data-tf="1d"]')
    p.wait_for_function("() => (document.getElementById('oichart').oiChart || {}).oiTfS === 86400")
    reads.release((TESTNET, "1h"), serve=False)
    reads.wait_held(p, (MAINNET, "1d"))
    assert p.evaluate(STATE)["close"] != 10.3, p.evaluate(STATE)               # Testnet's candles gone at once
    reads.release((MAINNET, "1d"), serve=False)
    p.wait_for_timeout(600)
    state = p.evaluate(STATE)
    assert state["close"] != 10.3, state                                      # and never back
    #: THE TAB SAYS THE UNIT DRAWN (Codex's adversarial review of cc6e1673: 1D on, 4H drawn), the minute's refresh too
    on = [t.split(":")[0] for t in state["tabs"] if t.endswith(" on") or t.endswith(":on")]
    assert state["drawn"] is None or on == [{900: "15m", 3600: "1h", 14400: "4h", 86400: "1d", 604800: "1w"}[state["drawn"]]], state
    srv.server.shutdown()


def test_a_testnet_read_ahead_never_answers_for_mainnet(tmp_path, sdk_types, browser):
    """Codex's adversarial review of 16a1aba0: a unit read ahead on Testnet, answering after the switch, was kept as
    Mainnet's and drawn as such when chosen. It is kept as Testnet's: the unit chosen is read on Mainnet."""
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p = _page(browser)
    reads = Reads(p, serve=True, hold=[(TESTNET, "1h"), (TESTNET, "1w")])
    p.goto(srv.url())
    p.wait_for_function("() => (document.getElementById('oichart').oiChart || {}).oiTfS === 14400")
    p.click('#oitf [data-tf="1h"]')
    reads.wait_held(p, (TESTNET, "1h"), (TESTNET, "1w"))                       # 1W read ahead, held
    reads.release((TESTNET, "1h"), serve=False)                                # the switch
    p.wait_for_function("() => (document.getElementById('oichart').oiChart || {}).oiTfS === 3600")
    reads.release((TESTNET, "1w"))                                             # Testnet's 1W, late
    p.wait_for_timeout(400)
    p.click('#oitf [data-tf="1w"]')
    p.wait_for_function("() => (document.getElementById('oichart').oiChart || {}).oiTfS === 604800")
    state = p.evaluate(STATE)
    assert state["close"] == 20.3 and (MAINNET, "1w") in reads.seen, (state, reads.seen)
    srv.server.shutdown()


def test_an_obsolete_refusal_never_cancels_the_same_unit_chosen_again(tmp_path, sdk_types, browser):
    """Codex's adversarial review of a80645c4: on Mainnet, 1H chosen (held), 1D drawn, 1H chosen again (held); the first
    1H refused before the second answers — it put 1D back, and the second 1H's candles were then dropped. Each choice
    is its own: the obsolete refusal is ignored, the latest 1H drawn."""
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p = _page(browser)
    reads = Reads(p, serve=True, refuse=[TESTNET], hold=[(MAINNET, "1h"), (MAINNET, "1h")], still=True)
    p.goto(srv.url())
    p.wait_for_function("() => { const c = document.getElementById('oichart').oiChart, d = c && c.oiSeries.data();"
                        " return c && c.oiTfS === 14400 && d.length && d[0].close === 20.3; }")
    p.click('#oitf [data-tf="1h"]')
    reads.wait_held(p, (MAINNET, "1h"))
    p.click('#oitf [data-tf="1d"]')
    p.wait_for_function("() => (document.getElementById('oichart').oiChart || {}).oiTfS === 86400")
    p.click('#oitf [data-tf="1h"]')
    reads.wait_held(p, (MAINNET, "1h"), count=2)
    reads.release((MAINNET, "1h"), serve=False)                                # the first 1H, refused late
    p.wait_for_timeout(300)
    reads.release((MAINNET, "1h"))                                             # the second, its candles
    p.wait_for_timeout(500)
    state = p.evaluate(STATE)
    assert state["drawn"] == 3600 and state["kept"] == "1h", (state, reads.seen)
    assert [t for t in state["tabs"] if t.endswith("on")] in (["1h:on"], ["1h:off on"]), state
    srv.server.shutdown()


def test_an_obsolete_answer_never_overwrites_newer_candles_kept(tmp_path, sdk_types, browser):
    """Codex's adversarial review of fad88452: 1H, 1D, 1H again; the second 1H answering first, then the first — the
    obsolete candles replaced the newer ones kept, and 1H chosen once more drew them. The unit keeps the latest sent."""
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p = _page(browser)
    reads = Reads(p, serve=True, refuse=[TESTNET], hold=[(MAINNET, "1h"), (MAINNET, "1h")], still=True)
    p.goto(srv.url())
    p.wait_for_function("() => (document.getElementById('oichart').oiChart || {}).oiTfS === 14400")
    p.click('#oitf [data-tf="1h"]')
    reads.wait_held(p, (MAINNET, "1h"))
    p.click('#oitf [data-tf="1d"]')
    p.wait_for_function("() => (document.getElementById('oichart').oiChart || {}).oiTfS === 86400")
    p.click('#oitf [data-tf="1h"]')
    reads.wait_held(p, (MAINNET, "1h"), count=2)
    first, second = reads.held[(MAINNET, "1h")]
    reads.closes = {id(first[0]): "100", id(second[0]): "200"}
    reads.held[(MAINNET, "1h")] = [second, first]                              # the second answers first
    reads.release((MAINNET, "1h"))
    p.wait_for_function("() => (document.getElementById('oichart').oiChart || {}).oiTfS === 3600")
    reads.release((MAINNET, "1h"))                                             # then the obsolete first
    p.wait_for_timeout(300)
    p.click('#oitf [data-tf="1d"]')
    p.wait_for_function("() => (document.getElementById('oichart').oiChart || {}).oiTfS === 86400")
    p.click('#oitf [data-tf="1h"]')
    p.wait_for_function("() => (document.getElementById('oichart').oiChart || {}).oiTfS === 3600")
    assert p.evaluate(STATE)["close"] == 200, p.evaluate(STATE)
    srv.server.shutdown()
