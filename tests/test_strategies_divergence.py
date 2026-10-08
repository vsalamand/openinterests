"""THE DIVERGENCE CRITERION'S ARITHMETIC (mandate §7, §8.5): the three golden cases derived
by hand on 2026-10-07 — TAO bearish under every combination, AVAX bullish under RSI but not
under RSI and CVD, SUI bearish twice as one alert extended — on the committed Hyperliquid
and Binance USDⓈ-M 4h candles; RSI as a series equal to `rsi_last`; the pivot rule of
`pivot4h`; an unconfirmed pivot never fires; an unmapped contract or a missing kline is
undecidable."""
from __future__ import annotations

import gzip
import json
from datetime import datetime, timezone
from decimal import Decimal as D
from pathlib import Path

from openinterests.research.momentum_breakout import indicators, pivot4h
from openinterests.research.strategies import divergence as dv

F = json.loads(gzip.open(Path(__file__).parent / "fixtures" / "strategies" / "divergence.json.gz").read())
SYMBOL = {"TAO": "TAOUSDT", "AVAX": "AVAXUSDT", "SUI": "SUIUSDT"}
NOON = 1791374400000                                     # 2026-10-07 12:00 UTC
#: The hand derivation cumulated the CVD from its own fetch start, 2026-08-18 12:00 UTC.
SINCE = 1787054400000


def candles(coin):
    return [{"t": r[0], "h": D(r[1]), "l": D(r[2]), "c": D(r[3])} for r in F["hyperliquid"][coin]]


def deltas(coin):
    """Net taker delta per candle: taker buy base − (volume − taker buy base)."""
    return {r[0]: 2 * D(r[1]) - D(r[2]) for r in F["binance_usdm"][SYMBOL[coin]]}


def at(day, hour):
    """2026 UTC: days above 20 are in September, the others in October."""
    return int(datetime(2026, 9 if day > 20 else 10, day, hour, tzinfo=timezone.utc).timestamp() * 1000)


def event(coin, combine, first_ms, second_ms):
    got = [e for e in dv.divergences(candles(coin), deltas=deltas(coin), combine=combine)
           if e["first"][0] == first_ms and e["second"][0] == second_ms]
    assert len(got) == 1
    return got[0]


def level(coin, t):
    return sum((v for k, v in deltas(coin).items() if SINCE <= k <= t), D(0)).quantize(D(1))


def test_rsi_as_a_series_is_rsi_last_value_by_value():
    for coin in SYMBOL:
        cs = candles(coin)
        series = dv.rsi_series([k["c"] for k in cs])
        assert len(series) == len(cs) and series[:14] == [None] * 14
        for end in (15, 100, 400, len(cs)):
            assert series[end - 1] == indicators.rsi_last(cs[:end], 14)


def test_the_pivots_are_pivot4h_s():
    for coin in SYMBOL:
        cs = candles(coin)
        assert dv.pivots(cs, 2) == pivot4h._pivots(cs, len(cs) - 1)


def test_tao_bearish_fires_under_every_combination():
    for how in dv.COMBINATIONS:
        e = event("TAO", how, at(6, 12), at(7, 0))
        assert e["state"] == dv.PASS, how
    assert (e["side"], e["first"][1], e["second"][1], e["confirmed_ms"]) == ("bearish", D("309.44"), D("309.99"), NOON)
    assert tuple(x.quantize(D("0.1")) for x in e["rsi"][:2]) == (D("50.3"), D("41.0"))
    assert e["cvd"][0].quantize(D(1)) == -10619
    assert (level("TAO", at(6, 12)), level("TAO", at(7, 0))) == (-1442425, -1453044)


def test_avax_bullish_fires_under_rsi_not_under_rsi_and_cvd():
    states = {how: event("AVAX", how, at(30, 12), at(1, 0))["state"] for how in dv.COMBINATIONS}
    assert states == {"rsi": dv.PASS, "cvd": dv.FAIL, "both": dv.FAIL, "either": dv.PASS}
    e = event("AVAX", "both", at(30, 12), at(1, 0))
    assert (e["side"], e["first"][1], e["second"][1]) == ("bullish", D("10.804"), D("10.779"))
    assert tuple(x.quantize(D("0.1")) for x in e["rsi"][:2]) == (D("50.5"), D("53.6"))
    assert e["cvd"][0].quantize(D(1)) == -145047
    assert (level("AVAX", at(30, 12)), level("AVAX", at(1, 0))) == (-22390878, -22535925)


def test_sui_bearish_twice_is_one_alert_extended_never_two():
    cs = candles("SUI")
    events = dv.divergences(cs, deltas=deltas("SUI"), combine="rsi")
    one, two = event("SUI", "rsi", at(25, 20), at(27, 8)), event("SUI", "rsi", at(27, 8), at(27, 20))
    assert [x.quantize(D("0.1")) for x in one["rsi"][:2] + two["rsi"][1:2]] == [D("75.3"), D("71.9"), D("71.2")]
    assert (one["second"][1], two["second"][1]) == (D("1.2888"), D("1.294"))
    sept = [a for a in dv.alerts(cs, events) if at(27, 0) <= a["fired_ms"] <= at(28, 20)]
    assert sept == [{"side": "bearish", "identity": (at(27, 8), D("1.2888")), "fired_ms": at(27, 20),
                     "extended": [at(28, 8)], "ended_ms": at(30, 8), "end": "12 candles", "level": D("1.294")}]


def test_an_alert_ends_at_a_close_beyond_its_second_pivot():
    cs = candles("AVAX")
    golden = [a for a in dv.alerts(cs, dv.divergences(cs, deltas=deltas("AVAX"), combine="rsi"))
              if a["identity"][0] == at(1, 0)]
    assert golden == [{"side": "bullish", "identity": (at(1, 0), D("10.779")), "fired_ms": at(1, 12), "extended": [],
                       "ended_ms": at(2, 20), "end": "a close beyond the second pivot", "level": D("10.779")}]
    closes = [k["c"] for k in cs if at(1, 12) <= k["t"] < at(2, 16)]
    assert min(closes) >= D("10.779") and next(k["c"] for k in cs if k["t"] == at(2, 16)) < D("10.779")


def test_an_unconfirmed_pivot_never_fires():
    cs = [k for k in candles("TAO") if k["t"] <= at(7, 4)]           # one candle after the 00:00 high
    assert not [e for e in dv.divergences(cs, deltas=deltas("TAO")) if e["second"][0] == at(7, 0)]
    cs = [k for k in candles("TAO") if k["t"] <= at(7, 8)]           # two: confirmed at its close
    assert [e["confirmed_ms"] for e in dv.divergences(cs, deltas=deltas("TAO")) if e["second"][0] == at(7, 0)] == [NOON, NOON]


def test_no_source_or_a_missing_kline_is_undecidable_never_a_pass():
    cs = candles("TAO")
    e = [x for x in dv.divergences(cs, deltas=None, combine="both") if x["second"][0] == at(7, 0) and x["side"] == "bearish"][0]
    assert e["cvd"] == (None, dv.UNDECIDABLE, "no Binance USDⓈ-M equivalent") and e["state"] == dv.UNDECIDABLE
    holed = {k: v for k, v in deltas("TAO").items() if k != at(6, 20)}
    for how, state in (("cvd", dv.UNDECIDABLE), ("both", dv.UNDECIDABLE), ("either", dv.PASS)):
        e = [x for x in dv.divergences(cs, deltas=holed, combine=how) if x["second"][0] == at(7, 0) and x["side"] == "bearish"][0]
        assert e["cvd"] == (None, dv.UNDECIDABLE, at(6, 20)) and e["state"] == state, how


def test_pivots_farther_apart_than_k_are_not_compared():
    cs = candles("TAO")
    assert [e for e in dv.divergences(cs, deltas=None, k=2) if e["second"][0] == at(7, 0) and e["side"] == "bearish"] == []


def test_tao_s_golden_divergence_extends_the_alert_fired_the_day_before():
    """Named at the checkpoint: under §7's identity rule, TAO's 7 Oct 12:00 divergence
    extends the bearish alert raised on 6 Oct 08:00 (05 Oct 08:00 → 20:00, RSI 54.1 → 53.3),
    live until then, rather than raising a second one."""
    cs = candles("TAO")
    for how in dv.COMBINATIONS[:3]:
        live = [a for a in dv.alerts(cs, dv.divergences(cs, deltas=deltas("TAO"), combine=how))
                if a["side"] == "bearish" and a["ended_ms"] is None]
        assert [(a["identity"][0], a["fired_ms"], a["extended"]) for a in live] == [(at(5, 20), at(6, 8), [NOON])], how


def test_the_rsi_series_survives_fourteen_moves_one_way():
    """Found building the Weekly (2026-10-08): fourteen rises first left the average loss an
    int divided into a float, and the next fall mixed float and Decimal — a crash."""
    from openinterests.research.strategies import divergence as dv
    closes = [D(100 + i) for i in range(16)] + [D(110)]
    out = dv.rsi_series(closes)
    assert out[14] == D(100) and out[-1] is not None and isinstance(out[-1], D)
