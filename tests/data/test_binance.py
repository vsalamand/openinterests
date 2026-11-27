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
    assert "data-api.binance.vision/api/v3/klines" in seen["urls"][2]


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


def test_fetch_funding_maps_timestamp_from_funding_time():
    raw = _fix("binance_funding.json")
    out = binance.fetch_funding(0, 1, getter=_getter_for("binance_funding.json"))
    assert out[0]["t"] == int(raw[0]["fundingTime"]) // 1000     # ms -> s
    assert len(out) == len(raw)
    assert set(out[0]) == {"t", "fr"}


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


def test_fetch_oi_hist_emits_btc_open_interest():
    raw = _fix("binance_oi_1h.json")
    out = binance.fetch_oi_hist("1h", 0, 1, getter=_getter_for("binance_oi_1h.json"))
    x0 = raw[0]
    assert out[0]["oi_btc"] == float(x0["sumOpenInterest"])   # BTC, NOT the USD notional
    assert out[0]["t"] == int(x0["timestamp"]) // 1000
    assert len(out) == len(raw)


def test_fetch_oi_hist_builds_correct_url_with_period():
    seen = {}

    def g(url, headers=None, timeout=25):
        seen["url"] = url
        return []

    binance.fetch_oi_hist("1h", 1000, 2000, getter=g)
    assert "https://fapi.binance.com/futures/data/openInterestHist?" in seen["url"]
    assert "period=1h" in seen["url"]
    assert "startTime=1000000" in seen["url"]
    assert "endTime=2000000" in seen["url"]
    assert "symbol=BTCUSDT" in seen["url"]


def test_fetch_oi_hist_default_period_is_1h():
    seen = {}

    def g(url, headers=None, timeout=25):
        seen["url"] = url
        return []

    binance.fetch_oi_hist(from_ts=1000, to_ts=2000, getter=g)
    assert "period=1h" in seen["url"]


def _ls_getter():
    fixtures = {
        "topLongShortAccountRatio": "binance_ls_account.json",
        "topLongShortPositionRatio": "binance_ls_position.json",
        "globalLongShortAccountRatio": "binance_ls_global.json",
    }

    def g(url, headers=None, timeout=25):
        for key, name in fixtures.items():
            if key in url:
                return _fix(name)
        raise AssertionError(url)
    return g


def test_fetch_long_short_returns_account_position_global_floats():
    acc = _fix("binance_ls_account.json")
    pos = _fix("binance_ls_position.json")
    glob = _fix("binance_ls_global.json")
    out = binance.fetch_long_short(getter=_ls_getter())
    assert out == {
        "account": float(acc[-1]["longShortRatio"]),
        "position": float(pos[-1]["longShortRatio"]),
        "global": float(glob[-1]["longShortRatio"]),
    }


def test_fetch_long_short_builds_correct_urls_with_period():
    seen = []

    def g(url, headers=None, timeout=25):
        seen.append(url)
        return [{"longShortRatio": "1.0"}]

    binance.fetch_long_short(period="1h", getter=g)
    assert len(seen) == 3
    for url in seen:
        assert "fapi.binance.com/futures/data/" in url
        assert "symbol=BTCUSDT" in url
        assert "period=1h" in url
        assert "limit=2" in url
    joined = " ".join(seen)
    assert "topLongShortAccountRatio" in joined
    assert "topLongShortPositionRatio" in joined
    assert "globalLongShortAccountRatio" in joined


def test_fetch_long_short_default_period_is_4h():
    seen = []

    def g(url, headers=None, timeout=25):
        seen.append(url)
        return [{"longShortRatio": "1.0"}]

    binance.fetch_long_short(getter=g)
    assert all("period=4h" in url for url in seen)


def test_fetch_futures_prices_returns_raw_list():
    raw = _fix("binance_futures_prices.json")
    out = binance.fetch_futures_prices(getter=_getter_for("binance_futures_prices.json"))
    assert out == raw


def test_fetch_futures_prices_builds_correct_url():
    seen = {}

    def g(url, headers=None, timeout=25):
        seen["url"] = url
        return []

    binance.fetch_futures_prices(getter=g)
    assert seen["url"] == "https://fapi.binance.com/fapi/v1/ticker/price"


def test_fetch_depth_parses_bids_and_asks():
    raw = _fix("binance_depth.json")
    out = binance.fetch_depth(getter=_getter_for("binance_depth.json"))
    assert out == {"bids": raw["bids"], "asks": raw["asks"]}


def test_fetch_depth_builds_correct_url():
    seen = {}

    def g(url, headers=None, timeout=25):
        seen["url"] = url
        return {"bids": [], "asks": []}

    binance.fetch_depth(getter=g)
    assert seen["url"] == "https://data-api.binance.vision/api/v3/depth?symbol=BTCUSDT&limit=5000"


def test_fetch_depth_samples_returns_requested_length():
    calls = []

    def g(url, headers=None, timeout=25):
        return {"bids": [["100", "1"]], "asks": [["101", "1"]]}

    out = binance.fetch_depth_samples(samples=3, getter=g, sleeper=calls.append)
    assert len(out) == 3


def test_fetch_depth_samples_sleeps_between_but_not_after_last():
    calls = []

    def g(url, headers=None, timeout=25):
        return {"bids": [["100", "1"]], "asks": [["101", "1"]]}

    binance.fetch_depth_samples(samples=3, interval_s=2, getter=g, sleeper=calls.append)
    assert calls == [2, 2]
