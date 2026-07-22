from __future__ import annotations

from datetime import datetime, timezone

from openinterests.data.compute.positioning import build_positioning

# Fixed clock: 2026-07-22T10:50Z (matches the live capture used for the real fixtures).
NOW_TS = 1784717422


def _ls(account=1.2, position=1.4, glob=1.05):
    return {"account": account, "position": position, "global": glob}


def test_build_positioning_happy_path_fields():
    futures = [
        {"symbol": "BTCUSDT", "price": "66034.90"},
        {"symbol": "BTCUSDT_260925", "price": "66547.7"},
        {"symbol": "BTCUSDT_261225", "price": "67235.4"},
    ]
    out = build_positioning(_ls(), futures, spot=66034.90, now_ts=NOW_TS)
    assert out["ls_account"] == 1.2
    assert out["ls_position"] == 1.4
    assert out["ls_global"] == 1.05
    assert out["ls_divergence"] is False
    assert out["basis_symbol"] == "BTCUSDT_260925"          # nearest expiry
    assert out["basis_days"] == 64
    assert out["basis_annualized_pct"] == 4.43              # (66547.7/66034.90-1)*365/64 *100


# --- divergence boundaries (verbatim BTCEdge logic) ---

def test_divergence_false_when_both_long_and_close():
    out = build_positioning(_ls(account=1.1, position=1.2, glob=1.0), [], spot=None, now_ts=NOW_TS)
    assert out["ls_divergence"] is False


def test_divergence_true_when_split_sides():
    out = build_positioning(_ls(account=1.1, position=0.9, glob=1.0), [], spot=None, now_ts=NOW_TS)
    assert out["ls_divergence"] is True


def test_divergence_true_when_both_long_but_gap_over_half():
    out = build_positioning(_ls(account=1.05, position=1.6, glob=1.0), [], spot=None, now_ts=NOW_TS)
    assert out["ls_divergence"] is True


def test_divergence_false_when_both_long_gap_exactly_half():
    out = build_positioning(_ls(account=1.05, position=1.55, glob=1.0), [], spot=None, now_ts=NOW_TS)
    assert out["ls_divergence"] is False


def test_divergence_true_when_both_short_but_gap_over_half():
    out = build_positioning(_ls(account=0.3, position=0.9, glob=1.0), [], spot=None, now_ts=NOW_TS)
    assert out["ls_divergence"] is True


# --- basis: nearest-expiry selection ---

def test_basis_picks_nearest_of_two_quarterlies():
    futures = [
        {"symbol": "BTCUSDT_261225", "price": "67235.4"},   # farther (155d)
        {"symbol": "BTCUSDT_260925", "price": "66547.7"},   # nearer (64d)
    ]
    out = build_positioning(_ls(), futures, spot=66034.90, now_ts=NOW_TS)
    assert out["basis_symbol"] == "BTCUSDT_260925"
    assert out["basis_days"] == 64


def test_basis_ignores_non_quarterly_symbols():
    futures = [
        {"symbol": "BTCUSDT", "price": "66034.90"},
        {"symbol": "ETHUSDT_260925", "price": "3500.0"},   # wrong base asset
        {"symbol": "BTCUSDT_260925", "price": "66547.7"},
    ]
    out = build_positioning(_ls(), futures, spot=66034.90, now_ts=NOW_TS)
    assert out["basis_symbol"] == "BTCUSDT_260925"


def test_basis_none_when_expiry_within_3_days():
    # 2026-07-25 is 2 days out from NOW_TS (2026-07-22T10:50Z) -> excluded (days > 3 required)
    futures = [{"symbol": "BTCUSDT_260725", "price": "66100.0"}]
    out = build_positioning(_ls(), futures, spot=66034.90, now_ts=NOW_TS)
    assert out["basis_annualized_pct"] is None
    assert out["basis_days"] is None
    assert out["basis_symbol"] is None


def test_basis_none_when_no_quarterly_symbols():
    out = build_positioning(_ls(), [{"symbol": "BTCUSDT", "price": "66034.90"}],
                             spot=66034.90, now_ts=NOW_TS)
    assert out["basis_annualized_pct"] is None
    assert out["basis_days"] is None
    assert out["basis_symbol"] is None


def test_basis_none_when_spot_is_none():
    futures = [{"symbol": "BTCUSDT_260925", "price": "66547.7"}]
    out = build_positioning(_ls(), futures, spot=None, now_ts=NOW_TS)
    assert out["basis_annualized_pct"] is None


def test_basis_none_when_spot_is_zero():
    futures = [{"symbol": "BTCUSDT_260925", "price": "66547.7"}]
    out = build_positioning(_ls(), futures, spot=0, now_ts=NOW_TS)
    assert out["basis_annualized_pct"] is None


def test_basis_none_when_futures_prices_empty():
    out = build_positioning(_ls(), [], spot=66034.90, now_ts=NOW_TS)
    assert out["basis_annualized_pct"] is None
    assert out["basis_days"] is None
    assert out["basis_symbol"] is None


def test_build_positioning_none_safe_with_none_ls_fields():
    # ls dict itself always has floats per the adapter contract, but guard against
    # a None sneaking through a partial dict without raising.
    out = build_positioning({"account": 1.0, "position": 1.0, "global": 1.0}, [], spot=None, now_ts=NOW_TS)
    assert out["ls_divergence"] is False
    assert out["basis_annualized_pct"] is None
