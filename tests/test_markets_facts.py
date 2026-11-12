"""MARKETS' HOURLY FACTS PASS (manual trade process mandate §1.5, lot 3): the indicators are what the Builder's judge
gives for its criterion on the market's candles, the changes and sums the last N closed hours (D5, lot L2:
`tests/test_markets_windows.py`); the candles kept per market and interval, read again from their tail only; a
value not read is absent with its reason, never zero."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.research.momentum_breakout import candles as cd
from openinterests.research.strategies import evaluate as ev
from openinterests.research.strategies import markets_facts as mf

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
    #: THE HOURS KEPT LONGER (Trade Ideas mandate §5.5, VWAP 30D): up to `keep("1h")`, never more
    assert len(mf.kept(tmp_path, "AVAX", "1h", now_ms=NOW, read=read)) <= mf.keep("1h") and len(read.calls) == 1
    assert mf.keep("4h") == mf.KEEP and mf.keep("1h") == 721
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
