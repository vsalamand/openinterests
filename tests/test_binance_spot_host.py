"""BINANCE SPOT'S MARKET DATA FROM ITS UNRESTRICTED HOST (Vincent, 2026-11-27, « ok go »): `api.binance.com` answers
HTTP 451 « Service unavailable from a restricted location » to Mainnet's machine (Canada) and to any browser in a
restricted country, so every Binance-sourced spot figure was empty there; `data-api.binance.vision` serves the same
public /api/v3 market-data routes (klines, depth, exchangeInfo, ticker) with `Access-Control-Allow-Origin: *`
(measured 2026-11-27). Every spot read — the server's and the browser's — goes there; the pages' policy allows it."""
from __future__ import annotations

import re
from pathlib import Path

from openinterests.app import policy, ui
from openinterests.data.adapters import binance as adapter
from openinterests.market import binance, chart
from openinterests.market.spot import binance as spot_binance
from openinterests.market.spot import live

ROOT = Path(__file__).resolve().parents[1]
HOST = "https://data-api.binance.vision"
#: THE RESTRICTED HOST, never `fapi.binance.com` (Binance futures: another question, no unrestricted mirror)
RESTRICTED = re.compile(r"(?<![\w.-])api\.binance\.com")


def test_the_market_data_host_is_named_once():
    assert binance.SPOT_HOST == HOST


def test_no_code_reads_the_restricted_spot_host():
    found = []
    for top in ("src", "scripts", "deploy"):
        for p in sorted((ROOT / top).rglob("*")):
            if p.is_file() and p.suffix in (".py", ".js", ".html", ".sh", ".service", ".caddy", ".json", ".css"):
                for n, line in enumerate(p.read_text(errors="replace").splitlines(), 1):
                    if RESTRICTED.search(line):
                        found.append(f"{p.relative_to(ROOT)}:{n}")
    assert found == []


def test_the_server_s_spot_reads_go_to_the_market_data_host():
    asked = []

    def get(url, *a, **k):
        asked.append(url)
        return []
    binance.spot_rows("BTC", "1h", 0, 3_600_000, get=get)
    adapter.fetch_candles("1h", 0, 3600, symbol="BTCUSDT", market="spot", getter=get)
    adapter.fetch_depth(symbol="BTCUSDT", getter=lambda url, *a, **k: asked.append(url) or {"bids": [], "asks": []})
    assert len(asked) == 3 and all(u.startswith(f"{HOST}/api/v3/") for u in asked)
    for url in (spot_binance.KLINES, spot_binance.INFO, live.KLINES, live.DEPTH, binance.SPOT_KLINES):
        assert url.startswith(f"{HOST}/api/v3/")


def test_the_browser_s_spot_reads_go_there_and_the_pages_policy_allows_them():
    allowed = policy.CONNECT.split()
    assert f"{HOST}/api/v3/klines" in chart.CVD_JS and f"{HOST}/api/v3/klines" in ui.LIVE_JS
    assert f"{HOST}/api/v3/depth" in ui.LIVE_JS
    assert HOST in allowed and "https://api.binance.com" not in allowed
    for host in set(re.findall(r'"(https://[^/"]+)/', chart.CVD_JS + ui.LIVE_JS)):
        assert host in allowed, host
