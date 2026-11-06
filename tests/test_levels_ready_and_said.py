"""THE PROPOSED PRICES READY AND SAID (Vincent's test, 2026-11-06): the Stop and Target windows of ZEC were empty — no
4H candle of ZEC on Testnet, its reasons kept but never shown; the levels are read at the page's opening, yet the window
asked them again; the chart read its candles again at each unit. And « Cancelled if Target or stop first »: removed."""
from __future__ import annotations

import json
import re

from tests.test_asset_chart_in_place import _candles
from tests.test_asset_page import Served, browser, scene, text  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def test_a_market_without_candles_says_so_in_its_windows(tmp_path, sdk_types):
    from openinterests.research.strategies import manual_assist
    s = scene(tmp_path)
    real = s.desk.service._testnet_info
    def info(body):
        return [] if body.get("type") == "candleSnapshot" else real(body)
    levels = manual_assist.assisted(s.root, post=info, clock=lambda: s.now_ms() / 1000)
    got = levels({"coin": "AVAX", "unit": "4h"})
    assert not got["entry"] and not got["stop"] and not got["target"]
    assert got["unknown"]["*"] == "No 4H candles for AVAX", got["unknown"]


def test_no_cancelled_if_line_in_the_block(tmp_path, sdk_types):
    """Vincent, 2026-11-06, on « Cancelled if Target or stop first »: « supprime ça » — the rule stays the trader's."""
    from openinterests.research.momentum_breakout import asset_page
    from tests.test_asset_page import _confirmed
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    assert "Cancelled if" not in asset_page.panel(s.desk.asset("AVAX"))
    _confirmed(s)
    assert "Cancelled if" not in asset_page.panel(s.desk.asset("AVAX"))


def _levels_body(stop="9.50", target="13.00"):
    def opt(name, price):
        return {"name": name, "price": price, "words": f"{name} {price}", "unit": "4h", "close_ms": 0}
    return {"entry": [], "stop": [opt("Swing low", stop)], "target": [opt("Prior high", target)], "unknown": {},
            "unit": "4h", "chosen": {}}


def test_the_windows_open_on_the_levels_read_at_the_page_s_opening(tmp_path, sdk_types, browser):
    """Read once at the opening, shown at once: Stop then Target open on that answer, no read of their own; a change of
    the preparation (its side, its stop) reads them again."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"stop": "10", "target": "12"})
    _candles(s)
    asked = []
    srv = Served(s, tmp_path, assisted=lambda b: (asked.append(b), _levels_body())[1])
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.wait_for_function("() => true")
    for _ in range(50):
        if asked:
            break
        p.wait_for_timeout(100)
    p.wait_for_timeout(300)
    n = len(asked)
    assert n == 1, asked
    p.click('[data-menu="stop"]')
    p.wait_for_selector('.pm.full [data-pr="9.50"]', timeout=3000)
    p.click(".pm.full .x")
    p.click('[data-menu="target"]')
    p.wait_for_selector('.pm.full [data-pr="13.00"]', timeout=3000)
    p.click(".pm.full .x")
    assert len(asked) == n                                   # no read of their own
    p.click('[data-set="direction"][data-v="short"]')
    p.wait_for_function("() => !document.getElementById('oiprep').hasAttribute('aria-busy')")
    p.click('[data-menu="stop"]')
    p.wait_for_selector('.pm.full [data-pr]', timeout=3000)
    assert len(asked) > n                                    # the preparation changed: read again
    srv.server.shutdown()


def test_a_unit_read_once_is_drawn_again_without_a_read(tmp_path, sdk_types, browser):
    """The chart reads each unit's candles once, the others after the page shows: a unit chosen is drawn from them at
    once; the minute's read brings it up to date."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"stop": "10", "target": "12"})
    _candles(s)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    now = s.now_ms()
    reads = []
    def info(route):
        body = json.loads(route.request.post_data or "{}")
        if body.get("type") != "candleSnapshot":
            return route.abort()
        req = body["req"]
        reads.append(req["interval"])
        step = {"15m": 900_000, "1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000, "1w": 604_800_000}[req["interval"]]
        t0 = now // step * step
        rows = [{"t": t0 - (60 - i) * step, "T": t0 - (59 - i) * step - 1, "o": "10", "h": "10.5", "l": "9.8",
                 "c": "10.2", "v": "1", "i": req["interval"], "s": "AVAX", "n": 1} for i in range(60)]
        return route.fulfill(status=200, content_type="application/json", body=json.dumps(rows))
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.route(re.compile(r"^https://api\.hyperliquid(-testnet)?\.xyz/info$"), info)
    p.goto(srv.url())
    p.wait_for_function("() => (window.oiCharts || []).length > 0", timeout=15000)
    for _ in range(80):                                       # the other units read after the page shows
        if {"15m", "1h", "1d", "1w"} <= set(reads):
            break
        p.wait_for_timeout(100)
    assert {"15m", "1h", "1d", "1w"} <= set(reads), reads
    n = len(reads)
    p.click('#oitf [data-tf="1h"]')
    p.wait_for_selector('#oitf [data-tf="1h"].on')
    p.wait_for_function("() => document.getElementById('oichart').oiChart.oiTfS === 3600", timeout=1000)
    assert reads[n:] in ([], ["1h"])                          # drawn from what was read; at most its catch-up
    srv.server.shutdown()


def test_a_change_of_side_empties_the_prices_of_the_other_side(tmp_path, sdk_types):
    """Vincent, 2026-11-06 (HYPE: a short's stop and Target kept under « Market buy », the chart drawing a short): « tu
    resets les champs quand on passe de Long à Short ». A limit's entry, the stop and the Target belong to one side:
    changing side empties them, their origins with them; choosing the same side again keeps them."""
    from openinterests.research import manual
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"direction": "short", "kind": "limit", "entry": "10.8", "stop": "11", "stop_from": "Swing high · 4H",
                            "target": "9"})
    s.desk.prepare("AVAX", {"direction": "short"})
    assert manual.draft(s.root, "AVAX")["stop"] == "11"
    s.desk.prepare("AVAX", {"direction": "long"})
    d = manual.draft(s.root, "AVAX")
    assert d["direction"] == "long" and d["kind"] == "limit"
    assert not {"entry", "stop", "target", "stop_from", "stop_opt", "entry_from", "entry_opt"} & set(d), d
