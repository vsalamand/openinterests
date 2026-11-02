from __future__ import annotations

from openinterests.data.http import get_json

CB = "https://api.exchange.coinbase.com"
_UA = {"User-Agent": "openinterests/0.1"}
#: Coinbase's candle row: [time, low, high, open, close, volume]
_AT = {"t": 0, "l": 1, "h": 2, "o": 3, "c": 4, "v": 5}


def fetch_candles(*, product="BTC-USD", getter=get_json, granularity=3600, rows=24, fields=("c",)) -> list:
    """Restored from the tag `legacy-v4-2026-09-21` (manual trade process, §0quinquies.12): the last `rows` candles of
    `granularity` seconds, oldest first, with `fields` — by default its former use, the last 24 hourly closes."""
    url = f"{CB}/products/{product}/candles?granularity={granularity}"
    raw = getter(url, headers=_UA)                # [[time, low, high, open, close, vol], ...] newest-first
    raw = sorted(raw, key=lambda r: r[0])         # oldest-first
    return [{f: (int(r[0]) if f == "t" else float(r[_AT[f]])) for f in fields} for r in raw[-rows:]]
