#!/usr/bin/env python3
"""THE VERSIONED LIST OF BINANCE USDⓈ-M EQUIVALENTS (mandate §7): each Hyperliquid contract
of the first market mapped to the Binance USDⓈ-M perpetual of the same asset — `<COIN>USDT`,
or `1000<COIN>USDT` for Hyperliquid's k-prefixed thousands — kept only when Binance trades
it and both marks agree within 2 %. Written once, read by the editor; never a live search.

    python3 scripts/strategies/binance_usdm_map.py <version>
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from decimal import Decimal
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "src" / "openinterests" / "research" / "strategies" / "binance_usdm.json"
GAP = Decimal("0.02")


def _get(url, body=None):
    req = urllib.request.Request(url, json.dumps(body).encode() if body else None, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def main(version: int):
    meta, ctxs = _get("https://api.hyperliquid.xyz/info", {"type": "metaAndAssetCtxs"})
    trading = {s["symbol"] for s in _get("https://fapi.binance.com/fapi/v1/exchangeInfo")["symbols"]
               if s["status"] == "TRADING" and s["contractType"] == "PERPETUAL" and s["quoteAsset"] == "USDT"}
    marks = {m["symbol"]: Decimal(m["markPrice"]) for m in _get("https://fapi.binance.com/fapi/v1/premiumIndex")}
    symbols, left = {}, []
    for asset, ctx in zip(meta["universe"], ctxs):
        if asset.get("isDelisted"):
            continue
        coin = asset["name"]
        tries = ([f"1000{coin[1:]}USDT"] if coin.startswith("k") else []) + [f"{coin}USDT"]
        found = next((s for s in tries if s in trading and s in marks), None)
        if found and abs(marks[found] / Decimal(ctx["markPx"]) - 1) <= GAP:
            symbols[coin] = found
        else:
            left.append(coin)
    doc = {"schema": "openinterests-binance-usdm/1", "version": version,
           "built_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "method": "Hyperliquid first-market contract → Binance USDⓈ-M <COIN>USDT (1000<COIN>USDT for k-prefixed), "
                     "trading as a USDT perpetual, marks within 2 %",
           "unmapped": sorted(left), "symbols": dict(sorted(symbols.items()))}
    OUT.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
    print(OUT, len(symbols), "mapped,", len(left), "left")


if __name__ == "__main__":
    main(int(sys.argv[1]))
