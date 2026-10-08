#!/usr/bin/env python3
"""THE CANDLE INDICATORS' CROSS-CHECK FIXTURE (Strategy Builder v2 mandate §7.2): BTC, AVAX
and TAO candles read once from Hyperliquid on 15m, 1h, 4h, 12h and 1d; on each timeframe
the closed candles the evaluator judges (the same rules: intraday closed by the read
instant, 4h by the 4h close, Daily and ISO weeks by the 4h close, the last 300); and
TradingView's RSI 14, EMA 21/50/200 and ADX 14 on those candles, computed by PineTS.

    NODE=…/bin/node PINETS_DIR=…/dir-with-node_modules python3 scripts/strategies/pine_crosscheck.py
"""
from __future__ import annotations

import gzip
import json
import os
import shutil
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve()
OUT = HERE.parents[2] / "tests" / "fixtures" / "strategies" / "timeframes.json.gz"
STEP = {"15m": 900_000, "1h": 3_600_000, "4h": 14_400_000, "12h": 43_200_000, "1d": 86_400_000}
COUNT = {"15m": 302, "1h": 302, "4h": 302, "12h": 302, "1d": 420}
DAY, H4, WINDOW = 86_400_000, 14_400_000, 300


def _get(coin, iv, now):
    body = {"type": "candleSnapshot", "req": {"coin": coin, "interval": iv, "startTime": now - COUNT[iv] * STEP[iv], "endTime": now}}
    req = urllib.request.Request("https://api.hyperliquid.xyz/info", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return [[k["t"], k["o"], k["h"], k["l"], k["c"], k["v"]] for k in json.load(r)]


def _weeks(daily, signal):
    weeks = {}
    for k in daily:
        if k[0] + DAY <= signal:
            weeks.setdefault(k[0] - ((k[0] // DAY + 3) % 7) * DAY, []).append(k)
    return [[t, w[0][1], str(max(float(k[2]) for k in w)), str(min(float(k[3]) for k in w)), w[-1][4],
             str(sum(float(k[5]) for k in w))] for t, w in sorted(weeks.items()) if len(w) == 7]


def main():
    now = int(time.time() * 1000)
    signal = now // H4 * H4 - H4
    raw, judged = {}, {}
    for coin in ("BTC", "AVAX", "TAO"):
        raw[coin] = {iv: [k for k in _get(coin, iv, now) if k[0] + STEP[iv] <= now] for iv in STEP}
        for iv in ("15m", "1h", "12h"):
            judged[f"{coin}|{iv}"] = raw[coin][iv][-WINDOW:]
        judged[f"{coin}|4h"] = [k for k in raw[coin]["4h"] if k[0] <= signal][-WINDOW:]
        judged[f"{coin}|1D"] = [k for k in raw[coin]["1d"] if k[0] + DAY <= signal][-WINDOW:]
        judged[f"{coin}|1W"] = _weeks(raw[coin]["1d"], signal)[-WINDOW:]
    with tempfile.TemporaryDirectory(dir=os.environ["PINETS_DIR"]) as tmp:
        shutil.copy(HERE.with_suffix(".mjs"), Path(tmp) / "run.mjs")
        (Path(tmp) / "in.json").write_text(json.dumps(judged))
        subprocess.run([os.environ["NODE"], "run.mjs", "in.json", "out.json"], cwd=tmp, check=True)
        pine = json.loads((Path(tmp) / "out.json").read_text())
    OUT.write_bytes(gzip.compress(json.dumps({"read_ms": now, "signal_ms": signal, "raw": raw, "pine": pine},
                                             separators=(",", ":")).encode(), mtime=0))
    print(OUT, {k: len(v) for k, v in judged.items()})


if __name__ == "__main__":
    main()
