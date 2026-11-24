"""MARKETS' 4H, 12H AND DAILY TAILS COMPOSED FROM THE 1H READ BY REST (framing 68, step α; the coordinator's decision of
2026-11-24: the market data leaves the trading minute instead of being rationed inside it). Each hourly pass reads the
1h of every market by REST as today; the longer intervals' tails are composed from the hours its kept 1h series holds
— no WebSocket in the path, no switch: REST stays the fallback, read by read. A candle the cache already keeps is
answered as kept; only the candles it lacks are composed; a missing hour, an interval without a trade, a candle not
closed or a history: REST exactly as before."""
from __future__ import annotations

import json
import shutil
from decimal import Decimal as D

import pytest

from openinterests.market import candles as cd
from openinterests.market import daily_cache
from openinterests.market import markets_facts as mf
from tests import markets_compose_recorded as rec
from tests.test_markets_ws_serve import COINS, FOUR, Rest, _perps, _spot

H, M, DAY = 3_600_000, 60_000, 86_400_000
STEP = {"4h": 4 * H, "12h": 12 * H, "1d": DAY}


def _rows(coin, interval):
    return [{"t": t, "o": D(o), "h": D(h), "l": D(l), "c": D(c), "v": D(v)}
            for t, o, h, l, c, v in rec.CANDLES[coin][interval]]


class Recorded:
    """Hyperliquid's REST as recorded: `candles.read`'s answer (the closed candles from the one holding `start`)."""

    def __init__(self):
        self.calls = []

    def __call__(self, coin, interval, start, now, **_k):
        self.calls.append((coin, interval, start))
        step = cd.INTERVAL_MS[interval]
        return [r for r in _rows(coin, interval) if r["t"] >= start // step * step and r["t"] + step <= now]


def _hold(root, coin, hours, now):
    mf._save(root, coin, "1h", hours, full_ms=now)


def _text(rows, fields="ohlc"):
    return [(r["t"], *(str(r[f]) for f in fields)) for r in rows]


# -- the composition, on Hyperliquid's own candles -------------------------------------------------------------------

@pytest.mark.parametrize("coin", ["BTC", "GRIFFAIN", "HMSTR"])
@pytest.mark.parametrize("interval", ["4h", "12h", "1d"])
def test_a_composed_candle_is_hyperliquid_s_own_on_o_h_l_c_as_written(tmp_path, coin, interval):
    """Recorded 2026-11-24 (2026-11-23's day): BTC, every hour traded; GRIFFAIN 2 hours without a trade, HMSTR 13 —
    an hour without a trade counts for nothing. o, h, l, c as Hyperliquid writes them; the volume within
    `VOLUME_GAP`. An interval without a single trade is read by REST (Hyperliquid writes it flat)."""
    end = rec.DAY + DAY + 20 * M
    _hold(tmp_path, coin, _rows(coin, "1h"), end)
    rest = Recorded()
    read = mf.composing(tmp_path, rest)
    step = STEP[interval]
    got = []
    for t in range(rec.DAY, rec.DAY + DAY, step):
        got += read(coin, interval, t, t + step + 20 * M)
    theirs = _rows(coin, interval)
    assert _text(got) == _text(theirs)
    assert all(cd.gap(a["v"], b["v"]) <= cd.VOLUME_GAP for a, b in zip(got, theirs))
    #: REST READ ONLY FOR AN INTERVAL WHOSE HOURS ALL WENT WITHOUT A TRADE
    quiet = [t for t in range(rec.DAY, rec.DAY + DAY, step)
             if not any(r["v"] for r in _rows(coin, "1h") if t <= r["t"] < t + step)]
    assert [s for _c, _iv, s in rest.calls] == quiet


def test_a_market_listed_inside_an_interval_or_an_hour_missing_reads_rest_never_a_candle_composed_short(tmp_path):
    hours = _rows("BTC", "1h")
    end = rec.DAY + DAY + 20 * M
    for n, held in enumerate((hours[2:], hours[:5] + hours[6:])):            # listed at 02:00; 05:00 missing
        root = tmp_path / str(n)
        _hold(root, "BTC", held, end)
        rest = Recorded()
        got = mf.composing(root, rest)("BTC", "4h", rec.DAY, rec.DAY + 8 * H + 20 * M)
        assert rest.calls == [("BTC", "4h", rec.DAY)] and got == rest("BTC", "4h", rec.DAY, rec.DAY + 8 * H + 20 * M)


def test_the_candle_still_open_is_never_served_composed_as_closed(tmp_path):
    _hold(tmp_path, "BTC", _rows("BTC", "1h"), rec.DAY + DAY + 20 * M)
    rest = Recorded()
    read = mf.composing(tmp_path, rest)
    #: THE SECOND 4H CANDLE OPEN (one millisecond before its close): the first alone, composed
    got = read("BTC", "4h", rec.DAY, rec.DAY + 8 * H - 1)
    assert [r["t"] for r in got] == [rec.DAY] and rest.calls == []
    #: NOTHING CLOSED IN THE SPAN: REST as before
    assert read("BTC", "4h", rec.DAY + 4 * H, rec.DAY + 8 * H - 1) == [] and len(rest.calls) == 1


def test_a_history_is_read_by_rest_even_with_every_hour_held(tmp_path):
    """More than `TAIL_CANDLES` candles is a history: REST's, though the series holds each of their hours."""
    _hold(tmp_path, "BTC", _rows("BTC", "1h"), rec.DAY + DAY + 20 * M)
    rest = Recorded()
    got = mf.composing(tmp_path, rest)("BTC", "4h", rec.DAY, rec.DAY + DAY + 20 * M)       # six 4h candles
    assert rest.calls == [("BTC", "4h", rec.DAY)] and len(got) == 6


def test_a_candle_the_cache_keeps_is_answered_as_kept_only_those_it_lacks_composed(tmp_path):
    """The kept series' overlap (`markets_facts.kept`, `daily_cache.reader`) meets the candle it keeps, written as it
    was — never a re-read for a volume written otherwise (the daily cache compares figure for figure)."""
    end = rec.DAY + DAY + 20 * M
    _hold(tmp_path, "BTC", _rows("BTC", "1h"), end)
    first = dict(_rows("BTC", "4h")[0], v=D(f'{_rows("BTC", "4h")[0]["v"]}0'))   # REST's, written otherwise
    mf._save(tmp_path, "BTC", "4h", [first], full_ms=end)
    rest = Recorded()
    read = mf.composing(tmp_path, rest)
    got = read("BTC", "4h", rec.DAY, rec.DAY + 8 * H + 20 * M)
    assert _text(got[:1], "ohlcv") == _text([first], "ohlcv") and len(got) == 2 and rest.calls == []
    #: THE KEPT SERIES GROWS BY ITS TAIL, NOTHING READ
    rows = mf.kept(tmp_path, "BTC", "4h", now_ms=rec.DAY + 8 * H + 20 * M, read=read)
    assert [r["t"] for r in rows] == [rec.DAY, rec.DAY + 4 * H] and rest.calls == []
    #: THE DAILY CACHE: its kept days answered as kept, the new day composed, its overlap the same — nothing read
    days = [{"t": rec.DAY - DAY * i, "o": D("1"), "h": D("2"), "l": D("1"), "c": D("2"), "v": D("3.10")}
            for i in (2, 1)]
    daily_cache._save(tmp_path, "BTC", from_day=rec.DAY // DAY - 800, to_day=rec.DAY // DAY,
                      full_day=rec.DAY // DAY, rows=days)
    got = daily_cache.reader(tmp_path, read)("BTC", "1d", rec.DAY - 800 * DAY, end, renew=False)
    assert rest.calls == [] and _text(got[-1:]) == _text(_rows("BTC", "1d"))


# -- the pass's weight --------------------------------------------------------------------------------------------------

def _pass(root, now, read, renew):
    mf.run(root, COINS, now_ms=now, read=read, daily_read=daily_cache.reader(root, read), spot_rows=_spot,
           perps_rows=_perps, renew_per_pass=renew)


@pytest.mark.parametrize("at", [FOUR, FOUR // DAY * DAY], ids=["4h close", "1D close"])
def test_the_pass_s_weight_composed_is_its_1h_tails_and_renewals(tmp_path, at):
    cold = tmp_path / "cold"
    cold.mkdir()
    _pass(cold, at - H + 20 * M, Rest(), renew=0)
    for coin in COINS:
        for iv in ("1h", "4h", "12h"):
            doc = mf._load(cold, coin, iv)
            mf._save(cold, coin, iv, doc["rows"], doc["full_ms"] - 8 * DAY)     # every series a week old
    weights = {}
    for name in ("rest", "composed"):
        root = tmp_path / name
        shutil.copytree(cold, root)
        rest = Rest()
        _pass(root, at + 20 * M, mf.composing(root, rest) if name == "composed" else rest, mf.RENEW_PER_PASS)
        weights[name] = rest.weight
    #: THIS FIXTURE'S REST IS THE COMPOSITION ITSELF: composed, the pass writes what it wrote by REST
    assert json.loads((tmp_path / "rest" / mf.FILE).read_text())["markets"] == \
        json.loads((tmp_path / "composed" / mf.FILE).read_text())["markets"]
    renewals = mf.RENEW_PER_PASS * (3 * cd.weight(mf.KEEP + 3) + cd.weight(mf.LONG_DAYS + 1))
    tails = len(COINS) - mf.RENEW_PER_PASS
    assert weights["composed"] == renewals + tails * cd.weight(3)              # the 1h tails alone, and the renewals
    universe = {name: renewals + (346 - mf.RENEW_PER_PASS) * (w - renewals) // tails for name, w in weights.items()}
    print(f"{'4h' if at == FOUR else '1D'} close: by REST {universe['rest']}, composed {universe['composed']} "
          f"(ceiling 200 × 60 = 12 000)")
    #: WITH `RENEW_PER_PASS` = 3 (tests/test_markets_pass_room.py): by REST 14 778 at a 4h close, 29 184 at 00:20 (with 7,
    #: 15 106 and 29 344); composed 7 575 at both (7 987)
    assert universe["rest"] == renewals + (346 - mf.RENEW_PER_PASS) * cd.weight(3) * (2 if at == FOUR else 4)
    assert universe["composed"] == renewals + (346 - mf.RENEW_PER_PASS) * cd.weight(3)
