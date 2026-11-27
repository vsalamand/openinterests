"""A NETWORK WITHOUT CANDLES FOR A MARKET IS NO CHART: THE CHART IS MAINNET'S, NAMED SO (Vincent, 2026-10-16, ZEC 4H:
the chart's surface empty, its watermark alone). ZEC is listed on Testnet (its mark 138.65 beside Mainnet's 1,210)
but Testnet's `candleSnapshot` answers `[]` at every timeframe (15m, 1h, 4h, 1d — read 2026-10-16): the page read
its network's candles, drew none, and fell back to Mainnet's only on a failed read, never on an empty one.

One rule for every market: Testnet's answer empty or unread, the chart draws Mainnet's candles — the kept 4h ones,
else Mainnet's read — and its watermark names Hyperliquid (Mainnet), never « Hyperliquid Testnet »."""
from __future__ import annotations

import json

import pytest

from openinterests.market import chart
from openinterests.app import market_page as market

pytestmark = pytest.mark.render
H4 = 14400
LAST = 1792123200                                   # 16 Oct 2026 04:00 UTC, a 4h close
TEST, MAIN = "https://api.hyperliquid-testnet.xyz/info", "https://api.hyperliquid.xyz/info"


def payload(n=240):
    bars = [{"time": LAST - (n - i) * H4, "open": 1200.0, "high": 1230.0, "low": 1180.0, "close": 1210.3}
            for i in range(n)]
    return {"coin": "ZEC", "mode": "pre", "bars": bars, "tf": "4H", "tf_s": H4, "stop": 1075.9, "target": 1497.1,
            "target_kind": "2 R", "entry": 1210.3, "entry_label": "Plan price", "limit": 1216.3, "from": LAST,
            "dec": 1, "levels": [], "keys": [], "abc": [], "open_tf": "4h", "net": "test",
            "held": [{"price": 1216.3, "title": "Entry", "color": "#58a6ff"}]}


def candles(req, sec, px="1210"):
    return [{"t": t * 1000, "o": px, "h": px, "l": px, "c": px}
            for t in range(req["startTime"] // 1000 // sec * sec, req["endTime"] // 1000, sec)][-160:]


def run(p, *, test_answer, click=None):
    playwright = pytest.importorskip("playwright.sync_api")
    asked = []

    def info(net):
        def serve(route):
            req = json.loads(route.request.post_data)["req"]
            asked.append((net, req["interval"]))
            sec = dict((tf, s) for _, tf, s in chart.TIMEFRAMES)[req["interval"]]
            body = (candles(req, sec) if net == "main" else test_answer)
            route.fulfill(status=200, content_type="application/json", body=json.dumps(body))
        return serve
    with playwright.sync_playwright() as pw:
        b = pw.chromium.launch()
        try:
            page = b.new_page(viewport={"width": 1280, "height": 900})
            page.route(TEST, info("test"))
            page.route(MAIN, info("main"))
            page.route("**/data-api.binance.vision/**", lambda r: r.abort())
            page.route("**/lwc.js", lambda r: r.fulfill(status=200, content_type="application/javascript",
                                                        body=chart.library()))
            page.set_content(f'<!doctype html><base href="http://localhost/">{market.chart_html(p)}')
            page.wait_for_function("document.getElementById('oichart').oiChart")
            if click:
                page.click(f"#oitf button[data-tf='{click}']")
            page.wait_for_function("document.getElementById('oichart').oiChart.oiSeries.data().length > 0",
                                   timeout=5000)
            got = page.evaluate("(function () { var c = document.getElementById('oichart').oiChart;"
                                " return {n: c.oiSeries.data().length, net: c.oiNet}; })()")
        finally:
            b.close()
    return got, asked


@pytest.mark.parametrize("answer", [[], {"error": "unknown coin"}])
def test_testnet_without_candles_draws_mainnet_s_kept_4h_named_mainnet(answer):
    got, asked = run(payload(), test_answer=answer)
    assert ("test", "4h") in asked                      # Testnet's own candles asked first
    #: then Mainnet's kept candles, named Mainnet — completed by Mainnet's 4h history (2026-11-25: 160 served here)
    assert got["net"] == "main" and got["n"] >= 240, got


def test_testnet_without_candles_reads_mainnet_at_another_timeframe():
    got, asked = run(payload(), test_answer=[], click="1h")
    assert asked[-1] == ("main", "1h") and got["n"] > 0 and got["net"] == "main"


def test_testnet_with_candles_keeps_testnet_s():
    """Unchanged: a market Testnet trades draws Testnet's candles, named Testnet."""
    got, asked = run(payload(), test_answer=[{"t": (LAST - k * H4) * 1000, "o": "138", "h": "139", "l": "137",
                                              "c": "138.6"} for k in range(30, 0, -1)])
    assert got == {"n": 30, "net": "test"} and ("main", "4h") not in asked
