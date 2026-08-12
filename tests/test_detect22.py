"""Intraday-2.2 triggers and selection axes (docs/INTRADAY-2.2-SELECTION.md).

The lab's contract: T3's flip gets a TIME ALLOWANCE (2.1's next-candle
demand killed 17 of 27 real cascades), an unpayable flip spends the
episode, the six confluence axes are frozen with unjudgeable counting
UNFAVORABLE, and the null arm is hash-seeded (replay-stable).
"""
from __future__ import annotations

from openinterests.intraday import detect22

DAY = 1786406400  # 2026-08-11T00:00Z, Tuesday


def _flat(n=288, px=70000.0):
    return [{"t": DAY + i * 300, "o": px, "h": px + 20, "l": px - 20,
             "c": px, "v": 10.0, "tb": 5.0} for i in range(n)]


def _with_cascade(flip_after=4, flip_close=68800.0):
    """Three -2% sell candles at 09:00, quiet tape at 68600, then a
    buy-delta flip candle `flip_after` candles after the cascade end."""
    candles = _flat()
    i0 = (9 * 3600) // 300                      # 09:00
    legs = [(70000, 70010, 69300, 69350), (69350, 69360, 68900, 68950),
            (68950, 68960, 68550, 68600)]
    for k, (o, h, lo, c) in enumerate(legs):
        candles[i0 + k].update(o=o, h=h, l=lo, c=c, v=50.0, tb=2.0)
    for j in range(i0 + 3, len(candles)):
        candles[j].update(o=68600.0, h=68640.0, l=68560.0, c=68600.0,
                          v=10.0, tb=5.0)
    fi = i0 + 2 + flip_after
    candles[fi].update(o=68600.0, h=max(flip_close + 50, 68850.0),
                       l=68580.0, c=flip_close, v=40.0, tb=32.0)
    return candles


def _state():
    return {"day": DAY, "delta_sorted": [0.0] * 100}


def test_t3_fires_on_a_flip_inside_the_window():
    out = detect22.detect_t3_capitulation(_with_cascade(flip_after=4),
                                          _state())
    assert len(out) == 1
    s = out[0]
    assert s["family"] == "t3_capitulation" and s["direction"] == "long"
    assert s["arm"] == "raw"
    assert s["entry"] == 68800.0
    # Target = 50% retrace of the first qualifying run (start 70000,
    # wick 68900); stop floored to 0.60% of the entry.
    assert s["target"] == 69450.0
    assert s["stop"] == 68800 - 68800 * 0.006
    assert s["expiry_ts"] == s["ts"] + detect22.EXPIRY_H * 3600
    assert s["rr_gross"] >= detect22.T3_PARAMS["min_rr"]


def test_t3_ignores_a_flip_past_the_window():
    out = detect22.detect_t3_capitulation(_with_cascade(flip_after=13),
                                          _state())
    assert out == []


def test_t3_an_unpayable_flip_spends_the_episode():
    # The flip lands 150$ under the retrace target: RR ~0.4 — the episode
    # ends there, it is never re-armed for a later, better-priced flip.
    out = detect22.detect_t3_capitulation(_with_cascade(flip_close=69300.0),
                                          _state())
    assert out == []


def test_confluence_scores_the_eight_axes():
    """Six since 2.2, EIGHT since intraday-2.4: volume (effort vs result)
    and spot-in-level joined on the panel's unanimous finding that the
    grid never looked at volume and never looked at spot conviction."""
    setup = {"direction": "long", "entry": 69000.0, "ts": 100}
    state = {"regime_prior": "ranging", "pdl": 69010.0,
             "vol_sorted": [float(v) for v in range(1, 101)],
             "range_sorted": [float(r) for r in range(1, 101)]}
    flow = {"funding_sign": -1, "funding_pctile": 80,      # crowd pays us
            "oi_delta_1h_pct": -0.5,                       # deleveraging
            "perp_delta_1h": -50.0,                        # entry against
            "spot_delta_1h": 10.0,                         # spot diverges
            "coinbase_premium_pct": 0.05}                  # US bid, long
    # Heavy volume, narrow range: absorption, the fade's favorable shape.
    candles = [{"t": 100, "h": 10.5, "l": 10.0, "v": 95.0}]
    score, detail = detect22.confluence(setup, state, flow, candles=candles)
    assert score == 8 and all(v is True for v in detail.values())
    assert sorted(detail) == ["funding", "oi", "perp_cvd", "regime",
                              "spot_perp_div", "spot_premium", "structure",
                              "volume"]
    # Crowded the WRONG way (funding pays the trade's side): axis off.
    score2, d2 = detect22.confluence(setup, state,
                                     {**flow, "funding_sign": 1},
                                     candles=candles)
    assert score2 == 7 and d2["funding"] is False
    # Heavy volume that DID move price is not absorption — for a FADE.
    wide = [{"t": 100, "h": 90.0, "l": 1.0, "v": 95.0}]
    score3, d3 = detect22.confluence(setup, state, flow, candles=wide)
    assert d3["volume"] is False and score3 == 7
    # A premium against the trade turns the spot axis off.
    _, d4 = detect22.confluence(setup, state,
                                {**flow, "coinbase_premium_pct": -0.05},
                                candles=candles)
    assert d4["spot_premium"] is False


def test_the_momentum_grid_wants_expansion_where_the_fade_wants_absorption():
    """The volume axis is a MIRROR, not a shared condition: a
    continuation is confirmed by heavy volume that DOES move price."""
    setup = {"direction": "long", "entry": 69000.0, "ts": 100}
    state = {"regime_prior": "trending", "pdl": 69010.0,
             "vol_sorted": [float(v) for v in range(1, 101)],
             "range_sorted": [float(r) for r in range(1, 101)]}
    narrow = [{"t": 100, "h": 10.5, "l": 10.0, "v": 95.0}]
    wide = [{"t": 100, "h": 90.0, "l": 1.0, "v": 95.0}]
    _, fade_narrow = detect22.confluence(setup, state, {}, candles=narrow)
    _, mom_narrow = detect22.confluence_momentum(setup, state, {},
                                                 candles=narrow)
    _, mom_wide = detect22.confluence_momentum(setup, state, {}, candles=wide)
    assert fade_narrow["volume"] is True
    assert mom_narrow["volume"] is False
    assert mom_wide["volume"] is True


def test_the_volume_axis_is_unjudgeable_without_candles():
    """A caller with no candles gets None, not False. That distinction is
    the whole point of the tri-state: a replay that cannot see the bar
    must not report a hostile one."""
    setup = {"direction": "long", "entry": 69000.0, "ts": 100}
    state = {"regime_prior": "ranging", "pdl": 69010.0}
    _, detail = detect22.confluence(setup, state, {})
    assert detail["volume"] is None
    assert detail["spot_premium"] is None


def test_confluence_unjudgeable_counts_unfavorable():
    setup = {"direction": "long", "entry": 69000.0}
    state = {"regime_prior": "ranging", "pdl": 69010.0}
    score, detail = detect22.confluence(setup, state, None)
    assert score == 2                       # regime + structure only
    assert score < detect22.SELECT_MIN      # no flow data -> raw arm only
    assert not detail["funding"] and not detail["perp_cvd"]


def test_confluence_momentum_mirrors_the_fade_shape():
    setup = {"direction": "long", "entry": 69000.0, "ts": 100}
    state = {"regime_prior": "trending", "pdl": 69010.0,
             "vol_sorted": [float(v) for v in range(1, 101)],
             "range_sorted": [float(r) for r in range(1, 101)]}
    flow = {"funding_sign": 1, "funding_pctile": 40,   # with, un-crowded
            "oi_delta_1h_pct": 0.5,                    # new money joins
            "perp_delta_1h": 50.0,                     # entry WITH flow
            "spot_delta_1h": 10.0,                     # spot confirms
            "coinbase_premium_pct": 0.05}              # US bid, long
    candles = [{"t": 100, "h": 90.0, "l": 1.0, "v": 95.0}]   # expansion
    score, detail = detect22.confluence_momentum(setup, state, flow,
                                                 candles=candles)
    assert score == 8 and all(v is True for v in detail.values())
    # Crowded WITH the trade (funding stretched same side): axis off.
    s2, d2 = detect22.confluence_momentum(
        setup, state, {**flow, "funding_pctile": 85}, candles=candles)
    assert s2 == 7 and d2["funding"] is False
    # With no flow and no candles, six axes are UNJUDGEABLE rather than
    # hostile — the tri-state, on the momentum mirror too.
    s3, d3 = detect22.confluence_momentum(setup, state, None)
    assert s3 == 2
    assert detect22.unjudgeable(d3) == 6


def test_the_null_arm_is_deterministic_and_needs_its_candle():
    candles = _flat()
    a = detect22.null_setup(DAY, "BTC", candles)
    b = detect22.null_setup(DAY, "BTC", candles)
    assert a is not None and a == b         # hash-seeded, replay-stable
    assert a["family"] == "null" and a["arm"] == "null"
    assert a["expiry_ts"] == a["ts"] + detect22.EXPIRY_H * 3600
    assert a["rr_gross"] == 1.8
    e = detect22.null_setup(DAY, "ETH", candles)
    assert e is not None and e["ts"] != a["ts"]   # per-asset draw
    assert detect22.null_setup(DAY, "BTC", []) is None


def _t2_state():
    # A REAL delta distribution (spread, not zeros): the press condition
    # must discriminate — p95 of this list is ~45.
    return {"day": DAY, "delta_sorted": [float(x) for x in range(-50, 51)],
            "pdh": 70800.0, "pdl": 69200.0, "pdc": 70000.0,
            "prior_profile": {"poc": 70000.0, "vah": 70600.0,
                              "val": 69400.0}}


def _t2_press(c=70550.0, tb=55.0, h=70840.0):
    candles = _flat()
    i = (10 * 3600) // 300      # 10:00 — pierce pdh, close back inside
    candles[i].update(o=70100.0, h=h, l=70090.0, c=c, v=60.0, tb=tb)
    return candles


def test_t2_fades_an_absorbed_press_at_the_prior_day_high():
    out = detect22.detect_t2_absorption(_t2_press(), _t2_state())
    assert len(out) == 1
    s = out[0]
    assert s["family"] == "t2_absorption" and s["direction"] == "short"
    assert s["entry"] == 70550.0 and s["target"] == 70000.0   # the POC
    assert s["ref"] == 70800.0                      # the anchor level
    assert s["stop"] > s["entry"]                   # short: stop above
    assert s["rr_gross"] >= detect22.T2_PARAMS["min_rr"]
    assert s["expiry_ts"] == s["ts"] + detect22.EXPIRY_H * 3600


def test_t2_needs_press_pierce_and_reclaim():
    state = _t2_state()
    # Same pierce but with NEUTRAL delta: no absorption signal.
    assert detect22.detect_t2_absorption(_t2_press(tb=30.0), state) == []
    # A wick that GRAZES the level (under the 0.05% buffer): no event.
    assert detect22.detect_t2_absorption(_t2_press(h=70820.0), state) == []
    # Extreme press mid-range, away from any level: no setup either.
    void = _flat()
    void[(10 * 3600) // 300].update(o=70000.0, h=70120.0, l=69990.0,
                                    c=70010.0, v=60.0, tb=55.0)
    assert detect22.detect_t2_absorption(void, state) == []


def test_t2_falls_back_to_the_opposite_edge_when_poc_cannot_pay():
    state = _t2_state()
    state["prior_profile"]["poc"] = 70400.0   # 150$ away: R:R 0.35
    out = detect22.detect_t2_absorption(_t2_press(), state)
    assert len(out) == 1 and out[0]["target"] == 69400.0   # the VAL


def test_t2_an_unpayable_structure_emits_nothing():
    state = _t2_state()
    state["prior_profile"] = {"poc": 70400.0, "vah": 70600.0}  # no VAL
    state["pdc"] = None
    assert detect22.detect_t2_absorption(_t2_press(), state) == []


def _t4_state(move6_p90=0.0095):
    # The vol-normalized floor (round-1 amendment): 0.95% here, so the
    # full 6-candle impulse (+1.11%) clears it while the overlapping
    # 5-impulse-candle window (+0.93%) does not.
    return {"day": DAY, "delta_sorted": [0.0] * 100,
            "move6_p90": move6_p90}


def _t4_day(retrace_to=0.5, resume=True, counter_tb=4.0,
            resume_close=None):
    """An upward flow impulse at 09:00 (+1.1% over 6 candles), a
    pullback to `retrace_to` of the impulse height, then a resumption
    candle with aligned flow breaking the prior candle's high."""
    candles = _flat()
    i0 = (9 * 3600) // 300
    px = 70000.0
    for k in range(6):                       # the impulse, delta-driven
        o = px + k * 130
        candles[i0 + k].update(o=o, h=o + 190, l=o - 20, c=o + 130,
                               v=50.0, tb=45.0)
    imp_hi, imp_lo = px + 5 * 130 + 190, px - 20    # 70840 / 69980
    height = imp_hi - imp_lo
    low = imp_hi - retrace_to * height
    for k in range(6, 10):                   # drifting, passive pullback
        candles[i0 + k].update(o=low + 80, h=low + 90, l=low + 60,
                               c=low + 70, v=8.0, tb=counter_tb)
    candles[i0 + 10].update(o=low + 60, h=low + 70, l=low, c=low + 20,
                            v=8.0, tb=counter_tb)   # the zone touch
    if resume:
        rc = low + 220 if resume_close is None else resume_close
        candles[i0 + 11].update(o=low + 20, h=rc + 20, l=low + 10,
                                c=rc, v=40.0, tb=36.0)
    return candles, imp_hi, imp_lo, low


def test_t4_buys_the_passive_pullback_resumption():
    candles, imp_hi, imp_lo, low = _t4_day()
    out = detect22.detect_t4_pullback(candles, _t4_state())
    assert len(out) == 1
    s = out[0]
    assert s["family"] == "t4_pullback" and s["direction"] == "long"
    assert s["entry"] == low + 220
    assert s["target"] == round(low + (imp_hi - imp_lo), 2)  # measured move
    assert s["stop"] < s["entry"]
    assert s["rr_gross"] >= detect22.T4_PARAMS["min_rr"]
    assert s["expiry_ts"] == s["ts"] + detect22.EXPIRY_H * 3600


def test_t4_the_impulse_floor_breathes_with_the_tape():
    candles, *_ = _t4_day()
    # A volatile fortnight (p90 of 6-candle moves at 1.3%): the same
    # +1.11% run is just tape noise, not an impulse.
    assert detect22.detect_t4_pullback(candles,
                                       _t4_state(move6_p90=0.013)) == []


def test_t4_resumption_needs_the_prior_extreme_broken():
    # Close above the prior CLOSE but under its HIGH: chop, no entry.
    candles, *_, low = _t4_day(resume_close=None)
    candles2, imp_hi, imp_lo, low = _t4_day(resume_close=None)
    candles2[(9 * 3600) // 300 + 11].update(
        h=low + 65, c=low + 60)              # prev high is low+70
    assert detect22.detect_t4_pullback(candles2, _t4_state()) == []


def test_t4_a_deep_retrace_kills_the_episode():
    candles, *_ = _t4_day(retrace_to=0.75)   # beyond the 62% zone
    assert detect22.detect_t4_pullback(candles, _t4_state()) == []


def test_t4_no_entry_before_the_zone_is_touched():
    candles, *_ = _t4_day(retrace_to=0.2)    # shallow drift, never in zone
    assert detect22.detect_t4_pullback(candles, _t4_state()) == []


def test_t1_floors_the_stop_and_holds_hours(monkeypatch):
    tight = {"family": "sweep_reclaim", "direction": "long",
             "ts": DAY + 9 * 3600, "entry": 70000.0, "stop": 69900.0,
             "target": 70600.0, "rr_gross": 6.0, "grade": "B"}
    monkeypatch.setattr(detect22, "detect_sweep_reclaim",
                        lambda c, s, params=None: [dict(tight)])
    out = detect22.detect_t1_sweep([], {})
    assert len(out) == 1
    s = out[0]
    assert s["family"] == "t1_sweep" and s["arm"] == "raw"
    assert s["stop"] == 70000 - 70000 * detect22.MIN_STOP_PCT / 100
    assert s["expiry_ts"] == tight["ts"] + detect22.EXPIRY_H * 3600


def test_t1_forwards_params_to_the_underlying_detector(monkeypatch):
    # 2026-08-11 (grid-veto re-test, Vincent): depth_atr_frac/reclaim_min
    # must reach detect_sweep_reclaim, or a grid pass silently tests the
    # same frozen defaults nine times.
    seen = {}

    def fake(c, s, params=None):
        seen["params"] = params
        return []

    monkeypatch.setattr(detect22, "detect_sweep_reclaim", fake)
    detect22.detect_t1_sweep([], {}, params={"depth_atr_frac": 0.4})
    assert seen["params"] == {"depth_atr_frac": 0.4}


def test_unjudgeable_reads_the_detail_not_the_flow():
    """This replaced a `missing_axes(flow)` that INFERRED the count from
    the flow dict. The two agreed until the grid grew: the volume axis
    needs candles and the trailing distributions, not flow, so the
    inference under-counted by one the moment intraday-2.4 landed. One
    source of truth now — the detail the scorer actually produced."""
    from openinterests.intraday.detect22 import unjudgeable
    assert unjudgeable({"a": None, "b": None, "c": True}) == 2
    assert unjudgeable({"a": True, "b": False}) == 0
    assert unjudgeable({}) == 0


def test_probe_axes_reports_the_percentiles_it_shares_with_the_axis():
    """The 2026-08-11 panel scored the six-axis grid 2.6/5 and named the
    absence of VOLUME as its first defect, unanimously. The axes are
    frozen 90 days and the threshold read measures the CURRENT grid, so
    this instruments rather than decides — but what is not captured now
    cannot be measured later."""
    from openinterests.intraday.detect22 import probe_axes
    state = {"vol_sorted": [float(v) for v in range(1, 101)],
             "range_sorted": [float(r) for r in range(1, 101)]}
    # Heavy volume, narrow range: the absorption shape all four proposed.
    candles = [{"t": 100, "o": 1.0, "h": 10.5, "l": 10.0, "c": 1.0, "v": 95.0}]
    out = probe_axes({"ts": 100}, state, candles)
    assert out["vol_pctile"] >= 80 and out["range_pctile"] <= 40
    # The absorption VERDICT moved into the scored grid (intraday-2.4);
    # probe_axes keeps the raw percentiles it and the axis both read, so
    # a future deadband can be measured rather than assumed.
    assert "absorption" not in out


def test_probe_axes_journals_the_oi_sign_the_panel_disagreed_on():
    """The round's sharpest split: one voice holds a FALLING OI means the
    squeeze already happened and the signal should be a RISING OI
    (trapped latecomers), another holds falling is right and only needs
    an amplitude floor. Opposite signs on one input — journaled raw so
    the tape settles it instead of a vote."""
    from openinterests.intraday.detect22 import probe_axes
    out = probe_axes({"ts": 1}, {}, [], flow={"oi_delta_1h_pct": -0.8})
    assert out["oi_delta_1h_pct"] == -0.8
    assert "oi_delta_1h_pct" not in probe_axes({"ts": 1}, {}, [], flow={})


def test_probe_axes_degrades_quietly_without_its_distributions():
    """Cards emitted before the trailing distributions existed must not
    crash the scan, and must not report a zero that would read as a
    measurement."""
    from openinterests.intraday.detect22 import probe_axes
    out = probe_axes({"ts": 1}, {}, [{"t": 1, "h": 2.0, "l": 1.0, "v": 5.0}])
    assert "vol_pctile" not in out and "absorption" not in out


# ============================================ intraday-2.3 selection rule

def _detail(**kw):
    """Six axes, defaulting to unjudgeable — the tests state only what
    they mean to state."""
    base = {"regime": None, "structure": None, "funding": None,
            "oi": None, "perp_cvd": None, "spot_perp_div": None}
    base.update(kw)
    return base


def test_structure_is_a_veto_not_one_point_of_six():
    """3 voices of 4: a setup that is not AT a level is not a weaker
    setup, it is a different thing. Under the old count it could be
    selected on four flow axes while sitting nowhere."""
    from openinterests.intraday.detect22 import select_verdict
    d = _detail(structure=False, regime=True, funding=True, oi=True,
                perp_cvd=True, spot_perp_div=True)
    selected, reason, _ = select_verdict(5, d)
    assert selected is False and reason == "structure veto"
    # The same five favorable axes WITH structure select.
    d2 = _detail(structure=True, regime=True, funding=True, oi=True,
                 perp_cvd=True, spot_perp_div=False)
    assert select_verdict(5, d2)[0] is True


def test_an_unjudgeable_axis_leaves_the_denominator():
    """The old rule scored an absent input as hostile, so a flow outage
    read as a hostile tape. Four favorable of four judged now selects;
    under the old rule 4/6 was the bar and this setup would have needed
    the two absent axes to be favorable — impossible by construction."""
    from openinterests.intraday.detect22 import select_verdict
    d = _detail(structure=True, regime=True, funding=True, oi=True)
    selected, reason, judged = select_verdict(4, d)
    assert judged == 4 and selected is True and reason is None


def test_the_floor_refuses_a_lucky_two_of_two():
    """The failure a proportional bar opens and the old all-or-nothing
    rule could not have: 100% of two judged axes is not evidence."""
    from openinterests.intraday.detect22 import select_verdict
    d = _detail(structure=True, regime=True)
    selected, reason, judged = select_verdict(2, d)
    assert judged == 2 and selected is False
    assert reason.startswith("insufficient data")


def test_the_share_is_unchanged_at_four_sixths():
    """The denominator moved; the BAR did not. Moving both at once would
    leave neither readable — the threshold is what chantier A' measures
    forward."""
    from openinterests.intraday.detect22 import SELECT_MIN, SELECT_SHARE
    assert SELECT_SHARE == SELECT_MIN / 6
    from openinterests.intraday.detect22 import select_verdict
    full = _detail(structure=True, regime=True, funding=True, oi=True,
                   perp_cvd=True, spot_perp_div=True)
    # 4 of 6 favorable still selects, 3 of 6 still does not.
    assert select_verdict(4, full)[0] is True
    assert select_verdict(3, full)[0] is False


def test_gamma_selects_the_family_and_does_not_score():
    """Unanimous, 4/4: dealer gamma decides WHICH KIND of setup the day
    offers. Long gamma compresses the tape — fades work, continuations
    do not — and short gamma is the mirror."""
    from openinterests.intraday.detect22 import family_allowed, gamma_regime
    assert gamma_regime(12.0) == "long" and gamma_regime(-3.0) == "short"
    assert family_allowed("t3_capitulation", "long") is True
    assert family_allowed("t4_pullback", "long") is False
    assert family_allowed("t4_pullback", "short") is True
    assert family_allowed("t3_capitulation", "short") is False


def test_an_unknown_gamma_allows_every_family():
    """Permissive where the axes are strict, and deliberately so: a
    selector that blocked everything when Deribit was unreachable would
    turn a data outage into a no-trade day — the same conflation of
    infrastructure with signal the tri-state rewrite removed."""
    from openinterests.intraday.detect22 import family_allowed, gamma_regime
    assert gamma_regime(None) is None
    for fam in ("t1_sweep_cvd", "t3_capitulation", "t4_pullback"):
        assert family_allowed(fam, None) is True


def test_confluence_reports_unjudgeable_as_none_not_false():
    """The tri-state itself: with no flow served, the four flow axes are
    None and the two state axes are judged. A False here would be the
    old bug."""
    from openinterests.intraday.detect22 import confluence
    setup = {"direction": "long", "entry": 100.0}
    score, detail = confluence(setup, {"regime_prior": "ranging"}, None)
    assert detail["regime"] is True
    assert detail["structure"] is False        # judged: no level near
    for axis in ("funding", "oi", "perp_cvd", "spot_perp_div"):
        assert detail[axis] is None, axis
    assert score == 1


def test_missing_axes_agrees_with_the_tri_state_detail():
    """Two ways of counting the same thing must not drift — the
    twin-defect this project keeps paying for."""
    from openinterests.intraday.detect22 import confluence, unjudgeable
    setup = {"direction": "long", "entry": 100.0}
    for flow in (None, {"perp_delta_1h": -5.0},
                 {"perp_delta_1h": -5.0, "spot_delta_1h": 2.0,
                  "oi_delta_1h_pct": -1.0, "funding_sign": 1.0,
                  "funding_pctile": 80.0}):
        _, detail = confluence(setup, {"regime_prior": "ranging"}, flow)
        assert unjudgeable(detail) == sum(1 for v in detail.values()
                                          if v is None)


# ================================ T5 — the long-gamma liquidity sweep

def _t5_state(below=None, above=None):
    """The POC sits ~1% from the zone on purpose: with a 0.60% minimum
    stop, a target closer than that cannot pay min_rr, and a fixture
    that ignored the floor would test a geometry the code never
    produces."""
    return {"day": DAY, "prior_profile": {"poc": 70200.0, "vah": 70600.0,
                                          "val": 68800.0},
            "liq_below_px": below, "liq_above_px": above}


def _sweep_candles(zone, side="long"):
    """A tape that penetrates `zone` and closes back inside two candles
    later — the archetype the panel described."""
    c = _flat()
    i = 100
    if side == "long":
        c[i].update(o=69700.0, h=69720.0, l=zone * 0.999, c=zone * 0.9995)
        c[i + 1].update(o=zone * 0.9995, h=zone * 1.002, l=zone * 0.9992,
                        c=zone * 1.0008)
    else:
        c[i].update(o=70300.0, h=zone * 1.001, l=70280.0, c=zone * 1.0005)
        c[i + 1].update(o=zone * 1.0005, h=zone * 1.0008, l=zone * 0.998,
                        c=zone * 0.9992)
    return c


def test_t5_fires_on_a_penetrated_and_reclaimed_liquidation_zone():
    """The only setup three of four panel voices proposed independently:
    a fade off an OBSERVED Hyperliquid liquidation zone, targeting the
    prior-day POC. The reference is not a chart level anybody can draw —
    it is where large accounts on a specific venue actually get
    liquidated."""
    zone = 69500.0
    out = detect22.detect_t5_liq_sweep(_sweep_candles(zone), _t5_state(below=zone))
    assert len(out) == 1
    s = out[0]
    assert s["family"] == "t5_liq_sweep" and s["direction"] == "long"
    assert s["ref"] == zone
    assert s["entry"] > zone            # reclaimed above the zone
    assert s["stop"] < zone             # beyond the sweep extreme
    assert s["target"] == 70200.0       # the prior-day POC
    assert s["rr_gross"] >= detect22.T5_PARAMS["min_rr"]
    assert s["expiry_ts"] == s["ts"] + detect22.EXPIRY_H * 3600


def test_t5_does_not_fire_without_an_OBSERVED_zone():
    """An unobserved level is not a weak signal, it is no signal.
    Inventing a modelled cluster here would trade away the whole point
    of the family — it exists to test the REFERENCE."""
    assert detect22.detect_t5_liq_sweep(_sweep_candles(69500.0),
                                        _t5_state()) == []


def test_t5_needs_a_real_penetration_not_a_graze():
    """A wick that touches the zone is not a stop run."""
    zone = 69500.0
    c = _flat()
    c[100].update(o=69700.0, h=69720.0, l=zone * 0.9999, c=69600.0)
    assert detect22.detect_t5_liq_sweep(c, _t5_state(below=zone)) == []


def test_t5_needs_the_reclaim_inside_its_window():
    """Price that runs the zone and STAYS below is not a failed sweep,
    it is a breakdown — and taking it as a fade is how a fade family
    dies."""
    zone = 69500.0
    c = _flat()
    for k in range(100, 140):
        c[k].update(o=zone * 0.99, h=zone * 0.995, l=zone * 0.98,
                    c=zone * 0.985)
    assert detect22.detect_t5_liq_sweep(c, _t5_state(below=zone)) == []


def test_t5_refuses_a_sweep_whose_stop_would_be_aberrant():
    """A 5% flush through the zone is an event, not a trade."""
    zone = 69500.0
    c = _flat()
    c[100].update(o=69700.0, h=69720.0, l=zone * 0.95, c=zone * 0.96)
    c[101].update(o=zone * 0.96, h=zone * 1.004, l=zone * 0.955,
                  c=zone * 1.003)
    assert detect22.detect_t5_liq_sweep(c, _t5_state(below=zone)) == []


def test_t5_is_a_long_gamma_family_only():
    """The long-gamma condition is NOT an axis: the family selector
    enforces it upstream, because dealer gamma decides which KIND of day
    it is, not how good one setup is."""
    assert detect22.family_allowed("t5_liq_sweep", "long") is True
    assert detect22.family_allowed("t5_liq_sweep", "short") is False


def test_t5_fires_once_per_side_per_day():
    """One setup per direction per day, like every other 2.2 family —
    a family that can fire ten times a day is a family whose N flatters
    itself."""
    zone = 69500.0
    c = _sweep_candles(zone)
    for k in (150, 151):
        c[k] = dict(c[100 + k - 150])
        c[k]["t"] = DAY + k * 300
    out = detect22.detect_t5_liq_sweep(c, _t5_state(below=zone))
    assert len(out) == 1
