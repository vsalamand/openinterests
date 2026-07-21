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
    assert state["structure"]["spot_usd"] and state["structure"]["spot_usd"] > 0
    assert "perps" in state and state["perps"]["funding_8h_pct"] is not None
    # Hyperliquid is non-critical: either the cross-venue total is present, or a gap explains it
    assert ("oi_btc_total" in state["perps"]) or any("hyperliquid" in g for g in state.get("_gaps", []))
    assert "levels" in state and state["levels"]["bull_trigger_usd"]
