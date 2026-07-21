from __future__ import annotations
from openinterests.data.compute.flow import build_perps, build_spot


def test_build_perps_units():
    c4 = [{"c": 64121, "vb": 9500, "vs": 9900}]          # taker = 9500/9900 ≈ 0.9596
    oi = [{"c": 6.60e9}, {"c": 6.57e9}]                  # -0.4545% ; oi_btc = 6.57e9/64146
    st = [{"fr": 0.000086, "lb": 40000, "ls": 52000}, {"fr": 0.000044, "lb": 26000, "ls": 33000}]
    p = build_perps(c4, oi, st, spot=64146)
    assert round(p["taker_4h"], 3) == 0.960
    assert round(p["funding_8h_pct"], 4) == 0.0044       # 0.000044 * 100
    assert round(p["oi_d24h_pct"], 2) == -0.45
    assert p["oi_btc"] == round(6.57e9 / 64146)
    assert p["liq_24h"] == {"buy": 26000, "sell": 33000}


def test_build_spot_cvd_and_premium():
    # 24h of 1h candles; net (vb-vs) = -1000*price worth over the window
    c1h = [{"c": 64000, "vb": 1000, "vs": 1100}, {"c": 64000, "vb": 900, "vs": 1000}]
    s = build_spot(c1h, spot=64000, coinbase_candles_24h=[{"c": 63954}])
    assert s["cvd_24h_btc"] == round((sum(c["vb"] - c["vs"] for c in c1h)) / 64000, 1)
    assert round(s["coinbase_premium_pct"], 3) == round((63954 / 64000 - 1) * 100, 3)


def test_build_spot_zero_spot_is_safe():
    out = build_spot([{"c": 0, "vb": 1, "vs": 1}], spot=0, coinbase_candles_24h=[{"c": 63954}])
    assert out.get("cvd_24h_btc") is None
    assert "coinbase_premium_pct" not in out  # guarded, not computed


def test_build_perps_cohort_7d_is_multiday_build():
    # OI rising across the window: base 6.0e9 -> now 6.8e9; spot 64000
    oi = [{"t": i, "c": c} for i, c in enumerate([6.0e9, 6.1e9, 6.2e9, 6.3e9, 6.4e9, 6.5e9, 6.7e9, 6.8e9])]
    p = build_perps([{"vb": 100, "vs": 100, "c": 64000}], oi, [{"fr": 0.0001, "lb": 0, "ls": 0}], 64000)
    # net build = (6.8e9 - 6.0e9)/64000 = 12500
    assert p["cohort_7d"]["btc"] == 12500
    # oi_d24h_pct stays the 1-day delta (6.8 vs 6.7)
    assert p["oi_d24h_pct"] == round((6.8e9 - 6.7e9) / 6.7e9 * 100, 2)


def test_build_perps_cohort_7d_clamps_on_net_decline():
    oi = [{"t": i, "c": c} for i, c in enumerate([6.8e9, 6.5e9])]
    p = build_perps([{"vb": 1, "vs": 1, "c": 64000}], oi, [{"fr": 0.0, "lb": 0, "ls": 0}], 64000)
    assert p["cohort_7d"]["btc"] == 0
