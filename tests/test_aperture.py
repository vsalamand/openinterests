"""The aperture — how wide the detectors look (2026-08-13).

The tests that matter assert the change cannot buy throughput by
lowering quality: geometry never widens, the strict population stays
recoverable, and the widening is a single knob rather than a set of
hand-tuned numbers.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from openinterests.intraday import aperture as ap          # noqa: E402
from openinterests.intraday import detect22 as d22         # noqa: E402


def test_geometry_never_widens():
    """The distinction the whole change rests on. Relaxing min_rr or the
    stop floor does not find MORE setups — it emits WORSE ones, buying
    throughput by lowering the quality of what the R metric counts."""
    for params in (d22.T2_PARAMS, d22.T3_PARAMS, d22.T4_PARAMS,
                   d22.T5_PARAMS):
        wide = ap.widen(params)
        for frozen in ap.GEOMETRY:
            assert frozen not in wide, f"{frozen} must not widen"
    # And the ones that DO widen are signal thresholds.
    assert "min_rr" in d22.T2_PARAMS and "min_rr" not in ap.widen(d22.T2_PARAMS)
    assert ap.widen(d22.T2_PARAMS)["delta_pct"] < d22.T2_PARAMS["delta_pct"]


def test_a_percentile_relaxes_by_its_tail_not_by_points():
    """At p=99 and p=95 the same subtraction means very different things
    — one doubles the accepted tail, the other moves it by a tenth."""
    wide = ap.widen({"delta_pct": 95, "casc_pct": 99}, factor=0.30)
    assert wide["delta_pct"] == 93.5      # 100 - 5*1.3
    assert wide["casc_pct"] == 98.7       # 100 - 1*1.3


def test_a_floor_relaxes_downward_and_a_window_lengthens():
    wide = ap.widen({"move_pct": 1.2, "window_n": 24}, factor=0.30)
    assert wide["move_pct"] < 1.2
    assert wide["window_n"] > 24


def test_a_window_always_moves_by_at_least_one_candle():
    """Rounding a small window by a small factor lands back on itself,
    and a "widened" parameter identical to the strict one would report
    every setup as a new discovery of nothing."""
    wide = ap.widen({"window_n": 2}, factor=0.05)
    assert wide["window_n"] == 3


def test_the_overlay_carries_only_what_changed():
    """An overlay, never a second copy of the defaults: a copied
    parameter set is the twin that drifts the day a default moves."""
    wide = ap.widen(d22.T3_PARAMS)
    assert set(wide) < set(d22.T3_PARAMS)
    assert wide


def test_a_zero_aperture_changes_nothing():
    """The knob must be able to close: WIDEN=0 has to reproduce the
    pre-widening product exactly, or a rollback is a rewrite."""
    assert ap.widen(d22.T2_PARAMS, factor=0) == {}


def test_the_identity_ignores_levels():
    """Matching strict against wide on entry/stop would report every
    strict setup as a new discovery the moment a level moves by a hair —
    inflating the one number this change is judged on."""
    a = {"family": "t2", "ts": 100, "direction": "long", "entry": 1.0}
    b = {"family": "t2", "ts": 100, "direction": "long", "entry": 1.5}
    assert ap.key(a) == ap.key(b)
    assert ap.key(a) != ap.key({**a, "ts": 101})


def test_widening_can_only_add_setups_never_remove_them():
    """The property that makes `strict` recoverable: if the wide pass
    could MISS a setup the strict pass found, the strict arm would not be
    a subset and the response curve would compare two different
    populations rather than one threshold.

    Driven by test_detect22's OWN fixtures rather than a second set built
    here — a parallel fixture is the twin that drifts the day a detector
    changes shape, and this file would then be testing a tape the
    detectors no longer see.
    """
    from test_detect22 import (_with_cascade, _state, _t4_day, _t4_state,
                               _sweep_candles, _t5_state)
    cases = ((d22.detect_t3_capitulation, _with_cascade(), _state(),
              d22.T3_PARAMS),
             (d22.detect_t4_pullback, _t4_day()[0], _t4_state(),
              d22.T4_PARAMS),
             (d22.detect_t5_liq_sweep, _sweep_candles(69800.0),
              _t5_state(below=69800.0), d22.T5_PARAMS))
    for fn, candles, state, params in cases:
        strict = {ap.key(s) for s in fn(candles, state)}
        wide = {ap.key(s) for s in fn(candles, state, ap.widen(params))}
        assert strict, f"{fn.__name__}: the fixture fires nothing strict"
        assert strict <= wide, f"{fn.__name__} lost a setup when widened"


def test_a_ceiling_relaxes_UPWARD():
    """A maximum the candidate must stay under widens by rising. Putting
    one in `_FLOORS` would TIGHTEN it while claiming to widen — the worst
    bug available here, because it would cut throughput under a change
    whose whole purpose is to raise it, and the response curve would then
    read as "widening does not help"."""
    wide = ap.widen({"band_pct": 1.0}, factor=0.30)
    assert wide["band_pct"] == 1.3


def test_every_new_family_parameter_is_classified():
    """A parameter in none of the four buckets is silently NOT widened —
    it would sit at its strict value while the readout reports an open
    aperture."""
    from openinterests.intraday import detect22 as d
    known = set(ap._FLOORS) | set(ap._CEILINGS) | set(ap._PERCENTILES) \
        | set(ap._WINDOWS) | set(ap.GEOMETRY)
    for name in ("T6_PARAMS", "T7_PARAMS", "T8_PARAMS"):
        params = getattr(d, name, None)
        if params is None:
            continue
        unclassified = sorted(set(params) - known)
        assert not unclassified, f"{name}: {unclassified}"
