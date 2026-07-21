from __future__ import annotations
import json
from pathlib import Path

from openinterests.data.adapters import binance

FIX = Path(__file__).resolve().parent / "fixtures"


def _fix(name):
    return json.loads((FIX / name).read_text())


def _getter_for(name):
    def g(url, headers=None, timeout=25):
        return _fix(name)
    return g


def test_fetch_candles_normalizes_kline():
    raw = _fix("binance_klines_4h.json")
    out = binance.fetch_candles("4h", 1_700_000_000, 1_700_100_000,
                                getter=_getter_for("binance_klines_4h.json"))
    r0 = raw[0]
    assert out[0]["t"] == int(r0[0]) // 1000          # ms -> s
    assert out[0]["o"] == float(r0[1])
    assert out[0]["h"] == float(r0[2])
    assert out[0]["l"] == float(r0[3])
    assert out[0]["c"] == float(r0[4])
    assert out[0]["vb"] == float(r0[9])               # taker buy base (index 9)
    assert out[0]["vs"] == float(r0[5]) - float(r0[9])  # volume - taker buy base
    assert len(out) == len(raw)


def test_fetch_candles_builds_ms_window_url():
    seen = {}

    def g(url, headers=None, timeout=25):
        seen["url"] = url
        return []

    binance.fetch_candles("1h", 1000, 2000, getter=g)
    assert "interval=1h" in seen["url"]
    assert "startTime=1000000" in seen["url"]          # 1000 * 1000
    assert "endTime=2000000" in seen["url"]


def test_fetch_candles_market_selects_host():
    seen = {}

    def g(url, headers=None, timeout=25):
        seen.setdefault("urls", []).append(url)
        return []

    binance.fetch_candles("1h", 1000, 2000, getter=g)                 # default -> futures
    binance.fetch_candles("1h", 1000, 2000, market="fapi", getter=g)  # explicit futures
    binance.fetch_candles("1h", 1000, 2000, market="spot", getter=g)  # spot
    assert "fapi.binance.com/fapi/v1/klines" in seen["urls"][0]
    assert "fapi.binance.com/fapi/v1/klines" in seen["urls"][1]
    assert "api.binance.com/api/v3/klines" in seen["urls"][2]


def test_fetch_oi_emits_usd_notional():
    raw = _fix("binance_oi_1d.json")
    out = binance.fetch_oi("1d", 0, 1, getter=_getter_for("binance_oi_1d.json"))
    x0 = raw[0]
    assert out[0]["c"] == float(x0["sumOpenInterestValue"])   # USD notional, NOT the BTC figure
    assert out[0]["t"] == int(x0["timestamp"]) // 1000


def test_fetch_funding_maps_rate():
    raw = _fix("binance_funding.json")
    out = binance.fetch_funding(0, 1, getter=_getter_for("binance_funding.json"))
    assert out[0]["fr"] == float(raw[0]["fundingRate"])


def test_fetch_funding_builds_correct_url():
    seen = {}

    def g(url, headers=None, timeout=25):
        seen["url"] = url
        return []

    binance.fetch_funding(1000, 2000, getter=g)
    assert "https://fapi.binance.com/fapi/v1/fundingRate?" in seen["url"]
    assert "klines" not in seen["url"]


def test_fetch_oi_builds_correct_url():
    seen = {}

    def g(url, headers=None, timeout=25):
        seen["url"] = url
        return []

    binance.fetch_oi("1d", 1000, 2000, getter=g)
    assert "https://fapi.binance.com/futures/data/openInterestHist?" in seen["url"]
    assert "klines" not in seen["url"]
