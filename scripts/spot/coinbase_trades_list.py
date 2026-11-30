#!/usr/bin/env python3
"""THE VERSIONED, COSTED LIST OF COINBASE PRODUCTS WHOSE TRADES ARE COLLECTED (swing product mandate,
lot 5, §0bis.3): the taker side on Coinbase exists only in its trades, so a continuous collector reads
them from now on, never a massive backfill, for the products of this list only.

THE RULE: a Hyperliquid first-market contract mapped to Coinbase by `coinbase_usd.json` (so a market
the six swing candidates can trade, whichever they are — never a list of the test strategies), whose
Coinbase 24-hour dollar volume is at least MIN_USD. Measured per product, from one public page of the
latest 1 000 trades and the 24-hour volume: trades per hour, pages per day (1 000 trades a page), the
polling interval that keeps one page per poll (5 to 60 minutes), requests per day, and the disk per day
(hourly aggregates only, 24 one-hour and 6 four-hour lines; the trades themselves are not kept).

    python3 scripts/spot/coinbase_trades_list.py <version>

A NEW VERSION ADDS, NEVER DROPS (framing 83, `openinterests-reviews/83-couverture-flux/ETAT.md` §6 step 1 bis): every
product the previous version collects is kept — its store's series go on, a market's CVD never loses its history to a
quieter day —, unchanged with its measured cost and polling interval; the contracts below the rule then and over it
now are added, each measured (WLFI and SKY on 2026-11-30).
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.market.spot import lists  # noqa: E402

MIN_USD = 1_000_000
PAGE = 1000
#: bytes per stored day: 24 one-hour and 6 four-hour lines, one gzip member per write — 5 943 bytes
#: measured with `spot.store` on 2026-10-13 for BTC-USD's widest numbers
DISK_PER_DAY = 6_000
OUT = lists._HERE / "coinbase_trades.json"


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "openinterests"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def _t(text: str) -> float:
    return datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()


def cost(trades_per_hour: float) -> dict:
    """What collecting one product costs: pages and requests per day, its polling interval, disk."""
    every = int(max(5, min(60, 0.5 * PAGE / max(trades_per_hour, 1e-9) * 60)) // 5 * 5)
    pages = trades_per_hour * 24 / PAGE
    return {"trades_per_hour": round(trades_per_hour), "pages_per_day": round(pages, 1),
            "every_minutes": every, "requests_per_day": round(max(pages, 24 * 60 / every)),
            "disk_bytes_per_day": DISK_PER_DAY}


def main(version: int):
    volume = {p["product_id"]: float(p.get("approximate_quote_24h_volume") or 0) for p in
              _get("https://api.coinbase.com/api/v3/brokerage/market/products?product_type=SPOT")["products"]}
    products, left = {}, {}
    kept = json.loads(OUT.read_text(encoding="utf-8"))["products"] if OUT.exists() else {}
    for coin, (pair, _) in lists.LISTS["coinbase"]["symbols"].items():
        usd = volume.get(pair, 0.0)
        if coin in kept:
            products[coin] = kept[coin]
            continue
        if usd < MIN_USD:
            left[coin] = round(usd)
            continue
        page = _get(f"https://api.exchange.coinbase.com/products/{pair}/trades?limit={PAGE}")
        hours = max(_t(page[0]["time"]) - _t(page[-1]["time"]), 1.0) / 3600
        products[coin] = {"product": pair, "usd_24h": round(usd), **cost(len(page) / hours)}
        time.sleep(0.25)
    totals = {k: round(sum(p[k] for p in products.values()), 1)
              for k in ("pages_per_day", "requests_per_day", "disk_bytes_per_day")}
    doc = {"schema": "openinterests-coinbase-trades/1", "version": version,
           "built_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "rule": f"coinbase_usd.json contracts with a Coinbase 24h volume ≥ ${MIN_USD:,}, and every product of the "
                   f"version before (never dropped); measured on the latest {PAGE} trades of each product",
           "totals": {"products": len(products), **totals}, "left_below_volume": left, "products": products}
    body = ",\n".join(f"  {json.dumps(c)}: {json.dumps(v)}" for c, v in products.items())
    head = json.dumps({k: v for k, v in doc.items() if k not in ("products", "left_below_volume")}, indent=1,
                      ensure_ascii=False)
    OUT.write_text(head[:-2] + f',\n "left_below_volume": {json.dumps(left)},\n "products": {{\n' + body
                   + "\n }\n}\n", encoding="utf-8")
    print(OUT, doc["totals"])


if __name__ == "__main__":
    main(int(sys.argv[1]))
