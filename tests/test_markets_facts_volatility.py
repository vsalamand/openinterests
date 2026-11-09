"""VOLATILITY 14 IN MARKETS' FACTS PASS (Portfolio mandate §1.8, §4 for lot D): ATR 14 ÷ last close × 100 at the
indicators' windows, by the order size's own function (`indicators.atr_pct_last`) on the candles the pass already
keeps — the Daily value the order size's (`chart.volatility_1d`), 1W the complete ISO weeks —; under 50 candles
unknown with its reason, never a value; and not one read more: the pass's reads the same with and without it."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal as D

from openinterests.research.momentum_breakout import chart
from openinterests.research.momentum_breakout import indicators as ind
from openinterests.research.strategies import daily_cache
from openinterests.research.strategies import markets_facts as mf

from tests.test_markets_facts import NOW, Reader, perps_rows, series, spot_rows

H = 3_600_000
DAY = 86_400_000


def facts(root, *, now_ms=NOW, read=None):
    read = read or Reader()
    r, perps = mf.reading(root, "AVAX", now_ms=now_ms, read=read, daily_read=daily_cache.reader(root, read),
                          spot_rows=spot_rows, perps_rows=perps_rows)
    return mf.facts_of(r, perps)


def closed(interval, now_ms):
    step = 7 * DAY if interval == "1w" else {"1h": H, "4h": 4 * H, "1d": DAY}[interval]
    if interval != "1w":
        return [k for k in series(interval, end=now_ms) if k["t"] + step <= now_ms // H * H]
    #: THE ISO WEEKS, grouped here by the calendar — complete (seven Daily candles) and closed by the hour
    weeks = {}
    for k in closed("1d", now_ms):
        day = dt.datetime.fromtimestamp(k["t"] / 1000, dt.timezone.utc).date()
        weeks.setdefault(day.isocalendar()[:2], []).append(k)
    return [{"t": w[0]["t"], "o": w[0]["o"], "h": max(k["h"] for k in w), "l": min(k["l"] for k in w),
             "c": w[-1]["c"]} for _, w in sorted(weeks.items()) if len(w) == 7]


def test_each_window_is_the_order_size_s_function_on_its_closed_candles(tmp_path):
    got, why = facts(tmp_path)
    for w, interval in (("1h", "1h"), ("4h", "4h"), ("1D", "1d"), ("1W", "1w")):
        assert D(got["volatility"][w]) == ind.atr_pct_last(closed(interval, NOW), 14), w
        assert f"volatility|{w}" not in why
    assert D(got["volatility"]["1D"]) > 0


def test_the_daily_value_is_the_order_size_s_even_just_after_midnight(tmp_path):
    """Volatility 14 · 1D in Data is the order size's measure: at 00:30 UTC both read the Daily closed at 00:00 —
    where the judge's own Daily rule (RSI's) still waits for the 4h candle to close."""
    now = NOW // DAY * DAY + 30 * 60_000
    got, _why = facts(tmp_path, now_ms=now)
    assert D(got["volatility"]["1D"]) == chart.volatility_1d(tmp_path, "AVAX", now_ms=now) * 100
    assert D(got["volatility"]["1D"]) != ind.atr_pct_last(closed("1d", now)[:-1], 14)


def test_under_fifty_candles_it_is_unknown_with_its_reason_never_a_value(tmp_path):
    class Young(Reader):
        def __call__(self, coin, interval, start, now, **_k):
            return super().__call__(coin, interval, start, now)[-40:]
    got, why = facts(tmp_path, read=Young())
    assert "volatility" not in got
    assert why["volatility|1h"] == "1h history too short" and why["volatility|1D"] == "daily history too short"
    assert why["volatility|1W"]


def test_a_series_not_read_is_unknown_with_its_reason(tmp_path):
    def down(*a, **k):
        raise mf.cd.Unavailable("candleSnapshot: down")
    r, perps = mf.reading(tmp_path, "AVAX", now_ms=NOW, read=down, daily_read=down, spot_rows=spot_rows,
                          perps_rows=perps_rows)
    got, why = mf.facts_of(r, perps)
    assert "volatility" not in got and why["volatility|4h"] == "candleSnapshot: down"


def test_the_pass_reads_nothing_more_for_it(tmp_path, monkeypatch):
    """A5 (mandate §4 for D): the pass's reads — each request, its interval and its window, hence its weight — the
    same with Volatility 14 as without it, on a first pass (every series read whole) and on the next hour's (tails)."""
    coins = ["AVAX", "SOL", "kPEPE"]

    def two_passes(root):
        calls = []

        def log(name, fn):
            def wrapped(*a, **k):
                out = fn(*a, **k)
                calls.append((name,) + a + (len(out),))
                return out
            return wrapped
        read = log("hl", Reader())
        docs = [mf.run(root, coins, now_ms=t, read=read, daily_read=daily_cache.reader(root, read),
                       spot_rows=log("spot", spot_rows), perps_rows=log("perps", perps_rows))
                for t in (NOW, NOW + H)]
        return calls, docs

    monkeypatch.setattr(mf, "VOLATILITY", ())
    before, docs = two_passes(tmp_path / "before")
    assert not any("volatility" in m for d in docs for m in d["markets"].values())
    monkeypatch.undo()
    after, docs = two_passes(tmp_path / "after")
    assert all(set(m["volatility"]) == {"1h", "4h", "1D", "1W"} for d in docs for m in d["markets"].values())
    assert after == before and len(after) > 3 * len(coins)
    weight = lambda calls: sum(mf.cd.weight(c[-1]) for c in calls if c[0] == "hl")       # noqa: E731
    assert weight(after) == weight(before) > 0
