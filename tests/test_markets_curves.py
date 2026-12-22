"""THE CURVE BESIDE A PRICE (framing 107): the marks this app captured, never a read of Hyperliquid; from the change's own
base to the price shown; none for a thin market, one without its base, or one whose price stepped (a split); the days
missed read again, one day file a minute, and nothing read twice for one capture."""
from __future__ import annotations

import pytest

from openinterests.app import columns
from openinterests.market import capture as cap
from openinterests.market import kept_series as ks

MIN, HOUR, DAY = 60_000, 3_600_000, 86_400_000
T = 1_796_000_400_000 // DAY * DAY + 12 * HOUR                  # noon, on the captures' grid


def put(root, t, **marks):
    """A capture at `t`: BIG trades $50M a day, THIN $1M."""
    doc = {"t_ms": t, "ctx": {c: ["1000", str(m), str(m), "0.00001", "1000000" if c == "THIN" else "50000000"]
                              for c, m in marks.items()}}
    cap.append(root, doc)
    return doc


def days(root, n=2, step=20 * MIN, price=lambda i: 100 + i, last=T):
    """`n` days of captures up to `last`; the last one, a mark a capture."""
    at = range(last - n * DAY, last + 1, step)
    return [put(root, t, BIG=price(i), THIN=price(i)) for i, t in enumerate(at)][-1]


def read(root, doc, bases=None, times=10):
    for _ in range(times):
        got = columns.curves(root, doc, bases or {})
    return got


def test_a_curve_goes_from_the_change_s_base_to_the_price_shown(tmp_path):
    doc = days(tmp_path)
    doc["prev_day"] = {"BIG": "50", "THIN": "50"}
    got = read(tmp_path, doc, {"4h": {"BIG": ["1", "300", "300", "0", "1"]}})
    #: 24h: from Hyperliquid's previous day price (50, its lowest) to the mark (its highest), a point an hour between
    assert got["BIG"]["24h"][0] == "0" and got["BIG"]["24h"][-1] == "z" and len(got["BIG"]["24h"]) == 25
    #: 4h: from its base (300) down to the mark: a curve and its figure cannot disagree
    assert got["BIG"]["4h"][0] > got["BIG"]["4h"][-1]
    #: NO BASE, NO CURVE; under $5M a day, none
    assert set(got["BIG"]) == {"24h", "4h"} and "THIN" not in got


@pytest.mark.parametrize("says", ["the capture", "the pass"])
def test_a_curve_is_missing_exactly_where_its_change_is(tmp_path, says):
    """A split within the 24 hours, before the 4: said by the price's step between two captures, or by the facts pass's
    hour (`split_ms`) alone. The step the pass read and found no split keeps both."""
    bases = {"4h": {"BIG": ["1", "200", "200", "0", "1"]}}
    doc = dict(days(tmp_path), prev_day={"BIG": "100"})
    row, split = {"hours_to": {"": str(T - 7 * HOUR)}}, T - 7 * HOUR
    if says == "the capture":
        doc["steps"] = {"BIG": T - 6 * HOUR}
    else:
        row["split_ms"] = {"": str(split)}
    drawn = read(tmp_path, doc, bases)
    assert set(drawn["BIG"]) == {"24h", "4h"}

    def of(row):
        f = columns.facts(doc, bases, {"t_ms": T, "markets": {"BIG": row}, "curves": drawn})["BIG"]
        assert {w for w, x in f["price_change"].items() if x is not None} >= set(f["curve"])
        return set(f["curve"])
    assert of(row) == {"4h"}
    if says == "the capture":
        assert of({"hours_to": {"": str(T)}}) == {"24h", "4h"}


def test_one_day_file_a_call_then_nothing_read_for_the_same_capture(tmp_path, monkeypatch):
    doc = dict(days(tmp_path), prev_day={"BIG": "50"})
    asked, real = [], ks._lines
    monkeypatch.setattr(ks, "_lines", lambda root, a, b: asked.append((a, b)) or real(root, a, b))
    for n in range(1, ks.OI15_DAYS + 2):
        columns.curves(tmp_path, doc, {})
        assert len(asked) == n and asked[-1][1] - asked[-1][0] < DAY
    assert ks.whole(tmp_path)
    before = len(asked)
    assert columns.curves(tmp_path, doc, {})["BIG"]["24h"] and len(asked) == before
    #: THE NEXT CAPTURE: its own marks alone
    nxt = dict(put(tmp_path, T + 5 * MIN, BIG=900), prev_day={"BIG": "50"})
    assert columns.curves(tmp_path, nxt, {})["BIG"]["24h"][-1] == "z" and len(asked) == before


def test_captures_missed_while_the_render_slept_are_read_again(tmp_path):
    first = dict(days(tmp_path, last=T - 6 * HOUR), prev_day={"BIG": "50"})
    read(tmp_path, first)
    #: SIX HOURS CAPTURED WITHOUT A RENDER
    for i, t in enumerate(range(T - 6 * HOUR + 20 * MIN, T + 1, 20 * MIN)):
        last = put(tmp_path, t, BIG=300 + i)
    assert len(read(tmp_path, dict(last, prev_day={"BIG": "50"}))["BIG"]["24h"]) == 25


def test_a_broken_file_or_none_never_stops_the_page(tmp_path):
    from openinterests.app import pages
    assert columns.curves(tmp_path, None, {}) == {} and pages._curves(tmp_path, {"t_ms": T}, {}) == {}
    doc = dict(days(tmp_path), prev_day={"BIG": "50"})
    (tmp_path / ks.DIR).mkdir(parents=True, exist_ok=True)
    for name in ("curves.json", str(ks.MARKS).rsplit("/", 1)[-1]):
        (tmp_path / ks.DIR / name).write_text("{")
    assert read(tmp_path, doc)["BIG"]["24h"]


def test_a_market_without_a_curve_is_drawn_without_one_the_others_as_they_moved():
    assert columns.curve_code([1.0, 2.0, 3.0]) == "0Vz" and columns.curve_code([5.0, 5.0]) == "UU"
