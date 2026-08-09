"""Intraday-2.0 session/detector/replay guards (docs/INTRADAY-V2-SPEC.md).

Round-3 amendment: session timestamps and rules ship as constants with
unit tests BEFORE the gate runs — these are those tests. The detector
code IS the product code; the gate replays these exact functions.
"""
from __future__ import annotations

from openinterests.intraday import session as S
from openinterests.intraday.detect import (
    A_PARAMS, B_PARAMS, detect_ib_break_retest, detect_sweep_reclaim,
)
from openinterests.intraday.replay import FRICTION_R, MGMT, walk

D = 1786406400  # 2026-08-11T00:00Z, a Tuesday


def _c(min_of_day, o, h, l, c, v=10.0, tb=5.0):  # noqa: E741
    return {"t": D + min_of_day * 60, "o": o, "h": h, "l": l, "c": c,
            "v": v, "tb": tb}


def _flat_day(px=70000.0, until_min=1260):
    return [_c(m, px, px, px, px) for m in range(0, until_min, 5)]


# ------------------------------------------------------ the frozen clock

def test_the_session_clock_is_the_registered_one():
    assert S.ASIA == (0, 7 * 3600)
    assert S.LONDON == (7 * 3600, 12 * 3600)
    assert S.IB == (13 * 3600 + 1800, 14 * 3600 + 1800)
    assert S.DETECT == (13 * 3600, 20 * 3600)
    assert S.IB_RETEST_CUTOFF == 17 * 3600
    assert S.EXPIRY == 21 * 3600
    assert S.VA_SHARE == 0.70


def test_the_registered_free_parameters_are_the_spec_values():
    # Simplicity cap: two free parameters per family, spec at the center.
    assert (A_PARAMS["depth_atr_frac"], A_PARAMS["reclaim_min"]) == (0.3, 45)
    assert (B_PARAMS["retest_tol_pct"], B_PARAMS["vol_mult"]) == (0.10, 1.5)
    assert A_PARAMS["min_rr_gross"] == B_PARAMS["min_rr_gross"] == 2.5
    assert MGMT == {"be_r": 1.0, "be_offset_r": 0.1,
                    "scratch_h": 3, "scratch_min_r": 0.5}
    assert FRICTION_R == 0.20


def test_setup_b_geometry_can_actually_clear_its_own_rr_bar():
    """The spec's mid-IB stop capped gross R:R at 2.0 < the 2.5 bar —
    Setup B could never emit (build-time amendment, flagged for Vincent).
    With the amended stop_frac_ib the bar is clearable near the edge."""
    w = 200.0
    entry_at_edge_rr = (1 * w) / (B_PARAMS["stop_frac_ib"] * w)
    assert entry_at_edge_rr >= B_PARAMS["min_rr_gross"]
    # ...and the OLD mid-IB stop could not, which is why it was amended.
    assert (1 * w) / (0.5 * w) < B_PARAMS["min_rr_gross"]


# ------------------------------------------------------------- session state

def test_vwap_never_reads_a_candle_still_open():
    candles = [_c(0, 100, 100, 100, 100), _c(5, 200, 200, 200, 200)]
    assert S.session_vwap(candles, upto_ts=D + 300) == 100.0
    assert S.session_vwap(candles, upto_ts=D + 600) == 150.0


def test_volume_profile_poc_sits_on_the_volume():
    candles = ([_c(m, 70000, 70010, 69990, 70000, v=100) for m in range(0, 60, 5)]
               + [_c(m, 71000, 71010, 70990, 71000, v=1) for m in range(60, 120, 5)])
    vp = S.volume_profile(candles)
    assert abs(vp["poc"] - 70000) < 70000 * S.PROFILE_BIN_PCT * 2
    assert vp["val"] <= vp["poc"] <= vp["vah"]


def test_cvd_degrades_to_none_without_taker_data():
    assert S.cvd([{"t": D, "o": 1, "h": 1, "l": 1, "c": 1, "v": 10,
                   "tb": None}]) is None
    assert S.cvd([_c(0, 1, 1, 1, 1, v=10, tb=2)]) == -6.0


def test_the_regime_router_is_deterministic():
    # Wide IB + moving VWAP -> trending; anything less -> ranging.
    assert S.regime(200, 150, 70000, 70100) == "trending"   # slope 0.14%
    assert S.regime(100, 150, 70000, 70100) == "ranging"    # narrow IB
    assert S.regime(200, 150, 70000, 70020) == "ranging"    # flat VWAP
    assert S.regime(None, 150, 70000, 70100) is None


def test_day_state_slices_the_windows():
    candles = _flat_day()
    candles[24] = _c(120, 70000, 70100, 70000, 70000)   # 02:00, Asia high
    st = S.day_state(candles, D)
    assert st["asia"][0] == 70100
    assert st["london"] == (70000.0, 70000.0)
    assert st["ib"] == (70000.0, 70000.0)


# --------------------------------------------------- Setup A: sweep-reclaim

def _sweep_day(reclaim=True, sell_flow=True):
    """13:30 sweeps the London high (nearest ref above), 13:40 reclaims."""
    candles = _flat_day()
    i_sweep, i_reclaim = 162, 164   # 13:30, 13:40
    tb = 2.0 if sell_flow else 8.0
    candles[i_sweep] = _c(810, 70000, 70150, 70000, 70080, tb=tb)
    candles[163] = _c(815, 70080, 70090, 70050, 70060, tb=tb)
    if reclaim:
        candles[i_reclaim] = _c(820, 70060, 70060, 70010, 70020, tb=tb)
    return candles


def _a_state():
    return {"day": D, "pdh": 70200.0, "pdl": 69000.0,
            "asia": (70100.0, 69900.0), "london": (70050.0, 69950.0),
            "prior_profile": {"poc": 69500.0, "vah": 69700.0, "val": 69300.0}}


def test_sweep_reclaim_detects_and_prices_the_setup():
    setups = detect_sweep_reclaim(_sweep_day(), _a_state())
    assert len(setups) == 1
    s = setups[0]
    assert s["family"] == "sweep_reclaim" and s["direction"] == "short"
    assert s["ref"] == 70050.0          # the NEAREST ref above the tape
    assert s["entry"] == 70020.0        # the reclaim close
    assert s["stop"] > 70150.0          # beyond the sweep extreme + buffer
    # VWAP (~70000) cannot pay 2.5R -> the target extends to prior POC.
    assert s["target"] == 69500.0
    assert s["rr_gross"] >= 2.5
    assert s["arm"] == "product" and s["grade"] == "B"   # CVD sell-side


def test_sweep_without_cvd_confirmation_goes_to_the_witness_arm():
    setups = detect_sweep_reclaim(_sweep_day(sell_flow=False), _a_state())
    assert len(setups) == 1
    assert setups[0]["arm"] == "witness" and setups[0]["grade"] == "C"


def test_a_sweep_that_never_reclaims_is_a_breakout_not_a_setup():
    candles = _flat_day()
    for i, m in enumerate(range(810, 1200, 5)):
        candles[162 + i] = _c(m, 70120, 70160, 70110, 70120)
    assert detect_sweep_reclaim(candles, _a_state()) == []


# ------------------------------------------------ Setup B: IB break-retest

def _ib_day(retest=True, vol_break=30.0):
    """IB 69900-70100; 15:00 breaks up on volume; 15:30 retests and holds."""
    candles = _flat_day()
    for i, m in enumerate(range(810, 870, 5)):        # 13:30-14:30 IB
        px = 69900 if i % 2 else 70100
        candles[162 + i] = _c(m, px, 70100, 69900, px)
    candles[180] = _c(900, 70090, 70160, 70080, 70150,  # 15:00 break close
                      v=vol_break, tb=vol_break * 0.8)
    if retest:
        candles[186] = _c(930, 70150, 70150, 70110, 70105)  # 15:30 touch
        candles[187] = _c(935, 70105, 70140, 70100, 70110)
        candles[188] = _c(940, 70110, 70170, 70105, 70115)  # 15m close holds
    return candles


def _b_state(regime="trending"):
    return {"day": D, "ib": (70100.0, 69900.0), "daily_atr": 300.0,
            "regime": regime}


def test_ib_break_retest_detects_and_prices_the_setup():
    setups = detect_ib_break_retest(_ib_day(), _b_state())
    assert len(setups) == 1
    s = setups[0]
    assert s["family"] == "ib_break_retest" and s["direction"] == "long"
    assert s["ref"] == 70100.0
    assert s["entry"] == 70115.0        # the retest-hold 15m close
    assert s["stop"] == 70100.0 - 0.25 * 200.0    # amended stop
    assert s["target"] == 70300.0       # 1 x IB width from the edge
    assert s["rr_gross"] >= 2.5         # clears the bar near the edge
    assert s["arm"] == "product" and s["grade"] == "B"


def test_ib_break_in_ranging_regime_is_witness_only():
    setups = detect_ib_break_retest(_ib_day(), _b_state(regime="ranging"))
    assert len(setups) == 1 and setups[0]["arm"] == "witness"


def test_a_low_volume_break_caps_the_grade_at_c():
    setups = detect_ib_break_retest(_ib_day(vol_break=10.0), _b_state())
    assert len(setups) == 1
    assert setups[0]["grade"] == "C" and setups[0]["arm"] == "witness"


def test_a_micro_ib_or_no_retest_emits_nothing():
    # IB narrower than 0.5 x daily ATR is noise (round-3).
    st = _b_state()
    st["ib"], st["daily_atr"] = (70050.0, 69950.0), 300.0
    assert detect_ib_break_retest(_ib_day(), st) == []
    # An unretested break is a chase.
    assert detect_ib_break_retest(_ib_day(retest=False), _b_state()) == []


# ------------------------------------------------------- the managed walk

def _setup(entry=70000.0, stop=69800.0, target=70500.0, direction="long"):
    return {"direction": direction, "ts": D + 54000,   # 15:00
            "entry": entry, "stop": stop, "target": target}


def _w(min_of_day, o, h, l, c):  # noqa: E741
    return _c(min_of_day, o, h, l, c)


def test_walk_stop_before_anything_is_the_full_loss():
    candles = [_w(900, 70000, 70010, 69790, 69800)]
    res = walk(_setup(), candles, D + S.EXPIRY)
    assert res["exit_kind"] == "stop" and res["r_gross"] == -1.0


def test_walk_be_moves_on_a_5m_close_at_1r_and_exits_at_be():
    candles = [
        _w(900, 70000, 70210, 70000, 70205),   # +1R close -> BE moves
        _w(905, 70205, 70210, 70015, 70030),   # BE stop (entry+0.1R) filled
    ]
    res = walk(_setup(), candles, D + S.EXPIRY)
    assert res["exit_kind"] == "be" and res["r_gross"] == 0.1


def test_walk_the_be_candles_own_dip_is_not_an_exit():
    candles = [_w(900, 70000, 70210, 70010, 70205)]  # dips to 70010 itself
    assert walk(_setup(), candles, D + S.EXPIRY) is None  # still open


def test_walk_scratch_fires_at_3h_without_half_r():
    candles = [_w(m, 70000, 70040, 69990, 70020)
               for m in range(900, 1085, 5)]         # 3h of nothing
    res = walk(_setup(), candles, D + S.EXPIRY)
    assert res["exit_kind"] == "scratch"
    # The candle ENDING exactly at entry+3h is the deadline candle: its
    # own close counts for the window and is also the exit mark.
    assert abs(res["r_gross"] - 0.1) < 1e-9
    assert res["exit_ts"] == D + 54000 + 3 * 3600


def test_walk_target_touch_pays_the_full_ratio():
    candles = [_w(900, 70000, 70510, 69990, 70400)]
    res = walk(_setup(), candles, D + S.EXPIRY)
    assert res["exit_kind"] == "target" and res["r_gross"] == 2.5


def test_walk_same_candle_stop_beats_target():
    candles = [_w(905, 70000, 70510, 69790, 70000)]
    res = walk(_setup(), candles, D + S.EXPIRY)
    assert res["exit_kind"] == "stop" and res["r_gross"] == -1.0


def test_walk_expiry_marks_only_when_data_reaches_the_expiry():
    open_ended = [_w(900, 70000, 70040, 69990, 70020)]
    assert walk(_setup(), open_ended, D + S.EXPIRY) is None
    reaching = [_w(m, 70000, 70140, 69990, 70100)
                for m in range(900, 1260, 5)]
    res = walk(_setup(), reaching, D + S.EXPIRY)
    assert res["exit_kind"] == "expiry" and res["r_gross"] == 0.5


# -------------------------------- instrument regressions (review 2026-08-09)

def test_a_two_candle_stop_run_is_still_a_sweep():
    """The mid-sweep 'beyond the tape' re-test discarded every sweep that
    took more than one candle to exceed ref+depth — the classic 2-candle
    stop-run was never detected."""
    candles = _flat_day()
    candles[162] = _c(810, 70000, 70060, 70000, 70040, tb=2)  # crosses ref
    candles[163] = _c(815, 70040, 70150, 70040, 70080, tb=2)  # reaches depth
    candles[164] = _c(820, 70080, 70090, 70010, 70020, tb=2)  # reclaims
    setups = detect_sweep_reclaim(candles, _a_state())
    assert len(setups) == 1
    assert setups[0]["ref"] == 70050.0 and setups[0]["entry"] == 70020.0


def test_a_single_candle_v_wick_is_its_own_reclaim():
    candles = _flat_day()
    candles[162] = _c(810, 70000, 70150, 69995, 70020, tb=2)  # sweep + close inside
    setups = detect_sweep_reclaim(candles, _a_state())
    assert len(setups) == 1
    assert setups[0]["entry"] == 70020.0
    assert setups[0]["ts"] == D + 815 * 60   # the sweep candle's own close


def test_a_divergence_at_the_extreme_confirms_without_net_delta():
    """Spec branch 2: effort unrewarded AT the extreme confirms even when
    the net path delta is buy-side (buying into the wick)."""
    candles = _flat_day()
    candles[162] = _c(810, 70000, 70150, 70000, 70080, tb=2)   # extreme sells
    candles[163] = _c(815, 70080, 70090, 70050, 70060, tb=9)
    candles[164] = _c(820, 70060, 70060, 70010, 70020, tb=9)   # net path buys
    setups = detect_sweep_reclaim(candles, _a_state())
    assert len(setups) == 1
    assert setups[0]["arm"] == "product" and setups[0]["grade"] == "B"


def test_b_an_unaligned_touch_keeps_its_own_15m_bucket():
    """Slicing the candle list at the touch left 2-of-3 buckets incomplete
    and dropped genuinely complete 15m holds."""
    candles = _ib_day(retest=False)
    candles[186] = _c(930, 70200, 70210, 70175, 70190)   # no touch yet
    candles[187] = _c(935, 70190, 70190, 70110, 70120)   # touch, mid-bucket
    candles[188] = _c(940, 70120, 70140, 70110, 70115)   # bucket closes beyond
    setups = detect_ib_break_retest(candles, _b_state())
    assert len(setups) == 1 and setups[0]["entry"] == 70115.0


def test_b_volume_median_reads_the_ny_session_not_asia():
    from openinterests.intraday.detect import B_PARAMS as bp
    # 13h of thin overnight tape must not deflate the reference median:
    # NY-session candles carry v=10, the break 12 — under 1.5x the NY
    # median even though it dwarfs an Asia-inclusive median of ~1.
    candles = _ib_day(vol_break=12.0)
    for i in range(0, 156):          # 00:00-13:00 overnight, v=1
        candles[i]["v"] = 1.0
    setups = detect_ib_break_retest(candles, _b_state())
    assert len(setups) == 1
    assert setups[0]["grade"] == "C"     # 12 < 1.5 x 10 -> unconfirmed
    assert bp["vol_mult"] == 1.5


def test_build_states_uses_calendar_prior_days():
    """A Monday's prior-day levels are SUNDAY's — BTC trades the weekend;
    weekday-only priors handed Monday Friday's levels."""
    from analysis.intraday_gate import build_states
    monday = D - S.DAY_S           # 2026-08-10
    days = {}
    for k in range(1, 19):
        day = monday - k * S.DAY_S
        days[day] = [{"t": day + m * 60, "o": 70000.0, "h": 70000.0,
                      "l": 70000.0, "c": 70000.0, "v": 10.0, "tb": 5.0}
                     for m in range(0, 1260, 5)]
    sunday = monday - S.DAY_S
    days[sunday][100]["h"] = 71234.0
    days[monday] = list(days[sunday - S.DAY_S])
    days[monday] = [{**c, "t": monday + (c["t"] - (sunday - S.DAY_S))}
                    for c in days[sunday - S.DAY_S]]
    states = build_states(days)
    assert sunday not in states            # weekend sessions never trade
    assert states[monday]["pdh"] == 71234.0


# ------------------------------------------------------------- gate wiring

def test_the_gate_grids_center_on_the_spec_values():
    from analysis.intraday_gate import GRID_A, GRID_B, EXPIRIES, OOS_FRACTION
    assert {"depth_atr_frac": 0.3, "reclaim_min": 45} in GRID_A
    assert {"retest_tol_pct": 0.10, "vol_mult": 1.5} in GRID_B
    assert len(GRID_A) == len(GRID_B) == 9
    assert EXPIRIES == (19 * 3600 + 1800, 21 * 3600)
    assert OOS_FRACTION == 0.4


def test_weekends_are_skipped_by_the_gate():
    from analysis.intraday_gate import _weekday
    assert _weekday(D) is True                       # Tuesday
    assert _weekday(D + 4 * 86400) is False          # Saturday
    assert _weekday(D + 5 * 86400) is False          # Sunday
