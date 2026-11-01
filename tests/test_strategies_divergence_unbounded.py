"""NO 60-CANDLE BOUND BETWEEN A DIVERGENCE'S PIVOTS IN A NEW VERSION (Builder cadrage 42, § 3; R3 ratified by Vincent
2026-11-01): the 60 is TradingView's indicator preset, not a convention. A divergence added now carries the hidden
setting `bound: none` — two consecutive pivots of a type are paired however far apart; a criterion saved before has
no `bound` and keeps its 60 (a saved version is never rewritten, its fingerprint never moves). The pivot stays
Williams' 2 candles each side, hidden."""
from __future__ import annotations

from openinterests.research.strategies import catalogue
from openinterests.research.strategies import divergence as dv
from openinterests.research.strategies import document as doc
from openinterests.research.strategies import evaluate as ev
from openinterests.research.strategies import momentum

DAY0 = 1_792_195_200_000                                   # 2026-10-17 00:00 UTC


def _reading() -> ev.Reading:
    from decimal import Decimal as D
    daily = [{"t": DAY0 - (300 - i) * ev.DAY, "o": D(100), "h": D(101), "l": D(99), "c": D(100 + i % 7), "v": D(1)}
             for i in range(300)]
    t = DAY0 + 11 * 3_600_000
    return ev.Reading(coin="AVAX", signal_candle_ms=t // ev.H4 * ev.H4 - ev.H4, at_ms=t, closed_at_ms=t, daily=daily,
                      four_hours=[])


def _crit(**params) -> dict:
    return {"element": "divergence", "params": dict({"timeframe": "Daily", "indicator": "rsi", "pivot": "2"}, **params),
            "comparison": "bullish", "values": []}


def _with(c: dict) -> dict:
    v = momentum.version(4)
    return dict(v, selection=dict(v["selection"], criteria=v["selection"]["criteria"] + [c]))


def test_a_divergence_added_now_is_unbounded_its_pivot_williams_2():
    m = next(x for f in catalogue.payload()["families"] for x in f["metrics"] if x["id"] == "divergence")
    assert m["defaults"]["params"]["bound"] == "none" and m["defaults"]["params"]["pivot"] == "2"


def test_a_saved_divergence_without_bound_still_validates_and_a_new_one_too():
    assert doc.validate(_with(_crit())) == []
    assert doc.validate(_with(_crit(bound="none"))) == []
    errs = doc.validate(_with(_crit(bound="30")))
    assert errs and errs[0].endswith(".params.bound: '30' not in ['60', 'none']")


def test_the_engine_pairs_pivots_at_most_60_apart_for_a_saved_one_however_far_for_a_new_one(monkeypatch):
    seen = []
    real = dv.divergences

    def spy(cs, **kw):
        seen.append(kw.get("k", 60))
        return real(cs, **kw)

    monkeypatch.setattr(dv, "divergences", spy)
    ev.divergence_events(_reading(), _crit())
    ev.divergence_events(_reading(), _crit(bound="none"))
    assert seen[0] == 60 and seen[1] is None


def test_unbounded_pairs_pivots_further_than_60_candles():
    """Two lows 80 Daily candles apart, the second lower, RSI higher: found unbounded, never with the bound."""
    from decimal import Decimal as D
    cs, t = [], 0
    path = [100 - i * 0.1 for i in range(40)] + [90] + [100 + i * 0.05 for i in range(79)] + [89] + \
           [92 + i * 0.01 for i in range(10)]
    for i, c in enumerate(path):
        cs.append({"t": i * 86_400_000, "o": D(str(c)), "h": D(str(c + 0.5)), "l": D(str(c)), "c": D(str(c)), "v": D(1)})
    lows = [(e["first"][1], e["second"][1]) for e in dv.divergences(cs, k=None) if e["side"] == "bullish"]
    assert (D("90"), D("89")) in lows
    assert (D("90"), D("89")) not in [(e["first"][1], e["second"][1]) for e in dv.divergences(cs) if e["side"] == "bullish"]
