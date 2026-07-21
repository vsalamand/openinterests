from __future__ import annotations
from openinterests.data.compute.flow import build_perps, build_spot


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
