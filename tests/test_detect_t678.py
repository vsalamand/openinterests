"""T6/T7/T8 — the first families to reach a detector through stage 1.

All three were harvested from X by `harvest_x.py` on 2026-08-13 from
named accounts, which is the discovery cycle closing for the first time
rather than another panel consultation.

The tests that matter assert they cannot cheat: every positioning read
is causal, an unknown series is a refusal rather than a zero, and the
geometry gate is the shared one so the three cannot drift apart on the
economics.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from openinterests.intraday import detect22 as d      # noqa: E402
from openinterests.intraday import session as S       # noqa: E402

DAY = 1_786_320_000 - (1_786_320_000 % 86400)


def _bars(n=60, px=100.0, tb_frac=0.9, start=None, step=0.0030):
    """A rising tape with heavy taker BUYING — the shape T6 fades."""
    out, t0 = [], (start if start is not None else DAY + 9 * 3600)
    for i in range(n):
        p = px * (1 + step * i)
        out.append({"t": t0 + i * 300, "o": p, "h": p * 1.001,
                    "l": p * 0.999, "c": p, "v": 100.0,
                    "tb": 100.0 * tb_frac})
    return out


def _oi(bars, start_oi=1000.0, drift=0.0):
    return [{"t": b["t"], "oi_btc": start_oi * (1 + drift * i)}
            for i, b in enumerate(bars)]


def _state(bars, **kw):
    st = {"day": DAY, "delta_sorted": sorted(
        [2 * 100.0 * 0.9 - 100.0] * 50 + [0.0] * 50)}
    st.update(kw)
    return st


# ------------------------------------------------------------- T6

def test_t6_fires_when_flow_rises_into_falling_open_interest():
    bars = _bars()
    st = _state(bars, oi_series=_oi(bars, drift=-0.002))   # OI shrinking
    out = d.detect_t6_cvd_oi(bars, st)
    assert out and out[0]["family"] == "t6_cvd_oi"
    assert out[0]["direction"] == "short"        # the fade, not the chase
    assert out[0]["oi_change_pct"] < 0


def test_t6_stays_silent_when_open_interest_grows():
    """Rising OI is FRESH positioning — the mechanism's whole claim is
    that covering and fresh money look identical on price and differ on
    open interest."""
    bars = _bars()
    st = _state(bars, oi_series=_oi(bars, drift=+0.002))
    assert d.detect_t6_cvd_oi(bars, st) == []


def test_t6_refuses_rather_than_assumes_when_open_interest_is_unknown():
    """An unknown change is not a flat one. Defaulting to zero would
    make every venue without an OI feed look like a market where
    positioning never moves."""
    bars = _bars()
    assert d.detect_t6_cvd_oi(bars, _state(bars)) == []
    assert d.detect_t6_cvd_oi(bars, _state(bars, oi_series=[])) == []


def test_t6_needs_a_taker_split_and_says_nothing_without_one():
    """Hyperliquid serves no buy/sell breakdown, and `float(tb or 0)`
    would compute delta = -volume: permanent fabricated selling."""
    bars = [{k: v for k, v in b.items() if k != "tb"} for b in _bars()]
    st = _state(bars, oi_series=_oi(bars, drift=-0.002))
    assert d.detect_t6_cvd_oi(bars, st) == []


# ------------------------------------------------------------- T7

def test_t7_fades_the_side_the_funding_pays_for():
    bars = _bars(tb_frac=0.5)
    st = _state(bars, oi_series=_oi(bars, drift=+0.004),
                funding_series=[{"t": b["t"], "fr": 0.0009} for b in bars])
    out = d.detect_t7_crowded(bars, st)
    assert out and out[0]["direction"] == "short"   # positive funding
    assert out[0]["oi_change_pct"] > 0


def test_t7_needs_leverage_arriving_faster_than_price():
    """The crowding IS the spread. Open interest that merely tracks a
    rally is participation, not crowding."""
    bars = _bars(tb_frac=0.5)
    st = _state(bars, oi_series=_oi(bars, drift=0.0),   # flat OI
                funding_series=[{"t": b["t"], "fr": 0.0009} for b in bars])
    assert d.detect_t7_crowded(bars, st) == []


# ------------------------------------------------------------- T8

def test_t8_rides_the_break_into_the_cluster():
    bars = _bars(n=40)
    last = float(bars[-1]["c"])
    # The band must clear the family's DERIVED floor of 0.95% — below
    # it the stop floor dominates and no break can pay min_rr. A
    # fixture under that floor would test a geometry the code never
    # produces.
    st = _state(bars, oi_series=_oi(bars, drift=+0.001),
                liq_below_px=last * 0.9885, liq_above_px=last * 0.9995)
    out = d.detect_t8_liq_compression(bars, st)
    assert out and out[0]["direction"] == "long"
    # The stop sits back INSIDE the band: a break that returns has failed.
    assert st["liq_below_px"] < out[0]["stop"] < st["liq_above_px"]
    # And the target is BEYOND the cluster, never at it — the cluster is
    # the fuel, not the destination.
    assert out[0]["target"] > st["liq_above_px"]


def test_t8_needs_a_compressed_band():
    bars = _bars(n=40)
    last = float(bars[-1]["c"])
    st = _state(bars, oi_series=_oi(bars, drift=+0.001),
                liq_below_px=last * 0.90, liq_above_px=last * 1.10)
    assert d.detect_t8_liq_compression(bars, st) == []


def test_t8_needs_the_clusters_to_exist():
    """An unobserved level is not a weak signal, it is no signal — the
    rule T5 already lives by, and inventing a modelled cluster here
    would trade away the one data advantage this project has."""
    bars = _bars(n=40)
    st = _state(bars, oi_series=_oi(bars))
    assert d.detect_t8_liq_compression(bars, st) == []


# --------------------------------------------------- shared invariants

def test_every_new_family_reads_positioning_causally():
    """The router lookahead manufactured a +0.50R edge in 2.1 by reading
    one bar ahead. `_series_at` takes rows stamped at or before the
    close and nothing after it."""
    rows = [{"t": 100, "oi_btc": 1.0}, {"t": 200, "oi_btc": 2.0},
            {"t": 300, "oi_btc": 3.0}]
    assert d._series_at(rows, 250, "oi_btc") == 2.0
    assert d._series_at(rows, 200, "oi_btc") == 2.0   # the close counts
    assert d._series_at(rows, 50, "oi_btc") is None


def test_all_three_share_one_geometry_gate():
    """Written once so the families cannot drift apart on the economics
    — which is also why the aperture freezes these keys."""
    assert d._plan(100.0, 99.0, 103.0, {"min_stop_pct": 0.6,
                                        "min_rr": 1.2})["rr_gross"] == 3.0
    # Under the R:R floor there is no setup, on any family.
    assert d._plan(100.0, 99.0, 100.5, {"min_stop_pct": 0.6,
                                        "min_rr": 1.2}) is None


def test_t8_states_its_operating_window_rather_than_hiding_it():
    """A family that silently never fires looks identical to a broken
    one. T8's band floor is DERIVED — min_rr × min_stop_pct +
    break_min_pct — and the binding constraint is the stop floor, which
    is geometry and frozen: widening it would buy setups by funding
    worse ones."""
    p = d.T8_PARAMS
    floor = p["min_rr"] * p["min_stop_pct"] + p["break_min_pct"]
    assert abs(floor - 0.95) < 1e-9
    assert p["band_pct"] > floor, "the ceiling must leave a window open"
    # A band under the derived floor emits nothing, by arithmetic.
    bars = _bars(n=40)
    last = float(bars[-1]["c"])
    st = _state(bars, oi_series=_oi(bars, drift=+0.001),
                liq_below_px=last * (1 - (floor - 0.15) / 100),
                liq_above_px=last * 0.9995)
    assert d.detect_t8_liq_compression(bars, st) == []
