"""Observed whale liquidation zones — HL clearinghouse (no network)."""
from __future__ import annotations

from openinterests.data.adapters.hyperliquid import fetch_whale_positions
from openinterests.data.compute.liquidations import build_hl_liquidations

LEADERBOARD = {"leaderboardRows": [
    {"ethAddress": "0xaaa", "accountValue": "9000000"},
    {"ethAddress": "0xbbb", "accountValue": "5000000"},
    {"ethAddress": "0xccc", "accountValue": "20000000"},
    {"ethAddress": None, "accountValue": "99999999"},      # skipped: no address
]}

STATES = {
    "0xccc": {"assetPositions": [
        {"position": {"coin": "BTC", "szi": "120.0", "liquidationPx": "61250.0",
                      "positionValue": "7800000"}},
        {"position": {"coin": "ETH", "szi": "-500", "liquidationPx": "2100",
                      "positionValue": "950000"}},
    ]},
    "0xaaa": {"assetPositions": [
        {"position": {"coin": "BTC", "szi": "-40", "liquidationPx": "68900",
                      "positionValue": "2600000"}},
        {"position": {"coin": "BTC", "szi": "10", "liquidationPx": None,
                      "positionValue": "640000"}},        # cross: no liq px
    ]},
    "0xbbb": {"assetPositions": []},
}


def _getter(url, **kw):
    return LEADERBOARD


def _poster(url, payload, **kw):
    assert payload["type"] == "clearinghouseState"
    return STATES[payload["user"]]


def test_fetch_whale_positions_filters_coin_and_ranks_by_account_value():
    rows = fetch_whale_positions(coin="BTC", top_n=2, getter=_getter,
                                 poster=_poster)
    # top_n=2 by accountValue -> 0xccc (20M) and 0xaaa (9M); 0xbbb cut.
    # BTC only, null liquidationPx skipped.
    assert [(r["px"], r["szi"]) for r in rows] == [(61250.0, 120.0),
                                                   (68900.0, -40.0)]
    eth = fetch_whale_positions(coin="ETH", top_n=3, getter=_getter,
                                poster=_poster)
    assert len(eth) == 1 and eth[0]["px"] == 2100.0


def test_build_hl_liquidations_clusters_by_side_of_spot():
    positions = [
        {"px": 61250.0, "szi": 120.0, "value_usd": 7_800_000},
        {"px": 61400.0, "szi": 80.0, "value_usd": 3_200_000},   # same 0.5% zone
        {"px": 58000.0, "szi": 15.0, "value_usd": 900_000},
        {"px": 68900.0, "szi": -40.0, "value_usd": 2_600_000},
    ]
    out = build_hl_liquidations(positions, spot=64500.0)
    assert out["observed"] is True and out["n_positions"] == 4
    # 61,250 and 61,400 collapse into one ~11M zone below spot.
    assert out["long_zones"][0]["musd"] == 11.0
    assert abs(out["long_zones"][0]["px"] - 61300) < 325   # 0.5% grid
    assert out["short_zones"][0]["px"] > 64500
    assert out["total_below_musd"] == 11.9
    assert out["total_above_musd"] == 2.6
    assert build_hl_liquidations([], 64500.0) is None


# --- B-05: a zone nobody can reach is noise (panel 2026-08-07) ------------
def test_zones_far_from_spot_are_dropped():
    """"Top whale long-liq zone $19,686" beside a $64k spot, and another at
    +427%: real numbers about real positions, irrelevant to any horizon
    this product plans on, and they made the whole block read as noise."""
    from openinterests.data.compute.liquidations import build_hl_liquidations
    spot = 64000.0
    out = build_hl_liquidations([
        {"px": 19686.0, "value_usd": 50e6, "szi": 1},    # -69%: dropped
        {"px": 340483.0, "value_usd": 90e6, "szi": -1},  # +432%: dropped
        {"px": 61000.0, "value_usd": 12e6, "szi": 1},    # -4.7%: kept
        {"px": 67000.0, "value_usd": 8e6, "szi": -1},    # +4.7%: kept
    ], spot)
    longs = [z["px"] for z in out["long_zones"]]
    shorts = [z["px"] for z in out["short_zones"]]
    assert all(abs(px - spot) / spot <= 0.15 for px in longs + shorts)
    assert longs and shorts                      # the relevant ones survive
    # the aggregate posture still counts EVERY position: it is a positioning
    # axis, not a level, and its archive must stay comparable over time
    assert out["whale_long_musd"] == 62.0 and out["whale_short_musd"] == 98.0
