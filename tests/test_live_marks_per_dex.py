"""A BUILDER'S MARKET'S PRICE LIVE ON EVERY PAGE (lot H3; scene S-A rehearsal, 2026-11-19: Portfolio's « Entry → Mark »
said « — » for the `scpe:SHAU` position): the browser's stream (`ui.LIVE_JS`) asks `allMids` of Hyperliquid's own dex AND
of each builder's dex a row of the page names — Hyperliquid's `allMids` frames are per dex (`{"type": "allMids", "dex":
"scpe"}`, read on Testnet 2026-11-19: `{"dex": "scpe", "mids": {"scpe:SHAU": "801.73", …}}`) —; one dex's frame never
takes another's prices away. A dex put on the page later (a part drawn in place) is asked then."""
from __future__ import annotations

import re

import pytest

from openinterests.research.momentum_breakout import ui
from tests.test_asset_page import browser  # noqa: F401 — the fixture
from tests.test_price_live_ticks import FAKE_WS

ROW = ('<div class="row" data-net="test" data-coin="{c}" data-kind="held" data-entry="{e}" data-size="1">'
       '<span data-px class="oi-sk"></span><b data-pnl></b></div>')


@pytest.mark.render
def test_a_builder_s_market_s_mark_is_streamed_from_its_own_dex_beside_hyperliquid_s(browser):
    body = ROW.format(c="AVAX", e="7") + ROW.format(c="scpe:SHAU", e="800")
    page = ui.shell("Portfolio", "Portfolio", body)
    p = browser.new_page()
    p.route(re.compile(r"^(?!http://oi\.test/).*"), lambda r: r.abort())
    p.route("http://oi.test/", lambda r: r.fulfill(status=200, content_type="text/html", body=page))
    p.route("http://oi.test/oi.js", lambda r: r.fulfill(status=200, content_type="text/javascript",
                                                         body=ui.LIVE_JS))
    p.route(re.compile(r"^http://oi\.test/(?!oi\.js$).+"), lambda r: r.fulfill(status=404, body=""))
    p.add_init_script(FAKE_WS)
    p.goto("http://oi.test/")
    p.wait_for_function("__ws.some(function (w) { return /testnet/.test(w.url) && w.sent.length >= 2; })")
    subs = p.evaluate("__ws.filter(function (w) { return /testnet/.test(w.url); })[0].sent.map(function (x) { "
                      "return x.subscription; })")
    assert {"type": "allMids"} in subs and {"type": "allMids", "dex": "scpe"} in subs
    px = "(c) => document.querySelector('[data-coin=\"' + c + '\"] [data-px]').textContent"
    p.evaluate("__push('test', {channel: 'allMids', data: {dex: 'scpe', mids: {'scpe:SHAU': '801.73'}}})")
    p.evaluate("__push('test', {channel: 'allMids', data: {mids: {AVAX: '7.0968'}}})")
    assert p.evaluate(px, "scpe:SHAU") == "$801.73" and p.evaluate(px, "AVAX") == "$7.0968"
    assert p.evaluate("document.querySelector('[data-coin=\"scpe:SHAU\"] [data-pnl]').textContent") == "+$1.73"
    #: A PART DRAWN LATER NAMING ANOTHER DEX: asked then, once
    p.evaluate("document.body.insertAdjacentHTML('beforeend', " + repr(ROW.format(c="xyz:NVDA", e="180")) + ");"
               "window.oiLive()")
    p.wait_for_function("__ws.filter(function (w) { return /testnet/.test(w.url); })[0].sent.some(function (x) { "
                        "return x.subscription.dex === 'xyz'; })")
    p.evaluate("window.oiLive()")
    assert p.evaluate("__ws.filter(function (w) { return /testnet/.test(w.url); })[0].sent.filter(function (x) { "
                      "return x.subscription.dex === 'xyz'; }).length") == 1
    p.close()
