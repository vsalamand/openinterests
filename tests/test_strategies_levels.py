"""THE KEY-LEVEL MATRIX (mandate §5.2, §8.3): AVAX at 2026-10-07 12:00 UTC against the table
derived by hand in the mandate; a contract without a previous period; an evolving level
that moves at the next candle and a closed one that does not; the five comparisons and
the crossing rule."""
from __future__ import annotations

import gzip
import json
from datetime import datetime, timezone
from decimal import Decimal as D
from pathlib import Path

from openinterests.research.strategies import levels as lv

HERE = Path(__file__).parent / "fixtures" / "strategies" / "momentum"
CANDLES = json.loads(gzip.open(HERE / "inputs.json.gz").read())["candles"]
_k = lambda r: {"t": r[0], "o": D(r[1]), "h": D(r[2]), "l": D(r[3]), "c": D(r[4]), "v": D(r[5])}  # noqa: E731
DAILY, FOUR = [_k(r) for r in CANDLES["1d"]["AVAX"]], [_k(r) for r in CANDLES["4h"]["AVAX"]]
NOON = 1791374400000                                  # 2026-10-07 12:00 UTC


def day(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%-d %b %Y")


#: The mandate's table (§5.2), hand-derived: (open, cur high, cur low, cur mid,
#: prev high, prev low, prev mid), the extremes' dates where it names them.
TABLE = {
    "4H": ("11.328", "11.336", "10.955", "11.1455", "11.354", "10.981", "11.1675"),
    "Daily": ("11.61", "11.66", "10.934", "11.297", "11.74", "11.107", "11.4235"),
    "Weekly": ("11.102", "11.74", "10.80", "11.27", "12.019", "10.143", "11.081"),
    "Monthly": ("10.947", "11.74", "10.432", "11.086", "12.019", "7.0372", "9.5281"),
    "Quarterly": ("10.947", "11.74", "10.432", "11.086", "12.019", "6.0382", "9.0286"),
    "Yearly": ("12.312", "14.947", "5.6826", "10.3148", "45.023", "7.6432", "26.3331"),
}
DATES = {("Weekly", "cur_high"): "6 Oct 2026", ("Weekly", "cur_low"): "5 Oct 2026",
         ("Weekly", "prev_high"): "29 Sep 2026", ("Weekly", "prev_low"): "28 Sep 2026",
         ("Monthly", "cur_low"): "2 Oct 2026", ("Monthly", "prev_low"): "2 Sep 2026",
         ("Quarterly", "prev_low"): "1 Aug 2026", ("Yearly", "cur_high"): "14 Jan 2026",
         ("Yearly", "cur_low"): "19 Jun 2026", ("Yearly", "prev_high"): "6 Jan 2025",
         ("Yearly", "prev_low"): "10 Oct 2025", ("Daily", "prev_high"): "6 Oct 2026"}


def test_avax_at_noon_is_the_mandate_s_table():
    m = lv.matrix(DAILY, FOUR, at_ms=NOON)
    for tf, row in TABLE.items():
        got = tuple(m[tf][e]["value"] for e in lv.ELEMENTS)
        assert got == tuple(D(x) for x in row), tf
    for (tf, e), date in DATES.items():
        assert day(m[tf][e]["origin_ms"]) == date, (tf, e)
    assert m["4H"]["open"]["state"] == "closed" and m["Daily"]["open"]["state"] == "evolving"
    assert {m[tf]["prev_high"]["state"] for tf in lv.TIMEFRAMES} == {"closed"}


def test_an_evolving_level_moves_at_the_next_candle_and_a_closed_one_does_not():
    now, later = lv.matrix(DAILY, FOUR, at_ms=NOON), lv.matrix(DAILY, FOUR + [
        {"t": NOON, "o": D("11.0"), "h": D("11.9"), "l": D("10.9"), "c": D("11.8"), "v": D(1)}], at_ms=NOON + lv.H4)
    assert later["Weekly"]["cur_high"]["value"] == D("11.9") != now["Weekly"]["cur_high"]["value"]
    assert later["Weekly"]["prev_high"] == now["Weekly"]["prev_high"]           # closed: unchanged
    assert later["Monthly"]["open"] == now["Monthly"]["open"]                   # fixed once opened


def test_a_contract_listed_inside_the_previous_period_has_it_undecidable():
    young = [k for k in DAILY if k["t"] >= datetime(2026, 9, 15, tzinfo=timezone.utc).timestamp() * 1000]
    m = lv.matrix(young, FOUR, at_ms=NOON)
    assert m["Monthly"]["prev_high"]["state"] == "undecidable" and m["Weekly"]["prev_high"]["state"] == "closed"
    assert m["Yearly"]["prev_low"]["reason"] == "no closed previous period in the contract's history"


def test_the_five_comparisons_and_the_crossing_rule():
    level = {"value": D("10"), "state": "closed"}
    assert lv.compare(level, [D("9"), D("10.5")], "closes_above") is True
    assert lv.compare(level, [D("9"), D("10.5")], "closes_below") is False
    assert lv.compare(level, [D("10.2")], "within_pct", "2") is True
    assert lv.compare(level, [D("10.3")], "within_pct", "2") is False
    #: a crossing compares each close with the level AS IT STOOD then
    assert lv.compare((level, {"value": D("10.4"), "state": "evolving"}), [D("9.9"), D("10.5")], "crossed_up") is True
    assert lv.compare((level, {"value": D("10.6"), "state": "evolving"}), [D("9.9"), D("10.5")], "crossed_up") is False
    assert lv.compare(({"value": D("10"), "state": "closed"},) * 2, [D("10.1"), D("9.9")], "crossed_down") is True
    assert lv.compare({"state": "undecidable"}, [D("1")], "closes_above") is None


def test_an_extreme_reached_twice_dates_from_its_first_time():
    base = 1791072000000                                              # Mon 5 Oct 00:00 UTC
    four = [{"t": base + i * lv.H4, "o": D(10), "h": D("12") if i in (1, 4) else D("11"), "l": D(9), "c": D(10),
             "v": D(1)} for i in range(6)]
    m = lv.matrix([], four, at_ms=base + 6 * lv.H4)
    assert m["Daily"]["cur_high"]["origin_ms"] == base + lv.H4


def test_a_close_already_above_the_level_as_it_stood_has_not_crossed_it():
    """The level rose from 9.8 to 10.4: the first close 9.9 was already above it."""
    assert lv.compare(({"value": D("9.8"), "state": "evolving"}, {"value": D("10.4"), "state": "evolving"}),
                      [D("9.9"), D("10.5")], "crossed_up") is False
