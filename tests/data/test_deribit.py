from __future__ import annotations
import json
import re
from pathlib import Path

from openinterests.data.adapters import deribit

FIX = Path(__file__).resolve().parent / "fixtures"
_RE = re.compile(r"BTC-(\d+[A-Z]{3}\d+)-(\d+)-([CP])$")


def _fixture():
    return json.loads((FIX / "deribit_options.json").read_text())


def test_url_and_currency():
    seen = {}

    def g(url, headers=None, timeout=25):
        seen["url"] = url
        return {"result": []}

    out = deribit.fetch_option_chain(getter=g)
    assert "get_book_summary_by_currency" in seen["url"]
    assert "currency=BTC" in seen["url"]
    assert "kind=option" in seen["url"]
    assert out == {"spot": None, "options": []}


def test_parses_recorded_fixture_row():
    raw = _fixture()

    def g(url, headers=None, timeout=25):
        return raw

    out = deribit.fetch_option_chain(getter=g)
    assert out["spot"] and out["spot"] > 0
    assert out["options"], "expected at least one parsed option row"
    # pick the first raw row that IS a parseable option with mark_iv, and match it
    src = next(o for o in raw["result"]
              if _RE.match(o["instrument_name"]) and o.get("mark_iv"))
    m = _RE.match(src["instrument_name"])
    parsed = next(o for o in out["options"]
                 if o["K"] == int(m.group(2)) and o["exp"] == m.group(1)
                 and o["call"] == (m.group(3) == "C"))
    assert parsed["iv"] == src["mark_iv"] / 100
    assert parsed["oi"] == (src.get("open_interest") or 0)
    assert isinstance(parsed["K"], int)


def test_skips_malformed_and_non_option_names():
    raw = {"result": [
        {"instrument_name": "BTC-17JUL26-100000-C", "underlying_price": 100000.0,
         "mark_iv": 55.0, "open_interest": 12.0},
        {"instrument_name": "BTC-PERPETUAL", "underlying_price": 100000.0,
         "mark_iv": 40.0, "open_interest": 9.0},              # not an option name
        {"instrument_name": "BTC-17JUL26-100000-C", "underlying_price": 100000.0,
         "mark_iv": None, "open_interest": 3.0},              # falsy mark_iv -> skip
        {"instrument_name": "ETH-17JUL26-3000-C", "underlying_price": 100000.0,
         "mark_iv": 60.0, "open_interest": 5.0},              # non-BTC -> skip
    ]}

    def g(url, headers=None, timeout=25):
        return raw

    out = deribit.fetch_option_chain(getter=g)
    assert out["options"] == [
        {"K": 100000, "exp": "17JUL26", "iv": 0.55, "oi": 12.0, "call": True},
    ]
    assert out["spot"] == 100000.0
