"""THE SPOT LISTS (swing product mandate, lot 5): Hyperliquid first-market contracts mapped to
Binance spot and Coinbase by versioned lists — known markets, markets absent from one venue, from
both, and other dexes said « not covered by Binance/Coinbase » — and the spot code kept out of the
campaign's GO footprint."""
from __future__ import annotations

from openinterests.execution import campaign
from openinterests.market.spot import lists as sl


def test_the_lists_are_versioned_and_map_known_markets():
    for venue in sl.VENUES:
        assert (sl.LISTS[venue]["schema"], sl.LISTS[venue]["venue"], sl.LISTS[venue]["version"]) == (
            sl.SCHEMA, venue, 1)
        assert not set(sl.LISTS[venue]["unmapped"]) & set(sl.LISTS[venue]["symbols"])
    assert {c: sl.source(c, "binance-spot") for c in ("BTC", "SUI", "HBAR", "kPEPE")} == {
        "BTC": ("BTCUSDT", 1), "SUI": ("SUIUSDT", 1), "HBAR": ("HBARUSDT", 1), "kPEPE": ("PEPEUSDT", 1000)}
    assert {c: sl.source(c, "coinbase") for c in ("BTC", "SOL", "kPEPE")} == {
        "BTC": ("BTC-USD", 1), "SOL": ("SOL-USD", 1), "kPEPE": ("PEPE-USD", 1000)}
    assert sl.coverage("BTC") == "Binance spot BTCUSDT · Coinbase BTC-USD"


def test_a_market_absent_from_one_venue_reads_the_other_alone():
    assert sl.sources("TRX") == {"binance-spot": ("TRXUSDT", 1)}            # Binance spot, not Coinbase
    assert sl.sources("MOODENG") == {"coinbase": ("MOODENG-USD", 1)}         # Coinbase, not Binance spot
    assert sl.coverage("MOODENG") == "Coinbase MOODENG-USD"


def test_a_market_absent_from_both_or_on_another_dex_is_not_covered():
    for coin in ("XMR", "KAS", "PURR", "xyz:TSLA", "para:BTC", "NOSUCH"):
        assert sl.sources(coin) == {} and sl.coverage(coin) == "not covered by Binance/Coinbase"


def test_the_match_takes_usdt_then_usdc_scales_thousands_and_refuses_another_asset():
    marks = {"BTC": "100000", "kPEPE": "0.01", "ONLYC": "2", "FAKE": "5", "GONE": "1"}
    prices = {"BTCUSDT": "100500", "BTCUSDC": "100400", "PEPEUSDT": "0.0000101", "ONLYCUSDC": "2.01",
              "FAKEUSDT": "0.3"}
    symbols, left = sl.match("binance-spot", marks, prices)
    assert symbols == {"BTC": ["BTCUSDT", 1], "kPEPE": ["PEPEUSDT", 1000], "ONLYC": ["ONLYCUSDC", 1]}
    assert left == ["FAKE", "GONE"]
    symbols, left = sl.match("coinbase", {"SOL": "150", "kSHIB": "0.012"}, {"SOL-USD": "151", "SHIB-USD": "0.000012"})
    assert symbols == {"SOL": ["SOL-USD", 1], "kSHIB": ["SHIB-USD", 1000]} and left == []
    assert sl.match("coinbase", {"TIA": "0.594"}, {"TIA-USD": "0.629"}) == ({}, ["TIA"])   # 5.9 % apart


#: WHAT THE TRADE PAGE READS OF THE SPOT PACKAGE since Vincent validated its overview (2026-10-13, reviews
#: 17-designer-review v3): the versioned lists and the live reads of the page's four values; since the aggregated spot
#: CVD (Vincent, 2026-10-15), the store's reader too — Coinbase's 4h and 1h measures, never a collector; since framing 83,
#: the one rule every surface sums the venues by (`spot.flow`)
PAGE_READS = {"market/spot/__init__.py", "market/spot/flow.py", "market/spot/lists.py", "market/spot/live.py",
              "market/spot/store.py",
              "market/spot/binance_spot.json", "market/spot/coinbase_usd.json", "market/spot/coinbase_trades.json"}


def test_no_module_of_the_order_path_reads_the_spot_collectors_or_store():
    """Collected and stored apart: no module of the order path, of the engine or of the pages reads the
    collectors — the trade page reads the lists, its live values and the store's reader only (`PAGE_READS`); the
    collector enters the GO's digest only through its own unit (`tests/test_spot_deploy_unit.py`)."""
    #: `spotting/` is the alerts and day limits package (#1748: the profile reads its limits), never a spot collector
    assert not [name for name in campaign.order_path_closure()
                if "spot" in name and not name.startswith("spotting/") and name not in PAGE_READS]
