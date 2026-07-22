from __future__ import annotations
from openinterests.data.compute.flow import build_perps, build_spot, cvd_series


def test_build_perps_hl_none_has_exactly_binance_fields():
    c4 = [{"c": 100000, "vb": 60, "vs": 40}]                 # taker = 60/40 = 1.5
    oi = [{"t": i, "c": c} for i, c in enumerate(
        [900e6, 910e6, 930e6, 950e6, 960e6, 980e6, 990e6, 1000e6])]
    funding = [{"fr": 0.0001}]                               # *100 -> 0.01%
    p = build_perps(c4, oi, funding, spot=100000, hl=None)
    assert set(p.keys()) == {"oi_btc", "oi_d24h_pct", "funding_8h_pct", "taker_4h", "cohort_7d"}
    assert p["oi_btc"] == 10000                              # 1e9 / 1e5
    assert p["taker_4h"] == 1.5
    assert p["funding_8h_pct"] == 0.01
    # cohort base = index -8 = 900e6 ; build = (1000e6 - 900e6)/1e5 = 1000
    assert p["cohort_7d"] == {"btc": 1000}
    # oi_d24h_pct stays the 1-day delta (index -1 vs -2)
    assert p["oi_d24h_pct"] == round((1000e6 - 990e6) / 990e6 * 100, 2)


def test_build_perps_cohort_clamps_on_net_decline():
    oi = [{"t": i, "c": c} for i, c in enumerate([1000e6, 900e6])]
    p = build_perps([{"vb": 1, "vs": 1, "c": 100000}], oi, [{"fr": 0.0}], 100000)
    assert p["cohort_7d"]["btc"] == 0


def test_build_perps_adds_hl_cross_venue_fields():
    c4 = [{"c": 100000, "vb": 60, "vs": 40}]
    oi = [{"t": i, "c": c} for i, c in enumerate([900e6, 1000e6])]
    funding = [{"fr": 0.00005}]                              # binance 8h% = 0.005
    hl = {"funding": 0.0000125, "open_interest_btc": 12000}
    p = build_perps(c4, oi, funding, spot=100000, hl=hl)
    assert p["funding_8h_pct_hl"] == round(0.0000125 * 8 * 100, 6)   # 0.01
    assert p["funding_divergence_pts"] == round(0.01 - 0.005, 6)     # 0.005
    assert p["oi_btc_hl"] == 12000
    assert p["oi_btc_total"] == p["oi_btc"] + 12000


def test_build_spot_cvd_sign_and_premium():
    c1h = [{"c": 100, "vb": 100, "vs": 50}, {"c": 100, "vb": 80, "vs": 30}]  # net = +100
    s = build_spot(c1h, spot=100, coinbase_candles_24h=[{"c": 101}])
    assert s["cvd_24h_btc"] == round(100, 1)                # +100.0, positive sign, no /spot
    assert s["coinbase_premium_pct"] == round((101 / 100 - 1) * 100, 3)      # 1.0


def test_build_spot_zero_spot_is_safe():
    out = build_spot([{"c": 0, "vb": 3, "vs": 1}], spot=0, coinbase_candles_24h=[{"c": 101}])
    assert out["cvd_24h_btc"] == 2.0                        # net = 2, no division by spot
    assert "coinbase_premium_pct" not in out                # guarded, not computed


def test_cvd_series_cumulative_and_aligned():
    candles = [
        {"t": 100, "vb": 10, "vs": 4},    # +6  -> running 6
        {"t": 200, "vb": 3, "vs": 8},     # -5  -> running 1
        {"t": 300, "vb": 5, "vs": 5},     # 0   -> running 1
        {"t": 400, "vb": 2, "vs": 0},     # +2  -> running 3
    ]
    out = cvd_series(candles)
    assert out == [
        {"t": 100, "cvd": 6.0},
        {"t": 200, "cvd": 1.0},
        {"t": 300, "cvd": 1.0},
        {"t": 400, "cvd": 3.0},
    ]
    assert len(out) == len(candles)


def test_cvd_series_missing_vb_vs_defaults_to_zero():
    candles = [{"t": 1, "vb": 5}, {"t": 2, "vs": 2}, {"t": 3}]
    out = cvd_series(candles)
    assert out == [
        {"t": 1, "cvd": 5.0},
        {"t": 2, "cvd": 3.0},
        {"t": 3, "cvd": 3.0},
    ]


def test_cvd_series_empty_input():
    assert cvd_series([]) == []
