"""LOT 9 OF THE USABILITY MANDATE (§5): « Breakdown » — the close below the low of the N closed
candles before it, on any timeframe; the mirror of « Breakout ». Computed from closed candles
only, judged by hand on recorded and on built candles."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research.strategies import catalogue, registry, words
from openinterests.research.strategies import document as doc
from openinterests.research.strategies import evaluate as ev
from tests.test_strategies_evaluate import crit, daily, reading
from tests.test_strategies_timeframes import reading as recorded

TFS = ("15m", "1h", "4h", "12h", "1D", "1W")


def test_it_is_offered_and_computed_on_every_timeframe():
    m = {m["id"]: (f["name"], m) for f in catalogue.payload()["families"] for m in f["metrics"]}["m.breakdown_low"]
    assert m[0] == "Trend" and m[1]["label"] == "Breakdown" and [w["window"] for w in m[1]["windows"]] == list(TFS)
    assert all(w["status"] == registry.COMPUTED for w in m[1]["windows"])
    assert m[1]["defaults"] == {"comparison": "closes_below", "values": [], "params": {"n": "20", "window": "1D"}}
    assert doc.FREE[("m.breakdown_low", "n")] == (2, 299)
    assert words.rule(crit("m.breakdown_low", "closes_below", n="55", window="4h")) == "close below the low of the 55 candles before"


def test_on_recorded_candles_by_hand_on_every_timeframe():
    r = recorded("AVAX")
    f = ev._Facts(r)
    for tf in TFS:
        cs, at = f.candles(tf)
        low = min(k["l"] for k in cs[-21:-1])
        v = ev.judge(crit("m.breakdown_low", "closes_below", n="20", window=tf), r)
        assert (v.state, v.value, v.at_ms) == ((ev.PASS if cs[-1]["c"] < low else ev.FAIL), str(low), at), tf
        assert v.state == ev.PASS or v.reason == "no breakdown"


def test_a_built_breakdown_passes_and_a_short_history_cannot_be_judged():
    cs = daily()
    cs[-1] = dict(cs[-1], c=D("1"), l=D("0.9"), o=D("1.5"))
    v = ev.judge(crit("m.breakdown_low", "closes_below", n="20", window="1D"), reading(daily=cs))
    assert v.state == ev.PASS and D(v.value) == min(k["l"] for k in cs[-21:-1])
    v = ev.judge(crit("m.breakdown_low", "closes_below", n="299", window="1D"), reading())
    assert v.state == ev.UNDECIDABLE and v.reason.startswith("history too short")
