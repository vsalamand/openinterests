"""LOT 6C OF THE SWING PRODUCT MANDATE (D6, Vincent 2026-10-15): « Range width » — the BASE's high–low band: the N
closed candles BEFORE the signal candle (the last closed one), Daily or 4h, over the base's last close, in %, compared
« below » or « above » a value; the signal candle never widens it (Vincent, 2026-10-15: a base 98–102 is 4 %, a
breakout candle to 110 must not make it fail). A
condition: context, or an abstention (« Range 20D ≥ 25 % », stored « below 25 % »). Judged on closed candles only, by
hand on recorded and on built candles; the same verdict whatever candles come after."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research.strategies import catalogue, registry, roles, trade_top, words
from openinterests.research.strategies import document as doc
from openinterests.research.strategies import evaluate as ev
from tests.test_strategies_evaluate import crit, daily, reading
from tests.test_strategies_timeframes import reading as recorded

E = "m.range_width"
STEP = {"4h": ev.H4, "1D": ev.DAY}


def width(cs, n):
    """The base: the N candles before the last closed one, over the base's last close."""
    base = cs[-1 - n:-1]
    return (max(k["h"] for k in base) - min(k["l"] for k in base)) / base[-1]["c"]


def test_it_is_offered_on_daily_and_4h_with_below_and_above_in_percent():
    m = {m["id"]: (f["name"], m) for f in catalogue.payload()["families"] for m in f["metrics"]}[E]
    assert m[0] == "Price change" and m[1]["label"] == "Range width" and m[1]["unit"] == "%"
    assert [w["window"] for w in m[1]["windows"]] == ["4h", "1D"]
    assert all(w["status"] == registry.COMPUTED for w in m[1]["windows"])
    assert [c for c, _n in m[1]["comparisons"]] == ["below", "above"]
    assert m[1]["defaults"] == {"comparison": "below", "values": ["0.12"], "params": {"n": "20", "window": "1D"}}
    assert doc.FREE[(E, "n")] == (2, 300)
    assert roles.allowed(crit(E, "below", "0.12", n="20", window="1D")) == (roles.CONTEXT, roles.ABSTAIN)


def test_its_words_in_the_builder_and_in_the_conditions():
    c = crit(E, "below", "0.12", n="20", window="1D")
    assert words.criterion(c) == ("Range width", "20D", "under 12 %")
    assert words.criterion(crit(E, "above", "0.06", n="12", window="4h")) == ("Range width", "12×4h", "over 6 %")
    assert f"{trade_top.named(c)} · {trade_top._rule(c)}" == "Range 20D · < 12 %"
    assert trade_top.named(crit(E, "above", "0.06", n="12", window="4h")) == "Range 12×4h"
    #: an abstention as its author set it: stored « below 25 % », it reads « ≥ 25 % »
    stored = dict(crit(E, "below", "0.25", n="20", window="1D"), role=roles.ABSTAIN)
    assert trade_top.abstains_when(stored) == "Range 20D ≥ 25 %"
    assert trade_top._value(c, "0.09371", short=True) == "9.4 %"


def test_on_recorded_candles_by_hand_daily_and_4h():
    r = recorded("AVAX")
    f = ev._Facts(r)
    for tf, n in (("1D", 20), ("4h", 12)):
        cs, at = f.candles(tf)
        value = width(cs, n)
        for cmp, bound in (("below", value + D("0.0001")), ("above", value - D("0.0001")), ("below", value)):
            v = ev.judge(crit(E, cmp, str(bound), n=str(n), window=tf), r)
            ok = value < bound if cmp == "below" else value > bound
            assert (v.state, D(v.value), v.at_ms) == ((ev.PASS if ok else ev.FAIL), value, at), (tf, cmp)
            assert v.state == ev.PASS or v.reason == f"{tf} range width out of band"


def test_the_same_verdict_with_later_candles_appended():
    """Determinism: the candles after the judged close — forming or later — never move the verdict."""
    r = recorded("TAO")
    for tf, n in (("1D", 20), ("4h", 12)):
        c = crit(E, "below", "0.15", n=str(n), window=tf)
        before = ev.judge(c, r)
        assert before.state in (ev.PASS, ev.FAIL), before
        key = "daily" if tf == "1D" else "four_hours"
        cs = getattr(r, key)
        last = max(cs, key=lambda k: k["t"])
        later = [dict(last, t=last["t"] + i * STEP[tf], h=last["h"] * 10, l=last["l"] / 10, c=last["c"] * 3)
                 for i in range(1, 6)]
        after = ev.judge(c, recorded("TAO", **{key: cs + later}))
        assert (after.state, after.value, after.at_ms, after.reason) == (
            before.state, before.value, before.at_ms, before.reason), tf
        assert ev.judge(c, recorded("TAO")) == before                         # read twice, the same


def test_a_built_range_and_a_short_history():
    cs = daily()
    v = ev.judge(crit(E, "below", "0.5", n="20", window="1D"), reading(daily=cs))
    closed = [k for k in cs if k["t"] + ev.DAY <= reading().signal_candle_ms]
    assert v.state == ev.PASS and D(v.value) == width(closed, 20)
    v = ev.judge(crit(E, "below", "0.5", n="299", window="1D"), reading())
    assert v.state == ev.UNDECIDABLE and v.reason.startswith("history too short")


def test_the_breakout_candle_never_widens_the_base():
    """A base 98–102 closing at 100 is 4 %; the signal candle breaking out to 110 is not in it — counted, the band
    would be (110 − 98) / 109 ≈ 11 % and « below 5 % » would fail."""
    cs = daily()
    closed = [i for i, k in enumerate(cs) if k["t"] + ev.DAY <= reading().signal_candle_ms]
    for i in closed[-21:-1]:
        cs[i] = dict(cs[i], o=D("100"), h=D("102"), l=D("98"), c=D("100"))
    cs[closed[-1]] = dict(cs[closed[-1]], o=D("100"), h=D("110"), l=D("100"), c=D("109"))
    v = ev.judge(crit(E, "below", "0.05", n="20", window="1D"), reading(daily=cs))
    assert (v.state, D(v.value)) == (ev.PASS, D("0.04"))
    assert ev.judge(crit(E, "above", "0.05", n="20", window="1D"), reading(daily=cs)).state == ev.FAIL


def test_a_version_with_it_as_an_abstention_validates_and_the_builder_s_default_saves():
    import tempfile
    from pathlib import Path

    from openinterests.research.strategies import editor as ed, store
    for cmp in ("below", "above"):
        errors = []
        doc._criterion(crit(E, cmp, "0.12", n="20", window="4h"), "$", errors)
        assert errors == [], (cmp, errors)
    errors = []
    doc._criterion(crit(E, "at_most", "0.12", n="20", window="4h"), "$", errors)
    doc._criterion(crit(E, "below", "0.12", n="20", window="1h"), "$", errors)
    assert len(errors) == 2
    root = Path(tempfile.mkdtemp())
    store.seed(root)
    e, (cmp, values, params) = ed.Editor(root), words.DEFAULTS[E]
    e.edit("momentum-breakout-swing", {"op": "add", "criterion": {"element": E, "comparison": cmp,
                                                                  "values": values, "params": params}})
    assert store.draft(root, "momentum-breakout-swing")["selection"]["criteria"][-1]["element"] == E
