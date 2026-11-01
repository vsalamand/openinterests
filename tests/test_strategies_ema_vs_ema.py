"""LOT 10 OF THE USABILITY MANDATE (§5): « EMA against EMA » — a fast EMA above or below a
slow one (e.g. EMA 21 above EMA 50), both periods free 2–300, on any timeframe, from closed
candles; each EMA the engine's (`indicators.ema_last`, equal to TradingView's `ta.ema`)."""
from __future__ import annotations

from openinterests.research.momentum_breakout import indicators
from openinterests.research.strategies import catalogue, registry, words
from openinterests.research.strategies import document as doc
from openinterests.research.strategies import evaluate as ev
from tests.test_strategies_evaluate import crit, reading
from tests.test_strategies_timeframes import reading as recorded

TFS = ("15m", "1h", "4h", "12h", "1D", "1W")


def test_it_is_offered_and_computed_with_two_free_periods():
    m = {m["id"]: (f["name"], m) for f in catalogue.payload()["families"] for m in f["metrics"]}["m.ema_vs_ema"]
    assert m[0] == "Trend" and m[1]["label"] == "EMA against EMA" and [w["window"] for w in m[1]["windows"]] == list(TFS)
    assert all(w["status"] == registry.COMPUTED for w in m[1]["windows"])
    assert m[1]["defaults"] == {"comparison": "fast_above", "values": [], "params": {"fast": "21", "slow": "50", "window": "1D"}}
    assert doc.FREE[("m.ema_vs_ema", "fast")] == doc.FREE[("m.ema_vs_ema", "slow")] == (2, 300)
    assert words.rule(crit("m.ema_vs_ema", "fast_below", fast="9", slow="200", window="4h")) == "EMA 9 below EMA 200"


def test_on_recorded_candles_by_hand_on_every_timeframe():
    r = recorded("AVAX")
    f = ev._Facts(r)
    for tf in TFS:
        cs, at = f.candles(tf)
        if len(cs) < 50:
            continue
        #: BY HAND ON EVERY CLOSED CANDLE READ (Builder cadrage 42, R4): the EMA's whole history, not the last 300
        whole, _ = f.candles(tf, full=True)
        a, b = indicators.ema_last(whole, 21), indicators.ema_last(whole, 50)
        for cmp, ok in (("fast_above", a > b), ("fast_below", a < b)):
            v = ev.judge(crit("m.ema_vs_ema", cmp, fast="21", slow="50", window=tf), r)
            assert (v.state, v.at_ms) == ((ev.PASS if ok else ev.FAIL), at), (tf, cmp)
            assert v.value == f"EMA 21 {a:.6g} vs EMA 50 {b:.6g}"
            assert v.state == ev.PASS or v.reason == f"EMA 21 {'below' if cmp == 'fast_above' else 'above'} EMA 50"


def test_a_period_beyond_the_history_cannot_be_judged():
    v = ev.judge(crit("m.ema_vs_ema", "fast_above", fast="21", slow="300", window="1D"), reading())
    assert v.state == ev.UNDECIDABLE and v.reason.startswith("history too short: EMA 300 needs 300 closed candles")


def test_the_document_takes_it_with_no_value_and_the_builder_s_default_saves():
    """Found by the presets test (2026-10-09): « above »/« below » take one value — EMA against EMA
    has its own comparisons, with none, so its default and every preset validate and save."""
    from openinterests.research.strategies import editor as ed, store
    import tempfile
    from pathlib import Path
    for cmp in ("fast_above", "fast_below"):
        errors = []
        doc._criterion(crit("m.ema_vs_ema", cmp, fast="21", slow="50", window="4h"), "$", errors)
        assert errors == [], (cmp, errors)
    root = Path(tempfile.mkdtemp())
    store.seed(root)
    e, (cmp, values, params) = ed.Editor(root), words.DEFAULTS["m.ema_vs_ema"]
    e.edit("momentum-breakout-swing", {"op": "add", "criterion": {"element": "m.ema_vs_ema", "comparison": cmp,
                                                                  "values": values, "params": params}})
    assert store.draft(root, "momentum-breakout-swing")["selection"]["criteria"][-1]["comparison"] == "fast_above"
