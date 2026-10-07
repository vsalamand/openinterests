#!/usr/bin/env python3
"""THE DIVERGENCE GOLDEN CASES' INPUTS (mandate §7), read once from public endpoints and
committed: TAO, AVAX and SUI 4h candles from Hyperliquid (high, low, close) and the same
4h klines from Binance USDⓈ-M (taker buy base volume, volume), 2026-07-01 00:00 UTC to the
candles closed by 2026-10-07 12:00 UTC.

    python3 scripts/strategies/divergence_fixtures.py
"""
from __future__ import annotations

import gzip
import json
import urllib.request
from pathlib import Path

START, END = 1782864000000, 1791374400000              # 2026-07-01 00:00, 2026-10-07 12:00 UTC
H4 = 4 * 3_600_000
OUT = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "strategies" / "divergence.json.gz"
PAIRS = {"TAO": "TAOUSDT", "AVAX": "AVAXUSDT", "SUI": "SUIUSDT"}


def _post(body):
    req = urllib.request.Request("https://api.hyperliquid.xyz/info", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def main():
    out = {"start_ms": START, "end_ms": END, "hyperliquid": {}, "binance_usdm": {}}
    for coin, symbol in PAIRS.items():
        rows = _post({"type": "candleSnapshot", "req": {"coin": coin, "interval": "4h", "startTime": START, "endTime": END}})
        out["hyperliquid"][coin] = [[k["t"], k["h"], k["l"], k["c"]] for k in rows if k["t"] + H4 <= END]
        url = (f"https://fapi.binance.com/fapi/v1/klines?symbol={symbol}&interval=4h&startTime={START}"
               f"&endTime={END - 1}&limit=1500")
        with urllib.request.urlopen(url, timeout=20) as r:
            out["binance_usdm"][symbol] = [[k[0], k[9], k[5]] for k in json.load(r) if k[0] + H4 <= END]
    OUT.write_bytes(gzip.compress(json.dumps(out, separators=(",", ":")).encode(), mtime=0))
    print(OUT, {c: len(v) for c, v in out["hyperliquid"].items()})


if __name__ == "__main__":
    main()
