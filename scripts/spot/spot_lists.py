#!/usr/bin/env python3
"""THE VERSIONED SPOT LISTS (swing product mandate, lot 5): every Hyperliquid first-market contract
mapped to its Binance spot pair and to its Coinbase pair, by `spot.lists.match` — the pair traded,
its last price within 2 % of Hyperliquid's mark. Public reads, no key; written once, read by the
collector; never a live search.

    python3 scripts/spot/spot_lists.py <version>

MARKETS' SECTION (framing 83, `openinterests-reviews/83-couverture-flux/ETAT.md` §6 step 1 bis; Vincent's O73): the
HIP-3 dexes' markets Binance spot reads by the instrument both venues publish — a crypto whose Binance base asset is its
coin, an FX market whose Hyperliquid display name is its pair against the dollar (« EURUSD » → EURUSDT, base EUR) —,
the price within 2 % a control; read by Markets' facts pass alone (`lists.facts_source`), written beside the list,
which it never changes:

    python3 scripts/spot/spot_lists.py markets <version>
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


def hip3_match(notes: dict, marks: dict, info: dict, prices: dict) -> "tuple[dict, dict, dict]":
    """`({coin: [pair, 1]}, {coin: proofs}, {coin: why})` for the HIP-3 markets (`marks`, `{coin: mark}`), from
    Hyperliquid's annotations (`notes`, `{coin: {category, displayName}}`) and Binance spot's `exchangeInfo` symbols
    (`info`, `{pair: {baseAsset, quoteAsset, status}}`) and last prices — the instrument first, the price a control."""
    from decimal import Decimal
    symbols, proofs, left = {}, {}, {}
    for coin, mark in sorted(marks.items()):
        note = notes.get(coin) or {}
        cat, display, name = note.get("category"), note.get("displayName") or "", coin.split(":")[-1]
        if cat == "fx" and display.endswith("USD") and len(display) == 6:
            base = display[:3]
        elif cat == "crypto":
            base = name
        else:
            continue
        pair = f"{base}USDT"
        got = info.get(pair)
        if not got or got.get("status") != "TRADING" or (got.get("baseAsset"), got.get("quoteAsset")) != (base, "USDT"):
            left[coin] = f"Binance spot trades no {base}/USDT pair"
            continue
        gap = abs(Decimal(prices[pair]) / Decimal(mark) - 1) if pair in prices else None
        if gap is None or gap > lists.GAP:
            left[coin] = "price not read" if gap is None else f"prices {gap * 100:.2f} % apart (control: 2 %)"
            continue
        symbols[coin] = [pair, 1]
        proofs[coin] = {"hyperliquid": {"category": cat, **({"displayName": display} if display else {})},
                        "binance": {"symbol": pair, "baseAsset": base, "quoteAsset": "USDT"}, "gap_pct": f"{gap * 100:.2f}"}
    return symbols, proofs, left


def markets(version: int):
    """MARKETS' SECTION of Binance spot's list (`binance_spot.json`), its strategies' part untouched."""
    notes = dict(_get(HL, {"type": "perpConciseAnnotations"}))
    marks_ = {}
    for d in _get(HL, {"type": "perpDexs"}):
        if not d:
            continue
        meta, ctxs = _get(HL, {"type": "metaAndAssetCtxs", "dex": d["name"]})
        marks_.update({a["name"]: c["markPx"] for a, c in zip(meta["universe"], ctxs) if not a.get("isDelisted")})
    info = {s["symbol"]: s for s in _get("https://data-api.binance.vision/api/v3/exchangeInfo")["symbols"]}
    symbols, proofs, left = hip3_match(notes, marks_, info, prices("binance-spot"))
    out = lists._HERE / lists.VENUES["binance-spot"][1]
    doc = json.loads(out.read_text(encoding="utf-8"))
    head = {k: v for k, v in doc.items() if k not in ("unmapped", "symbols", "markets")}
    section = {"version": version, "built_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "method": "HIP-3 dexes' markets → Binance spot <BASE>USDT, BASE the coin (crypto) or the base currency "
                         "of Hyperliquid's display name (FX), status TRADING, last price within 2 % (a control); read by "
                         "Markets' facts pass alone",
               "symbols": symbols, "proofs": proofs, "excluded": left}
    text = layout(head, doc["unmapped"], doc["symbols"])
    out.write_text(text[:-3] + ',\n "markets": ' + json.dumps(section, ensure_ascii=False) + "\n}\n", encoding="utf-8")
    print(out, len(symbols), "mapped in Markets' section")


def main(version: int):
    hl = marks()
    for venue in lists.VENUES:
        symbols, left = lists.match(venue, hl, prices(venue))
        print(write(venue, version, symbols, left), len(symbols), "mapped,", len(left), "left")


if __name__ == "__main__":
    if sys.argv[1:2] == ["markets"]:
        markets(int(sys.argv[2]))
    else:
        main(int(sys.argv[1]))
