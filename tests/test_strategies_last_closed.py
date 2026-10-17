"""THE LAST CLOSED CANDLE OF EACH UNIT (timeframe mandate §3.1, proof 1 in part): a version on the clock of its
units' closes reads, at the judged instant, each unit's last candle closed by it — at 11:00 UTC the 1h of 11:00,
the 4h of 08:00, the Daily of 00:00; at 00:00 the three units the candle just closed. A forming candle is never
read. A version before keeps the 4h close's rule, the Daily of J−2 at midnight included (`evaluate._Facts.daily`)."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.research.strategies import composer, document, engine
from openinterests.research.strategies import evaluate as ev

H, H4, DAY = 3_600_000, ev.H4, ev.DAY
DAY0 = 1_792_195_200_000                                   # 2026-10-17 00:00 UTC


def _series(step: int, end_ms: int, n: int, *, forming: bool = True) -> list:
    """`n` candles of `step` closing by `end_ms`, each closing one tick above the one before — and, with
    `forming`, the candle that opens at `end_ms` and has not closed."""
    first = end_ms - n * step
    out = [{"t": first + i * step, "o": D(100 + i), "h": D(101 + i), "l": D(99 + i), "c": D("100.5") + i,
            "v": D(10)} for i in range(n)]
    if forming:
        out.append({"t": end_ms, "o": D(999), "h": D(999), "l": D(999), "c": D(999), "v": D(10)})
    return out


def reading(instant_ms: int, **over) -> ev.Reading:
    """What a pass at `instant_ms` reads: every unit through its last close, plus a forming candle each."""
    signal = instant_ms // H4 * H4 - H4
    kw = dict(coin="AVAX", signal_candle_ms=signal, at_ms=instant_ms + 120_000, closed_at_ms=instant_ms,
              daily=_series(DAY, instant_ms // DAY * DAY, 320), four_hours=_series(H4, instant_ms // H4 * H4, 320),
              candles={"1h": _series(H, instant_ms, 320)}, ctx={"day_notional": "1e9", "funding": "0", "oi_now": "1",
                                                              "mark": "100"},
              comparators={"BTC": (D("0.5"), D("0.5"))}, comparators_closed={"BTC": (D("-0.5"), D("-0.5"))})
    kw.update(over)
    return ev.Reading(**kw)


def doc(*criteria, clock=document.LAST_CLOSED) -> dict:
    return {"selection": {"universe": {"markets": "all", "notional_24h_floor": "0"}, "criteria": list(criteria)},
            "result": {"kind": "watch", "template": {}}, "risk": {}, "clock": clock}


def ema(window: str) -> dict:
    return {"element": "m.close_vs_ema", "params": {"n": "21", "window": window}, "comparison": "closes_above",
            "values": []}


def instants(d: dict, r: ev.Reading) -> list:
    return [v.at_ms for v in ev.evaluate(d, r)["verdicts"]]


def test_at_11_00_each_unit_reads_its_last_close():
    t = DAY0 + 11 * H
    assert instants(doc(ema("1h"), ema("4h"), ema("1D")), reading(t)) == [t, DAY0 + 8 * H, DAY0]


def test_at_midnight_the_three_units_read_the_candle_just_closed():
    assert instants(doc(ema("1h"), ema("4h"), ema("1D")), reading(DAY0)) == [DAY0, DAY0, DAY0]


def test_a_version_before_keeps_the_4h_close_s_rule_its_daily_of_j_minus_2_at_midnight():
    r = reading(DAY0)
    assert instants(doc(ema("4h"), ema("1D"), clock="4h-close"), r) == [DAY0, DAY0 - DAY]
    t = DAY0 + 11 * H                                       # off a 4h close, its 4h is the close's, its 1h the read's
    assert instants(doc(ema("1h"), ema("4h"), clock="4h-close"), reading(t)) == [t, DAY0 + 8 * H]


def test_a_forming_candle_is_never_read():
    t = DAY0 + 11 * H
    for w in ("1h", "4h", "1D"):
        v = ev.evaluate(doc(ema(w)), reading(t))["verdicts"][0]
        assert "999" not in (v.value or "") and v.state == ev.PASS


def test_the_comparators_are_those_of_the_daily_closed_by_the_instant():
    strength = {"element": "m.relative_strength", "params": {"window": "7d"}, "comparison": "outperforms", "values": []}
    r = reading(DAY0 + 11 * H, comparators={"BTC": (D(1), D(1))}, comparators_closed={"BTC": (D(-1), D(-1))})
    assert ev.evaluate(doc(strength), r)["verdicts"][0].state == ev.PASS
    assert ev.evaluate(doc(strength, clock="4h-close"), r)["verdicts"][0].state == ev.FAIL


def test_a_level_reads_its_close_at_the_instant():
    t = DAY0 + 11 * H
    for candle, at in (("1H", t), ("4H", DAY0 + 8 * H), ("1D", DAY0)):
        c = {"element": "level.condition", "comparison": "closes_above", "values": [],
             "params": {"candle": candle, "level": "prev_low", "period": "Monthly"}}
        assert ev.evaluate(doc(c), reading(t))["verdicts"][0].at_ms == at


def test_a_signal_candle_is_the_last_closed_of_its_unit():
    t = DAY0 + 11 * H
    d = doc(clock=document.LAST_CLOSED)
    f = ev.facts(d, reading(t))
    for tf, at in (("1h", t), ("4h", DAY0 + 8 * H), ("Daily", DAY0)):
        candle, _ = composer._signal(reading(t), tf, f)
        assert candle["t"] + composer.STEP_MS[tf] == at


def test_a_version_on_its_units_closes_without_an_instant_is_refused():
    with pytest.raises(ValueError):
        ev.evaluate(doc(ema("1D")), reading(DAY0, closed_at_ms=None))


def test_the_engine_s_gaps_follow_the_version_s_rule():
    strength = {"element": "daily.relative_strength_7d", "params": {"vs": "BTC or ETH"}, "comparison": "outperforms",
                "values": []}
    r = reading(DAY0)
    assert engine._gaps(r, strength, True) != engine._gaps(r, strength, False)
