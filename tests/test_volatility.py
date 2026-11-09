"""Volatility 14 — ATR 14 (Wilder) over the last close, Portfolio mandate §1.6, §1.8, §0ter decision 1;
the order size's reader keeps the last expected closed Daily candle or nothing (Vincent, 2026-11-09).

Written before the module. Every expected number is derived by hand in the comments, from
closed forms independent of the implementation; the step-by-step Wilder case uses n = 2 so
that each step can be checked on paper, the threshold and the reader the mandate's 14.
"""
from __future__ import annotations

import gzip
import json
from decimal import Decimal as D

from openinterests.research.momentum_breakout import chart
from openinterests.research.momentum_breakout import indicators as ind

DAY_MS = 86_400_000
HOUR_MS = 3_600_000


def candle(i, o, h, l, c):
    return {"t": i * DAY_MS, "o": D(str(o)), "h": D(str(h)), "l": D(str(l)), "c": D(str(c))}


def stepped(count, close=50):
    """`count` candles at a constant close; the first 14 true ranges 2, every later one 4 (the
    previous close is the candle's own middle, so the true range is its high − low)."""
    out = [candle(0, close, close + 1, close - 1, close)]
    for i in range(1, count):
        half = 1 if i <= 14 else 2
        out.append(candle(i, close, close + half, close - half, close))
    return out


# The ATR, Wilder.

def test_the_atr_by_hand_with_n_2_takes_the_gaps():
    # (h, l, c): (10,8,9) (11,9,10.5) (14,12,13) (12,11,11.5) (13,11,12)
    # TR: max(2, |11−9|, |9−9|) = 2; max(2, |14−10.5|, |12−10.5|) = 3.5 (a gap up);
    #     max(1, |12−13|, |11−13|) = 2 (the low's gap down); max(2, |13−11.5|, |11−11.5|) = 2
    # seed (2 + 3.5)/2 = 2.75 → (2.75·1 + 2)/2 = 2.375 → (2.375·1 + 2)/2 = 2.1875
    hlc = [(10, 8, 9), (11, 9, 10.5), (14, 12, 13), (12, 11, 11.5), (13, 11, 12)]
    cs = [candle(i, c, h, l, c) for i, (h, l, c) in enumerate(hlc)]
    assert ind.atr_last(cs, 2) == D("2.1875")


def test_volatility_14_is_the_wilder_atr_over_the_last_close_in_percent():
    # 50 candles, 49 true ranges: 14 of 2 → seed 2; then 35 of 4, each step
    # ATR' = (13·ATR + 4)/14, i.e. 4 − (4 − ATR)·13/14 → ATR = 4 − 2·(13/14)^35
    # (13/14)^35 = e^(35·ln(13/14)) ≈ 0.074737 → ATR ≈ 3.850526; close 50 → ≈ 7.701052 %
    # (a simple mean of the last 14 would say 4 → 8 %)
    got = ind.atr_pct_last(stepped(50))
    assert abs(got - (4 - 2 * (D(13) / 14) ** 35) / 50 * 100) < D("1e-20")
    assert round(got, 6) == D("7.701052")


def test_volatility_14_needs_fifty_candles_and_is_never_guessed():
    assert ind.atr_pct_last(stepped(49)) is None
    assert ind.atr_pct_last([]) is None
    assert ind.atr_pct_last(stepped(50)) is not None


def test_volatility_14_reads_the_last_window_only():
    # older history beyond WINDOW (300) never moves the value
    cs = stepped(320)
    wilder = ind.atr_pct_last(cs)
    for k in cs[:20]:
        k["h"], k["l"] = k["h"] + 30, k["l"] - 30
    assert ind.atr_pct_last(cs) == wilder


# The reader for the order size: the kept Mainnet Daily candles.

def keep(root, coin, cs):
    """A file as the engine's Daily cache writes it (`strategies.daily_cache._save`)."""
    path = root / chart.DAILY_DIR / f"{coin}.json.gz"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(json.dumps({
        "coin": coin, "from_day": 0, "to_day": len(cs), "full_day": len(cs),
        "rows": [[k["t"], str(k["o"]), str(k["h"]), str(k["l"]), str(k["c"]), "1"] for k in cs]}).encode()))


def closed_at(cs):
    """The moment the last candle of `cs` closed: 00:00 UTC of the day after it opened."""
    return cs[-1]["t"] + DAY_MS


def test_the_daily_volatility_is_a_fraction_of_the_close(tmp_path):
    cs = stepped(50)
    keep(tmp_path, "SOL", cs)
    got = chart.volatility_1d(tmp_path, "SOL", now_ms=closed_at(cs) + HOUR_MS)
    assert round(got, 8) == D("0.07701052")              # ≈ 7.701052 % above, as a fraction


def test_the_last_expected_closed_daily_candle_or_nothing(tmp_path):
    # the last expected closed Daily candle opens at 00:00 UTC of now's day − 1 day
    cs = stepped(50)
    keep(tmp_path, "SOL", cs)
    today = closed_at(cs)                                # yesterday's candle closed at today's 00:00 UTC
    assert chart.volatility_1d(tmp_path, "SOL", now_ms=today + 5 * 60_000) is not None          # 00:05
    assert chart.volatility_1d(tmp_path, "SOL", now_ms=today + DAY_MS - 1) is not None          # 23:59:59.999
    # tomorrow 00:00: today's candle is expected and not kept — None, though the last closed only 24 h ago
    assert chart.volatility_1d(tmp_path, "SOL", now_ms=today + DAY_MS) is None
    # the next day at 00:05: its yesterday missing, the day before kept — None, its close only 24 h 05 ago
    assert chart.volatility_1d(tmp_path, "SOL", now_ms=today + DAY_MS + 5 * 60_000) is None


def test_fewer_than_fifty_kept_candles_give_no_volatility(tmp_path):
    cs = stepped(49)
    keep(tmp_path, "SOL", cs)
    assert chart.volatility_1d(tmp_path, "SOL", now_ms=closed_at(cs) + HOUR_MS) is None


def test_a_missing_or_unreadable_file_gives_no_volatility(tmp_path):
    now = closed_at(stepped(50)) + HOUR_MS
    assert chart.volatility_1d(tmp_path, "SOL", now_ms=now) is None
    (tmp_path / chart.DAILY_DIR).mkdir()
    (tmp_path / chart.DAILY_DIR / "SOL.json.gz").write_bytes(b"not a gzip")
    assert chart.volatility_1d(tmp_path, "SOL", now_ms=now) is None
    keep(tmp_path, "ETH", stepped(50))
    (tmp_path / chart.DAILY_DIR / "ETH.json.gz").rename(tmp_path / chart.DAILY_DIR / "BTC.json.gz")
    assert chart.volatility_1d(tmp_path, "BTC", now_ms=now) is None                  # another coin's series
    assert chart.volatility_1d(tmp_path, "ETH", now_ms=now) is None                  # moved away


def test_a_forming_daily_candle_never_enters_the_volatility(tmp_path):
    cs = stepped(50)
    now = closed_at(cs) + 5 * HOUR_MS
    forming = candle(50, 50, 90, 10, 60)                 # opened at today's 00:00 UTC, closes 19 h after now
    keep(tmp_path, "SOL", cs + [forming])
    assert round(chart.volatility_1d(tmp_path, "SOL", now_ms=now), 8) == D("0.07701052")
    # 49 closed candles and a forming one are not 50
    keep(tmp_path, "AVAX", cs[1:] + [forming])
    assert chart.volatility_1d(tmp_path, "AVAX", now_ms=now) is None
