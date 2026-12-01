"""WHICH SPOT MARKET READS WHICH HYPERLIQUID CONTRACT (swing product mandate, lot 5).

Two versioned lists, never a live search: `binance_spot.json` (Binance spot, `<COIN>USDT`, or
`<COIN>USDC` where it is the only quote) and `coinbase_usd.json` (Coinbase, `<COIN>-USD`, or
`<COIN>-USDC` where it is the only quote). Both are written by `scripts/spot/spot_lists.py` from
the first-market contracts of Hyperliquid: a contract is mapped when the venue trades the pair
and its last price, times the contract's scale (1 000 for Hyperliquid's k-prefixed thousands),
agrees with Hyperliquid's mark within 2 % — the same ticker naming another asset is left out.
A contract on no list reads « not covered by Binance/Coinbase »: other dexes (`xyz:`, `para:`…)
never are, by nature.
"""
from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

SCHEMA = "openinterests-spot-list/1"
GAP = Decimal("0.02")
#: venue key → (the name said wherever a measure is, the list's file)
VENUES = {"binance-spot": ("Binance spot", "binance_spot.json"),
          "coinbase": ("Coinbase", "coinbase_usd.json")}
NOT_COVERED = "not covered by Binance/Coinbase"
_HERE = Path(__file__).parent


def candidates(venue: str, coin: str) -> list:
    """[(pair, scale)] tried in order for a first-market contract."""
    base, scale = (coin[1:], 1000) if coin[:1] == "k" and coin[1:2].isupper() else (coin, 1)
    if venue == "binance-spot":
        return [(f"{base}USDT", scale), (f"{base}USDC", scale)]
    return [(f"{base}-USD", scale), (f"{base}-USDC", scale)]


def match(venue: str, marks: dict, prices: dict) -> "tuple[dict, list]":
    """({coin: [pair, scale]}, unmapped coins) from Hyperliquid's marks and the venue's last prices
    of its trading pairs."""
    symbols, left = {}, []
    for coin, mark in sorted(marks.items()):
        found = next(([pair, scale] for pair, scale in candidates(venue, coin)
                      if pair in prices and abs(Decimal(prices[pair]) * scale / Decimal(mark) - 1) <= GAP), None)
        if found:
            symbols[coin] = found
        else:
            left.append(coin)
    return symbols, left


def load(venue: str, here: Path = _HERE) -> dict:
    return json.loads((here / VENUES[venue][1]).read_text(encoding="utf-8"))


LISTS = {venue: load(venue) for venue in VENUES}


def source(coin: str, venue: str) -> "tuple | None":
    """(pair, scale) of a contract on a venue, from the versioned list; None when absent."""
    found = LISTS[venue]["symbols"].get(coin)
    return None if found is None else (found[0], found[1])


def facts_source(coin: str, venue: str) -> "tuple | None":
    """(pair, scale) as Markets' facts pass reads it: the versioned list, then its Markets' section — HIP-3 markets
    mapped by the instrument (framing 83 §6 step 1 bis: `xyz:EUR` by EURUSDT), read by that pass alone."""
    found = source(coin, venue)
    if found is not None:
        return found
    got = ((LISTS[venue].get("markets") or {}).get("symbols") or {}).get(coin)
    return None if got is None else (got[0], got[1])


def sources(coin: str) -> dict:
    """{venue: (pair, scale)} of every venue that covers the contract."""
    return {venue: s for venue in VENUES if (s := source(coin, venue)) is not None}


def coverage(coin: str) -> str:
    """« Binance spot BTCUSDT · Coinbase BTC-USD », or « not covered by Binance/Coinbase »."""
    found = sources(coin)
    return " · ".join(f"{VENUES[v][0]} {pair}" for v, (pair, _) in found.items()) if found else NOT_COVERED
