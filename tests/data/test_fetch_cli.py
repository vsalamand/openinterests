from __future__ import annotations
import json
from pathlib import Path

from openinterests.__main__ import main

FIX = Path(__file__).resolve().parent / "fixtures"


def _load(name):
    return json.loads((FIX / name).read_text())


def _getter(url, headers=None, timeout=25):
    if "/api/v3/depth" in url:
        return _load("binance_depth.json")
    if "/openInterestHist" in url:
        if "period=1h" in url:
            return _load("binance_oi_1h.json")
        if "period=4h" in url:
            return _load("binance_oi_4h.json")
        return _load("binance_oi_1d.json")
    if "/fundingRate" in url:
        return _load("binance_funding.json")
    if "api.binance.com/api/v3/klines" in url:    # spot market 1h -> spot-block CVD
        return _load("binance_klines_1h_spot.json")
    if "fapi.binance.com" in url and "/klines" in url:
        if "interval=1d" in url:
            return _load("binance_klines_1d.json")
        if "interval=4h" in url:
            return _load("binance_klines_4h.json")
        if "interval=15m" in url:   # day-trade chart timeframe (2026-08-06)
            return _load("binance_klines_1h.json")
        if "interval=1h" in url:
            return _load("binance_klines_1h.json")
        if "interval=1w" in url:
            return _load("binance_klines_1w.json")
        if "interval=1M" in url:
            return _load("binance_klines_1M.json")
    if "/candles" in url:
        return _load("coinbase_candles.json")
    if "get_book_summary_by_currency" in url:
        return _load("deribit_options.json")
    if "finance.yahoo.com" in url:
        return _load("yahoo_nq.json") if "NQ" in url else _load("yahoo_dxy.json")
    if "faireconomy.media" in url:
        return _load("forexfactory_calendar.json")
    if "stablecoins.llama.fi" in url:
        return _load("defillama_stablecoins.json")
    if "/futures/data/topLongShortAccountRatio" in url:
        return _load("binance_ls_account.json")
    if "/futures/data/topLongShortPositionRatio" in url:
        return _load("binance_ls_position.json")
    if "/futures/data/globalLongShortAccountRatio" in url:
        return _load("binance_ls_global.json")
    if "fapi.binance.com/fapi/v1/ticker/price" in url:
        return _load("binance_futures_prices.json")
    if "stats-data.hyperliquid.xyz" in url:
        return None                       # whale leaderboard: best-effort, degrades
    if "farside.co.uk" in url:
        return None                       # ETF auto-fetch: best-effort, degrades to None
    raise AssertionError(url)


def _poster(url, body, headers=None, timeout=25):
    return _load("hyperliquid_ctx.json")


def test_fetch_writes_state(tmp_path):
    out = tmp_path / "state.json"
    rc = main(["fetch", "--asset", "BTC", "--out", str(out), "--now", "1721043200"],
              getter=_getter, poster=_poster, sleeper=lambda _: None)
    assert rc == 0
    state = json.loads(out.read_text())
    assert state["ts"].startswith("20")
    assert "structure" in state and "levels" in state


def test_fetch_creates_missing_out_parent_dir(tmp_path):
    out = tmp_path / "nested" / "state.json"
    rc = main(["fetch", "--asset", "BTC", "--out", str(out), "--now", "1721043200"],
              getter=_getter, poster=_poster, sleeper=lambda _: None)
    assert rc == 0
    assert out.exists()
