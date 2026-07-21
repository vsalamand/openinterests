from __future__ import annotations
import json
from pathlib import Path

from openinterests.data.adapters import mmt

FIX = Path(__file__).resolve().parent / "fixtures"


def _getter_for(mapping):
    # returns a fake get_json that dispatches by substring in the URL
    def getter(url, headers=None, timeout=25):
        for needle, path in mapping.items():
            if needle in url:
                return json.loads((FIX / path).read_text())
        raise AssertionError(f"unexpected url {url}")
    return getter


def test_fetch_candles_returns_points_and_hits_right_endpoint():
    seen = {}
    def getter(url, headers=None, timeout=25):
        seen["url"] = url
        seen["hdr"] = headers
        return json.loads((FIX / "candles_4h.json").read_text())
    pts = mmt.fetch_candles("btc/usd", "4h", 1721000000, 1721043200, getter=getter)
    assert len(pts) == 3
    assert pts[-1]["c"] == 64121
    assert "/candles?" in seen["url"] and "tf=4h" in seen["url"] and "symbol=btc%2Fusd" in seen["url"]
    assert seen["hdr"]["X-API-Key"] == "test-key"  # from MMT_API_KEY (see conftest below)


def test_fetch_oi_and_stats():
    oi = mmt.fetch_oi("btc/usd", "1d", 1, 2, getter=_getter_for({"/oi?": "oi_1d.json"}))
    assert oi[-1]["c"] == 6.57e9
    st = mmt.fetch_stats("btc/usd", "8h", 1, 2, getter=_getter_for({"/stats?": "stats_8h.json"}))
    assert st[-1]["fr"] == 0.000044 and st[-1]["ls"] == 33000
