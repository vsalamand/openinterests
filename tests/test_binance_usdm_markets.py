"""BINANCE USDⓈ-M FOR MARKETS' HIP-3 CONTRACTS, TRADFI INCLUDED (framing 83 §6 step 1; Vincent's O73, 2026-11-30): a
mapping rests on the instrument both venues publish — the kind, the listing, one unit —, the price only a control: a
contract whose price is close but whose instrument differs is refused. Markets' section is read by the facts pass alone:
the strategies' list, its name and its coverage are unchanged, and the Break / Bounce engine reads no flow."""
from __future__ import annotations

import ast
from pathlib import Path

from openinterests.market import binance as bn
from openinterests.market import markets_facts as mf
from scripts.strategies import binance_usdm_map as m

ROOT = Path(__file__).resolve().parents[1]
NVDA = {"symbol": "NVDAUSDT", "status": "TRADING", "quoteAsset": "USDT", "contractType": "TRADIFI_PERPETUAL",
        "underlyingType": "EQUITY", "baseAsset": "NVDA"}
NVDA_INDEX = [{"exchange": "binance_future", "symbol": "NVDAUSDT"},
              {"exchange": "dxfeed", "symbol": "NVDA:USLF24//uindex(USDTUSD)"},
              {"exchange": "pyth_pro", "symbol": "NVDA//uindex(USDTUSD)"}]
NVDA_DESC = "NVDA references 1 share of NVIDIA Corporation common stock (Nasdaq: NVDA), quoted in USD."


def identify(coin="xyz:NVDA", category="stocks", display="NVDA", description=NVDA_DESC, info=NVDA,
             constituents=NVDA_INDEX, hl="180.0", bn_="180.3", scale=1):
    return m.identify(coin, category=category, display=display, description=description, info=info,
                      constituents=constituents, hl_mark=hl, bn_mark=bn_, scale=scale)


def test_a_stock_is_mapped_by_its_listing_named_in_binance_s_index_with_its_proofs():
    got, why = identify()
    assert why is None
    assert got["identity"].startswith("listing code NVDA in Binance's index: dxfeed:NVDA:USLF24")
    assert got["hyperliquid"]["listing"] == "Nasdaq: NVDA" and got["binance"]["underlyingType"] == "EQUITY"
    assert got["gap_pct"] == "0.17"


def test_a_numeric_listing_is_found_with_its_zeros_and_currency():
    info = dict(NVDA, symbol="SKHYNIXUSDT", underlyingType="KR_EQUITY", baseAsset="SKHYNIX")
    got, why = identify("xyz:SKHX", display="SKHYNIX", info=info,
                        description="SKHYNIX references 1 SK hynix Inc. common share (KRX: 000660).",
                        constituents=[{"exchange": "kaiko", "symbol": "KK_RFR_A000660KRW_USD//uindex(USDTUSD)"}])
    assert why is None and "000660" in got["identity"]


def test_a_commodity_is_mapped_when_binance_s_index_reads_that_very_market():
    info = dict(NVDA, symbol="XAUUSDT", underlyingType="COMMODITY", baseAsset="XAU")
    got, why = identify("xyz:GOLD", category="commodities", display="GOLD", info=info,
                        description="GOLD references the USD spot price of 1 troy ounce of gold (XAU/USD).",
                        constituents=[{"exchange": "hyperliquid", "symbol": "xyz:GOLD//uindex(USDTUSD)"}])
    assert why is None and got["identity"] == "Binance's index reads xyz:GOLD itself (hyperliquid:xyz:GOLD)"


def test_a_close_price_never_maps_a_stock_to_a_crypto_of_the_same_ticker():
    coin = {"symbol": "BBUSDT", "status": "TRADING", "quoteAsset": "USDT", "contractType": "PERPETUAL",
            "underlyingType": "COIN", "baseAsset": "BB"}
    got, why = identify("xyz:BB", info=coin, hl="0.25", bn_="0.25",
                        description="BB references 1 share of BlackBerry Limited common stock (NYSE: BB).")
    assert got is None and "PERPETUAL on COIN" in why


def test_a_close_price_never_maps_an_index_to_the_fund_of_the_same_ticker():
    info = dict(NVDA, symbol="SMHUSDT", baseAsset="SMH")
    got, why = identify("para:SMH", info=info, hl="300", bn_="300.5",
                        description="SMH tracks the MarketVector US Listed Semiconductor 25 Continuous Index (MVCSMH).",
                        constituents=[{"exchange": "dxfeed", "symbol": "SMH:USLF24"}])
    assert got is None and "one unit" in why


def test_a_close_price_never_maps_another_listing_of_the_same_company():
    info = dict(NVDA, symbol="GIGADEVUSDT", underlyingType="HK_EQUITY", baseAsset="GIGADEV")
    got, why = identify("xyz:GIGADEV", info=info, hl="10", bn_="10.1",
                        description="GIGADEV references 1 GigaDevice Semiconductor Inc. A-share (SSE: 603986).",
                        constituents=[{"exchange": "pyth_pro", "symbol": "3986HK"}])
    assert got is None and "603986" in why


def test_another_hyperliquid_market_in_binance_s_index_proves_nothing_for_this_one():
    info = dict(NVDA, symbol="UNITREEUSDT", underlyingType="CN_EQUITY", baseAsset="UNITREE")
    got, why = identify("para:UNITREE", info=info, hl="50", bn_="50.1",
                        description="Tracks the value of one share of Unitree ahead of its public listing.",
                        constituents=[{"exchange": "hyperliquid", "symbol": "xyz:UNITREE//uindex(USDTUSD)"}])
    assert got is None


def test_a_market_without_a_description_or_a_category_is_left_out():
    assert identify("io:NVDA", description=None)[1] == "Hyperliquid publishes no description of the instrument"
    assert "category None" in identify("xyz:SOXS", category=None)[1]


def test_the_price_is_still_a_control():
    got, why = identify(bn_="190")
    assert got is None and "apart" in why


def test_markets_section_is_read_by_the_facts_pass_alone_the_strategies_list_unchanged():
    section = bn.LIST["markets"]
    assert section["symbols"] and set(section["symbols"]) == set(section["proofs"])
    assert not set(section["symbols"]) & set(bn.LIST["symbols"])
    assert all(":" in c for c in section["symbols"])
    for coin, symbol in section["symbols"].items():
        assert bn.symbol(coin) is None and bn.name(coin) is None             # the strategies never read it
        assert bn.facts_symbol(coin) == symbol
    assert (bn.LIST["schema"], bn.LIST["version"], len(bn.LIST["symbols"])) == ("openinterests-binance-usdm/1", 1, 173)
    assert bn.coverage().startswith("Binance USDⓈ-M list v1 of 2026-10-07: 173 Hyperliquid contracts")


def test_the_facts_pass_reads_a_hip3_contract_through_markets_section():
    coin, symbol = next(iter(bn.LIST["markets"]["symbols"].items()))
    asked = []

    def get(url):
        asked.append(url)
        return [[0, "1", "1", "1", "1", "10", 3_599_999, "100", 5, "6", "70", "0"]]
    got = mf.usdm_rows(coin, "1h", 0, 3_600_000, get=get)
    assert f"symbol={symbol}&" in asked[0] and got == {0: (40, 100)}


def test_break_bounce_reads_no_flow():
    """The engine's rules read no CVD, no Binance and no spot: its modules import none of them (ETAT.md §1.1)."""
    for path in (ROOT / "src/openinterests/ideas/hypotheses.py",):
        tree = ast.parse(path.read_text())
        names = {a.name for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
        mods = {n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        assert not any(w in x for x in names | mods for w in ("binance", "spot", "flow", "markets_facts"))
    rules = (ROOT / "src/openinterests/ideas/systems").rglob("*.json")
    assert all(not any(w in p.read_text().lower() for w in ("cvd", "binance", "coinbase")) for p in rules)
