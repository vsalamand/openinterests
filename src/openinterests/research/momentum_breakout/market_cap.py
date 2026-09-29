"""MARKET CAP AND IDENTITY — Momentum Breakout Swing, mandate §1 and §3bis.

IDENTITY, EXPLICIT AND VERIFIABLE (Vincent, 2026-09-29). CoinGecko lists
Hyperliquid's perpetuals itself (`/derivatives/exchanges/hyperliquid`,
public): each ticker carries the link of its Hyperliquid trading page and
the asset's `coin_id`. `identity_from_listing` keeps, for each main
perpetual (`https://app.hyperliquid.xyz/trade/<COIN>`, not a
builder-deployed `DEX:COIN` market), the one `coin_id` the source gives. A
perpetual the source lists without an id, with two ids, or not at all is
NOT ESTABLISHED; only Vincent adds a manual entry. The map is a versioned
file (`identity.json`); at a scan, the live listing is read again and an
id that changed at the source excludes the instrument. No identity is
inferred from a symbol or a price; the price gap is recorded as an anomaly
signal, with no threshold.

MARKET CAP. CoinGecko Demo `coins/markets`, the key in the
`x-cg-demo-api-key` header only, never in a URL, a log or an error. A
market cap updated more than 60 minutes before the decision instant is
stale; an asset the source does not return has none.
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from openinterests.research.paper.market import Unavailable

BASE = "https://api.coingecko.com/api/v3"
LISTING_URL = f"{BASE}/derivatives/exchanges/hyperliquid?include_tickers=unexpired"
TRADE_PREFIX = "https://app.hyperliquid.xyz/trade/"
KEY_VARIABLE = "COINGECKO_API_KEY"
STALE_MS = 60 * 60 * 1000
PER_PAGE = 250
IDENTITY_PATH = Path(__file__).with_name("identity.json")


def load_identity(path=IDENTITY_PATH) -> dict:
    return json.loads(Path(path).read_text())


def get_json(url: str, headers: dict, *, timeout: float = 20):
    req = urllib.request.Request(url, headers={"Accept": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


def identity_from_listing(listing: dict, coins: list) -> dict:
    """{"map": {coin: coin_id}, "not_established": [coin, …]} for `coins`."""
    ids = {}
    for t in listing.get("tickers") or []:
        url = t.get("trade_url") or ""
        if t.get("contract_type") != "perpetual" or not url.startswith(TRADE_PREFIX):
            continue
        coin = url[len(TRADE_PREFIX):]
        if ":" in coin or "/" in coin:
            continue
        ids.setdefault(coin, set()).add(t.get("coin_id"))
    mapped, missing = {}, []
    for coin in coins:
        found = ids.get(coin, set())
        if len(found) == 1 and None not in found:
            mapped[coin] = next(iter(found))
        else:
            missing.append(coin)
    return {"map": mapped, "not_established": sorted(missing)}


def read_listing(get=get_json) -> dict:
    try:
        listing = get(LISTING_URL, {})
    except Exception as exc:                            # noqa: BLE001
        raise Unavailable(f"CoinGecko listing: {type(exc).__name__}") from None
    if not isinstance(listing, dict) or not isinstance(listing.get("tickers"), list):
        raise Unavailable("CoinGecko listing: answer not understood")
    return listing


def asset_id(coin: str, identity: dict, *, live: "dict | None" = None) -> tuple:
    """(coin_id, None) or (None, reason). `live` is the listing read at the scan."""
    manual = (identity.get("manual") or {}).get(coin)
    if manual is not None:
        return manual["id"], None
    cid = (identity.get("map") or {}).get(coin)
    if cid is None:
        return None, "identity not established"
    if live is not None and coin in live["map"] and live["map"][coin] != cid:
        return None, "identity changed at the source"
    return cid, None


def _ms(text) -> int:
    return int(datetime.fromisoformat(str(text).replace("Z", "+00:00")).timestamp() * 1000)


def read_caps(asset_ids: list, *, key: str, get=get_json) -> dict:
    """{coin_id: {market_cap, updated_ms, price}} for the ids CoinGecko returns."""
    out = {}
    for i in range(0, len(asset_ids), PER_PAGE):
        chunk = asset_ids[i:i + PER_PAGE]
        url = f"{BASE}/coins/markets?" + urllib.parse.urlencode(
            {"vs_currency": "usd", "ids": ",".join(chunk), "per_page": PER_PAGE})
        try:
            answer = get(url, {"x-cg-demo-api-key": key})
        except Exception as exc:                        # noqa: BLE001
            raise Unavailable(f"CoinGecko markets: {type(exc).__name__}") from None
        if not isinstance(answer, list):
            raise Unavailable("CoinGecko markets: answer not understood")
        for row in answer:
            try:
                cap, price = Decimal(str(row["market_cap"])), Decimal(str(row["current_price"]))
                out[row["id"]] = {"market_cap": cap, "updated_ms": _ms(row["last_updated"]),
                                  "price": price}
            except (KeyError, TypeError, ValueError, InvalidOperation):
                continue                                 # unreadable: not returned
    return out


def market_cap_for(cid: str, caps: dict, *, t_ms: int) -> tuple:
    row = caps.get(cid)
    if row is None or row["market_cap"] <= 0:
        return None, "market cap not found"
    if t_ms - row["updated_ms"] > STALE_MS:
        return None, "market cap stale"
    return row["market_cap"], None


def price_gap(cid: str, caps: dict, *, mark: Decimal) -> "Decimal | None":
    row = caps.get(cid)
    if row is None or not mark:
        return None
    return row["price"] / mark - 1
