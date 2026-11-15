"""AN ASSET'S PRICE LIVE, A ROW READ AHEAD, THE RENDER BEHIND THE PAGES (Vincent, 2026-11-15: « GO pour le prix immédiat
et vivant, le préchargement borné et la priorité basse du rendu. Je ratifie cette modification de priorité, sans
changement de priorité du négociant »):
- the browser follows the asset in view on its own context (`activeAssetCtx`, about a tick a second) beside `allMids`
  (a frame every 5 s or so) — its `midPx`, the same mid; an `allMids` frame never takes a fresher tick back;
- a pointer resting on an asset's link asks the desk to read that asset's page ahead, bounded;
- the minute's render yields the processor to the pages; the trader's priority unchanged."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests.test_asset_page import Served, browser, scene  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

ROOT = Path(__file__).resolve().parents[1]

FAKE_WS = """
window.__ws = [];
window.WebSocket = function (url) { var me = this; this.url = url; this.sent = []; __ws.push(this);
  setTimeout(function () { me.onopen && me.onopen(); }, 0); };
WebSocket.prototype.send = function (x) { this.sent.push(JSON.parse(x)); };
WebSocket.prototype.close = function () {};
window.__push = function (net, msg) { __ws.forEach(function (w) {
  if (w.url.indexOf(net === "test" ? "testnet" : "api.hyperliquid.xyz") >= 0 && w.onmessage) w.onmessage({data: JSON.stringify(msg)}); }); };
"""
HEADER = "document.querySelector('.kst [data-px]')"


@pytest.mark.render
@pytest.mark.journey
def test_the_asset_in_view_follows_its_own_ticks_an_older_snapshot_never_takes_one_back(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    try:
        p = browser.new_page(viewport={"width": 1280, "height": 900})
        p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
        p.add_init_script(FAKE_WS)
        p.goto(srv.url())
        #: ITS OWN CONTEXT, on its own network, beside allMids
        p.wait_for_function("__ws.some(function (w) { return /testnet/.test(w.url) && w.sent.length >= 2; })")
        subs = p.evaluate("__ws.filter(function (w) { return /testnet/.test(w.url); })[0].sent.map(function (x) { return x.subscription; })")
        assert {"type": "activeAssetCtx", "coin": "AVAX"} in subs and {"type": "allMids"} in subs
        p.evaluate("window.__mid = []; document.addEventListener('oi-mid', function (e) { __mid.push(e.detail); })")
        p.evaluate("__push('test', {channel: 'activeAssetCtx', data: {coin: 'AVAX', ctx: {midPx: '10.61', markPx: '10.6'}}})")
        assert p.evaluate(f"{HEADER}.textContent") == "$10.610"
        assert p.evaluate("[].map.call(document.querySelectorAll('#oiprep [data-px]'), function (e) { return e.textContent; })") == ["$10.610"]
        #: an allMids snapshot right after never takes the fresher tick back
        p.evaluate("__push('test', {channel: 'allMids', data: {mids: {AVAX: '10.40'}}})")
        assert p.evaluate(f"{HEADER}.textContent") == "$10.610"
        #: the page's price event carries the tick: the chart's last candle follows it there (`chart.py`, « oi-mid »)
        assert {"net": "test", "mids": {"AVAX": "10.61"}} in p.evaluate("__mid")
        p.close()
    finally:
        srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_a_pointer_resting_on_an_asset_s_row_reads_its_page_ahead_once(tmp_path, sdk_types, browser):
    from openinterests.research.momentum_breakout import columns
    s = scene(tmp_path)
    columns.save(s.root, {"columns": [dict(c) for c in columns.DEFAULT], "phone": 0}, at_ms=1)     # Open interest $
    columns.save_scope(s.root, {"tf": "24h", "types": [], "where": []}, at_ms=1)
    srv = Served(s, tmp_path)
    try:
        p = browser.new_page(viewport={"width": 1280, "height": 900})
        p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
        asked = []
        p.on("request", lambda r: asked.append(r.url) if "/api/warm?coin=" in r.url and "AVAX" not in r.url else None)
        p.goto(srv.url())
        row = 'aside.lp a.row[data-coin="BTC"]'
        p.wait_for_selector(row)
        p.hover(row)
        p.wait_for_timeout(400)
        assert [u.split("?")[1] for u in asked] == ["coin=BTC"]
        p.mouse.move(5, 5)
        p.hover(row)
        p.wait_for_timeout(400)
        assert len(asked) == 1                                     # the same asset again soon: never asked twice
        p.close()
    finally:
        srv.server.shutdown()


def _unit(name: str) -> dict:
    out = {}
    for line in (ROOT / "deploy" / name).read_text().splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def test_the_minute_s_render_yields_the_processor_the_trader_s_priority_unchanged():
    paper = _unit("openinterests-paper.service")
    assert paper.get("Nice") == "10" and int(paper.get("CPUWeight", "100")) < 100
    for keep in ("openinterests-momentum-trader.service", "openinterests-approval.service",
                 "openinterests-dashboard.service"):
        u = _unit(keep)
        assert "Nice" not in u and "CPUWeight" not in u, keep
