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


def test_confluence_scores_the_six_frozen_axes():
    setup = {"direction": "long", "entry": 69000.0}
    state = {"regime_prior": "ranging", "pdl": 69010.0}
    flow = {"funding_sign": -1, "funding_pctile": 80,      # crowd pays us
            "oi_delta_1h_pct": -0.5,                       # deleveraging
            "perp_delta_1h": -50.0,                        # entry against
            "spot_delta_1h": 10.0}                         # spot diverges
    score, detail = detect22.confluence(setup, state, flow)
    assert score == 6 and all(detail.values())
    assert sorted(detail) == ["funding", "oi", "perp_cvd", "regime",
                              "spot_perp_div", "structure"]
    # Crowded the WRONG way (funding pays the trade's side): axis off.
    score2, d2 = detect22.confluence(setup, state, {**flow,
                                                    "funding_sign": 1})
    assert score2 == 5 and d2["funding"] is False


def test_confluence_unjudgeable_counts_unfavorable():
    setup = {"direction": "long", "entry": 69000.0}
    state = {"regime_prior": "ranging", "pdl": 69010.0}
    score, detail = detect22.confluence(setup, state, None)
    assert score == 2                       # regime + structure only
    assert score < detect22.SELECT_MIN      # no flow data -> raw arm only
    assert not detail["funding"] and not detail["perp_cvd"]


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


def test_t1_floors_the_stop_and_holds_hours(monkeypatch):
    tight = {"family": "sweep_reclaim", "direction": "long",
             "ts": DAY + 9 * 3600, "entry": 70000.0, "stop": 69900.0,
             "target": 70600.0, "rr_gross": 6.0, "grade": "B"}
    monkeypatch.setattr(detect22, "detect_sweep_reclaim",
                        lambda c, s: [dict(tight)])
    out = detect22.detect_t1_sweep([], {})
    assert len(out) == 1
    s = out[0]
    assert s["family"] == "t1_sweep" and s["arm"] == "raw"
    assert s["stop"] == 70000 - 70000 * detect22.MIN_STOP_PCT / 100
    assert s["expiry_ts"] == tight["ts"] + detect22.EXPIRY_H * 3600
