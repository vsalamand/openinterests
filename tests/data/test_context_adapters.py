from __future__ import annotations
import json
from pathlib import Path

from openinterests.data.adapters import yahoo, forexfactory, defillama

FIX = Path(__file__).resolve().parent / "fixtures"


def _load(name):
    return json.loads((FIX / name).read_text())


# ---------------- yahoo ----------------
def test_yahoo_url_symbol_and_ua_header():
    seen = {}

    def g(url, headers=None, timeout=25):
        seen["url"] = url
        seen["headers"] = headers
        return {"chart": {"result": [{"indicators": {"quote": [{"close": [1.0]}]}}]}}

    yahoo.fetch_closes("NQ=F", getter=g)
    assert "finance/chart/" in seen["url"]
    assert "range=3mo" in seen["url"] and "interval=1d" in seen["url"]
    assert "NQ%3DF" in seen["url"]                       # "=" is url-encoded
    assert seen["headers"] == {"User-Agent": "Mozilla/5.0"}


def test_yahoo_returns_floats_dropping_nulls():
    raw = _load("yahoo_nq.json")

    def g(url, headers=None, timeout=25):
        return raw

    closes = yahoo.fetch_closes("NQ=F", getter=g)
    assert closes, "expected some closes"
    assert all(isinstance(c, float) for c in closes)
    assert None not in closes
    src = raw["chart"]["result"][0]["indicators"]["quote"][0]["close"]
    assert len(closes) == len([x for x in src if x is not None])


def test_yahoo_dxy_symbol_not_encoded_extra():
    seen = {}

    def g(url, headers=None, timeout=25):
        seen["url"] = url
        return {"chart": {"result": [{"indicators": {"quote": [{"close": [1.0]}]}}]}}

    yahoo.fetch_closes("DX-Y.NYB", getter=g)
    assert "chart/DX-Y.NYB?" in seen["url"]              # hyphen/dot are safe, unchanged


# ------------- forexfactory -------------
def test_forexfactory_url_ua_and_raw_passthrough():
    raw = _load("forexfactory_calendar.json")
    seen = {}

    def g(url, headers=None, timeout=25):
        seen["url"] = url
        seen["headers"] = headers
        return raw

    out = forexfactory.fetch_calendar(getter=g)
    assert "ff_calendar_thisweek.json" in seen["url"]
    assert seen["headers"] == {"User-Agent": "Mozilla/5.0"}
    assert out is raw                                    # raw passthrough, unfiltered
    assert isinstance(out, list) and out
    assert {"title", "country", "date", "impact"} <= set(out[0])


# -------------- defillama --------------
def test_defillama_url_and_rows():
    raw = _load("defillama_stablecoins.json")
    seen = {}

    def g(url, headers=None, timeout=25):
        seen["url"] = url
        return raw

    out = defillama.fetch_stablecoin_history(getter=g)
    assert "stablecoincharts/all" in seen["url"]
    assert out is raw
    assert isinstance(out, list) and len(out) >= 31
    assert "peggedUSD" in out[-1]["totalCirculating"]
