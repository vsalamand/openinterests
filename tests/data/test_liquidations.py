from __future__ import annotations

from openinterests.data.compute.liquidations import build_liquidations


def _candle(t, o, c):
    return {"t": t, "o": o, "h": max(o, c), "l": min(o, c), "c": c}


def test_build_liquidations_long_build_tier_math_hand_verified():
    # Single hourly OI build of 100 BTC on a flat-to-up candle (close >= open ->
    # long build). entry = (100000 + 100000) / 2 = 100000.
    # 10x tier: qty = 100 * 0.40 = 40; lp = 100000 * (1 - 1/10 + 0.005) = 90500.
    # 25x tier: qty = 100 * 0.30 = 30; lp = 100000 * (1 - 1/25 + 0.005) = 96500.
    # 50x tier: qty = 100 * 0.20 = 20; lp = 100000 * (1 - 1/50 + 0.005) = 98500.
    # 100x tier: qty = 100 * 0.10 = 10; lp = 100000 * (1 - 1/100 + 0.005) = 99500.
    oi_1h = [{"t": 0, "oi_btc": 1000.0}, {"t": 3600, "oi_btc": 1100.0}]
    candles_1h = [_candle(0, 100000, 100000), _candle(3600, 100000, 100000)]
    out = build_liquidations(oi_1h, candles_1h, spot=100000)

    assert out["estimate"] is True
    assert out["spot"] == 100000
    assert out["long_clusters"] == [
        {"price": 90500, "btc": 40.0},
        {"price": 96500, "btc": 30.0},
        {"price": 98500, "btc": 20.0},
        {"price": 99500, "btc": 10.0},
    ]
    assert out["short_clusters"] == []
    assert out["top_long_price"] == 90500
    assert out["top_long_btc"] == 40.0
    assert out["top_short_price"] is None
    assert out["top_short_btc"] is None


def test_build_liquidations_short_build_tier_math():
    # OI build of 100 BTC on a down candle (close < open -> short build).
    # entry = (100000 + 99900) / 2 = 99950.
    # 10x tier: lp = 99950 * (1 + 1/10 - 0.005) = 109445.25 -> bucket 109500.
    oi_1h = [{"t": 0, "oi_btc": 1000.0}, {"t": 3600, "oi_btc": 1100.0}]
    candles_1h = [_candle(0, 100000, 99900), _candle(3600, 100000, 99900)]
    out = build_liquidations(oi_1h, candles_1h, spot=100000)

    assert out["short_clusters"][0] == {"price": 109500, "btc": 40.0}
    assert out["long_clusters"] == []
    assert out["top_short_price"] == 109500
    assert out["top_short_btc"] == 40.0
    assert out["top_long_price"] is None


def test_build_liquidations_skips_negative_and_zero_deltas():
    # OI falls, then stays flat: no builds anywhere -> empty clusters, but the
    # block is still present (estimate True), since inputs themselves were valid.
    oi_1h = [
        {"t": 0, "oi_btc": 1000.0},
        {"t": 3600, "oi_btc": 900.0},   # delta -100, skip
        {"t": 7200, "oi_btc": 900.0},   # delta 0, skip
    ]
    candles_1h = [_candle(0, 100000, 100000), _candle(3600, 100000, 99000),
                  _candle(7200, 99000, 99000)]
    out = build_liquidations(oi_1h, candles_1h, spot=100000)

    assert out["estimate"] is True
    assert out["long_clusters"] == []
    assert out["short_clusters"] == []
    assert out["top_long_price"] is None
    assert out["top_long_btc"] is None
    assert out["top_short_price"] is None
    assert out["top_short_btc"] is None


def test_build_liquidations_skips_hour_with_no_matching_candle():
    oi_1h = [{"t": 0, "oi_btc": 1000.0}, {"t": 3600, "oi_btc": 1100.0}]
    candles_1h = [_candle(0, 100000, 100000)]  # no candle at t=3600
    out = build_liquidations(oi_1h, candles_1h, spot=100000)
    assert out["long_clusters"] == []
    assert out["short_clusters"] == []


def test_build_liquidations_excludes_tiers_beyond_spot():
    # Entry far above spot: only the deepest-discount tiers (lower leverage)
    # land below spot; higher-leverage tiers liquidate above spot and are excluded.
    oi_1h = [{"t": 0, "oi_btc": 1000.0}, {"t": 3600, "oi_btc": 1100.0}]
    candles_1h = [_candle(0, 200000, 200000), _candle(3600, 200000, 200000)]
    out = build_liquidations(oi_1h, candles_1h, spot=100000)
    # 10x: lp = 200000*0.905 = 181000 -- still above spot 100000, excluded.
    assert out["long_clusters"] == []


def test_build_liquidations_top5_truncation_and_sort_order():
    # Six distinct hourly builds at widely different price levels each produce
    # a distinct bucket via the 10x tier alone; only the top 5 by size survive,
    # sorted descending by btc.
    oi_1h = [{"t": 0, "oi_btc": 0.0}]
    candles_1h = [_candle(0, 100000, 100000)]
    cumulative = 0.0
    for i in range(1, 7):
        t = i * 3600
        price = 100000 + i * 10000  # distinct entry per hour -> distinct bucket
        cumulative += i * 100.0     # increasing delta sizes: 100, 200, ..., 600
        oi_1h.append({"t": t, "oi_btc": cumulative})
        candles_1h.append(_candle(t, price, price))
    out = build_liquidations(oi_1h, candles_1h, spot=10_000_000)  # spot high enough for all lp
    assert len(out["long_clusters"]) == 5
    btcs = [c["btc"] for c in out["long_clusters"]]
    assert btcs == sorted(btcs, reverse=True)


def test_build_liquidations_none_when_oi_empty():
    assert build_liquidations([], [{"t": 0, "o": 1, "h": 1, "l": 1, "c": 1}], spot=1) is None


def test_build_liquidations_none_when_oi_single_point():
    assert build_liquidations([{"t": 0, "oi_btc": 1.0}],
                               [{"t": 0, "o": 1, "h": 1, "l": 1, "c": 1}], spot=1) is None


def test_build_liquidations_none_when_candles_empty():
    oi_1h = [{"t": 0, "oi_btc": 1.0}, {"t": 3600, "oi_btc": 2.0}]
    assert build_liquidations(oi_1h, [], spot=1) is None
