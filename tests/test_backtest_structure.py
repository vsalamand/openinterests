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


def test_close_mode_invalidation_survives_wicks():
    # Wick through the invalidation does NOT exit in close mode; a daily
    # close beyond it does, at that close (r can be worse than -1).
    mk = lambda seq, t0=0: [_c(t0 + i * H4, lo, hi, cl)
                            for i, (lo, hi, cl) in enumerate(seq)]
    # start=1; candles 1..5 wick below inv 64,000 but close above; candle 5
    # (t=5*H4, day-final) closes at 63,800 -> invalidated at 63,800.
    seq = [(64400, 64600, 64500),
           (63900, 64600, 64200),   # wick through 64,000, closes above
           (63950, 64500, 64300),
           (63900, 64400, 64100),
           (63850, 64300, 64050),
           (63700, 64100, 63800)]   # t=5*H4 -> day-final close below inv
    res = bt._simulate(mk(seq), 1, "long", 64500.0, 66000.0, 64000.0,
                       exit_mode="close")
    assert res["status"] == "invalidated"
    assert res["r"] == -1.4  # (63800-64500)/500

    # Same series in touch mode dies on the first wick at -1R.
    res_t = bt._simulate(mk(seq), 1, "long", 64500.0, 66000.0, 64000.0,
                         exit_mode="touch")
    assert res_t["status"] == "invalidated" and res_t["r"] == -1.0


def test_retest_entry_and_grid_protocol_render():
    # Retest config: after the breakout close, a pullback touches the broken
    # VAH and closes back above -> entry at that 4h close.
    candles = _synthetic_breakout_series()
    # Insert a retest candle right after the breakout day: touches 64,100
    # region (weekly VAH ~64,000-64,100) and closes back above.
    cfg = {"exit": "touch", "inv": "wpoc", "entry": "retest"}
    res = bt.run_backtest(candles, cfg)
    pop = res["trades"] + res["observations"]
    # The rally candles never pull back to the level -> retest never fills.
    assert pop == []
    # Grid protocol renders end-to-end on synthetic data (no crash, all cells).
    md = bt.run_protocol(candles)
    assert "PROTOCOL V2" in md and "touch/wpoc/close" in md


def test_flags_and_funding_percentile():
    ts, pct = bt.rolling_funding_pctile(
        [{"t": i * 28800, "fr": 0.0001 * i} for i in range(300)])
    assert pct[-1] == 100.0  # monotonically rising -> latest is top pctile
    assert bt._funding_pct_at((ts, pct), ts[-1] + 1) == 100.0
    assert bt._funding_pct_at(None, 123) is None


def test_efficiency_ratio_and_regimes():
    trend = [100.0 + i for i in range(130)]           # straight line -> ER 1.0
    chop = [100.0 + (i % 2) for i in range(130)]      # pure chop -> ER ~0
    assert bt.efficiency_ratio(trend)[-1] == 1.0
    assert bt.efficiency_ratio(chop)[-1] <= 0.05
    # Regime needs 30 trailing ER values; a chop tail after a trend flips it.
    mixed = trend + [trend[-1] + (i % 2) for i in range(60)]
    reg = bt.regimes(mixed)
    assert reg[129] in (None, "trending", "ranging")
    assert reg[-1] == "ranging"


def test_mr_family_fades_the_breakout():
    # Same synthetic series: close above weekly VAH -> MR shorts back to the
    # weekly POC; the subsequent rally through the comp edge invalidates it.
    candles = _synthetic_breakout_series()
    res = bt.run_backtest_mr(candles, "cedge")
    assert res["trades"], "MR family should fade the breakout close"
    tr = res["trades"][0]
    assert tr["dir"] == "short"
    assert tr["status"] == "invalidated" and tr["r"] == -1.0
    # V3 protocol report renders end-to-end.
    md = bt.run_protocol_v3(candles)
    assert "PROTOCOL V3" in md and "momentum(V1)" in md and "mr/cedge" in md


def test_v4_wickfail_rotation():
    # Poke above the weekly VAH that closes back inside -> short toward the
    # VAL, invalidated at the poke extreme; here the market rotates -> target.
    candles = []
    t = 0
    # 30 days accepted across TWO buckets (63,900 / 64,100) so the weekly
    # value area has width: VAL 63,900 / VAH 64,100.
    for d in range(30):
        px = 63900 if d % 2 == 0 else 64100
        for _ in range(6):
            candles.append(_c(t, px - 100, px + 100, px, vol=500)); t += H4
    # Poke day: high 64,600 (beyond VAH), closes back at 64,000 (inside).
    for i in range(5):
        candles.append(_c(t, 63950, 64050, 64000, vol=100)); t += H4
    candles.append(_c(t, 63950, 64600, 64000, vol=100)); t += H4
    # Rotation: drifts to the VAL region without touching 64,600.
    for _ in range(4):
        candles.append(_c(t, 63850, 64050, 63900, vol=100)); t += H4
    res = bt.run_backtest_v4(candles, "wickfail")
    assert res["trades"], "wickfail should fire on the failed poke"
    tr = res["trades"][0]
    assert tr["dir"] == "short"
    assert tr["status"] == "target_hit"
    assert tr["r"] > 0
    md = bt.run_protocol_v4(candles)
    assert "PROTOCOL V4" in md and "wickfail" in md


def test_v4_accept2_requires_two_consecutive_closes():
    # One close outside is a poke -> no accept2 trade; two closes -> trade.
    candles = _synthetic_breakout_series()  # single breakout close only
    assert bt.run_backtest_v4(candles, "accept2")["trades"] == []


def test_v5_funding_extreme_fades_and_blocks_pyramiding():
    # 40 flat days then a steady decline; funding monotonically rising ->
    # the trailing percentile pins at 100 -> p97.5 short signals fire.
    candles, t = [], 0
    for d in range(40):
        for _ in range(6):
            candles.append(_c(t, 63900, 64100, 64000)); t += H4
    px = 64000.0
    for d in range(15):
        px -= 300
        for _ in range(6):
            candles.append(_c(t, px - 100, px + 100, px)); t += H4
    funding = [{"t": i * 28800, "fr": 0.0001 * (i + 1)}
               for i in range(3 * 55)]

    trades = bt.run_backtest_v5(candles, funding, {"p": 97.5, "exit": "h5"})
    shorts = [tr for tr in trades if tr["dir"] == "short"]
    assert shorts, "rising funding percentile must fire short signals"
    assert all(tr["pct"] >= 97.5 for tr in shorts)
    # One position at a time: h5 trades are >= 5 days apart.
    ts = [tr["t"] for tr in trades]
    assert all(b - a >= 5 * 86400 for a, b in zip(ts, ts[1:]))
    # The decline makes the fade profitable in ATR units.
    assert sum(tr["r"] for tr in trades if tr["t"] >= 40 * 86400 - 15 * 86400) != 0
    decline = [tr["r"] for tr in trades if tr["t"] >= 39 * 86400]
    assert all(r > 0 for r in decline)

    # Bracket cell resolves through _simulate (target 2 ATR below entry).
    brk = bt.run_backtest_v5(candles, funding, {"p": 97.5, "exit": "brkt"})
    assert any(tr["status"] in ("target_hit", "invalidated", "expired")
               for tr in brk)
    # Protocol report renders end-to-end (small n -> not-testable path is fine).
    md = bt.run_protocol_v5(candles, funding)
    assert "PROTOCOL V5" in md and "p97.5/h5" in md


def test_the_backtest_states_its_calibration_floor():
    """R-08: this instrument refetches `--years 3` from the day it runs,
    so the window slides and P1's "reproduce a known result" is only ever
    approximate. That imposes a readability FLOOR — an effect smaller
    than the run-to-run drift is undetectable — and the header must say
    so, because the 2026-08-12 re-measurement was read as valid only
    because its effect was twenty-seven times that drift."""
    from pathlib import Path
    src = (Path(__file__).resolve().parent.parent / "analysis"
           / "backtest_structure.py").read_text(encoding="utf-8")
    assert "NO FROZEN DATASET" in src
    assert "P1 CONTROL DID NOT REPRODUCE EXACTLY" in src
    # And the switch must default to the primitive that produced the
    # recorded verdicts — a control that silently moved measures nothing.
    assert 'default="point"' in src
