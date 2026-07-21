#!/usr/bin/env python3
"""Dev-only: capture + trim live JSON from the free endpoints into tests/data/fixtures/.

Run once (needs network):  python3 scripts/record_fixtures.py
Not a test — keeps the default suite offline and deterministic.

If Binance geo-blocks (451/403), retry against api.binance.com / data-api.binance.vision
and record the working host in the plan.
"""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path

FIX = Path(__file__).resolve().parent.parent / "tests" / "data" / "fixtures"
FAPI = "https://fapi.binance.com"
SPOT = "https://api.binance.com"
CB = "https://api.exchange.coinbase.com"
HL = "https://api.hyperliquid.xyz/info"
UA = {"User-Agent": "openinterests/0.1"}


def _get(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.load(r)


def _post(url, body, headers=None):
    data = json.dumps(body).encode()
    h = {"Content-Type": "application/json", **(headers or {})}
    req = urllib.request.Request(url, data=data, headers=h, method="POST")
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.load(r)


def _write(name, obj):
    FIX.mkdir(parents=True, exist_ok=True)
    (FIX / name).write_text(json.dumps(obj, indent=2), encoding="utf-8")
    n = len(obj) if isinstance(obj, list) else 1
    print(f"wrote {name}  (len={n})")


def main():
    _write("binance_klines_1d.json",
           _get(f"{FAPI}/fapi/v1/klines?symbol=BTCUSDT&interval=1d&limit=60"))
    _write("binance_klines_4h.json",
           _get(f"{FAPI}/fapi/v1/klines?symbol=BTCUSDT&interval=4h&limit=18"))
    _write("binance_klines_1h.json",
           _get(f"{FAPI}/fapi/v1/klines?symbol=BTCUSDT&interval=1h&limit=48"))
    _write("binance_klines_1h_spot.json",
           _get(f"{SPOT}/api/v3/klines?symbol=BTCUSDT&interval=1h&limit=48"))
    _write("binance_oi_1d.json",
           _get(f"{FAPI}/futures/data/openInterestHist?symbol=BTCUSDT&period=1d&limit=10"))
    _write("binance_funding.json",
           _get(f"{FAPI}/fapi/v1/fundingRate?symbol=BTCUSDT&limit=10"))
    _write("coinbase_candles.json",
           _get(f"{CB}/products/BTC-USD/candles?granularity=3600", headers=UA))
    _write("hyperliquid_ctx.json",
           _post(HL, {"type": "metaAndAssetCtxs"}))


if __name__ == "__main__":
    main()
