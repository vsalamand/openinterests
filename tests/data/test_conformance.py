"""Conformance: a cleanly-assembled spine state resolves every spine pointer the
copywriter's gold exemplar uses.

FOLLOW-UP (logged, not this plan): the exemplar and the 1228Z fixture state carry
BTCEdge-legacy date-suffixed field names (levels.best_4h_candle_close_jul15,
options.max_pain_jul17, options.oi_jul17_btc). The generic data layer emits clean
names (best_4h_candle_close). This test normalizes the legacy suffix when comparing
(_norm below). When the exemplar + fixture are re-authored to clean names, delete
_norm and compare pointers verbatim.
"""
from __future__ import annotations
import json
import re
from pathlib import Path

from openinterests.data.assemble import assemble_state
from openinterests.pointers import resolve_pointer
from openinterests.read import load_read

REPO = Path(__file__).resolve().parent.parent.parent
FIX = Path(__file__).resolve().parent / "fixtures"

# strip a trailing legacy date suffix (_jul15) from the last dotted segment only
_SUFFIX = re.compile(r"_(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\d{1,2}$")


def _norm(pointer: str) -> str:
    head, _, last = pointer.rpartition(".")
    last = _SUFFIX.sub("", last)
    return f"{head}.{last}" if head else last


def _load(name):
    return json.loads((FIX / name).read_text())


def _getter(url, headers=None, timeout=25):
    if "/api/v3/depth" in url:
        return _load("binance_depth.json")
    if "/openInterestHist" in url:
        if "period=1h" in url:
            return _load("binance_oi_1h.json")
        if "period=4h" in url:
            return _load("binance_oi_4h.json")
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
        if "interval=15m" in url:   # day-trade chart timeframe (2026-08-06)
            return _load("binance_klines_1h.json")
        if "interval=1h" in url:
            return _load("binance_klines_1h.json")
        if "interval=1w" in url:
            return _load("binance_klines_1w.json")
        if "interval=1M" in url:
            return _load("binance_klines_1M.json")
    if "/candles" in url:
        return _load("coinbase_candles.json")
    if "get_book_summary_by_currency" in url:
        return _load("deribit_options.json")
    if "finance.yahoo.com" in url:
        return _load("yahoo_nq.json") if "NQ" in url else _load("yahoo_dxy.json")
    if "faireconomy.media" in url:
        return _load("forexfactory_calendar.json")
    if "stablecoins.llama.fi" in url:
        return _load("defillama_stablecoins.json")
    if "/futures/data/topLongShortAccountRatio" in url:
        return _load("binance_ls_account.json")
    if "/futures/data/topLongShortPositionRatio" in url:
        return _load("binance_ls_position.json")
    if "/futures/data/globalLongShortAccountRatio" in url:
        return _load("binance_ls_global.json")
    if "fapi.binance.com/fapi/v1/ticker/price" in url:
        return _load("binance_futures_prices.json")
    if "stats-data.hyperliquid.xyz" in url:
        return None                       # whale leaderboard: best-effort, degrades
    if "farside.co.uk" in url:
        return None                       # ETF auto-fetch: best-effort, degrades to None
    raise AssertionError(url)


def _poster(url, body, headers=None, timeout=25):
    return _load("hyperliquid_ctx.json")


# blocks this spine produces; macro/stablecoins are Plan 2
SPINE_BLOCKS = {"structure", "perps", "spot", "levels", "derived", "options"}


def _exemplar_pointers():
    d = load_read(REPO / "exemplars" / "BTC-auction-2026-07-16-1228Z.read.json")
    ptrs = set()
    for a in d.verdict.atoms:
        ptrs.add(a.pointer)
    for b in d.story:
        for a in b.atoms:
            ptrs.add(a.pointer)
    for l in d.levels:
        for a in [l.trigger, l.distance_pct, l.spot_ref] + list(l.atoms):
            ptrs.add(a.pointer)
    return ptrs


def test_normalizer_strips_only_legacy_date_suffix():
    assert _norm("levels.best_4h_candle_close_jul15") == "levels.best_4h_candle_close"
    # clean names are untouched
    assert _norm("spot.coinbase_premium_pct") == "spot.coinbase_premium_pct"
    assert _norm("spot.cvd_24h_btc") == "spot.cvd_24h_btc"
    assert _norm("structure.last_4h_closes.0") == "structure.last_4h_closes.0"


def test_assembled_state_resolves_spine_pointers():
    state = assemble_state(now_ts=1721043200, getter=_getter, poster=_poster, sleeper=lambda _: None)
    spine_ptrs = [p for p in _exemplar_pointers() if p.split(".")[0] in SPINE_BLOCKS]
    assert spine_ptrs, "expected some spine pointers in the exemplar"
    missing = []
    for p in spine_ptrs:
        try:
            resolve_pointer(state, _norm(p))
        except (KeyError, IndexError, ValueError):
            missing.append(p)
    assert not missing, f"spine state missing pointers the copywriter needs: {missing}"


def test_options_pointers_resolve():
    state = assemble_state(now_ts=1721043200, getter=_getter, poster=_poster, sleeper=lambda _: None)
    assert "options" in state, state.get("_gaps")
    resolve_pointer(state, _norm("options.max_pain_jul17"))   # -> options.max_pain
    resolve_pointer(state, "options.flip_display")
