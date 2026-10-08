#!/usr/bin/env python3
"""THE FREE EMA PERIOD'S CROSS-CHECK (Strategy Builder v3 mandate §4.2): on the very candles
of the timeframes fixture (`pine_crosscheck.py`, no new read), TradingView's `ta.ema` at
periods outside 21/50/200 — 7 and 34 — computed by PineTS.

    NODE=…/bin/node PINETS_DIR=…/dir-with-node_modules python3 scripts/strategies/pine_ema_free.py
"""
from __future__ import annotations

import gzip
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))
import pine_crosscheck as pc  # noqa: E402

FIXTURE = HERE.parents[2] / "tests" / "fixtures" / "strategies"
PERIODS = (7, 34)


def main():
    f = json.loads(gzip.open(FIXTURE / "timeframes.json.gz").read())
    now, signal, judged = f["read_ms"], f["signal_ms"], {}
    for coin, raw in f["raw"].items():
        for iv in ("15m", "1h", "12h"):
            judged[f"{coin}|{iv}"] = raw[iv][-pc.WINDOW:]
        judged[f"{coin}|4h"] = [k for k in raw["4h"] if k[0] <= signal][-pc.WINDOW:]
        judged[f"{coin}|1D"] = [k for k in raw["1d"] if k[0] + pc.DAY <= signal][-pc.WINDOW:]
        judged[f"{coin}|1W"] = pc._weeks(raw["1d"], signal)[-pc.WINDOW:]
    script = HERE.with_suffix(".mjs")
    with tempfile.TemporaryDirectory(dir=os.environ["PINETS_DIR"]) as tmp:
        shutil.copy(script, Path(tmp) / "run.mjs")
        (Path(tmp) / "in.json").write_text(json.dumps(judged))
        subprocess.run([os.environ["NODE"], "run.mjs", "in.json", "out.json"], cwd=tmp, check=True)
        out = json.loads((Path(tmp) / "out.json").read_text())
    (FIXTURE / "ema_free.json").write_text(json.dumps({"periods": list(PERIODS), "pine": out}, indent=0, sort_keys=True) + "\n")
    print({k: v for k, v in list(out.items())[:2]})


if __name__ == "__main__":
    main()
