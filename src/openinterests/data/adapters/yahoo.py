from __future__ import annotations

from urllib.parse import quote

from openinterests.data.http import get_json

YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart"
_UA = {"User-Agent": "Mozilla/5.0"}


def fetch_closes(symbol, *, getter=get_json) -> list:
    url = f"{YAHOO}/{quote(symbol, safe='-.')}?range=3mo&interval=1d"
    j = getter(url, headers=_UA)
    closes = j["chart"]["result"][0]["indicators"]["quote"][0]["close"]
    return [float(x) for x in closes if x is not None]
