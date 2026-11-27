from __future__ import annotations

import time

from openinterests.data.http import get_json
from openinterests.market.binance import SPOT_HOST

FAPI = "https://fapi.binance.com/fapi/v1/klines"
SPOT = f"{SPOT_HOST}/api/v3/klines"
FAPI_HOST = "https://fapi.binance.com"


def fetch_candles(interval, from_ts, to_ts, *, symbol="BTCUSDT", market="fapi", getter=get_json) -> list:
    base = SPOT if market == "spot" else FAPI
    url = (f"{base}?symbol={symbol}&interval={interval}"
           f"&startTime={from_ts * 1000}&endTime={to_ts * 1000}&limit=1500")
    out = []
    for r in getter(url):
        vol = float(r[5]); tbb = float(r[9])
        out.append({"t": int(r[0]) // 1000, "o": float(r[1]), "h": float(r[2]),
                    "l": float(r[3]), "c": float(r[4]), "vb": tbb, "vs": vol - tbb})
    return out


def fetch_oi(period, from_ts, to_ts, *, symbol="BTCUSDT", getter=get_json) -> list:
    url = (f"{FAPI_HOST}/futures/data/openInterestHist?symbol={symbol}&period={period}"
           f"&startTime={from_ts * 1000}&endTime={to_ts * 1000}&limit=500")
    return [{"t": int(x["timestamp"]) // 1000, "c": float(x["sumOpenInterestValue"])}
            for x in getter(url)]


def fetch_oi_hist(period="1h", from_ts=None, to_ts=None, *, symbol="BTCUSDT", getter=get_json) -> list:
    """Same openInterestHist endpoint as fetch_oi, but emitting sumOpenInterest
    (BTC) instead of sumOpenInterestValue (USD) -- feeds the liquidation estimate,
    which needs BTC size, not USD notional."""
    url = (f"{FAPI_HOST}/futures/data/openInterestHist?symbol={symbol}&period={period}"
           f"&startTime={from_ts * 1000}&endTime={to_ts * 1000}&limit=500")
    return [{"t": int(x["timestamp"]) // 1000, "oi_btc": float(x["sumOpenInterest"])}
            for x in getter(url)]


def fetch_funding(from_ts, to_ts, *, symbol="BTCUSDT", getter=get_json) -> list:
    url = (f"{FAPI_HOST}/fapi/v1/fundingRate?symbol={symbol}"
           f"&startTime={from_ts * 1000}&endTime={to_ts * 1000}&limit=1000")
    return [{"t": int(x["fundingTime"]) // 1000, "fr": float(x["fundingRate"])} for x in getter(url)]


def fetch_long_short_hist(period="1d", limit=30, *, symbol="BTCUSDT",
                          getter=get_json) -> list:
    """Global long/short account ratio history (~30d max served) — feeds the
    positioning percentile baseline."""
    url = (f"{FAPI_HOST}/futures/data/globalLongShortAccountRatio?symbol={symbol}"
           f"&period={period}&limit={limit}")
    return [float(x["longShortRatio"]) for x in getter(url)]


def fetch_long_short(period="4h", *, symbol="BTCUSDT", getter=get_json) -> dict:
    def ratio(endpoint):
        url = (f"{FAPI_HOST}/futures/data/{endpoint}?symbol={symbol}"
               f"&period={period}&limit=2")
        return float(getter(url)[-1]["longShortRatio"])

    return {
        "account": ratio("topLongShortAccountRatio"),
        "position": ratio("topLongShortPositionRatio"),
        "global": ratio("globalLongShortAccountRatio"),
    }


def fetch_futures_prices(*, getter=get_json) -> list:
    return getter(f"{FAPI_HOST}/fapi/v1/ticker/price")


def fetch_depth(*, symbol="BTCUSDT", limit=5000, getter=get_json) -> dict:
    d = getter(f"{SPOT_HOST}/api/v3/depth?symbol={symbol}&limit={limit}")
    return {"bids": d["bids"], "asks": d["asks"]}


def fetch_depth_samples(samples=5, interval_s=2, *, symbol="BTCUSDT", limit=5000,
                        getter=get_json, sleeper=time.sleep) -> list:
    out = []
    for i in range(samples):
        out.append(fetch_depth(symbol=symbol, limit=limit, getter=getter))
        if i < samples - 1:
            sleeper(interval_s)
    return out
