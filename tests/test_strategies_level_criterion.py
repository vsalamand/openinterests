"""THE LEVEL CRITERION (mandate §1.3, §5.2): the 4h close against a level of the matrix, in
the catalogue, judged by the evaluator in three states, said in the editor's words."""
from __future__ import annotations

import gzip
import json
from datetime import datetime, timezone
from decimal import Decimal as D
from pathlib import Path

from openinterests.research.strategies import document as doc
from openinterests.research.strategies import evaluate as ev
from openinterests.research.strategies import words

HERE = Path(__file__).parent / "fixtures" / "strategies" / "momentum"
CANDLES = json.loads(gzip.open(HERE / "inputs.json.gz").read())["candles"]
_k = lambda r: {"t": r[0], "o": D(r[1]), "h": D(r[2]), "l": D(r[3]), "c": D(r[4]), "v": D(r[5])}  # noqa: E731
DAILY, FOUR = [_k(r) for r in CANDLES["1d"]["AVAX"]], [_k(r) for r in CANDLES["4h"]["AVAX"]]
NOON = 1791374400000


def level(cmp, *values, timeframe="Monthly", element="prev_high"):
    return {"element": "level.key", "params": {"timeframe": timeframe, "element": element},
            "comparison": cmp, "values": list(values)}


def reading(daily=DAILY):
    return ev.Reading(coin="AVAX", signal_candle_ms=NOON - ev.H4, at_ms=NOON + 9000, daily=daily, four_hours=FOUR)


def test_avax_at_noon_closes_below_september_s_high_as_the_mock_up_shows():
    """Mock-ups, screen 8: « Level · 4h 14:00 · 10.997 ‹ 12.019 · Monthly · Previous High »."""
    v = ev.judge(level("closes_below"), reading())
    assert (v.state, v.value, v.at_ms) == (ev.PASS, "10.997 vs 12.019", NOON)
    v = ev.judge(level("closes_above"), reading())
    assert (v.state, v.reason) == (ev.FAIL, "4h close not above Monthly · Previous High")
    assert ev.judge(level("within_pct", "1", timeframe="Daily", element="cur_low"), reading()).state == ev.PASS
    assert ev.judge(level("crossed_up"), reading()).state == ev.FAIL


def test_a_level_the_contract_cannot_have_is_undecidable():
    young = [k for k in DAILY if k["t"] >= datetime(2026, 9, 15, tzinfo=timezone.utc).timestamp() * 1000]
    v = ev.judge(level("closes_below"), reading(daily=young))
    assert (v.state, v.reason) == (ev.UNDECIDABLE, "no closed previous period in the contract's history")


def test_the_level_criterion_is_in_the_catalogue_and_said_in_the_editor_s_words():
    assert words.criterion(level("closes_below")) == ("Level", "4h close", "below Monthly · Previous High")
    assert words.rule(level("within_pct", "2", timeframe="Weekly", element="open")) == "within 2 % of Weekly · Open"
    errors = []
    doc._criterion(level("closes_below", timeframe="Hourly"), "$", errors)
    assert errors and "timeframe" in errors[0]
    errors = []
    doc._criterion(level("within_pct"), "$", errors)
    assert errors and "within_pct takes 1" in errors[0]


def test_a_crossing_judges_each_close_against_the_level_as_it_stood():
    """The day's mid rose from 10.3 to 11 with the second candle: the first close 10.4 was
    already above it, so 11.2 crossed nothing — though it is above the mid now."""
    base = 1791331200000                                               # 7 Oct 00:00 UTC
    four = [{"t": base - ev.H4 * k, "o": D(10), "h": D("10.2"), "l": D("9.9"), "c": D(10), "v": D(1)} for k in (2, 1)][::-1]
    four += [{"t": base, "o": D("10.1"), "h": D("10.6"), "l": D(10), "c": D("10.4"), "v": D(1)},
             {"t": base + ev.H4, "o": D("10.4"), "h": D(12), "l": D(10), "c": D("11.2"), "v": D(1)}]
    r = ev.Reading(coin="X", signal_candle_ms=base + ev.H4, at_ms=base + 2 * ev.H4, daily=[], four_hours=four)
    assert ev.judge(level("crossed_up", timeframe="Daily", element="cur_mid"), r).state == ev.FAIL
    assert ev.judge(level("closes_above", timeframe="Daily", element="cur_mid"), r).state == ev.PASS


def test_a_close_not_below_is_said_so():
    v = ev.judge(level("closes_below", element="cur_low"), reading())
    assert (v.state, v.reason) == (ev.FAIL, "4h close not below Monthly · Current Low")
