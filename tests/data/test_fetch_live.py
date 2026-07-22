from __future__ import annotations
import os
import time

import pytest

pytestmark = pytest.mark.skipif(
    not os.environ.get("OI_LIVE"),
    reason="live network fetch, opt-in (set OI_LIVE=1)",
)


def test_live_fetch_produces_microstructure():
    from openinterests.data.assemble import assemble_state
    state = assemble_state(now_ts=int(time.time()))
    assert "structure" in state, state.get("_gaps")
    spot = state["structure"]["spot_usd"]
    assert spot and spot > 0
    assert "perps" in state and state["perps"]["funding_8h_pct"] is not None
    # Hyperliquid is non-critical: either the cross-venue total is present, or a gap explains it
    assert ("oi_btc_total" in state["perps"]) or any("hyperliquid" in g for g in state.get("_gaps", []))
    assert "levels" in state and state["levels"]["bull_trigger_usd"]
    # Deribit options is non-critical: sane block, or a gap explains its absence
    if "options" in state:
        o = state["options"]
        assert o["max_pain"] is not None
        assert 0.75 * spot <= o["max_pain"] <= 1.25 * spot     # max_pain near spot
        assert o["iv_front_pct"] is not None
        assert 10 <= o["iv_front_pct"] <= 200                  # plausible IV %
    else:
        assert any("options" in g for g in state.get("_gaps", []))
    # macro is non-critical: sane correlations (or a gap explains its absence)
    if "macro" in state:
        m = state["macro"]
        for k in ("corr_nq", "corr_dxy"):
            assert m[k] is None or (-1.0 <= m[k] <= 1.0)
        assert m["events"] is None or isinstance(m["events"], str)
    else:
        assert any(g.startswith(("macro_nq", "macro_dxy", "macro_compute")) for g in state.get("_gaps", []))

    # stablecoins is non-critical: plausible total supply (or a gap)
    if "stablecoins" in state:
        assert state["stablecoins"]["total_usd"] > 1e11      # ~$100B+ total supply
    else:
        assert any("stablecoins" in g for g in state.get("_gaps", []))

    # liquidations is a non-critical ESTIMATE (not observed): sane clusters
    # (longs below spot, shorts above), or a gap explains its absence. The
    # honesty flag must always be True when the block is present.
    if "liquidations" in state:
        liq = state["liquidations"]
        assert liq["estimate"] is True
        for cluster in liq["long_clusters"]:
            assert cluster["price"] < spot
        for cluster in liq["short_clusters"]:
            assert cluster["price"] > spot
    else:
        assert any("oi_1h" in g or "liquidations" in g for g in state.get("_gaps", []))

    # orderbook walls: non-critical, samples the real ~8s window (5x2s
    # default). Walls must sit within +/-5% of mid, sizes must be sane, and
    # the persistence (stability) flags must be present when a wall exists.
    if "orderbook" in state:
        ob = state["orderbook"]
        assert ob["mid"] and ob["mid"] > 0
        for wall in ob["bid_walls"] + ob["ask_walls"]:
            assert abs(wall["price"] - ob["mid"]) / ob["mid"] <= 0.06  # +/-5% w/ bucket slack
            assert wall["btc"] >= 0
            assert isinstance(wall["stable"], bool)
        if ob["top_bid_wall_price"] is not None:
            assert isinstance(ob["top_bid_wall_stable"], bool)
        if ob["top_ask_wall_price"] is not None:
            assert isinstance(ob["top_ask_wall_stable"], bool)
    else:
        assert any("depth" in g or "orderbook" in g for g in state.get("_gaps", []))
