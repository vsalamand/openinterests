"""THE 1H AND 1D CLOSES (Strategy Builder v2 mandate §3): a key-level condition on the 1H
or the 1D close — the last closed by the read, or by the 4h close — against the matrix
of the candles closed by then; a divergence on 1h candles, closed by the read, its CVD on
Binance USDⓈ-M 1h klines. The 4H close stays the engine's."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research.strategies import evaluate as ev
from openinterests.research.strategies import levels as lv
from openinterests.research.strategies import momentum, preview
from tests.test_strategies_divergence import NOON, at, candles as golden, deltas as golden_deltas
from tests.test_strategies_timeframes import F, _k, reading

READ, SIGNAL, H, H4, DAY = F["read_ms"], F["signal_ms"], 3_600_000, ev.H4, ev.DAY


def level(candle, cmp, lvl="prev_high", period="Weekly", coin="AVAX", values=()):
    return ev.judge({"element": "level.condition", "comparison": cmp, "values": list(values),
                     "params": {"candle": candle, "level": lvl, "period": period}}, reading(coin))


def test_a_level_against_the_last_1h_and_1d_close():
    raw = F["raw"]["AVAX"]
    daily, four = [_k(r) for r in raw["1d"]], [_k(r) for r in raw["4h"]]
    for candle, step, rows, end, said in (("1H", H, raw["1h"], READ, "1h"), ("1D", DAY, raw["1d"], SIGNAL + H4, "Daily")):
        closes = [_k(r) for r in rows if r[0] + step <= end]
        close_ms = closes[-1]["t"] + step
        lvl = lv.matrix(daily, [k for k in four if k["t"] + H4 <= close_ms], at_ms=close_ms)["Weekly"]["prev_high"]
        up, down = level(candle, "closes_above"), level(candle, "closes_below")
        assert up.value == down.value == f"{closes[-1]['c']} vs {lvl['value']}" and up.at_ms == close_ms
        above = closes[-1]["c"] > lvl["value"]
        assert (up.state, down.state) == ((ev.PASS, ev.FAIL) if above else (ev.FAIL, ev.PASS))
        failed = down if above else up
        assert failed.reason == f"{said} close not {'below' if above else 'above'} Weekly · Previous High"
        #: the current week's high, from the 4h candles closed by that close — none after it
        cur = lv.matrix(daily, [k for k in four if k["t"] + H4 <= close_ms], at_ms=close_ms)["Weekly"]["cur_high"]
        assert level(candle, "closes_above", "cur_high").value == f"{closes[-1]['c']} vs {cur['value']}"


def test_a_crossing_takes_the_matrix_at_the_close_before_and_at_the_close(monkeypatch):
    seen, real = [], lv.matrix

    def spy(daily, four, *, at_ms):
        seen.append((at_ms, max((k["t"] for k in four), default=None)))
        return real(daily, four, at_ms=at_ms)
    monkeypatch.setattr(lv, "matrix", spy)
    closes = [r for r in F["raw"]["AVAX"]["1h"] if r[0] + H <= READ]
    t = closes[-1][0] + H
    level("1H", "crossed_down", "cur_high", "Daily")
    assert [a for a, _ in seen] == [t, t - H]                            # the matrix keeps what is closed by each


def test_a_1h_crossing_reads_the_level_as_it_stood_at_the_close_before():
    raw = F["raw"]["AVAX"]
    daily, four = [_k(r) for r in raw["1d"]], [_k(r) for r in raw["4h"]]
    closes = [_k(r) for r in raw["1h"] if r[0] + H <= READ]
    t = closes[-1]["t"] + H
    m = lambda at_ms: lv.matrix(daily, [k for k in four if k["t"] + H4 <= at_ms], at_ms=at_ms)["Daily"]["cur_high"]  # noqa: E731
    before, now = m(t - H), m(t)
    up = closes[-2]["c"] <= before["value"] and closes[-1]["c"] > now["value"]
    v = level("1H", "crossed_up", "cur_high", "Daily")
    assert v.state == (ev.PASS if up else ev.FAIL) and v.at_ms == t


def test_the_4h_close_is_the_engine_s():
    for cmp in ("closes_above", "crossed_down"):
        mine = level("4H", cmp, "prev_low", "Monthly")
        theirs = ev.judge({"element": "level.key", "comparison": cmp, "values": [],
                           "params": {"timeframe": "Monthly", "element": "prev_low"}}, reading("AVAX"))
        assert mine == ev.Verdict("level.condition", theirs.state, theirs.value, theirs.at_ms, theirs.reason)


def test_tao_s_divergence_on_1h_candles_is_the_4h_one_relabelled():
    """The divergence does not depend on the timeframe: TAO's golden 4h candles and deltas,
    relabelled one hour apart, give the same verdict on 1h."""
    four, d4 = golden("TAO"), golden_deltas("TAO")
    t0 = four[0]["t"]
    relabel = lambda t: t0 + (t - t0) // 4                                # noqa: E731
    hourly = [dict(k, t=relabel(k["t"])) for k in four]
    at_ms = relabel(NOON)
    r = ev.Reading(coin="TAO", signal_candle_ms=at_ms // H4 * H4 - H4, at_ms=at_ms, candles={"1h": hourly},
                   deltas={"1h": {relabel(t): v for t, v in d4.items()}})
    c = {"element": "divergence", "comparison": "bearish", "values": [], "params": {"timeframe": "1h", "indicator": "both", "pivot": "2"}}
    v = ev.judge(c, r)
    assert (v.state, v.value, v.at_ms) == (ev.PASS, "309.44 → 309.99 · RSI 50.3 → 41.0 · Binance USDⓈ-M TAOUSDT −10619", at_ms)
    assert ev.judge(c, ev.Reading(coin="TAO", signal_candle_ms=r.signal_candle_ms, at_ms=at_ms)).reason == "1h candles not read"


def test_the_preview_reads_1h_candles_and_klines_for_them():
    d = momentum.version(4)
    crit = [{"element": "level.condition", "comparison": "closes_above", "values": [],
             "params": {"candle": "1H", "level": "prev_high", "period": "Daily"}},
            {"element": "divergence", "comparison": "bullish", "values": [],
             "params": {"timeframe": "1h", "indicator": "cvd", "pivot": "2"}}]
    doc = {**d, "selection": dict(d["selection"], criteria=crit)}
    assert preview.candle_intervals(doc) == {"1h"} and preview.cvd_intervals(doc) == {"1h"}
    alone = {**d, "selection": dict(d["selection"], criteria=crit[:1])}
    assert preview.candle_intervals(alone) == {"1h"} and preview.cvd_intervals(alone) == set()
    asked = []

    def klines(coin, iv, start, end):
        asked.append((iv, (end - start) // DAY, end))
        return {}

    def contexts(pacer=None, sizes=False):
        return {"t_ms": READ, "ctx": {"AVAX": ("1", "1", "1", "0", "9")}, "sizes": {}}
    preview.readings(["AVAX"], root=None, now_ms=READ, read=lambda *a, **k: [], contexts=contexts, cvd={"1h"}, klines=klines)
    assert asked == [("1h", 13, READ)]
