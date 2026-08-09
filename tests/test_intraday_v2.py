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


# ===================================== 2.1 families (docs/INTRADAY-2.1-RESEARCH)

from openinterests.intraday.detect21 import (  # noqa: E402
    FAMILIES21, MIN_STOP_PCT, detect_absorption, detect_cascade,
    detect_funding_fade, detect_vwap_break,
)


def _c21(min_of_day, o, h, l, c, v=10.0, tb=5.0):  # noqa: E741
    return {"t": D + min_of_day * 60, "o": o, "h": h, "l": l, "c": c,
            "v": v, "tb": tb}


def _state21(spread=10.0):
    return {"day": D, "regime": "ranging",
            "delta_sorted": sorted(x * spread / 10 for x in range(-10, 11))}


def test_21_grids_center_on_the_registered_params():
    for fam, (fn, base, grid) in FAMILIES21.items():
        frees = list(grid[0].keys())
        assert len(frees) == 2, fam            # simplicity cap holds
        assert {k: base[k] for k in frees} in grid, fam
    assert MIN_STOP_PCT == 0.40


def test_21_absorption_fades_an_absorbed_extreme_toward_vwap():
    candles = []
    for i in range(40):                       # 09:00+, oscillating +-400
        px = 70000 + (400 if i % 2 else -400)
        candles.append(_c21(540 + i * 5, px, px + 20, px - 20, px))
    candles.append(_c21(740, 70400, 70900, 70350, 70750, v=60, tb=50))
    setups = detect_absorption(candles, _state21())
    assert len(setups) == 1
    s = setups[0]
    assert s["family"] == "absorption" and s["direction"] == "short"
    assert s["entry"] == 70750.0
    # Structural stop (0.10% past the extreme) is under the 0.40% floor:
    # widened to the fundability minimum.
    assert abs(s["stop"] - 70750 * 1.004) < 0.5
    assert s["rr_gross"] >= 2.0
    assert s["arm"] == "product"              # ranging = its regime
    # Absorption on a trending day journals as witness (regime routing).
    trending = {**_state21(), "regime": "trending"}
    assert detect_absorption(candles, trending)[0]["arm"] == "witness"
    # Same candle WITHOUT the delta extreme: no setup (flow is the trigger).
    candles[-1] = _c21(740, 70400, 70900, 70350, 70750, v=60, tb=30)
    assert detect_absorption(candles, _state21()) == []


def test_21_vwap_break_needs_volume_and_cvd_together():
    candles = []
    for i in range(30):                       # rising tape, modest flow
        px = 70000 + i * 10
        candles.append(_c21(780 + i * 5, px, px + 15, px - 15, px + 10,
                            v=10, tb=6))
    # The break prints at 15:30 — post-IB, where the trend family is
    # allowed to act (its router input closes at 14:30; causality rule).
    candles.append(_c21(930, 70300, 70560, 70300, 70550, v=30, tb=25))
    trending = {**_state21(), "regime": "trending"}
    setups = detect_vwap_break(candles, trending)
    assert len(setups) == 1
    s = setups[0]
    assert s["family"] == "vwap_break" and s["direction"] == "long"
    assert s["entry"] == 70550.0 and s["rr_gross"] == 2.5
    assert s["stop"] < 70550.0                # at the session VWAP
    assert s["arm"] == "product"              # its regime
    # One family per regime: the same break on a RANGING day is measured
    # in the witness arm, never published (iteration 1: +0.50R trending
    # vs -0.50R ranging OOS — the split the thesis predicts).
    assert detect_vwap_break(candles, _state21())[0]["arm"] == "witness"
    # The break without volume expansion must not trigger (conjunction:
    # a session-long buy tape keeps CVD above its MA, so volume is the
    # discriminating leg on this fixture).
    weak = candles[:-1] + [_c21(930, 70300, 70560, 70300, 70550, v=10,
                                tb=8)]
    assert detect_vwap_break(weak, _state21()) == []


def test_21_cascade_fades_forced_seller_exhaustion():
    candles = [_c21(540 + i * 5, 70000, 70020, 69980, 70000)
               for i in range(10)]
    candles += [
        _c21(590, 70000, 70010, 69400, 69450, v=50, tb=0),
        _c21(595, 69450, 69460, 68900, 68950, v=50, tb=0),
        _c21(600, 68950, 68960, 68450, 68500, v=50, tb=0),  # -2.2% run
        _c21(605, 68500, 68750, 68450, 68700, v=50, tb=40),  # flow flips
    ]
    setups = detect_cascade(candles, _state21())
    assert len(setups) == 1
    s = setups[0]
    assert s["family"] == "cascade" and s["direction"] == "long"
    assert s["entry"] == 68700.0
    assert s["target"] == round(68450 + 0.5 * (70000 - 68450), 2)
    assert abs(s["entry"] - s["stop"]) / s["entry"] >= 0.006 - 1e-6
    # A green candle whose own delta stays negative is not exhaustion.
    candles[-1] = _c21(605, 68500, 68750, 68450, 68700, v=50, tb=10)
    assert detect_cascade(candles, _state21()) == []


def test_21_funding_fade_fades_the_crowded_side_at_the_timestamp():
    ev = D + 8 * 3600
    pre = {"t": ev - 600, "o": 70000, "h": 70050, "l": 69950, "c": 69960,
           "v": 10, "tb": 4}    # red candle BEFORE settlement
    post = {"t": ev + 300, "o": 70000, "h": 70050, "l": 69950, "c": 69960,
            "v": 10, "tb": 4}   # red candle after it
    fctx = {ev: {"rate": 0.0008, "thr": 0.0003}}
    # POST-settlement only: the rate does not exist before ev_ts — a
    # pre-settlement entry is lookahead live can never reproduce.
    assert detect_funding_fade([pre], {"day": D}, funding=fctx) == []
    setups = detect_funding_fade([pre, post], {"day": D}, funding=fctx)
    assert len(setups) == 1
    s = setups[0]
    assert s["direction"] == "short"          # positive funding = crowd long
    assert s["entry"] == 69960.0 and s["ts"] == ev + 600
    assert abs(s["stop"] - 69960 * 1.007) < 0.5
    assert s["expiry_ts"] == s["ts"] + 4 * 3600
    # Below the percentile threshold: the timestamp is quiet, no trade.
    assert detect_funding_fade([pre, post], {"day": D},
                               funding={ev: {"rate": 0.0002,
                                             "thr": 0.0003}}) == []


def test_21_per_trade_friction_reads_the_stop_width():
    from analysis.intraday_gate21 import friction_of
    assert abs(friction_of({"entry": 100.0, "stop": 99.5}) - 0.24) < 1e-9
    assert abs(friction_of({"entry": 100.0, "stop": 99.0}) - 0.12) < 1e-9


def test_21_walk_management_can_be_disabled_for_the_audit():
    # be_r/scratch_h None = the unmanaged counterfactual: no BE, no
    # scratch — hold to target, stop or expiry (assumption audit).
    off = {"be_r": None, "scratch_h": None}
    candles = [
        _w(900, 70000, 70210, 70000, 70205),   # +1R close: BE would move
        _w(905, 70205, 70210, 70015, 70030),   # ...and would exit at +0.1R
        _w(910, 70030, 70510, 70020, 70400),   # unmanaged rides to target
    ]
    res = walk(_setup(), candles, D + S.EXPIRY, mgmt=off)
    assert res["exit_kind"] == "target" and res["r_gross"] == 2.5
    # 3h of nothing: no scratch either — the walk stays open.
    quiet = [_w(m, 70000, 70040, 69990, 70020) for m in range(900, 1120, 5)]
    assert walk(_setup(), quiet, D + S.EXPIRY, mgmt=off) is None


def test_21_prior_regime_switch_is_causal_from_the_day_open():
    candles = []
    for i in range(30):
        px = 70000 + i * 10
        candles.append(_c21(540 + i * 5, px, px + 15, px - 15, px + 10,
                            v=10, tb=6))
    candles.append(_c21(690, 70300, 70560, 70300, 70550, v=30, tb=25))
    # 11:30 setup: forbidden under the causal post-IB rule...
    st = {**_state21(), "regime": "trending", "regime_prior": "trending"}
    assert detect_vwap_break(candles, st) == []
    # ...allowed with YESTERDAY'S label (known at 00:00), product-armed.
    got = detect_vwap_break(candles, st, params={"prior_regime": True})
    assert len(got) == 1 and got[0]["arm"] == "product"
    # Yesterday ranging -> witness, even on a trending today.
    st2 = {**st, "regime_prior": "ranging"}
    got2 = detect_vwap_break(candles, st2, params={"prior_regime": True})
    assert got2[0]["arm"] == "witness"


# ------------------------------- context builders (weekly review, 2026-08-09)
#
# The router/regime/context builders had NO direct test — only their
# downstream consumers (detect21's use of `regime_prior`, above) were
# guarded, and this exact area ("router lookahead") already produced a
# fake +0.50R edge this week, caught only by manual review (CLAUDE.md).
# These pin the two causal invariants build_states21/funding_ctx_for
# exist to guarantee.

from openinterests.intraday.context import (  # noqa: E402
    build_states21, funding_ctx_for,
)


def _day_candles(day, tb_val=5.0):
    return [{"t": day + m * 60, "o": 70000.0, "h": 70000.0, "l": 70000.0,
             "c": 70000.0, "v": 10.0, "tb": tb_val, "_day": day}
            for m in range(0, 1260, 5)]


def test_build_states21_prior_days_never_reach_today_or_the_future(monkeypatch):
    """`prior = days[max(0, i-28):i]` is the whole causal claim — pin the
    slice boundary directly rather than trust it by inspection."""
    from openinterests.intraday import session as S
    day_keys, d = [], D - 40 * S.DAY_S
    while len(day_keys) < 30:
        if S.is_weekday(d):
            day_keys.append(d)
        d += S.DAY_S
    days = {dk: _day_candles(dk) for dk in day_keys}

    seen = []

    def fake_day_state(candles, day, prior_days=None):
        seen.append((day, prior_days or []))
        return {"regime": "ranging"}

    monkeypatch.setattr(S, "day_state", fake_day_state)
    build_states21(days)

    assert seen                                    # the fixture is big enough
    for day, prior_days in seen:
        for one_days_candles in prior_days:
            for c in one_days_candles:
                assert c["_day"] < day, (day, c["_day"])


def test_build_states21_regime_prior_lags_by_exactly_one_day(monkeypatch):
    """`regime_prior` is what the router knew at 00:00 — yesterday's OWN
    regime, never today's and never stale by more than one day."""
    from openinterests.intraday import session as S
    day_keys, d = [], D - 40 * S.DAY_S
    while len(day_keys) < 30:
        if S.is_weekday(d):
            day_keys.append(d)
        d += S.DAY_S
    days = {dk: _day_candles(dk) for dk in day_keys}

    # A distinct, unmistakable regime label per day.
    monkeypatch.setattr(S, "day_state",
                        lambda candles, day, prior_days=None:
                        {"regime": f"regime-of-{day}"})
    states = build_states21(days)

    ordered = sorted(states)
    assert states[ordered[0]]["regime_prior"] is None   # no yesterday to cite
    for prev_day, day in zip(ordered, ordered[1:]):
        assert states[day]["regime_prior"] == f"regime-of-{prev_day}"
        assert states[day]["regime_prior"] != states[day]["regime"]


def test_funding_ctx_for_threshold_excludes_the_events_own_and_future_rates():
    """The trailing percentile must be a function of the PAST only — an
    event's own settlement rate (or a later one) leaking into its own
    threshold is the exact "predicted rate visible pre-settlement" risk
    the module's docstring calls near-lookahead."""
    day = D
    ev = day + 8 * 3600
    # 90 unremarkable trailing rows, all BEFORE ev.
    funding = [{"t": ev - (i + 1) * 3600, "fr": 0.0001} for i in range(90)]
    # A wild outlier AT the event and one just AFTER it — if either leaked
    # into the trailing window the 95th-pct threshold would move far off
    # the quiet 0.0001 baseline.
    funding.append({"t": ev, "fr": 5.0})
    funding.append({"t": ev + 1800, "fr": 5.0})
    ctx = funding_ctx_for(day, funding, 95)
    assert ctx[ev]["thr"] is not None
    assert ctx[ev]["thr"] < 0.001, ctx[ev]      # unmoved by the outliers
    # The event's own rate is still readable (it decides the fade itself),
    # exact-match preferred over the +/-30min fallback.
    assert ctx[ev]["rate"] == 5.0


def test_funding_ctx_for_threshold_is_unjudgeable_under_60_trailing_rows():
    day = D
    ev = day + 16 * 3600
    funding = [{"t": ev - (i + 1) * 3600, "fr": 0.0001} for i in range(59)]
    ctx = funding_ctx_for(day, funding, 95)
    assert ctx[ev]["thr"] is None                # 59 < 60: stays quiet
    funding.append({"t": ev - 60 * 3600, "fr": 0.0001})
    ctx = funding_ctx_for(day, funding, 95)
    assert ctx[ev]["thr"] is not None             # 60 is enough


# ============================ 2.2 triggers (docs/INTRADAY-2.2-SELECTION.md)
#
# Vincent arbitrated "Go sur les 3" 2026-08-09: T1 sweep-reclaim (2.0's
# entry mechanics, widened to hold-hours exits) and T3 capitulation fade
# (2.1's cascade math, redesigned reversal window) — the forward lab's
# two triggers, both witness-only until a pre-registered promotion read.

from openinterests.intraday.detect22 import (  # noqa: E402
    detect_capitulation_fade, detect_sweep_reclaim_v22,
)


def _t1_sweep_candles():
    """13:30 sweeps the London high (70050) up to 70300 (>0.3x-ATR-frac
    depth), 13:40 reclaims back below it."""
    candles = _flat_day()
    candles[162] = _c(810, 70000, 70300, 70000, 70280, tb=2.0)
    candles[163] = _c(815, 70280, 70290, 70250, 70260, tb=2.0)
    candles[164] = _c(820, 70260, 70260, 70000, 70020, tb=2.0)
    return candles


def _t1_state(poc):
    return {"day": D, "pdh": 70200.0, "pdl": 69000.0,
            "asia": (70100.0, 69900.0), "london": (70050.0, 69950.0),
            "prior_profile": {"poc": poc}}


def test_22_sweep_reclaim_holds_the_040pct_floor_and_the_25_30_rr_band():
    setups = detect_sweep_reclaim_v22(_t1_sweep_candles(),
                                      _t1_state(poc=69153.34))
    assert len(setups) == 1
    s = setups[0]
    assert s["family"] == "sweep_reclaim_v22" and s["direction"] == "short"
    assert s["entry"] == 70020.0
    # The 0.40% floor overrides the tight stop_buffer-derived stop.
    assert abs(s["stop"] - s["entry"]) / s["entry"] >= 0.0040 - 1e-9
    assert 2.5 <= s["rr_gross"] <= 3.0
    assert s["expiry_ts"] == s["ts"] + 8 * 3600           # hold-hours exit
    assert s["arm"] == "raw"


def test_22_sweep_reclaim_rejects_a_target_outside_the_rr_band():
    # POC too close: best available R:R sits under 2.5.
    assert detect_sweep_reclaim_v22(_t1_sweep_candles(),
                                    _t1_state(poc=69800.0)) == []
    # POC too far: R:R overshoots 3.0 — still not "toward the opposite
    # structure" in the sense the band pre-registers.
    assert detect_sweep_reclaim_v22(_t1_sweep_candles(),
                                    _t1_state(poc=68000.0)) == []


def _t3_run_candles():
    """A qualifying -2.14% / extreme-run-delta cascade, ending at 10:05."""
    candles = [_c(540 + i * 5, 70000, 70020, 69980, 70000, tb=5.0)
              for i in range(10)]
    candles += [
        _c(590, 70000, 70010, 69400, 69700, v=50, tb=0),
        _c(595, 69700, 69710, 69200, 69300, v=50, tb=0),
        _c(600, 69300, 69310, 68450, 68500, v=50, tb=0),
    ]
    return candles


def _t3_state():
    return {"day": D, "regime": "ranging",
            "delta_sorted": sorted(x for x in range(-10, 11))}


def test_22_capitulation_fade_fires_inside_the_widened_reversal_window():
    # 45 minutes after the run ends (10:05) — NOT the immediate next
    # candle, which 2.1's original cascade required and which starved it.
    candles = _t3_run_candles() + [
        _c(650, 68500, 68750, 68450, 68700, v=50, tb=40)]
    setups = detect_capitulation_fade(candles, _t3_state())
    assert len(setups) == 1
    s = setups[0]
    assert s["family"] == "capitulation_fade" and s["direction"] == "long"
    assert s["entry"] == 68700.0
    assert s["stop"] < s["entry"]                 # long: stop below entry
    assert s["rr_gross"] >= 1.2
    assert s["expiry_ts"] == s["ts"] + 8 * 3600


def test_22_capitulation_fade_ignores_the_immediate_next_candle():
    """The exact behaviour 2.1's cascade had and the redesign replaces:
    a reversal 5 minutes after the run (the "next candle" form) is
    OUTSIDE the pre-registered 30-60min window and must not fire."""
    candles = _t3_run_candles() + [
        _c(610, 68500, 68750, 68450, 68700, v=50, tb=40)]
    assert detect_capitulation_fade(candles, _t3_state()) == []


def test_22_capitulation_fade_reversal_window_is_half_open_30_to_60():
    # 30 minutes after the run end (10:35): the window's inclusive edge.
    at_lo = _t3_run_candles() + [
        _c(635, 68500, 68750, 68450, 68700, v=50, tb=40)]
    assert len(detect_capitulation_fade(at_lo, _t3_state())) == 1
    # 60 minutes after (11:05): the window's exclusive edge.
    at_hi = _t3_run_candles() + [
        _c(665, 68500, 68750, 68450, 68700, v=50, tb=40)]
    assert detect_capitulation_fade(at_hi, _t3_state()) == []
    # 65 minutes after: clearly stale, no fade.
    too_late = _t3_run_candles() + [
        _c(670, 68500, 68750, 68450, 68700, v=50, tb=40)]
    assert detect_capitulation_fade(too_late, _t3_state()) == []


def test_22_capitulation_fade_reversal_may_land_past_the_21h_detect_cutoff():
    """Regression guard: the run must FORM inside the 07:00-21:00 session
    window, but its 30-60min reversal window must not be clipped by that
    same cutoff — a run ending at 20:50 has its reversal window sit
    entirely past 21:00, which the fix must still catch (found empirically:
    the reversal-candle loop was reusing the run-formation window check)."""
    late = [_c(1185 + i * 5, 70000, 70020, 69980, 70000, tb=5.0)
           for i in range(10)]
    late += [
        _c(1235, 70000, 70010, 69400, 69700, v=50, tb=0),
        _c(1240, 69700, 69710, 69200, 69300, v=50, tb=0),
        _c(1245, 69300, 69310, 68450, 68500, v=50, tb=0),
    ]
    # Run end_ts is minute 1250 (20:50); 45min later (21:35) is past the
    # 21:00 session cutoff — the exact case the old code silently dropped.
    reversal = _c(1295, 68500, 68750, 68450, 68700, v=50, tb=40)
    setups = detect_capitulation_fade(late + [reversal], _t3_state())
    assert len(setups) == 1
    assert setups[0]["direction"] == "long"
    assert setups[0]["entry"] == 68700.0


def test_22_capitulation_fade_direction_matches_the_qualifying_run():
    """Regression guard: `direction` must read the MATCHED run's own
    side, not a stale loop variable from the run-discovery pass (found
    empirically while writing this test — the bug this test now pins)."""
    candles = _t3_run_candles() + [
        _c(650, 68500, 68750, 68450, 68700, v=50, tb=40)]
    setups = detect_capitulation_fade(candles, _t3_state())
    assert setups[0]["direction"] == "long"
    assert setups[0]["stop"] < setups[0]["entry"] < setups[0]["target"]
