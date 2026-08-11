from __future__ import annotations
from openinterests.data.compute.structure import ema, vprofile, build_structure, _ema_last

_DAY = 86400


def test_ema_seed_is_sma_then_smoothed():
    e = ema([2, 4, 6, 8], 2)          # seed = (2+4)/2 = 3
    assert e[0] == 3
    assert round(e[1], 4) == round(6 * (2 / 3) + 3 * (1 / 3), 4)  # k=2/3


def test_vprofile_poc_and_value_area():
    # price 100 has the most volume -> POC 100; VA expands around it
    candles = [
        {"h": 101, "l": 99, "c": 100, "vb": 50, "vs": 50},   # tp≈100, vol 100
        {"h": 101, "l": 99, "c": 100, "vb": 40, "vs": 40},   # tp≈100, vol 80
        {"h": 111, "l": 109, "c": 110, "vb": 5, "vs": 5},    # tp≈110, vol 10
        {"h": 91, "l": 89, "c": 90, "vb": 5, "vs": 5},       # tp≈90, vol 10
    ]
    vp = vprofile(candles, bucket=10, va=0.70)
    assert vp["poc"] == 100
    assert vp["val"] <= 100 <= vp["vah"]
    assert vp["buckets"] == [
        {"price": 90, "vol": 10},
        {"price": 100, "vol": 180},
        {"price": 110, "vol": 10},
    ]


def test_vprofile_hvn_lvn_known_distribution():
    # Hand-built bucket volumes (bucket=10), by price:
    #   80:2  90:60  100:100(POC)  110:5  120:20  130:70  140:3
    # Value-area expansion (va=0.70, total=260, threshold=182) walks:
    #   start {100}=100 -> +90(60)=160 -> +110(5)=165 -> +120(20)=185 (>=182) stop
    # => val=90, vah=120, poc=100.
    # Outside VA: {80:2, 130:70, 140:3} -> HVN (max outside) = 130.
    # Inside VA excl. POC: {90:60, 110:5, 120:20} -> LVN (min inside) = 110.
    candles = [
        {"h": 101, "l": 99, "c": 100, "vb": 50, "vs": 50},    # vol 100 @ 100 (POC)
        {"h": 91, "l": 89, "c": 90, "vb": 30, "vs": 30},      # vol 60 @ 90
        {"h": 111, "l": 109, "c": 110, "vb": 2, "vs": 3},     # vol 5 @ 110 (LVN, inside gap)
        {"h": 121, "l": 119, "c": 120, "vb": 10, "vs": 10},   # vol 20 @ 120 (vah)
        {"h": 81, "l": 79, "c": 80, "vb": 1, "vs": 1},        # vol 2 @ 80 (outside)
        {"h": 131, "l": 129, "c": 130, "vb": 35, "vs": 35},   # vol 70 @ 130 (HVN, outside shelf)
        {"h": 141, "l": 139, "c": 140, "vb": 1, "vs": 2},     # vol 3 @ 140 (outside)
    ]
    vp = vprofile(candles, bucket=10, va=0.70)
    assert vp == {
        "poc": 100, "val": 90, "vah": 120, "hvn": 130, "lvn": 110,
        "buckets": [
            {"price": 80, "vol": 2},
            {"price": 90, "vol": 60},
            {"price": 100, "vol": 100},
            {"price": 110, "vol": 5},
            {"price": 120, "vol": 20},
            {"price": 130, "vol": 70},
            {"price": 140, "vol": 3},
        ],
    }


def test_vprofile_hvn_lvn_none_for_single_bucket_profile():
    candles = [{"h": 101, "l": 99, "c": 100, "vb": 10, "vs": 10}]
    vp = vprofile(candles, bucket=10, va=0.70)
    assert vp == {
        "poc": 100, "val": 100, "vah": 100, "hvn": None, "lvn": None,
        "buckets": [{"price": 100, "vol": 20}],
    }


def test_vprofile_hvn_none_when_value_area_spans_whole_range():
    # Two equal-volume buckets (POC's share is under the 70% va threshold, so
    # expansion pulls in the only other bucket) -- the whole range becomes the
    # value area, so nothing sits outside [val, vah] -> hvn is None. lvn is
    # still defined (the lone non-POC bucket inside VA).
    candles = [
        {"h": 101, "l": 99, "c": 100, "vb": 25, "vs": 25},   # vol 50 @ 100 (POC, tie-break winner)
        {"h": 91, "l": 89, "c": 90, "vb": 25, "vs": 25},      # vol 50 @ 90
    ]
    vp = vprofile(candles, bucket=10, va=0.70)
    assert vp["poc"] == 100
    assert vp["val"] == 90
    assert vp["vah"] == 100
    assert vp["hvn"] is None
    assert vp["lvn"] == 90
    assert vp["buckets"] == [{"price": 90, "vol": 50}, {"price": 100, "vol": 50}]


def test_vprofile_empty_candles_returns_none_for_all_keys():
    vp = vprofile([], bucket=10, va=0.70)
    assert vp == {"poc": None, "val": None, "vah": None, "hvn": None, "lvn": None, "buckets": []}


def test_build_structure_shape():
    c4 = [{"t": i, "o": 1, "h": 2, "l": 0.5, "c": 64000 + i, "vb": 1, "vs": 1} for i in range(3)]
    c1d = [{"t": 0, "o": 1, "h": 65590, "l": 64451, "c": 64500, "vb": 1, "vs": 1},
           {"t": 1, "o": 1, "h": 64750, "l": 63843, "c": 64146, "vb": 1, "vs": 1}]
    c1h = [{"t": i, "h": 64200, "l": 64000, "c": 64100, "vb": 10, "vs": 10} for i in range(30)]
    s = build_structure(64146, c1d, c4, c1h)
    assert s["spot_usd"] == 64146
    assert s["pdh"] == 65590 and s["pdl"] == 64451           # prior day's H/L
    assert s["day_low"] == 63843 and s["day_high"] == 64750  # latest day
    assert s["last_4h_closes"] == [64000, 64001, 64002]
    # `spread_from` and `point_fallbacks` ride the spread primitive
    # (ruleset swing-2.3): a reader must never have to guess which
    # profile produced a level, nor miss a silent point fallback.
    assert set(s["vp_week"]) == {"poc", "val", "vah", "hvn", "lvn",
                                 "buckets", "spread_from", "point_fallbacks"}
    assert set(s["ema_1d"]) == {"20", "50", "200"}


def _c(t, h, l, c, vb=1, vs=1):
    return {"t": t, "o": c, "h": h, "l": l, "c": c, "vb": vb, "vs": vs}


def _minimal_args():
    c4 = [{"t": i, "o": 1, "h": 2, "l": 0.5, "c": 64000 + i, "vb": 1, "vs": 1} for i in range(3)]
    c1d = [{"t": 0, "o": 1, "h": 65590, "l": 64451, "c": 64500, "vb": 1, "vs": 1},
           {"t": 1, "o": 1, "h": 64750, "l": 63843, "c": 64146, "vb": 1, "vs": 1}]
    c1h = [{"t": i, "h": 64200, "l": 64000, "c": 64100, "vb": 10, "vs": 10} for i in range(30)]
    return c4, c1d, c1h


def test_pwh_pwl_from_prior_completed_week():
    c4, c1d, c1h = _minimal_args()
    c1w = [
        _c(0, 60000, 58000, 59000),                # 2 weeks ago
        _c(7 * _DAY, 66000, 61000, 65000),          # prior completed week -> [-2]
        _c(14 * _DAY, 67000, 64000, 66500),         # in-progress week -> [-1], must be ignored
    ]
    s = build_structure(64146, c1d, c4, c1h, candles_1w=c1w)
    assert s["pwh"] == 66000
    assert s["pwl"] == 61000


def test_pwh_pwl_none_when_fewer_than_two_weekly_candles():
    c4, c1d, c1h = _minimal_args()
    s = build_structure(64146, c1d, c4, c1h, candles_1w=[_c(0, 66000, 61000, 65000)])
    assert s["pwh"] is None
    assert s["pwl"] is None
    s2 = build_structure(64146, c1d, c4, c1h, candles_1w=None)
    assert s2["pwh"] is None
    assert s2["pwl"] is None


def test_pmh_pml_from_prior_completed_month():
    c4, c1d, c1h = _minimal_args()
    c1M = [
        _c(0, 58000, 55000, 57000),                  # 2 months ago
        _c(31 * _DAY, 70000, 60000, 68000),           # prior completed month -> [-2]
        _c(62 * _DAY, 72000, 66000, 71000),           # in-progress month -> [-1], ignored
    ]
    s = build_structure(64146, c1d, c4, c1h, candles_1M=c1M)
    assert s["pmh"] == 70000
    assert s["pml"] == 60000


def test_pmh_pml_none_when_fewer_than_two_monthly_candles():
    c4, c1d, c1h = _minimal_args()
    s = build_structure(64146, c1d, c4, c1h, candles_1M=[_c(0, 70000, 60000, 68000)])
    assert s["pmh"] is None
    assert s["pml"] is None
    s2 = build_structure(64146, c1d, c4, c1h, candles_1M=None)
    assert s2["pmh"] is None
    assert s2["pml"] is None


def test_ema_4h_matches_ema_last_math():
    _, c1d, c1h = _minimal_args()
    closes = [64000 + i * 3 for i in range(250)]
    c4 = [{"t": i, "o": 1, "h": c + 1, "l": c - 1, "c": c, "vb": 1, "vs": 1}
          for i, c in enumerate(closes)]
    s = build_structure(64146, c1d, c4, c1h)
    assert s["ema_4h"]["20"] == _ema_last(closes, 20)
    assert s["ema_4h"]["50"] == _ema_last(closes, 50)
    assert s["ema_4h"]["200"] == _ema_last(closes, 200)


def test_ema_4h_none_when_history_short():
    _, c1d, c1h = _minimal_args()
    closes = [64000 + i for i in range(10)]           # fewer than 20
    c4 = [{"t": i, "o": 1, "h": c + 1, "l": c - 1, "c": c, "vb": 1, "vs": 1}
          for i, c in enumerate(closes)]
    s = build_structure(64146, c1d, c4, c1h)
    assert s["ema_4h"] == {"20": None, "50": None, "200": None}


def test_vp_session_scopes_to_current_utc_day_only():
    c4, c1d, _ = _minimal_args()
    day_start = 20000 * _DAY
    now_ts = day_start + 8 * 3600  # 08:00 UTC — a session with 8 hours in it
    c1h = (
        # yesterday: huge volume at price ~100, must be excluded from vp_session
        [_c(day_start - 3600 * (k + 1), 101, 99, 100, vb=1000, vs=1000) for k in range(5)]
        # today: a REAL cluster at 200 — eight hours working the same
        # range. Under the point approximation this fixture had to be a
        # rising staircase, because identical candles all landed in ONE
        # bin; the spread primitive fills the range, so a cluster can be
        # written as a cluster (ruleset swing-2.3).
        + [_c(day_start + 3600 * k, 201, 199, 200, vb=10, vs=10)
           for k in range(8)]
    )
    s = build_structure(200, c1d, c4, c1h, now_ts=now_ts)
    assert s["vp_session"]["poc"] == 200


def test_vp_session_none_when_no_candles_in_current_day():
    c4, c1d, _ = _minimal_args()
    day_start = 20000 * _DAY
    now_ts = day_start + 5 * 3600
    c1h = [_c(day_start - 3600 * (k + 1), 101, 99, 100, vb=1, vs=1) for k in range(5)]
    s = build_structure(64146, c1d, c4, c1h, now_ts=now_ts)
    assert s["vp_session"] is None


def test_vp_session_none_when_now_ts_absent():
    c4, c1d, c1h = _minimal_args()
    s = build_structure(64146, c1d, c4, c1h, now_ts=None)
    assert s["vp_session"] is None


def test_vp_comp30_covers_full_1h_window():
    c4, c1d, _ = _minimal_args()
    day_start = 20000 * _DAY
    now_ts = day_start + 8 * 3600
    c1h = (
        [_c(day_start - 3600 * (k + 1), 101, 99, 100, vb=1000, vs=1000) for k in range(5)]
        + [_c(day_start + 3600 * k, 201, 199, 200, vb=10, vs=10)
           for k in range(8)]
    )
    s = build_structure(200, c1d, c4, c1h, now_ts=now_ts)
    # composite spans both days -> dominated by yesterday's heavier volume at 100
    assert s["vp_comp30"]["poc"] == 100
    # while the session (today only) still isolates the smaller cluster at 200
    assert s["vp_session"]["poc"] == 200


def test_vp_comp30_none_when_no_1h_candles():
    c4, c1d, _ = _minimal_args()
    s = build_structure(64146, c1d, c4, [])
    assert s["vp_comp30"] is None


def test_auto_bucket_scales_with_price():
    from openinterests.data.compute.structure import auto_bucket
    assert auto_bucket(64000) == 100.0   # BTC levels unchanged
    assert auto_bucket(1900) == 2.5      # ETH: ~0.13% bins, not 5.3%
    assert auto_bucket(None) == 100.0    # defensive default


def test_eth_weekly_value_area_has_width():
    # A realistic ETH week (prices 1,880-1,930) must NOT collapse to a
    # single-price value area — the 2026-07-31 first-ETH-brief bug.
    from openinterests.data.compute.structure import auto_bucket, vprofile
    import random
    rnd = random.Random(7)
    candles = []
    for i in range(168):
        px = 1905 + 25 * rnd.uniform(-1, 1)
        candles.append({"t": i * 3600, "h": px + 3, "l": px - 3, "c": px,
                        "vb": 50, "vs": 50})
    vp = vprofile(candles, bucket=auto_bucket(1905))
    assert vp["vah"] > vp["val"]
    assert (vp["vah"] - vp["val"]) >= 10  # several bins wide


# --- B-09: an immature session value area is no signal at all -------------
def test_a_young_session_serves_no_value_area():
    """Panel 2026-08-07 (ETH): "session VAL = POC = VAH à 03:31 UTC" — three
    hours of tape narrated as a value area. Under six hours there is no
    session to profile, so the block is absent rather than misleading."""
    c4, c1d, _ = _minimal_args()
    day_start = 20000 * _DAY
    c1h = [_c(day_start + 3600 * k, 201, 199, 200, vb=10, vs=10)
           for k in range(3)]
    s = build_structure(200, c1d, c4, c1h, now_ts=day_start + 3 * 3600)
    assert s["vp_session"] is None


def test_a_session_collapsed_onto_one_bucket_is_suppressed():
    """Enough hours, but every trade in one bin: VAL == VAH is a printing
    artefact, not a value area."""
    c4, c1d, _ = _minimal_args()
    day_start = 20000 * _DAY
    # 8 hours all inside a single auto-bucket (0.25 wide at price 200)
    c1h = [_c(day_start + 3600 * k, 200.05, 200.0, 200.0, vb=10, vs=10)
           for k in range(8)]
    s = build_structure(200, c1d, c4, c1h, now_ts=day_start + 8 * 3600)
    assert s["vp_session"] is None
