"""FREE VALUES WHERE THE ENGINE COMPUTES THEM (Strategy Builder v3 mandate §1, §4.2): the EMA
at any period from 2 to 300, equal to TradingView's `ta.ema` (PineTS) at 7 and 34 on every
timeframe; its data limit said, « history too short » with both counts; the breakout over
N candles; open interest by magnitude; a saved criterion without the new parameter read at
its default, its fingerprint unchanged."""
from __future__ import annotations

import json
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.research.strategies import catalogue, document as doc, evaluate as ev, momentum, words
from tests.test_strategies_timeframes import TFS, close, reading

PINE = json.loads((Path(__file__).parent / "fixtures" / "strategies" / "ema_free.json").read_text())["pine"]


def judge(element, comparison="closes_above", values=(), **params):
    return {"element": element, "comparison": comparison, "values": list(values), "params": params}


@pytest.mark.parametrize("coin", ["BTC", "AVAX", "TAO"])
@pytest.mark.parametrize("tf", TFS)
def test_the_ema_at_a_free_period_equals_tradingview_s(coin, tf):
    r = reading(coin)
    for n in (7, 34):
        got = ev.judge(judge("m.close_vs_ema", n=str(n), window=tf), r)
        if PINE[f"{coin}|{tf}"]["candles"] < n:
            assert got.state == ev.UNDECIDABLE
            continue
        assert got.state in (ev.PASS, ev.FAIL), (coin, tf, n, got)
        assert close(D(got.value.split(" vs ")[1]), PINE[f"{coin}|{tf}"][f"ema{n}"], D("1e-5")), (coin, tf, n)


def test_the_ema_period_is_free_from_2_to_300_and_its_limit_said():
    ok = judge("m.close_vs_ema", n="34", window="1D")
    v4 = momentum.version(4)
    with_ = lambda c: dict(v4, selection=dict(v4["selection"], criteria=v4["selection"]["criteria"] + [c]))  # noqa: E731
    at = len(v4["selection"]["criteria"])
    assert doc.validate(with_(ok)) == []
    for bad in ("1", "301", "3.5", "x"):
        errs = doc.validate(with_(dict(ok, params={"n": bad, "window": "1D"})))
        assert errs == [f"$.selection.criteria[{at}].params.n: {bad!r} is a whole number from 2 to 300"], bad
    m = next(x for f in catalogue.payload()["families"] for x in f["metrics"] if x["id"] == "m.close_vs_ema")
    #: THE BUILDER OFFERS EMA 20 · 50 · 200, NAMED (Builder cadrage 42, § 3): no number to type; a saved period
    #: between 2 and 300 still validates (above). THE EMA ON EVERY CLOSED CANDLE READ (R4): the note says it
    assert m["free"] == {} and m["params"]["n"] == ["20", "50", "200"]
    assert "every closed candle read" in m["limit"]
    #: more than the history holds: « history too short », both counts
    got = ev.judge(judge("m.close_vs_ema", n="300", window="1W"), reading("BTC"))
    assert got.state == ev.UNDECIDABLE and got.reason.startswith("history too short: EMA 300 needs 300 closed candles, ")
    assert got.reason.endswith(" available")


def test_the_breakout_over_n_candles_and_a_saved_one_reads_20():
    r = reading("AVAX")
    cs = r.daily
    for n in (10, 20, 55):
        got = ev.judge(judge("m.breakout_high", n=str(n), window="1D"), r)
        high = max(k["h"] for k in cs[-1 - n:-1])                     # by hand: the N candles before the last
        assert got.value == str(high) and got.state == (ev.PASS if cs[-1]["c"] > high else ev.FAIL), n
    saved = ev.judge(judge("m.breakout_high", window="1D"), r)       # no n: a version saved before v3
    assert saved.value == ev.judge(judge("m.breakout_high", n="20", window="1D"), r).value
    assert words.rule(judge("m.breakout_high", window="1D")) == "close above the high of the 20 candles before"
    assert words.rule(judge("m.breakout_high", n="55", window="1D")) == "close above the high of the 55 candles before"


def test_saved_versions_keep_their_fingerprints():
    from tests.test_strategies_momentum import FINGERPRINTS
    for v in (1, 2, 3, 4):
        d = momentum.version(v)
        assert doc.validate({k: x for k, x in d.items() if k != "sha256"}) == [] and \
            doc.fingerprint(d).startswith(FINGERPRINTS[v]), v


@pytest.mark.parametrize("cmp,values,state,rule", [
    ("at_least", ["0.05"], ev.PASS, "at least +5 % against 1h before"),
    ("at_least", ["0.10"], ev.FAIL, "at least +10 % against 1h before"),
    ("at_most", ["-0.05"], ev.FAIL, "at most -5 % against 1h before"),
    ("between", ["0.05", "0.10"], ev.PASS, "+5 % to +10 % against 1h before"),
])
def test_open_interest_by_magnitude(cmp, values, state, rule):
    """1 080 against 1 000 an hour before: +8 %."""
    r = reading("AVAX", ctx={"oi_now": "1080"}, oi_past={"1h": ("1000", 123)})
    got = ev.judge(judge("m.oi_change", cmp, values, window="1h"), r)
    assert got.state == state and got.value == "1080 vs 1000"
    if state == ev.FAIL:
        assert got.reason == "open interest change out of band over 1h"
    assert words.rule(judge("m.oi_change", cmp, values, window="1h")) == rule
