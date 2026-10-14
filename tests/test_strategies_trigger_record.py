"""THE TRIGGER, RECORDED ON EACH RECOMMENDATION (swing product mandate, lot 1; the validated trade page of
2026-10-13, reviews 17-designer-review v3): the engine writes what the chart draws — the signal candle's
timeframe and close, the swept level and where it comes from, the divergence's two dated pivots with their
RSI, the structure's dated A·B·C — beside the verdicts, which do not change. A record written before has no
`trigger`: the page draws nothing more for it."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research.strategies import engine, trigger
from openinterests.research.strategies import evaluate as ev
from tests.test_strategies_divergence import NOON, candles, deltas
from tests.test_strategies_swing_failure import B, H4, composed, passes, root, scene, sweep  # noqa: F401

DIVERGENCE = {"element": "divergence", "comparison": "bearish", "values": [],
              "params": {"timeframe": "4h", "indicator": "rsi", "pivot": "2"}}


def test_a_sweep_records_its_level_where_it_comes_from_and_the_rejection_candle(root):
    cs, d = scene(), composed([sweep()])
    passes(root, d, cs, [B + 20])
    r = engine.recommendations(root)[0]
    assert r["trigger"] == {"timeframe": "4h", "signal_close_ms": cs[B + 20]["t"] + H4,
                            "level": {"price": "110", "from_ms": cs[B + 10]["t"], "candle_ms": cs[B + 20]["t"],
                                      "timeframe": "4h"}}


def test_a_pivot_level_is_dated_from_its_pivot_candle():
    cs = scene()
    a = ev.sweep_anchor(composed([sweep()]), _at(cs, B + 20))
    assert a["level_at"] == cs[B + 10]["t"]                              # the pivot's own candle


def _at(cs, i):
    return ev.Reading(coin="X", signal_candle_ms=cs[i]["t"], at_ms=cs[i]["t"] + H4, daily=[], four_hours=cs[:i + 1],
                      ctx={"day_notional": "1000000000", "mark": str(cs[i]["c"]), "funding": "0", "oi_now": "1"})


def test_a_divergence_records_its_two_pivots_dated_with_their_rsi():
    r = ev.Reading(coin="TAO", signal_candle_ms=NOON - H4, at_ms=NOON, four_hours=candles("TAO"),
                   deltas={"4h": deltas("TAO")})
    d = composed([DIVERGENCE])
    got = trigger.drawing(d, r, {"entry_tf": "4h", "signal_close_ms": NOON})
    first, second = got["pivots"]
    assert (D(first["price"]), D(second["price"]), first["rsi"], second["rsi"]) == (
        D("309.44"), D("309.99"), "50.3", "41.0")
    assert first["t_ms"] < second["t_ms"] < NOON and got["pivots_timeframe"] == "4h"
    #: the verdict the record carries is the evaluator's, unchanged
    assert ev.judge(DIVERGENCE, r).value == "309.44 → 309.99 · RSI 50.3 → 41.0"


def test_no_live_divergence_records_no_pivot():
    r = ev.Reading(coin="TAO", signal_candle_ms=NOON - H4, at_ms=NOON, four_hours=candles("TAO"),
                   deltas={"4h": deltas("TAO")})
    d = composed([dict(DIVERGENCE, comparison="bullish")])
    assert "pivots" not in trigger.drawing(d, r, {"entry_tf": "4h", "signal_close_ms": NOON})


def test_a_structure_records_a_b_c_on_their_candles():
    plan = {"entry_tf": "4h", "signal_close_ms": 30 * H4,
            "structure": {"origin": D("1.9641"), "origin_at": 10 * H4, "entry": D("2.49"), "entry_at": 20 * H4,
                          "low": D("1.9728"), "low_at": 27 * H4}}
    got = trigger.drawing(composed([]), None, plan)
    assert got["abc"] == [{"name": "A", "price": "1.9641", "t_ms": 10 * H4},
                          {"name": "B", "price": "2.49", "t_ms": 20 * H4},
                          {"name": "C", "price": "1.9728", "t_ms": 27 * H4}]
