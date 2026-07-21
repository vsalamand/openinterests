from __future__ import annotations
from openinterests.data.compute.structure import ema, vprofile, build_structure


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
    assert set(s["ema_1d"]) == {"20", "50", "200"} or "20" in s["ema_1d"]
