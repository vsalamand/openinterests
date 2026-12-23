"""MARKETS' HOURLY FACTS PASS (manual trade process mandate §1.5, lot 3): the indicators are what the Builder's judge
gives for its criterion on the market's candles, the changes and sums the last N closed hours (D5, lot L2:
`tests/test_markets_windows.py`); the candles kept per market and interval, read again from their tail only; a
value not read is absent with its reason, never zero."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.market import candles as cd
from openinterests.ideas.strategies import evaluate as ev
from openinterests.market import markets_facts as mf

H = 3_600_000
NOW = 1_793_000_000_000 // (12 * H) * (12 * H) + 30 * 60_000


def series(interval, n=400, end=NOW, base=100.0):
    step = cd.INTERVAL_MS[interval]
    last = end // step * step - step
    out = []
    for i in range(n):
        t = last - (n - 1 - i) * step
        k = t // step                                     # a candle's values depend on its time alone
        c = D(str(round(base + (k % 17) * 0.7 - (k % 5) * 0.3, 4)))
        out.append({"t": t, "o": c, "h": c + 1, "l": c - 1, "c": c, "v": D(10 + k % 7)})
    return out


class Reader:
    def __init__(self):
        self.calls = []

    def __call__(self, coin, interval, start, now, **_k):
        self.calls.append((interval, start))
        return [k for k in series(interval, end=now) if k["t"] >= start]


def spot_rows(coin, interval, start, end):
    return {t: (D(1), D(1000 + (t // H) % 9), D(50 - (t // H) % 7)) for t in range(start // H * H, end // H * H, H)}


def perps_rows(coin, interval, start, end):
    step = cd.INTERVAL_MS[interval]
    return {t: D(20) for t in range(start // step * step, end // step * step, step)}


def test_each_value_is_the_builder_s_judge_on_the_same_candles(tmp_path):
    read = Reader()
    r, perps = mf.reading(tmp_path, "AVAX", now_ms=NOW, read=read, daily_read=read, spot_rows=spot_rows,
                          perps_rows=perps_rows)
    got, why = mf.facts_of(r, perps)
    for m, (element, windows) in mf.METRICS.items():
        for w in windows:
            v = ev.judge({"element": element, "comparison": "above", "values": ["-1e30"], "params": {"window": w}}, r)
            if v.value is None:
                assert f"{m}|{w}" in why and w not in got.get(m, {})
            else:
                x = D(v.value) * (100 if m.endswith("_change") else 1)
                assert D(got[m][w]) == x, (m, w)
    c1 = series("1h", end=NOW)
    assert D(got["price_change"]["1h"]) == (c1[-1]["c"] / c1[-2]["c"] - 1) * 100
    #: « 24h » IS THE LAST 24 HOURS (D5, validated 2026-11-09): the perps' CVD over 24 closed 1h rows, no longer six 4h
    assert got["cvd_perps"] == {"1h": "20", "4h": "80", "24h": "480", "7d": "3360"}


def test_the_spot_cvd_share_of_volume_is_its_delta_over_its_volume(tmp_path):
    read = Reader()
    r, perps = mf.reading(tmp_path, "AVAX", now_ms=NOW, read=read, daily_read=read, spot_rows=spot_rows,
                          perps_rows=perps_rows)
    got, _why = mf.facts_of(r, perps)
    rows = r.spot["1h"]
    end = NOW // H * H
    want = [end - (i + 1) * H for i in range(4)]
    assert D(got["spot_cvd_pct"]["4h"]) == sum(rows[t][2] for t in want) / sum(rows[t][1] for t in want) * 100


def test_the_candles_are_kept_and_read_again_from_their_tail_only(tmp_path):
    read = Reader()
    mf.kept(tmp_path, "AVAX", "1h", now_ms=NOW, read=read)
    assert len(read.calls) == 1                                  # whole, the first time
    #: THE HOURS KEPT LONGER (« Trending », framing 109-spotting: 45 days): up to `keep("1h")`, never more
    assert len(mf.kept(tmp_path, "AVAX", "1h", now_ms=NOW, read=read)) <= mf.keep("1h") and len(read.calls) == 1
    assert mf.keep("4h") == mf.KEEP and mf.keep("1h") == 1081
    got = mf.kept(tmp_path, "AVAX", "1h", now_ms=NOW + 2 * H, read=read)
    assert len(read.calls) == 2 and read.calls[-1][1] == got[-3]["t"]       # its tail, from the last kept candle
    assert got[-1]["t"] == (NOW + 2 * H) // H * H - H


def test_a_value_not_read_is_absent_with_its_reason(tmp_path):
    def down(*a):
        raise cd.Unavailable("candleSnapshot: down")
    r, perps = mf.reading(tmp_path, "AVAX", now_ms=NOW, read=down, daily_read=down, spot_rows=spot_rows,
                          perps_rows=perps_rows)
    got, why = mf.facts_of(r, perps)
    assert "rsi" not in got and why["rsi|1h"] and "price_change" not in got


def test_the_pass_writes_every_market_and_reads_back(tmp_path):
    read = Reader()
    doc = mf.run(tmp_path, ["AVAX", "SOL"], now_ms=NOW, read=read, daily_read=read, spot_rows=spot_rows,
                 perps_rows=perps_rows)
    assert set(doc["markets"]) == {"AVAX", "SOL"} and mf.load(tmp_path)["t_ms"] == NOW
    assert mf.load(tmp_path / "none") == {}


def test_the_unit_s_script_finds_its_package_without_pythonpath(tmp_path):
    """The VPS unit runs the script with the venv's python from the checkout, no PYTHONPATH (2026-11-02: the first
    pass failed on « No module named 'openinterests' »): the script puts `src` on its path, as the engine's does."""
    import os
    import subprocess
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env.update(OI_MOMENTUM_DIR=str(tmp_path), OI_NETWORK="testnet")
    out = subprocess.run([sys.executable, str(root / "scripts" / "machine" / "markets_facts.py")], cwd=tmp_path,
                         env=env, capture_output=True, text=True, timeout=120)
    assert "ModuleNotFoundError" not in out.stderr, out.stderr[-400:]
    assert out.returncode == 1 and "no capture" in out.stderr


# -- a price series broken by a split (the cause read on xyz:SNDK and io:SNDK, 2026-12-01) --------------------------

DAY = 86_400_000
H4 = 4 * H
#: THE SPLIT, ten days before the pass, Hyperliquid's candles never adjusted: xyz:SNDK opened at 92.583 on
#: 2026-11-20 after a close of 753.69; io:SNDK went from 756.9 to 92.98 inside its 21:00 hour of 2026-11-19
SPLIT = NOW // DAY * DAY - 10 * DAY
INSIDE = SPLIT + 21 * H + 30 * 60_000


def split(cs, interval, *, inside: bool, by=8):
    """`cs` before the split at `by` times its price: from the open of the candle at `SPLIT` (`inside` False, a gap,
    xyz:SNDK), or inside the candle holding 21:30 UTC (`inside`, io:SNDK), its open and high still at the old scale."""
    step, at = cd.INTERVAL_MS[interval], INSIDE if inside else SPLIT
    out = []
    for k in cs:
        if k["t"] + step <= at:
            k = {**k, "o": k["o"] * by, "h": k["h"] * by, "l": k["l"] * by, "c": k["c"] * by}
        elif k["t"] < at:
            k = {**k, "o": k["o"] * by, "h": k["h"] * by}
        out.append(k)
    return out


class SplitReader(Reader):
    def __init__(self, *, inside: bool, by=8):
        super().__init__()
        self.inside, self.by = inside, by

    def __call__(self, coin, interval, start, now, **_k):
        return split(super().__call__(coin, interval, start, now), interval, inside=self.inside, by=self.by)


def _facts(tmp_path, coin, read):
    r, perps = mf.reading(tmp_path, coin, now_ms=NOW, read=read, daily_read=read, spot_rows=spot_rows,
                          perps_rows=perps_rows)
    return mf.facts_of(r, perps)


@pytest.mark.parametrize("coin, inside", [("xyz:SNDK", False), ("io:SNDK", True), ("BTC", False)])
def test_a_split_series_is_never_read_as_a_trend(tmp_path, coin, inside):
    """A SERIES WHOSE PRICE CHANGES SCALE IS NEVER READ ACROSS ITS BREAK (framing 84, fourth review W2): an open 8
    times below the previous close — or, on a deployer's market, a close — is a split, not a move. Before the fix,
    the Daily's averages mixed both scales and `readings.trend` said « down » (Data: « Downtrend 1D · 1D oversold ·
    stretched below its 20-day average »); now the Daily is not read, with its reason, and every value is read on the
    candles after the break only, as for a market listed then."""
    from openinterests.ideas import indicators
    from openinterests.market import readings
    got, why = _facts(tmp_path, coin, SplitReader(inside=inside))
    assert readings.trend(got, "1D") is None
    assert "price series broken" in why["series|1D"]
    assert "EMA 20 · 1D" not in got.get("levels", {}) and "1D" not in got.get("rsi", {})
    #: THE HOURS TOO (review of 1bbe5956): the 1h and 12h series are cut, their break said
    assert "series|1h" in why and "series|12h" in why
    assert "volatility_x" not in got
    #: 4H HAS MORE THAN 50 CANDLES SINCE THE BREAK: read on them alone, never on the old scale
    first = INSIDE // H4 * H4 + H4 if inside else SPLIT + H4
    after = [k for k in series("4h", end=NOW, n=mf.keep("4h")) if first <= k["t"] and k["t"] + H4 <= NOW // H4 * H4]
    assert "series|4h" in why and readings.trend(got, "4h") is not None
    assert D(got["levels"]["EMA 50 · 4H"]) == indicators.ema_last(after, 50)


def test_a_whole_series_and_a_real_move_are_read(tmp_path):
    """THE BREAK IS A SCALE, NOT A MOVE: a series without a break is read as before; a crypto market halving inside a
    candle (WLFI −53 % on 2026-11-28) moved, and is read; the same on a deployer's market, where shares split, is a
    break (xyz:KIOXIA, 3.1 times inside its candle of 2026-09-28)."""
    plain, plain_why = _facts(tmp_path / "plain", "AVAX", Reader())
    assert not any(k.startswith("series|") for k in plain_why) and plain["levels"]["EMA 20 · 1D"]
    moved, moved_why = _facts(tmp_path / "moved", "WLFI", SplitReader(inside=True, by=2))
    assert not any(k.startswith("series|") for k in moved_why) and moved["levels"]["EMA 20 · 1D"]
    _got, why = _facts(tmp_path / "split", "xyz:KIOXIA", SplitReader(inside=True, by=3))
    assert "series|1D" in why


#: THE CASES MEASURED ON THE PRODUCT'S DAILY CANDLES (359 markets, 2026-12-01): the previous close, the candle's open
#: and close
@pytest.mark.parametrize("coin, prev, o, c, broken", [
    ("xyz:SNDK", "753.69", "92.583", "80.844", True),    # 2026-11-20: an open 8.1 times below the close before
    ("io:SNDK", "782.87", "783.07", "93.8", True),       # 2026-11-19: the split inside the candle
    ("xyz:KIOXIA", "357.0", "356.5", "114.12", True),    # 2026-09-28: 3.1 times, inside the candle
    ("xyz:KORU", "10.335", "10.33", "6.3456", False),    # 2026-11-05: −39 %, a move
    ("io:GPRO", "1.1643", "1.1691", "1.9119", False),    # 2026-09-02: +64 %, a move
    ("WLFI", "0.21", "0.21", "0.099", False),            # a crypto market halving inside a candle: a move
    ("WLFI", "0.21", "0.14", "0.14", True),              # a crypto market opening 1.5 times below its close: a reset
])
def test_the_break_rule_on_the_measured_cases(coin, prev, o, c, broken):
    before = {"t": 0, "o": D(prev), "h": D(prev), "l": D(prev), "c": D(prev)}
    k = {"t": DAY, "o": D(o), "h": max(D(o), D(c)), "l": min(D(o), D(c)), "c": D(c)}
    assert (mf.broken(coin, [before, k]) == 1) is broken
    assert mf.broken(coin, [before]) is None
