"""The real-data smoke — the only check that does not drive fakes.

Its INVARIANTS are testable here with synthetic broken states; what cannot
be tested here is the data itself, which is the whole point of running it
on the VPS against the live market.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("smoke", REPO / "deploy" / "smoke.py")
smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smoke)


def _run(state):
    smoke.fails.clear()
    smoke.checked = 0
    smoke.state_invariants(state, "BTC")
    return list(smoke.fails)


def test_a_clean_state_passes_every_invariant():
    assert _run({
        "structure": {"spot_usd": 64000.0,
                      "vp_session": {"val": 63800.0, "vah": 64200.0}},
        "orderbook": {"bid_walls": [{"price": 63900.0}],
                      "ask_walls": [{"price": 64100.0}]},
        "liquidations_hl": {"long_zones": [{"px": 61000.0}]},
        "macro": {"events": "Aug 07 12:30 UTC Claims", "next_event_ts": 1},
    }) == []


def test_the_shapes_that_reached_the_reader_through_a_green_suite():
    """Each of these shipped: a price on both sides of the book, a session
    value area with no width, a liquidation zone 70% away, a populated
    calendar with no structured next event."""
    broken = _run({
        "structure": {"spot_usd": 64000.0,
                      "vp_session": {"val": 64000.0, "vah": 64000.0}},
        "orderbook": {"bid_walls": [{"price": 64000.0}],
                      "ask_walls": [{"price": 64000.0}]},
        "liquidations_hl": {"long_zones": [{"px": 19686.0}]},
        "macro": {"events": "Aug 07 12:30 UTC Claims"},
    })
    assert len(broken) == 4, broken


def test_a_wall_the_appendix_cannot_show_is_a_finding():
    """The table carries three per side; a fourth the prose could cite
    would be unverifiable — the shape that made a real number read as
    invented."""
    fails = _run({
        "structure": {"spot_usd": 64000.0},
        "orderbook": {"ask_walls": [{"price": 64100.0 + i} for i in range(4)]},
    })
    assert any("beyond the three" in f for f in fails), fails


def test_a_missing_spot_stops_the_run_rather_than_cascading():
    fails = _run({"structure": {}})
    assert fails == ["BTC: spot present"]
