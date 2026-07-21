from __future__ import annotations
import json
from pathlib import Path

from openinterests.data.adapters import coinbase

FIX = Path(__file__).resolve().parent / "fixtures"


def test_fetch_candles_oldest_last_and_ua_header():
    raw = json.loads((FIX / "coinbase_candles.json").read_text())  # newest-first [[t,l,h,o,c,v],...]

    def g(url, headers=None, timeout=25):
        assert headers and "User-Agent" in headers          # Coinbase 403s without one
        return raw

    out = coinbase.fetch_candles(getter=g)
    assert all(set(d) == {"c"} for d in out)
    assert len(out) <= 24
    latest = max(raw, key=lambda r: r[0])                    # most recent by time
    assert out[-1]["c"] == float(latest[4])                  # close is index 4, oldest-last
