"""THE THREE-STATE EVALUATOR (mandate §5.1, §8.2): pass, fail, undecidable — undecidable
never selects; every criterion judged, the first that did not pass named in the engine's
words; every value with the instant of its data; no forming candle read."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research.strategies import evaluate as ev
from openinterests.research.strategies import momentum

DAY, H4 = ev.DAY, ev.H4
SIGNAL = 1791374400000 - H4                      # the 08:00 UTC candle of 7 Oct, closed at 12:00


def daily(n=120, start=D("10"), step=D("0.05"), wobble=True):
    first = (SIGNAL // DAY) * DAY - n * DAY
    out = []
    for i in range(n):
        c = start + i * step + (D("0.3") if wobble and i % 3 == 0 else 0)
        out.append({"t": first + i * DAY, "o": c - D("0.1"), "h": c + D("0.2"), "l": c - D("0.3"), "c": c, "v": D(1)})
    return out


def reading(**over):
    r = ev.Reading(coin="AVAX", signal_candle_ms=SIGNAL, at_ms=SIGNAL + H4 + 9000, daily=daily(),
                   ctx={"day_notional": "20000000", "funding": "0.00001", "oi_now": "110", "mark": "15"},
                   oi_d3=(D("100"), SIGNAL - 3 * DAY), comparators={"BTC": (D("0"), D("-0.01"))})
    for k, v in over.items():
        setattr(r, k, v)
    return r


V3 = momentum.version(3)


def crit(element, comparison, *values, **params):
    return {"element": element, "params": params, "comparison": comparison, "values": list(values)}


def test_the_universe_floor_is_judged_first_in_the_engine_s_words():
    out = ev.evaluate(V3, reading(ctx={"day_notional": "4000000", "funding": "0", "oi_now": "1", "mark": "1"}))
    assert out["first"].reason == "24 h volume ≤ $5 M" and not out["selected"]
    assert len(out["verdicts"]) == len(V3["selection"]["criteria"])       # every criterion judged


def test_undecidable_never_selects_and_names_its_reason():
    out = ev.evaluate(V3, reading(daily="daily history incomplete"))
    assert out["first"].state == ev.UNDECIDABLE and out["first"].reason == "daily history incomplete"
    assert not out["selected"]
    v = ev.judge(crit("ctx.oi_vs_72h", "rising"), reading(oi_d3=None))
    assert (v.state, v.reason) == (ev.UNDECIDABLE, "Hyperliquid open-interest history missing")
    v = ev.judge(crit("ctx.funding", "below", "0.0001"), reading(ctx={"day_notional": "1", "oi_now": "1", "mark": "1"}))
    assert (v.state, v.reason) == (ev.UNDECIDABLE, "funding unknown")
    assert ev.judge(crit("retired.market_cap", "above", "1"), reading()).state == ev.UNDECIDABLE
    v = ev.judge(crit("ctx.oi_vs_72h", "rising"), reading(ctx={"day_notional": "1", "funding": "0", "oi_now": None}))
    assert (v.state, v.reason) == (ev.UNDECIDABLE, "open interest not read")


def test_the_first_criterion_not_passed_is_named_in_the_document_s_order():
    out = ev.evaluate(V3, reading())                                # no 4h candles were read
    states = {v.element: v.state for v in out["verdicts"]}
    assert states["4h.structure_abc"] == ev.UNDECIDABLE and out["first"].element != "universe"
    first_not_passed = next(v for v in out["verdicts"] if v.state != ev.PASS)
    assert out["first"] == first_not_passed


def test_each_value_carries_the_instant_of_its_data():
    v = ev.judge(crit("daily.adx", "above", "22", n="14"), reading())
    assert v.at_ms == (SIGNAL // DAY) * DAY                         # the Daily closed at 00:00
    v = ev.judge(crit("ctx.oi_vs_72h", "rising"), reading())
    assert v.state == ev.PASS and v.at_ms == SIGNAL - 3 * DAY       # the capture's own instant
    v = ev.judge(crit("ctx.funding", "below", "0.0001"), reading())
    assert v.state == ev.PASS and v.at_ms == SIGNAL + H4 + 9000


def test_a_forming_candle_is_never_read():
    """A Daily candle opened today is still forming at 12:00: it changes nothing."""
    cs = daily()
    forming = dict(cs[-1], t=(SIGNAL // DAY) * DAY, c=D("999"), h=D("999"))
    a = ev.judge(crit("daily.rsi", "between", "55", "75", n="14"), reading(daily=cs))
    b = ev.judge(crit("daily.rsi", "between", "55", "75", n="14"), reading(daily=cs + [forming]))
    assert a == b


def test_the_engine_s_wording_for_the_v3_thresholds():
    assert ev.judge(crit("daily.adx", "above", "99", n="14"), reading()).reason == "ADX ≤ 99"
    v = ev.judge(crit("daily.relative_strength_7d", "outperforms", vs="BTC or ETH"),
                 reading(comparators={"BTC": (D(0), D(9))}))
    assert (v.state, v.reason) == (ev.FAIL, "no 7-day outperformance")
    v = ev.judge(crit("daily.relative_strength_7d", "outperforms", vs="BTC or ETH"), reading(comparators={}))
    assert (v.state, v.reason) == (ev.UNDECIDABLE, "comparator candle not served")
    v = ev.judge(crit("ctx.funding", "below", "0.0001"),
                 reading(ctx={"day_notional": "1", "oi_now": "1", "mark": "1", "funding": "0.0002"}))
    assert v.reason == "funding extreme"
    v = ev.judge(crit("ctx.oi_vs_72h", "rising"), reading(oi_d3=(D("120"), 0)))
    assert (v.state, v.reason) == (ev.FAIL, "open interest not rising")


def test_the_4h_caps_in_the_engine_s_words():
    """A 4h close 40 % above the close six candles before: « 24 h change above 30 % »."""
    first = SIGNAL - 59 * H4
    cs = [{"t": first + i * H4, "o": D(10), "h": D("10.5"), "l": D("9.5"), "c": D(10), "v": D(1)} for i in range(60)]
    cs[-1] = dict(cs[-1], c=D(14), h=D(14))
    v = ev.judge(crit("4h.change_24h", "at_most", "0.30"), reading(four_hours=cs))
    assert (v.state, v.reason, v.at_ms) == (ev.FAIL, "24 h change above 30 %", SIGNAL + H4)
    v = ev.judge(crit("4h.change_7d", "at_most", "0.60"), reading(four_hours=cs))
    assert v.state == ev.PASS
