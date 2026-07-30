"""Structural backtest engine — synthetic-candle tests (no network)."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "backtest_structure", REPO / "analysis" / "backtest_structure.py")
bt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bt)

H4 = 4 * 3600


def _c(t, low, high, close, vol=100.0):
    return {"t": t, "o": close, "h": high, "l": low, "c": close,
            "vb": vol / 2, "vs": vol / 2}


def test_simulate_target_invalidation_expiry_and_same_candle():
    # Long from 64,500, target 66,000, inv 64,000.
    mk = lambda seq: [_c(i * H4, lo, hi, cl) for i, (lo, hi, cl) in enumerate(seq)]

    tgt = bt._simulate(mk([(64400, 64600, 64500), (64800, 66100, 66000)]),
                       1, "long", 64500.0, 66000.0, 64000.0)
    assert tgt["status"] == "target_hit"
    assert tgt["r"] == 3.0  # (66000-64500)/500

    inv = bt._simulate(mk([(64400, 64600, 64500), (63900, 64600, 64000)]),
                       1, "long", 64500.0, 66000.0, 64000.0)
    assert inv["status"] == "invalidated" and inv["r"] == -1.0

    both = bt._simulate(mk([(64400, 64600, 64500), (63900, 66100, 65000)]),
                        1, "long", 64500.0, 66000.0, 64000.0)
    assert both["status"] == "invalidated"  # same-candle rule, conservative

    quiet = [(64400, 64700, 64550)] * 35
    exp = bt._simulate(mk(quiet), 1, "long", 64500.0, 66000.0, 64000.0)
    assert exp["status"] == "expired"
    assert exp["r"] == 0.1  # (64550-64500)/500


def test_race_conservative_ordering():
    mk = lambda seq: [_c(i * H4, lo, hi, cl) for i, (lo, hi, cl) in enumerate(seq)]
    # Target touched first -> True.
    assert bt._race(mk([(0, 0, 0), (64800, 66100, 66000)]),
                    1, "long", 66000.0, 64000.0) is True
    # POC touched first -> False; both in one candle -> False (conservative).
    assert bt._race(mk([(0, 0, 0), (63900, 64600, 64200)]),
                    1, "long", 66000.0, 64000.0) is False
    assert bt._race(mk([(0, 0, 0), (63900, 66100, 65000)]),
                    1, "long", 66000.0, 64000.0) is False


def _synthetic_breakout_series():
    """24 wide days (comp VA wide, VAH ~66-67k) then 6 tight days at 64,000
    (weekly VA narrow), then a breakout day closing 64,500 and a rally that
    touches the comp edge."""
    candles = []
    t = 0
    # Wide regime ABOVE the later acceptance: comp VA expands upward, so the
    # comp VAH (the long target) sits well above the tight week.
    for d in range(24):
        px = [65000, 66000, 67000, 65000, 66000, 67000][d % 6]
        for _ in range(6):
            candles.append(_c(t, px - 200, px + 200, px, vol=300))
            t += H4
    # Tight regime: one week accepted at 64,000 (weekly VA hugs 64,000).
    for _ in range(6):
        for _ in range(6):
            candles.append(_c(t, 63900, 64100, 64000, vol=500))
            t += H4
    # Breakout day: last candle closes 64,500 above the weekly VAH.
    for i in range(5):
        candles.append(_c(t, 63950, 64200, 64100, vol=100)); t += H4
    candles.append(_c(t, 64300, 64550, 64500, vol=100)); t += H4
    # Rally: touches 67,000+ (comp VAH region) without revisiting 64,000.
    for _ in range(6):
        candles.append(_c(t, 64600, 67500, 67000, vol=100)); t += H4
    return candles


def test_run_backtest_finds_the_breakout_and_scores_it():
    res = bt.run_backtest(_synthetic_breakout_series())
    assert len(res["trades"]) == 1
    trade = res["trades"][0]
    assert trade["dir"] == "long"
    assert trade["status"] == "target_hit"
    assert trade["r"] == 3.0
    assert trade["rr_at_entry"] == 3.0
    assert True in res["base"]  # the breakout's base-rate row
    # Report renders without touching the network.
    md = bt.render_report(res)
    assert "Base rate" in md and "expectancy" in md
