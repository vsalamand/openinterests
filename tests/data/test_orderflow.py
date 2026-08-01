"""Orderflow proxies — absorption / delta divergence / OI flush (no network)."""
from __future__ import annotations

from openinterests.data.compute.orderflow import build_orderflow

H4 = 4 * 3600


def _c(i, close, vol=100.0, spread=100.0, vb=None):
    v = vol / 2
    return {"t": i * H4, "o": close, "h": close + spread, "l": close - spread,
            "c": close, "vb": vb if vb is not None else v,
            "vs": vol - (vb if vb is not None else v)}


def _quiet(n, close=64000.0):
    return [_c(i, close) for i in range(n)]


def test_no_signal_returns_none():
    assert build_orderflow(_quiet(140)) is None
    assert build_orderflow(_quiet(50)) is None  # not enough history


def test_absorption_flags_outsized_volume_with_no_displacement():
    candles = _quiet(140)
    # Last candle: 4x median volume inside HALF the median range.
    candles[-1] = _c(139, 64050.0, vol=400.0, spread=50.0)
    out = build_orderflow(candles)
    assert out["absorption_px"] == 64050.0
    assert out["absorption_vol_x"] == 4.0
    assert out["absorption_age_h"] == 0
    # Same volume with a WIDE range is displacement, not absorption.
    candles[-1] = _c(139, 64050.0, vol=400.0, spread=300.0)
    out = build_orderflow(candles)
    assert out is None or "absorption_px" not in out


def test_cvd_divergence_bearish_on_unconfirmed_high():
    # First half: rally to 65,000 with strong buying (vb high). Second half:
    # marginally higher high at 65,100 while sellers dominate every candle ->
    # cumulative delta peaks in the FIRST half -> bearish divergence.
    candles = _quiet(110)
    for j, px in enumerate([64200, 64500, 64800, 65000, 64300] * 3):  # 15, vb 80%
        candles.append(_c(110 + j, float(px), vol=100.0, vb=80.0))
    base = len(candles)
    for j in range(15):  # 15 drift candles to a higher high on 90% selling
        px = 64900.0 + 20 * j  # tops at 65,180 > 65,000
        candles.append(_c(base + j, px, vol=100.0, vb=10.0))
    out = build_orderflow(candles)
    assert out["cvd_divergence"] == "bearish"


def test_oi_flush_detected_from_24h_drop():
    candles = _quiet(140)
    oi = [{"t": i * H4, "oi_btc": 100000.0} for i in range(20)]
    for k in range(1, 7):  # -6% over the last 6 candles (24h)
        oi[-k]["oi_btc"] = 100000.0 * (1 - 0.01 * (7 - k))
    out = build_orderflow(candles, oi)
    assert out["oi_flush_24h_pct"] <= -4.0
    # Flat OI -> no flush key.
    flat = [{"t": i * H4, "oi_btc": 100000.0} for i in range(20)]
    assert build_orderflow(candles, flat) is None
