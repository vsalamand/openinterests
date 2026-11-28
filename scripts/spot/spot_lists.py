#!/usr/bin/env python3
"""THE VERSIONED SPOT LISTS (swing product mandate, lot 5): every Hyperliquid first-market contract
mapped to its Binance spot pair and to its Coinbase pair, by `spot.lists.match` — the pair traded,
its last price within 2 % of Hyperliquid's mark. Public reads, no key; written once, read by the
collector; never a live search.

    python3 scripts/spot/spot_lists.py <version>
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.market.spot import lists  # noqa: E402

HL = "https://api.hyperliquid.xyz/info"
METHOD = {
    "binance-spot": "Hyperliquid first-market contract → Binance spot <COIN>USDT, else <COIN>USDC (<COIN> without "
                    "the k of Hyperliquid's thousands, scale 1000), status TRADING, last price × scale within 2 % "
                    "of Hyperliquid's mark",
    "coinbase": "Hyperliquid first-market contract → Coinbase <COIN>-USD, else <COIN>-USDC (<COIN> without the k of "
                "Hyperliquid's thousands, scale 1000), status online and not disabled, last price × scale within "
                "2 % of Hyperliquid's mark",
}


def _get(url, body=None):
    req = urllib.request.Request(url, json.dumps(body).encode() if body else None,
                                 {"Content-Type": "application/json", "User-Agent": "openinterests"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def marks() -> dict:
    meta, ctxs = _get(HL, {"type": "metaAndAssetCtxs"})
    return {a["name"]: c["markPx"] for a, c in zip(meta["universe"], ctxs) if not a.get("isDelisted")}


def prices(venue: str) -> dict:
    if venue == "binance-spot":
        trading = {s["symbol"] for s in _get("https://data-api.binance.vision/api/v3/exchangeInfo")["symbols"]
                   if s["status"] == "TRADING"}
        return {p["symbol"]: p["price"] for p in _get("https://data-api.binance.vision/api/v3/ticker/price")
                if p["symbol"] in trading}
    products = _get("https://api.coinbase.com/api/v3/brokerage/market/products?product_type=SPOT")["products"]
    return {p["product_id"]: p["price"] for p in products
            if p["status"] == "online" and not p["trading_disabled"] and not p["is_disabled"] and p["price"]}


def write(venue: str, version: int, symbols: dict, left: list) -> Path:
    head = {"schema": lists.SCHEMA, "venue": venue, "version": version,
            "built_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "method": METHOD[venue]}
    out = lists._HERE / lists.VENUES[venue][1]
    out.write_text(layout(head, left, symbols), encoding="utf-8")
    return out


def layout(head: dict, left: list, symbols: dict) -> str:
    """The list's text: the header, the unmapped on one line, five contracts per line."""
    pairs = [f"{json.dumps(c)}: {json.dumps(v)}" for c, v in symbols.items()]
    body = ",\n".join("  " + ", ".join(pairs[i:i + 5]) for i in range(0, len(pairs), 5))
    return (json.dumps(head, indent=1, ensure_ascii=False)[:-2] + f',\n "unmapped": {json.dumps(left)},'
            + '\n "symbols": {\n' + body + "\n }\n}\n")


def main(version: int):
    hl = marks()
    for venue in lists.VENUES:
        symbols, left = lists.match(venue, hl, prices(venue))
        print(write(venue, version, symbols, left), len(symbols), "mapped,", len(left), "left")


if __name__ == "__main__":
    main(int(sys.argv[1]))
