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
    assert set(s["vp_week"]) == {"poc", "val", "vah"}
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
    now_ts = day_start + 5 * 3600  # 05:00 UTC on the current day
    c1h = (
        # yesterday: huge volume at price ~100, must be excluded from vp_session
        [_c(day_start - 3600 * (k + 1), 101, 99, 100, vb=1000, vs=1000) for k in range(5)]
        # today: smaller volume at price ~200
        + [_c(day_start + 3600 * k, 201, 199, 200, vb=10, vs=10) for k in range(5)]
    )
    s = build_structure(64146, c1d, c4, c1h, now_ts=now_ts)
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
    now_ts = day_start + 5 * 3600
    c1h = (
        [_c(day_start - 3600 * (k + 1), 101, 99, 100, vb=1000, vs=1000) for k in range(5)]
        + [_c(day_start + 3600 * k, 201, 199, 200, vb=10, vs=10) for k in range(5)]
    )
    s = build_structure(64146, c1d, c4, c1h, now_ts=now_ts)
    # composite spans both days -> dominated by yesterday's heavier volume at 100
    assert s["vp_comp30"]["poc"] == 100
    # while the session (today only) still isolates the smaller cluster at 200
    assert s["vp_session"]["poc"] == 200


def test_vp_comp30_none_when_no_1h_candles():
    c4, c1d, _ = _minimal_args()
    s = build_structure(64146, c1d, c4, [])
    assert s["vp_comp30"] is None
