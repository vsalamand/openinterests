from __future__ import annotations
import os
import time

import pytest

pytestmark = pytest.mark.skipif(
    not os.environ.get("MMT_API_KEY"),
    reason="live MMT fetch needs MMT_API_KEY (opt-in)",
)


def test_live_fetch_produces_microstructure():
    from openinterests.data.assemble import assemble_state
    state = assemble_state(now_ts=int(time.time()))
    # microstructure must be present and sane against the real API
    assert "structure" in state, state.get("_gaps")
    assert state["structure"]["spot_usd"] and state["structure"]["spot_usd"] > 0
    assert "perps" in state and state["perps"]["funding_8h_pct"] is not None
    assert "levels" in state and state["levels"]["bull_trigger_usd"]
