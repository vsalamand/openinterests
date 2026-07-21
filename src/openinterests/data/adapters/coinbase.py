from __future__ import annotations

from openinterests.data.http import get_json

CB = "https://api.exchange.coinbase.com"
_UA = {"User-Agent": "openinterests/0.1"}


def fetch_candles(*, product="BTC-USD", getter=get_json) -> list:
    url = f"{CB}/products/{product}/candles?granularity=3600"
    rows = getter(url, headers=_UA)               # [[time, low, high, open, close, vol], ...] newest-first
    rows = sorted(rows, key=lambda r: r[0])       # oldest-first
    return [{"c": float(r[4])} for r in rows[-24:]]
