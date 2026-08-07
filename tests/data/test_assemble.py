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
    if "/candles" in url:                     # coinbase premium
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


def test_core_blocks_no_gaps_and_hl_fields():
    state = assemble_state(now_ts=NOW, getter=_getter, poster=_poster, sleeper=lambda _: None)
    assert state["ts"].startswith("20")
    for b in ("structure", "perps", "spot", "levels", "derived", "referentiels"):
        assert b in state, state.get("_gaps")
    assert "_gaps" not in state
    p = state["perps"]
    for f in ("funding_8h_pct_hl", "funding_divergence_pts", "oi_btc_hl", "oi_btc_total"):
        assert f in p


def test_etf_block_always_present_and_unavailable_without_manual():
    # No data/etf_manual.json in the test env + Farside auto degrades to None
    # -> the block is still present, honestly marked unavailable, no crash.
    state = assemble_state(now_ts=NOW, getter=_getter, poster=_poster, sleeper=lambda _: None)
    assert "etf" in state
    assert state["etf"]["status"] == "unavailable"
    assert state["etf"]["net_musd"] is None
    assert "_gaps" not in state          # honest degrade, not a fetch gap


def test_etf_manual_override_flows_through(monkeypatch):
    import openinterests.data.assemble as asm
    manual = {"date": "2024-07-14", "net_musd": 181.0, "source": "Farside", "status": "confirmed"}
    monkeypatch.setattr(asm, "_read_etf_manual", lambda: manual)
    # NOW -> 2024-07-15; 2024-07-14 is 1 day old -> still scored
    state = assemble_state(now_ts=NOW, getter=_getter, poster=_poster, sleeper=lambda _: None)
    assert state["etf"]["status"] == "confirmed"
    assert state["etf"]["net_musd"] == 181.0


def test_funding_failure_drops_only_perps():
    def bad(url, headers=None, timeout=25):
        if "/fundingRate" in url:
            raise HttpError("boom")
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster, sleeper=lambda _: None)
    assert "perps" not in state
    assert "structure" in state and "spot" in state and "levels" in state
    assert any("funding" in g for g in state["_gaps"])


def test_hyperliquid_failure_is_non_critical():
    def bad_poster(url, body, headers=None, timeout=25):
        raise HttpError("hl down")

    state = assemble_state(now_ts=NOW, getter=_getter, poster=bad_poster, sleeper=lambda _: None)
    assert "perps" in state                    # Binance-only perps survives
    p = state["perps"]
    assert "oi_btc" in p and "funding_8h_pct" in p
    assert "funding_8h_pct_hl" not in p         # the 4 cross-venue fields are dropped
    assert "oi_btc_total" not in p
    assert "funding_divergence_pts" not in p
    assert "oi_btc_hl" not in p
    assert any("hyperliquid" in g for g in state["_gaps"])


def test_candles_1d_failure_keeps_referentiels():
    def bad(url, headers=None, timeout=25):
        if "fapi.binance.com" in url and "/klines" in url and "interval=1d" in url:
            raise HttpError("boom")
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster, sleeper=lambda _: None)
    assert "structure" not in state
    assert "levels" not in state
    assert "perps" in state
    assert "spot" in state
    assert "referentiels" in state              # perps+spot were available, unaffected by candles_1d
    assert any("candles_1d" in g or "structure" in g for g in state["_gaps"])


def test_malformed_funding_payload_drops_only_perps():
    def bad(url, headers=None, timeout=25):
        if "/fundingRate" in url:
            return [{"wrong": 1}]
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster, sleeper=lambda _: None)
    assert "perps" not in state
    assert "structure" in state and "spot" in state
    assert any("funding" in g for g in state["_gaps"])


def test_futures_1h_failure_keeps_spot_via_spot_klines():
    def bad(url, headers=None, timeout=25):
        if "fapi.binance.com" in url and "/klines" in url and "interval=1h" in url:
            raise HttpError("boom")
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster, sleeper=lambda _: None)
    assert "spot" in state                      # built from spot-market klines despite futures 1h failure
    assert state["spot"]["cvd_24h_btc"] is not None
    assert "structure" not in state             # structure needs futures c1h, correctly absent
    assert any("candles_1h" in g for g in state["_gaps"])


def test_options_block_present_with_deribit_fixture():
    state = assemble_state(now_ts=NOW, getter=_getter, poster=_poster, sleeper=lambda _: None)
    assert "options" in state, state.get("_gaps")
    o = state["options"]
    assert "max_pain" in o and "flip_display" in o
    assert set(o) == {
        "max_pain", "flip_usd", "flip_display", "gex_musd_1pct", "oi_front_btc",
        "front_expiry_date", "front_expiry_days",
        "iv_front_pct", "iv_30d_pct", "breakeven_1d_pct", "skew_7d_pts", "skew_30d_pts",
    }


def test_deribit_failure_drops_only_options():
    def bad(url, headers=None, timeout=25):
        if "get_book_summary_by_currency" in url:
            raise HttpError("deribit down")
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster, sleeper=lambda _: None)
    assert "options" not in state
    assert "structure" in state and "perps" in state and "spot" in state
    assert any("options" in g for g in state["_gaps"])


def test_options_compute_failure_drops_only_options():
    def bad(url, headers=None, timeout=25):
        if "get_book_summary_by_currency" in url:
            # Return a chain with ONE instrument carrying an invalid month code
            # that matches regex BTC-(\d+[A-Z]{3}\d+)-(\d+)-([CP])$ but fails
            # parse_expiry with KeyError on MONTHS["XYZ"]
            return {
                "result": [
                    {
                        "instrument_name": "BTC-17XYZ26-65000-C",
                        "mark_iv": 40,
                        "underlying_price": 66000,
                        "open_interest": 5,
                    }
                ]
            }
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster, sleeper=lambda _: None)
    # assemble_state should NOT raise; compute failure is caught
    assert "options" not in state  # options block is omitted on compute failure
    # Other blocks should be intact
    assert "structure" in state
    assert "perps" in state
    # A gap mentioning options_compute should be recorded
    assert any("options_compute" in g for g in state.get("_gaps", []))


def test_macro_and_stablecoins_blocks_present():
    state = assemble_state(now_ts=NOW, getter=_getter, poster=_poster, sleeper=lambda _: None)
    assert "macro" in state, state.get("_gaps")
    # next_event/next_event_ts are STRUCTURED (2026-08-07): the events
    # string is chronological but prose picked from it freely, and named
    # tomorrow's payrolls while the day's own print was nine hours away.
    assert set(state["macro"]) == {"corr_nq", "corr_dxy", "events",
                                   "next_event", "next_event_ts"}
    assert "stablecoins" in state, state.get("_gaps")
    assert set(state["stablecoins"]) == {"total_usd", "change_7d_pct", "change_30d_pct", "change_7d_z"}
    assert state["stablecoins"]["total_usd"] > 1e11


def test_yahoo_failure_drops_only_macro():
    def bad(url, headers=None, timeout=25):
        if "finance.yahoo.com" in url:
            raise HttpError("yahoo down")
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster, sleeper=lambda _: None)
    assert "macro" not in state                 # both series gone -> no macro
    assert "stablecoins" in state               # unaffected
    assert "structure" in state and "perps" in state and "options" in state
    assert any("macro_nq" in g or "macro_dxy" in g for g in state["_gaps"])


def test_forexfactory_failure_keeps_macro_with_events_none():
    def bad(url, headers=None, timeout=25):
        if "faireconomy.media" in url:
            raise HttpError("ff down")
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster, sleeper=lambda _: None)
    assert "macro" in state                     # correlations still compute
    assert state["macro"]["events"] is None     # sub-gap: events dropped only
    assert state["macro"]["corr_nq"] is not None or state["macro"]["corr_dxy"] is not None
    assert any("macro_events" in g for g in state["_gaps"])


def test_defillama_failure_drops_only_stablecoins():
    def bad(url, headers=None, timeout=25):
        if "stablecoins.llama.fi" in url:
            raise HttpError("llama down")
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster, sleeper=lambda _: None)
    assert "stablecoins" not in state
    assert "macro" in state                     # unaffected
    assert "structure" in state and "options" in state
    assert any("stablecoins" in g for g in state["_gaps"])


def test_structure_gains_multi_tf_fields_on_happy_path():
    state = assemble_state(now_ts=NOW, getter=_getter, poster=_poster, sleeper=lambda _: None)
    assert "structure" in state, state.get("_gaps")
    s = state["structure"]
    for f in ("pwh", "pwl", "pmh", "pml", "ema_4h", "vp_session", "vp_comp30"):
        assert f in s
    assert s["pwh"] is not None and s["pwl"] is not None
    assert s["pmh"] is not None and s["pml"] is not None
    assert set(s["ema_4h"]) == {"20", "50", "200"}


def test_weekly_fetch_failure_omits_only_pwh_pwl():
    def bad(url, headers=None, timeout=25):
        if "fapi.binance.com" in url and "/klines" in url and "interval=1w" in url:
            raise HttpError("boom")
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster, sleeper=lambda _: None)
    assert "structure" in state, state.get("_gaps")
    s = state["structure"]
    assert s["pwh"] is None and s["pwl"] is None
    # the rest of structure survives untouched
    assert s["pmh"] is not None and s["pml"] is not None
    assert set(s["ema_4h"]) == {"20", "50", "200"}
    assert any("candles_1w" in g for g in state["_gaps"])


def test_monthly_fetch_failure_omits_only_pmh_pml():
    def bad(url, headers=None, timeout=25):
        if "fapi.binance.com" in url and "/klines" in url and "interval=1M" in url:
            raise HttpError("boom")
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster, sleeper=lambda _: None)
    assert "structure" in state, state.get("_gaps")
    s = state["structure"]
    assert s["pmh"] is None and s["pml"] is None
    assert s["pwh"] is not None and s["pwl"] is not None
    assert any("candles_1M" in g for g in state["_gaps"])


def test_positioning_block_present_on_happy_path():
    state = assemble_state(now_ts=NOW, getter=_getter, poster=_poster, sleeper=lambda _: None)
    assert "positioning" in state, state.get("_gaps")
    p = state["positioning"]
    assert set(p) == {
        "ls_account", "ls_position", "ls_global", "ls_divergence",
        "basis_annualized_pct", "basis_days", "basis_symbol",
    }
    assert p["ls_account"] is not None and p["ls_position"] is not None and p["ls_global"] is not None
    assert isinstance(p["ls_divergence"], bool)


def test_long_short_failure_omits_only_positioning():
    def bad(url, headers=None, timeout=25):
        if "/futures/data/topLongShortAccountRatio" in url:
            raise HttpError("boom")
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster, sleeper=lambda _: None)
    assert "positioning" not in state
    assert "structure" in state and "perps" in state and "spot" in state
    assert any("ls" in g for g in state["_gaps"])


def test_futures_prices_failure_leaves_ls_but_no_basis():
    def bad(url, headers=None, timeout=25):
        if "fapi.binance.com/fapi/v1/ticker/price" in url:
            raise HttpError("boom")
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster, sleeper=lambda _: None)
    assert "positioning" in state, state.get("_gaps")
    p = state["positioning"]
    assert p["ls_account"] is not None and p["ls_position"] is not None and p["ls_global"] is not None
    assert p["basis_annualized_pct"] is None
    assert p["basis_days"] is None
    assert p["basis_symbol"] is None
    assert any("futures_prices" in g for g in state["_gaps"])


def test_positioning_compute_failure_omits_only_positioning():
    def bad(url, headers=None, timeout=25):
        if "fapi.binance.com/fapi/v1/ticker/price" in url:
            # quarterly symbol present but missing "price" -> KeyError inside
            # build_positioning's basis scan (ls fetch itself still succeeds)
            return [{"symbol": "BTCUSDT_260925"}]
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster, sleeper=lambda _: None)
    assert "positioning" not in state
    assert "structure" in state and "perps" in state
    assert any("positioning_compute" in g for g in state["_gaps"])


def test_stablecoins_malformed_payload_drops_only_stablecoins():
    def bad(url, headers=None, timeout=25):
        if "stablecoins.llama.fi" in url:
            # Malformed history: last row has totalCirculating = None
            # This causes build_stablecoins to call .get() on None -> AttributeError
            return [{"totalCirculating": {"peggedUSD": 1e11}}] * 30 + [{"totalCirculating": None}]
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster, sleeper=lambda _: None)
    # assemble_state should NOT raise; compute failure is caught by safe()
    assert "stablecoins" not in state          # stablecoins block is omitted on compute failure
    # Other blocks should be intact
    assert "macro" in state
    assert "structure" in state
    # A gap mentioning stablecoins_compute should be recorded
    assert any("stablecoins_compute" in g for g in state.get("_gaps", []))


def test_liquidations_block_present_on_happy_path():
    state = assemble_state(now_ts=NOW, getter=_getter, poster=_poster, sleeper=lambda _: None)
    assert "liquidations" in state, state.get("_gaps")
    liq = state["liquidations"]
    assert liq["estimate"] is True
    assert set(liq) == {
        "estimate", "spot", "long_clusters", "short_clusters",
        "top_long_price", "top_long_btc", "top_short_price", "top_short_btc",
    }


def test_oi_hist_failure_omits_only_liquidations():
    def bad(url, headers=None, timeout=25):
        if "/openInterestHist" in url and "period=1h" in url:
            raise HttpError("boom")
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster, sleeper=lambda _: None)
    assert "liquidations" not in state
    # perps/spot use the untouched period=1d oi fetch -- unaffected
    assert "structure" in state and "perps" in state and "spot" in state
    assert any("oi_1h" in g for g in state["_gaps"])


def test_liquidations_compute_failure_omits_only_liquidations():
    def bad(url, headers=None, timeout=25):
        if "/openInterestHist" in url and "period=1h" in url:
            return [{"bogus": "row"}]  # missing timestamp/sumOpenInterest -> KeyError in fetch_oi_hist
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster, sleeper=lambda _: None)
    assert "liquidations" not in state
    assert "structure" in state and "perps" in state and "spot" in state
    assert any("oi_1h" in g for g in state["_gaps"])


def test_orderbook_block_present_on_happy_path():
    state = assemble_state(now_ts=NOW, getter=_getter, poster=_poster, sleeper=lambda _: None)
    assert "orderbook" in state, state.get("_gaps")
    ob = state["orderbook"]
    assert set(ob) == {
        "mid", "samples", "bid_walls", "ask_walls",
        "top_bid_wall_price", "top_bid_wall_btc", "top_bid_wall_stable",
        "top_ask_wall_price", "top_ask_wall_btc", "top_ask_wall_stable",
    }
    # the fake getter serves the same depth fixture for every sample -> every
    # wall present is stable (seen == samples) -- the anti-spoofing signal.
    assert ob["samples"] == 5
    assert ob["top_bid_wall_stable"] is True
    assert ob["top_ask_wall_stable"] is True


def test_depth_fetch_failure_omits_only_orderbook():
    def bad(url, headers=None, timeout=25):
        if "/api/v3/depth" in url:
            raise HttpError("boom")
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster, sleeper=lambda _: None)
    assert "orderbook" not in state
    assert "structure" in state and "perps" in state and "spot" in state
    assert any("depth" in g for g in state["_gaps"])


def test_orderbook_compute_failure_omits_only_orderbook():
    def bad(url, headers=None, timeout=25):
        if "/api/v3/depth" in url:
            return {"bids": [], "asks": []}  # empty book -> IndexError computing mid
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster, sleeper=lambda _: None)
    assert "orderbook" not in state
    assert "structure" in state and "perps" in state and "spot" in state


def test_series_candles_4h_present_on_happy_path():
    state = assemble_state(now_ts=NOW, getter=_getter, poster=_poster, sleeper=lambda _: None)
    assert "series" in state, state.get("_gaps")
    candles = state["series"]["candles_4h"]
    assert 0 < len(candles) <= 120
    for c in candles:
        assert set(c) == {"t", "o", "h", "l", "c", "v"}
        assert isinstance(c["t"], int)
        for k in ("o", "h", "l", "c", "v"):
            assert isinstance(c[k], float)


def test_series_avwap_present_and_aligned_to_candles_4h():
    state = assemble_state(now_ts=NOW, getter=_getter, poster=_poster, sleeper=lambda _: None)
    assert "series" in state, state.get("_gaps")
    candles = state["series"]["candles_4h"]
    assert "avwap" in state["series"], state.get("_gaps")
    av = state["series"]["avwap"]
    assert set(av) == {
        "from_swing_low", "from_swing_high",
        "anchor_low_t", "anchor_low_price", "anchor_high_t", "anchor_high_price",
    }
    assert len(av["from_swing_low"]) == len(candles)
    assert len(av["from_swing_high"]) == len(candles)
    assert isinstance(av["anchor_low_t"], int)
    assert isinstance(av["anchor_high_t"], int)
    assert isinstance(av["anchor_low_price"], float)
    assert isinstance(av["anchor_high_price"], float)


def test_series_avwap_absent_when_too_short_for_swings_but_candles_4h_survive():
    # Fabricate a 4h response with only 5 candles -- shorter than 2*k+1=11, so
    # recent_swings() returns None and avwap must be an honest gap, not a crash.
    short_raw = [
        [i * 4 * 3600 * 1000, "100", "110", "90", "105", "10", 0, 0, 0, "5", 0, 0]
        for i in range(5)
    ]

    def few_candles(url, headers=None, timeout=25):
        if "fapi.binance.com" in url and "/klines" in url and "interval=4h" in url:
            return short_raw
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=few_candles, poster=_poster, sleeper=lambda _: None)
    assert "series" in state, state.get("_gaps")
    assert len(state["series"]["candles_4h"]) == 5
    assert "avwap" not in state["series"]


def test_series_absent_when_candles_4h_fetch_fails():
    def bad(url, headers=None, timeout=25):
        if "fapi.binance.com" in url and "/klines" in url and "interval=4h" in url:
            raise HttpError("boom")
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster, sleeper=lambda _: None)
    assert "series" not in state
    # rest of state intact -- structure/perps use c4h too, so they also drop,
    # but blocks that don't depend on c4h must survive.
    assert "spot" in state
    assert any("candles_4h" in g for g in state["_gaps"])


def test_series_oi_4h_present_on_happy_path():
    state = assemble_state(now_ts=NOW, getter=_getter, poster=_poster, sleeper=lambda _: None)
    assert "series" in state, state.get("_gaps")
    oi_4h = state["series"]["oi_4h"]
    assert 0 < len(oi_4h) <= 120
    for row in oi_4h:
        assert set(row) == {"t", "oi_btc"}
        assert isinstance(row["t"], int)
        assert isinstance(row["oi_btc"], float)


def test_series_oi_4h_absent_when_fetch_fails():
    def bad(url, headers=None, timeout=25):
        if "/openInterestHist" in url and "period=4h" in url:
            raise HttpError("boom")
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster, sleeper=lambda _: None)
    assert "series" in state, state.get("_gaps")
    assert "oi_4h" not in state["series"]
    # rest of series survives
    assert "candles_4h" in state["series"]
    assert any("oi_4h" in g for g in state["_gaps"])


def test_series_funding_hist_present_on_happy_path():
    state = assemble_state(now_ts=NOW, getter=_getter, poster=_poster, sleeper=lambda _: None)
    assert "series" in state, state.get("_gaps")
    fh = state["series"]["funding_hist"]
    assert len(fh) > 0
    for row in fh:
        assert set(row) == {"t", "fr"}
        assert isinstance(row["t"], int)
        assert isinstance(row["fr"], float)


def test_series_funding_hist_absent_when_fetch_fails():
    def bad(url, headers=None, timeout=25):
        if "/fundingRate" in url:
            raise HttpError("boom")
        return _getter(url, headers, timeout)

    state = assemble_state(now_ts=NOW, getter=bad, poster=_poster, sleeper=lambda _: None)
    assert "series" in state, state.get("_gaps")
    assert "funding_hist" not in state["series"]
    assert "candles_4h" in state["series"]
    # build_perps also depends on funding -- perps drops too, but series survives
    assert "perps" not in state
    assert any("funding_hist" in g for g in state["_gaps"])


def test_series_cvd_4h_present_and_aligned_to_candles_4h():
    state = assemble_state(now_ts=NOW, getter=_getter, poster=_poster, sleeper=lambda _: None)
    assert "series" in state, state.get("_gaps")
    candles = state["series"]["candles_4h"]
    cvd = state["series"]["cvd_4h"]
    assert len(cvd) == len(candles)
    for c, v in zip(candles, cvd):
        assert v["t"] == c["t"]
        assert set(v) == {"t", "cvd"}
        assert isinstance(v["cvd"], float)


def test_depth_samples_use_injected_sleeper_not_real_time_sleep():
    # assemble_state's own `sleeper` kwarg must reach fetch_depth_samples: 5
    # samples -> 4 sleeper calls (between snapshots, not after the last).
    # This proves the plumbing is wired -- and that the default (real
    # time.sleep) is NOT used when a sleeper is supplied, so tests never hang.
    calls = []
    assemble_state(now_ts=NOW, getter=_getter, poster=_poster, sleeper=calls.append)
    assert calls == [2, 2, 2, 2]


def test_avwap_scalars_mirrored_into_structure():
    # The narrative cites the current AVWAP values: they must exist as
    # scalars the audit table can render (panel 2026-08-01, orphan numbers).
    state = assemble_state(now_ts=NOW, getter=_getter, poster=_poster, sleeper=lambda _: None)
    av = state["series"]["avwap"]
    last_low = next(x for x in reversed(av["from_swing_low"]) if x is not None)
    last_high = next(x for x in reversed(av["from_swing_high"]) if x is not None)
    assert state["structure"]["avwap_low_usd"] == round(last_low, 1)
    assert state["structure"]["avwap_high_usd"] == round(last_high, 1)
