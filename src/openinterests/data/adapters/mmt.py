from __future__ import annotations

import os
import urllib.parse

from openinterests.data.http import get_json

MMT_BASE = "https://eu-central-1.mmt.gg/api/v1"


def _headers() -> dict:
    key = os.environ.get("MMT_API_KEY", "")
    return {"X-API-Key": key}


def _fetch(path: str, symbol: str, tf: str, from_ts: int, to_ts: int,
           exchange: str, getter) -> list:
    q = urllib.parse.urlencode(
        {"exchange": exchange, "symbol": symbol, "tf": tf, "from": from_ts, "to": to_ts},
        safe="/"
    )
    url = f"{MMT_BASE}/{path}?{q}"
    payload = getter(url, headers=_headers())
    return payload.get("data", [])


def fetch_candles(symbol, tf, from_ts, to_ts, exchange="binancef", getter=get_json) -> list:
    return _fetch("candles", symbol, tf, from_ts, to_ts, exchange, getter)


def fetch_oi(symbol, tf, from_ts, to_ts, exchange="binancef", getter=get_json) -> list:
    return _fetch("oi", symbol, tf, from_ts, to_ts, exchange, getter)


def fetch_stats(symbol, tf, from_ts, to_ts, exchange="binancef", getter=get_json) -> list:
    return _fetch("stats", symbol, tf, from_ts, to_ts, exchange, getter)
