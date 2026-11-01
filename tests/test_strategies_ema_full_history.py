"""THE EMA ON THE WHOLE HISTORY READ (Builder cadrage 42, § 3 « l'EMA 200 », R4 ratified by Vincent 2026-11-01): an EMA
is the standard one — α = 2 / (n + 1), seeded by the SMA of the first n closes of EVERYTHING read, as StockCharts and
the platforms compute it —, never the one restarted on the last 300 candles (`indicators.WINDOW`), whose seed still
weighs ≈ 37 % in an EMA 200. The other indicators keep their 300 candles. A unit on which an EMA is read is read deep
enough (`indicators.EMA_HISTORY`); a unit without one is read as before."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research.momentum_breakout import indicators
from openinterests.research.paper.strategy_ema import ema
from openinterests.research.strategies import evaluate as ev
from openinterests.research.strategies import preview

H, H4, DAY = 3_600_000, ev.H4, ev.DAY
DAY0 = 1_792_195_200_000                                   # 2026-10-17 00:00 UTC


def _series(step: int, end_ms: int, n: int) -> list:
    """`n` closed candles ending at `end_ms`: a long fall, then a rise — so the EMA restarted on the last 300 candles
    and the EMA of the whole history stand far apart, the last close between them."""
    first = end_ms - n * step
    out = []
    for i in range(n):
        c = D(200) - D(i) / 4 if i < n - 300 else D(200) - D(n - 300) / 4 + D(i - (n - 300)) / 10
        out.append({"t": first + i * step, "o": c, "h": c + 1, "l": c - 1, "c": c, "v": D(10)})
    return out


def _reading(**over) -> ev.Reading:
    t = DAY0 + 11 * H
    kw = dict(coin="AVAX", signal_candle_ms=t // H4 * H4 - H4, at_ms=t + 120_000, closed_at_ms=t,
              daily=_series(DAY, DAY0, 800), four_hours=_series(H4, t // H4 * H4, 1000),
              candles={"1h": _series(H, t, 1000)},
              ctx={"day_notional": "1e9", "funding": "0", "oi_now": "1", "mark": "100"})
    kw.update(over)
    return ev.Reading(**kw)


def _doc(*criteria) -> dict:
    return {"selection": {"universe": {"markets": "all", "notional_24h_floor": "0"}, "criteria": list(criteria)},
            "result": {"kind": "watch", "template": {}}, "risk": {}, "clock": "last_closed"}


def _verdicts(*criteria) -> list:
    return ev.evaluate(_doc(*criteria), _reading())["verdicts"]


def _full(cs: list, n: int) -> D:
    return ema([k["c"] for k in cs], n)[-1]


def test_the_daily_ema_200_is_the_whole_history_s_not_the_last_300():
    r = _reading()
    whole, window = _full(r.daily, 200), _full(r.daily[-indicators.WINDOW:], 200)
    assert abs(whole - window) > 1                          # the scene sets them apart
    v, = _verdicts({"element": "m.close_vs_ema", "params": {"n": "200", "window": "1D"}, "comparison": "closes_above",
                    "values": []})
    assert v.value.endswith(f"vs {whole:.6g}")


def test_an_intraday_ema_reads_its_unit_s_whole_history():
    r = _reading()
    whole = _full(r.candles["1h"], 200)
    v, = _verdicts({"element": "m.close_vs_ema", "params": {"n": "200", "window": "1h"}, "comparison": "closes_above",
                    "values": []})
    assert v.value.endswith(f"vs {whole:.6g}")


def test_ema_against_ema_reads_the_whole_history_too():
    r = _reading()
    fast, slow = _full(r.candles["1h"], 50), _full(r.candles["1h"], 200)
    v, = _verdicts({"element": "m.ema_vs_ema", "params": {"fast": "50", "slow": "200", "window": "1h"},
                    "comparison": "fast_above", "values": []})
    assert v.value == f"EMA 50 {fast:.6g} vs EMA 200 {slow:.6g}"


def test_the_other_indicators_keep_their_300_candles():
    f = ev._Facts(_reading(), True)
    cs, _ = f.daily()
    assert len(cs) == indicators.WINDOW
    full, _ = f.daily(full=True)
    assert len(full) == 800


def test_a_unit_with_an_ema_is_read_deep_enough_a_unit_without_one_as_before():
    spans = {}

    def read(coin, interval, start, end, pacer=None):
        spans[interval] = (end - start) // {"1h": H, "4h": H4, "1d": DAY, "15m": 900_000}[interval]
        return []

    def contexts(pacer=None, sizes=False):
        return {"t_ms": DAY0 + 11 * H, "ctx": {"AVAX": ("1", "100", "100", "0", "1e9")}, "sizes": {"AVAX": 2}}

    with_ema = _doc({"element": "m.close_vs_ema", "params": {"n": "200", "window": "1h"}, "comparison": "closes_above",
                     "values": []},
                    {"element": "m.close_vs_ema", "params": {"n": "200", "window": "4h"}, "comparison": "closes_above",
                     "values": []})
    assert preview.ema_units(with_ema) == {"1h", "4h"}
    preview.readings(["AVAX"], root=None, now_ms=DAY0 + 11 * H, read=read, contexts=contexts, oi_at=lambda c, t: (None, None),
                     intraday={"1h"}, deep=preview.ema_units(with_ema))
    assert spans["1h"] >= indicators.EMA_HISTORY and spans["4h"] >= indicators.EMA_HISTORY
    spans.clear()
    preview.readings(["AVAX"], root=None, now_ms=DAY0 + 11 * H, read=read, contexts=contexts, oi_at=lambda c, t: (None, None),
                     intraday={"1h"})
    assert spans["1h"] == indicators.WINDOW + 2 and spans["4h"] == 40 * 6     # as before
