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
from openinterests.ideas import trade_ideas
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

class Ticking:
    """THE PASS'S CLOCK MOVES READ BY READ (the VPS's 00:20 pass of 2026-11-25: its daily step ended at 00:58:49, its
    valuation ran after 01:00): each read takes `step` ms of the pass's time, so the pass crosses the full hour as it
    does on the VPS. A frozen clock never crosses it, and it hid the 1h tail read twice at the day's close."""

    def __init__(self, read, now, step):
        self.read, self.t, self.step = read, now, step

    def __call__(self, *a, **k):
        self.t += self.step
        return self.read(*a, **k)


def _pass(root, now, read, renew, *, step=None, coins=COINS, valued=None):
    ticking = Ticking(read, now, step) if step else None

    def seen(coin, r, got, t):
        if valued is not None:
            valued.append((coin, r.at_ms, r.closed_at_ms, t))
        if ticking:
            ticking.t += step                                                  # a market's valuation takes its time
    mf.run(root, coins, now_ms=now, read=ticking or read, daily_read=daily_cache.reader(root, ticking or read),
           spot_rows=_spot, perps_rows=_perps, renew_per_pass=renew, clock=(lambda: ticking.t) if ticking else None,
           on_valued=seen)
    return ticking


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
        #: A READ EVERY 100 S, AS ON THE VPS (about 142 units a minute, 21 a read): the daily step ends before the full
        #: hour, the valuation runs after it
        ticking = _pass(root, at + 20 * M, mf.composing(root, rest) if name == "composed" else rest,
                        mf.RENEW_PER_PASS, step=100_000)
        assert ticking.t > at + H + 20 * M                                    # the pass crossed the full hour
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
    #: WITH `RENEW_PER_PASS` = 3 (tests/test_markets_pass_room.py), ITS CLOCK CROSSING THE FULL HOUR: by REST 14 778 at
    #: a 4h close, 29 184 at 00:20; composed 7 575 at both — at 00:20 only since the valuation reads the hours closed at
    #: the pass's start (before: 7 575 on a frozen clock, 2 × 21 a market on the VPS, 135 of 357 valued). A universe
    #: none of whose markets the previous pass valued after midnight: the most the 00:20 pass reads (below: fewer)
    assert universe["rest"] == renewals + (346 - mf.RENEW_PER_PASS) * cd.weight(3) * (2 if at == FOUR else 4)
    assert universe["composed"] == renewals + (346 - mf.RENEW_PER_PASS) * cd.weight(3)


# -- the day's close: one 1h read per market in its pass ----------------------------------------------------------------

DAY_CLOSE = FOUR // DAY * DAY


def test_at_the_day_s_close_a_market_the_previous_pass_valued_after_midnight_costs_nothing(tmp_path):
    """THE VPS'S MIX (2026-11-25): the 23:20 pass valued 104 of 357 markets after midnight — their Daily composed, their
    1h series holding the hour closed at 00:00 —; the 00:20 pass reads only the others, once each."""
    root = tmp_path
    #: THE 23:20 PASS, ITS CLOCK CROSSING MIDNIGHT: four reads a market (nothing kept), the last third after 00:00
    _pass(root, DAY_CLOSE - H + 20 * M, Rest(), 0, step=37_500)
    start = DAY_CLOSE + 20 * M
    holding = [c for c in COINS if not daily_cache.lacks_day(root, c, now_ms=start)]
    assert 0 < len(holding) < len(COINS)
    rest, valued = Rest(), []
    ticking = _pass(root, start, mf.composing(root, rest), 0, step=100_000, valued=valued)
    assert ticking.t > DAY_CLOSE + H                                         # the pass crossed the full hour
    assert rest.weight == (len(COINS) - len(holding)) * cd.weight(3)
    #: EVERY MARKET VALUED ON THE CANDLES CLOSED AT THE PASS'S START, judged at its own instant (Codex's review of
    #: 6b0adf0f: the trade ideas' window, `receivable`, and their `judged_at_ms` read `at_ms`): a close judged past its
    #: window is late, never antedated
    assert {closed for _c, _a, closed, _t in valued} == {start // H * H}
    assert all(r_at == t for _c, r_at, _cl, t in valued) and max(t for *_x, t in valued) > DAY_CLOSE + 75 * M
    late = [r_at for _c, r_at, _cl, _t in valued if r_at > DAY_CLOSE + 75 * M]
    assert late and not any(trade_ideas.receivable(DAY_CLOSE, r_at) for r_at in late)
    universe, lacking = 357, 357 - 104
    print(f"00:20 on the VPS's mix: {lacking} × {cd.weight(3)} = {lacking * cd.weight(3)} and the renewals "
          f"(3 a pass: about 234 to 400), and the markets that never hold the day (3 a pass, about 100)")
    #: THE 00:20 PASS OF 2026-11-25 RESTATED: 253 × 21 = 5 313, ≈ 5 650 to 5 800 with the renewals and the three
    #: markets read at every pass — against 8 232 spent there for 135 of the 357 valued
    assert lacking * cd.weight(3) == 5_313 and universe - lacking == 104


def test_a_market_lacking_the_day_at_every_pass_never_moves_an_ordinary_pass_to_its_start(tmp_path):
    """ON THE VPS, THREE MARKETS LACK THE DAY AT EVERY PASS (« daily close first: 3 markets read », hourly since
    2026-11-24 16:20): the daily step reads them, and an ordinary pass's markets are still valued on the candles closed
    at their own instant — only the day's first pass reads at its start."""
    root = tmp_path
    _pass(root, DAY_CLOSE + 20 * M, Rest(), 0)                               # the day's first pass: every day held
    stale = daily_cache._load(root, COINS[0])
    daily_cache._save(root, COINS[0], from_day=stale["from_day"], to_day=stale["to_day"] - 1,
                      full_day=stale["full_day"], rows=stale["rows"][:-1])
    start = DAY_CLOSE + H + 20 * M
    assert daily_cache.lacks_day(root, COINS[0], now_ms=start)
    rest, valued = Rest(), []
    _pass(root, start, mf.composing(root, rest), 0, step=100_000, valued=valued)
    assert any(c == COINS[0] for c, *_x in rest.calls)                       # the daily step read it
    assert len(valued) == len(COINS) and all(closed == t // H * H for _c, _a, closed, t in valued)
    assert max(t for *_x, t in valued) > start                               # valued at their own instants, later
