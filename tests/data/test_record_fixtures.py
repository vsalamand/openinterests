from __future__ import annotations
import importlib.util
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent


def _load_record_fixtures():
    path = REPO / "scripts" / "record_fixtures.py"
    spec = importlib.util.spec_from_file_location("record_fixtures", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)      # importing does no network (main() is __main__-guarded)
    return mod


def _row(name, strike, underlying):
    return {"instrument_name": name, "underlying_price": underlying,
            "mark_iv": 55.0, "open_interest": 10.0}


def test_trim_keeps_front_7d_30d_and_strikes_within_20pct():
    rf = _load_record_fixtures()
    now = datetime(2026, 7, 15, 8, tzinfo=timezone.utc)
    spot = 100000.0
    payload = {"result": [
        _row("BTC-17JUL26-100000-C", 100000, spot),   # front (2d), in-band
        _row("BTC-17JUL26-130000-C", 130000, spot),   # front but +30% -> dropped
        _row("BTC-22JUL26-100000-P", 100000, spot),   # 7d, in-band
        _row("BTC-14AUG26-95000-C", 95000, spot),     # 30d, in-band
        _row("BTC-26DEC26-100000-C", 100000, spot),   # far expiry -> dropped
        {"instrument_name": "BTC-PERPETUAL", "underlying_price": spot,
         "mark_iv": None, "open_interest": 1.0},      # non-option -> dropped
    ]}
    out = rf._trim_deribit(payload, now)
    names = {o["instrument_name"] for o in out["result"]}
    assert names == {
        "BTC-17JUL26-100000-C",
        "BTC-22JUL26-100000-P",
        "BTC-14AUG26-95000-C",
    }
