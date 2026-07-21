from __future__ import annotations
import json
from pathlib import Path

from openinterests.data.assemble import assemble_state
from openinterests.data.http import HttpError

FIX = Path(__file__).resolve().parent / "fixtures"
NOW = 1721043200


def _load(name):
    return json.loads((FIX / name).read_text())


def _getter(url, headers=None, timeout=25):
    if "/openInterestHist" in url:
        return _load("binance_oi_1d.json")
    if "/fundingRate" in url:
        return _load("binance_funding.json")
    if "api.binance.com/api/v3/klines" in url:    # spot market 1h -> spot-block CVD
        return _load("binance_klines_1h_spot.json")
    if "fapi.binance.com" in url and "/klines" in url:
        if "interval=1d" in url:
            return _load("binance_klines_1d.json")
        if "interval=4h" in url:
            return _load("binance_klines_4h.json")
        if "interval=1h" in url:
            return _load("binance_klines_1h.json")
    if "/candles" in url:                     # coinbase premium
        return _load("coinbase_candles.json")
    raise AssertionError(url)


def _poster(url, body, headers=None, timeout=25):
    return _load("hyperliquid_ctx.json")


def test_core_blocks_no_gaps_and_hl_fields():
    state = assemble_state(now_ts=NOW, getter=_getter, poster=_poster)
    assert state["ts"].startswith("20")
    for b in ("structure", "perps", "spot", "levels", "derived", "referentiels"):
        assert b in state, state.get("_gaps")
    assert "_gaps" not in state
    p = state["perps"]
    for f in ("funding_8h_pct_hl", "funding_divergence_pts", "oi_btc_hl", "oi_btc_total"):
        assert f in p


def test_funding_failure_drops_only_perps():
    def bad(url, headers=None, timeout=25):
        if "/fundingRate" in url:
            raise HttpError("boom")
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster)
    assert "perps" not in state
    assert "structure" in state and "spot" in state and "levels" in state
    assert any("funding" in g for g in state["_gaps"])


def test_hyperliquid_failure_is_non_critical():
    def bad_poster(url, body, headers=None, timeout=25):
        raise HttpError("hl down")

    state = assemble_state(now_ts=NOW, getter=_getter, poster=bad_poster)
    assert "perps" in state                    # Binance-only perps survives
    p = state["perps"]
    assert "oi_btc" in p and "funding_8h_pct" in p
    assert "funding_8h_pct_hl" not in p         # the 4 cross-venue fields are dropped
    assert "oi_btc_total" not in p
    assert any("hyperliquid" in g for g in state["_gaps"])
