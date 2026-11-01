"""THE CANDLE INDICATORS ON EVERY TIMEFRAME (Strategy Builder v2 mandate §3, §7.2): on BTC,
AVAX and TAO, 15m to 1W, the evaluator's RSI 14, ADX 14 and EMA 21/50/200 equal
TradingView's `ta.rsi`, `ta.dmi` and `ta.ema` run by PineTS on the very candles the
evaluator judges (fixture: scripts/strategies/pine_crosscheck.py); closed candles only;
1W is the ISO week from Monday; too little history is undecidable, said by its timeframe."""
from __future__ import annotations

import gzip
import json
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.research.momentum_breakout import indicators as ind
from openinterests.research.strategies import evaluate as ev
from openinterests.research.strategies import momentum, preview

F = json.loads(gzip.open(Path(__file__).parent / "fixtures" / "strategies" / "timeframes.json.gz").read())
TFS = ("15m", "1h", "4h", "12h", "1D", "1W")
STEP = {"15m": 900_000, "1h": 3_600_000, "4h": ev.H4, "12h": 43_200_000, "1D": ev.DAY, "1W": 7 * ev.DAY}
PRECISION = D("1e-9")


def _k(r):
    return {"t": r[0], "o": D(r[1]), "h": D(r[2]), "l": D(r[3]), "c": D(r[4]), "v": D(r[5])}


def reading(coin, **over):
    raw = F["raw"][coin]
    kw = dict(coin=coin, signal_candle_ms=F["signal_ms"], at_ms=F["read_ms"], daily=[_k(r) for r in raw["1d"]],
              four_hours=[_k(r) for r in raw["4h"]], candles={iv: [_k(r) for r in raw[iv]] for iv in ("15m", "1h", "12h")})
    kw.update(over)
    return ev.Reading(**kw)


def close(mine, theirs, precision=PRECISION):
    return abs(D(str(mine)) - D(str(theirs))) <= precision * abs(D(str(theirs)))


@pytest.mark.parametrize("coin", ["BTC", "AVAX", "TAO"])
@pytest.mark.parametrize("tf", TFS)
def test_rsi_adx_and_ema_equal_tradingview_s_on_the_judged_candles(coin, tf):
    got = ev._Facts(reading(coin)).candles(tf)
    assert not isinstance(got, str), got
    cs, at = got
    pine = F["pine"][f"{coin}|{tf}"]
    assert close(ind.rsi_last(cs, 14), pine["rsi"]) and close(ind.adx_last(cs, 14), pine["adx"])
    for n in (21, 50, 200):
        if pine[f"ema{n}"] is not None:
            assert close(ind.ema_last(cs, n), pine[f"ema{n}"]), n
    assert at == cs[-1]["t"] + STEP[tf]
    assert at <= (F["read_ms"] if tf in ("15m", "1h", "12h") else F["signal_ms"] + ev.H4)


@pytest.mark.parametrize("tf", TFS)
def test_the_evaluator_judges_the_builder_criteria_with_those_values(tf):
    r = reading("AVAX")
    pine = F["pine"][f"AVAX|{tf}"]
    rsi = ev.judge({"element": "m.rsi", "comparison": "above", "values": ["0"], "params": {"window": tf}}, r)
    assert rsi.state == ev.PASS and close(rsi.value, pine["rsi"])
    adx = ev.judge({"element": "m.adx", "comparison": "above", "values": ["100"], "params": {"window": tf}}, r)
    assert adx.state == ev.FAIL and close(adx.value, pine["adx"]) and adx.reason == "ADX ≤ 100"
    #: THE EMA ON THE WHOLE HISTORY READ (Builder cadrage 42, R4, ratified 2026-11-01): `ema_last` equals TradingView's
    #: `ta.ema` on the same candles (the test above); the judge now gives it every closed candle read, not the last 300
    whole, _ = ev._Facts(r).candles(tf, full=True)
    for n in ("21", "50", "200"):
        if pine[f"ema{n}"] is None:
            continue
        ema = ev.judge({"element": "m.close_vs_ema", "comparison": "closes_above", "values": [], "params": {"n": n, "window": tf}}, r)
        assert close(D(ema.value.split(" vs ")[1]), ind.ema_last(whole, int(n)), D("1e-5")) and ema.state in (ev.PASS, ev.FAIL), n


def test_a_forming_candle_is_never_read_and_weeks_start_on_monday():
    r = reading("BTC")
    forming = {"t": F["read_ms"] - 600_000, "o": D(1), "h": D(10 ** 9), "l": D(1), "c": D(10 ** 9), "v": D(1)}
    over = reading("BTC", candles=dict(r.candles, **{"15m": r.candles["15m"] + [forming]}))
    assert ev._Facts(over).candles("15m") == ev._Facts(r).candles("15m")
    weeks, _ = ev._Facts(r).candles("1W")
    assert all((w["t"] // ev.DAY + 3) % 7 == 0 for w in weeks) and len(weeks) == 59


def test_too_little_history_is_undecidable_by_its_timeframe():
    r = reading("TAO")
    short = reading("TAO", candles=dict(r.candles, **{"1h": r.candles["1h"][-40:]}))
    v = ev.judge({"element": "m.rsi", "comparison": "above", "values": ["0"], "params": {"window": "1h"}}, short)
    assert (v.state, v.reason) == (ev.UNDECIDABLE, "1h history too short")
    unread = reading("TAO", candles=None)
    assert ev.judge({"element": "m.rsi", "comparison": "above", "values": ["0"], "params": {"window": "12h"}}, unread).reason == "12h candles not read"


def test_the_preview_reads_only_the_intraday_intervals_a_criterion_needs():
    d = momentum.version(4)
    crit = [{"element": "m.rsi", "comparison": "above", "values": ["50"], "params": {"window": "1h"}},
            {"element": "m.adx", "comparison": "above", "values": ["20"], "params": {"window": "1W"}},
            {"element": "m.body", "comparison": "at_least", "values": ["0.5"], "params": {"window": "12h"}}]
    assert preview.candle_intervals({**d, "selection": dict(d["selection"], criteria=crit)}) == {"1h", "12h"}
    assert preview.candle_intervals(d) == set()


@pytest.mark.parametrize("tf", ["1h", "4h", "1W"])
def test_the_breakout_body_and_wick_read_the_timeframe_s_last_closed_candle(tf):
    r = reading("BTC")
    cs, at = ev._Facts(r).candles(tf)
    brk = ev.judge({"element": "m.breakout_high", "comparison": "closes_above", "values": [], "params": {"window": tf}}, r)
    assert (brk.value, brk.at_ms, brk.state == ev.PASS) == (str(ind.high_before(cs, 20)), at, ind.breakout(cs))
    clean = ind.cleanliness(cs[-1])
    body = ev.judge({"element": "m.body", "comparison": "at_least", "values": ["0"], "params": {"window": tf}}, r)
    wick = ev.judge({"element": "m.upper_wick", "comparison": "at_most", "values": ["1"], "params": {"window": tf}}, r)
    assert (body.value, wick.value) == ((str(clean[0]), str(clean[1])) if clean else (None, None))


def test_the_preview_reads_the_intraday_candles_closed_by_the_read_instant():
    now, asked = F["read_ms"], []

    def read(coin, interval, start, end, pacer=None):
        asked.append((coin, interval))
        rows = F["raw"]["AVAX"]["1d" if interval == "1d" else interval]
        return [_k(x) for x in rows] + ([{"t": now - 60_000, "o": D(1), "h": D(1), "l": D(1), "c": D(1), "v": D(1)}]
                                        if interval == "1h" else [])

    def contexts(pacer=None, sizes=False):
        return {"t_ms": now, "ctx": {"AVAX": ("1", "1", "1", "0", "9")}, "sizes": {}}
    rs, _, _ = preview.readings(["AVAX"], root=None, now_ms=now, read=read, contexts=contexts, intraday={"1h"})
    bars = rs["AVAX"].candles["1h"]
    assert set(rs["AVAX"].candles) == {"1h"} and bars[-1]["t"] + 3_600_000 <= now and ("AVAX", "1h") in asked
    assert ("AVAX", "15m") not in asked
