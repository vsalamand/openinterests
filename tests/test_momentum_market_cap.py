"""Market cap and identity of Momentum Breakout Swing — mandate §1, §3bis.

Written before the module (Vincent, 2026-09-29): an EXPLICIT, verifiable
map from each Hyperliquid perpetual to its CoinGecko asset id, taken from
CoinGecko's own Hyperliquid listing, where each perpetual's ticker carries
the link of its Hyperliquid trading page and the asset's `coin_id`. No
identity from symbols or prices; an entry the source does not give is not
established, and only Vincent adds one by hand. The price is recorded as
an anomaly signal, never a threshold.

Fixtures are real answers of 2026-09-29, trimmed: the listing (BTC, JUP,
HYPE, ADA without `coin_id`, and a builder-deployed `HYNA:BTC` that is not
the main perpetual) and a Demo `coins/markets` reply for BTC and JUP.
"""
from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest

from openinterests.research.momentum_breakout import market_cap as mc
from openinterests.research.paper.market import Unavailable

FIX = Path(__file__).parent / "fixtures" / "momentum"
LISTING = json.loads((FIX / "coingecko_hyperliquid_derivatives.json").read_text())
MARKETS = json.loads((FIX / "coingecko_markets.json").read_text())
#: 2026-09-29 14:04:20 UTC, CoinGecko's `last_updated` in the fixture.
UPDATED_MS = 1_790_690_660_000
MIN_MS = 60_000


# The identity map, from the source's own listing.

def test_the_map_takes_the_coin_id_the_source_gives_each_main_perpetual():
    m = mc.identity_from_listing(LISTING, ["BTC", "JUP", "HYPE", "ADA", "DOGE"])
    assert m["map"] == {"BTC": "bitcoin", "JUP": "jupiter-exchange-solana",
                        "HYPE": "hyperliquid"}
    # ADA is listed without an asset id; DOGE is not listed at all.
    assert m["not_established"] == ["ADA", "DOGE"]


def test_a_builder_deployed_market_is_not_the_main_perpetual():
    only_hyna = {"tickers": [t for t in LISTING["tickers"] if "HYNA:" in t["trade_url"]]}
    assert mc.identity_from_listing(only_hyna, ["BTC"])["map"] == {}


def test_two_tickers_naming_two_assets_for_one_perpetual_establish_nothing():
    listing = {"tickers": LISTING["tickers"] + [dict(
        next(t for t in LISTING["tickers"] if t["trade_url"].endswith("/trade/JUP")),
        coin_id="jupiter")]}
    m = mc.identity_from_listing(listing, ["JUP"])
    assert m["map"] == {} and m["not_established"] == ["JUP"]


def test_a_manual_entry_is_explicit_and_wins_only_where_the_source_is_silent():
    identity = {"map": {"BTC": "bitcoin"}, "manual": {"ADA": {"id": "cardano",
                "by": "Vincent", "note": "listed without coin_id"}}}
    assert mc.asset_id("ADA", identity) == ("cardano", None)
    assert mc.asset_id("BTC", identity) == ("bitcoin", None)
    assert mc.asset_id("DOGE", identity) == (None, "identity not established")


def test_the_source_changing_its_answer_excludes_the_instrument():
    identity = {"map": {"JUP": "jupiter"}, "manual": {}}
    live = mc.identity_from_listing(LISTING, ["JUP"])
    assert mc.asset_id("JUP", identity, live=live) == (None, "identity changed at the source")


# The market cap at the scan.

def test_market_caps_are_read_with_their_update_instant_and_price():
    caps = mc.read_caps(["bitcoin", "jupiter-exchange-solana"], key="k",
                        get=lambda url, headers: MARKETS)
    assert caps["jupiter-exchange-solana"] == {
        "market_cap": Decimal("1086658399"), "updated_ms": UPDATED_MS,
        "price": Decimal("0.327152")}


def test_the_key_travels_in_the_demo_header_and_never_in_the_url():
    seen = {}

    def get(url, headers):
        seen["url"], seen["headers"] = url, headers
        return MARKETS
    mc.read_caps(["bitcoin"], key="secret-demo-key", get=get)
    assert seen["headers"] == {"x-cg-demo-api-key": "secret-demo-key"}
    assert "secret-demo-key" not in seen["url"]


def test_a_failed_read_is_unavailable_and_does_not_show_the_key():
    def boom(url, headers):
        raise OSError(f"refused for {headers}")
    with pytest.raises(Unavailable) as err:
        mc.read_caps(["bitcoin"], key="secret-demo-key", get=boom)
    assert "secret-demo-key" not in str(err.value)


def caps():
    return mc.read_caps(["bitcoin", "jupiter-exchange-solana"], key="k",
                        get=lambda url, headers: MARKETS)


def test_a_fresh_market_cap_is_the_value():
    got = mc.market_cap_for("jupiter-exchange-solana", caps(), t_ms=UPDATED_MS + 59 * MIN_MS)
    assert got == (Decimal("1086658399"), None)


def test_a_market_cap_older_than_an_hour_is_stale():
    got = mc.market_cap_for("jupiter-exchange-solana", caps(), t_ms=UPDATED_MS + 61 * MIN_MS)
    assert got == (None, "market cap stale")


def test_an_asset_the_source_does_not_return_has_no_market_cap():
    assert mc.market_cap_for("cardano", caps(), t_ms=UPDATED_MS) == (None, "market cap not found")


def test_the_price_gap_is_recorded_as_a_signal_not_a_verdict():
    # CoinGecko 0.327152 against a mark of 0.3272: a fraction, no threshold.
    gap = mc.price_gap("jupiter-exchange-solana", caps(), mark=Decimal("0.3272"))
    assert gap == Decimal("0.327152") / Decimal("0.3272") - 1


def test_the_versioned_map_is_explicit_and_consistent():
    doc = json.loads(mc.IDENTITY_PATH.read_text())
    assert doc["source"] == mc.LISTING_URL
    assert all(isinstance(v, str) and v for v in doc["map"].values())
    assert not set(doc["map"]) & set(doc["manual"])
    assert not set(doc["not_established"]) & (set(doc["map"]) | set(doc["manual"]))
    assert all(e["by"] == "Vincent" for e in doc["manual"].values())
    assert doc["map"]["BTC"] == "bitcoin" and doc["map"]["HYPE"] == "hyperliquid"
