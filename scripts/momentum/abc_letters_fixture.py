#!/usr/bin/env python3
"""THE A·B·C LETTERS' FIXTURE (Strategy Builder v3 mandate §1ter, lot 7): for each rules-v3 plan
of a store copy, its three pivots (price, 4h candle start) and Hyperliquid's 1h and 15m candles
of each pivot's 4h window — what the chart draws the letters on.

    python3 scripts/momentum/abc_letters_fixture.py <plans-dir>
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "momentum" / "abc_letters.json"
H4 = 14_400_000


def _ms(iso: str) -> int:
    return int(datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp() * 1000)


def _get(coin, iv, start, end):
    body = {"type": "candleSnapshot", "req": {"coin": coin, "interval": iv, "startTime": start, "endTime": end}}
    req = urllib.request.Request("https://api.hyperliquid.xyz/info", json.dumps(body).encode(), {"Content-Type": "application/json"})
    time.sleep(0.5)
    with urllib.request.urlopen(req, timeout=30) as r:
        return [{"time": k["t"] // 1000, "high": float(k["h"]), "low": float(k["l"])} for k in json.load(r)]


def main(plans_dir: str):
    out = []
    for p in sorted(Path(plans_dir).glob("*.json")):
        s = json.loads(p.read_text()).get("signal") or {}
        if s.get("timeframe") != "4h":
            continue
        f = json.loads(p.read_text())
        abc = [{"name": n, "price": float(s[k]), "time": _ms(s[k + "_at"]) // 1000}
               for n, k in (("A", "origin"), ("B", "entry"), ("C", "low"))]
        bars = {}
        for iv in ("1h", "15m"):
            got = []
            for m in abc:
                got += _get(f["instrument"], iv, m["time"] * 1000, m["time"] * 1000 + H4 - 1)
            bars[iv] = sorted({b["time"]: b for b in got}.values(), key=lambda b: b["time"])
        out.append({"plan_id": f["plan_id"], "abc": abc, "bars": bars})
    OUT.write_text(json.dumps(out, separators=(",", ":")) + "\n")
    print(OUT, len(out))


if __name__ == "__main__":
    main(sys.argv[1])
