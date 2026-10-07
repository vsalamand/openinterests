"""THE CVD'S SOURCE (mandate §7, §8.5): the versioned list of Binance USDⓈ-M equivalents —
never a live search, other dexes and unmapped coins without a source — the name said with
the symbol, and the klines read into the net taker delta of closed candles only."""
from __future__ import annotations

import json

import pytest

from openinterests.research.strategies import binance as bn
from tests.test_strategies_divergence import F, NOON, deltas


def test_the_list_is_versioned_and_maps_the_golden_contracts():
    assert (bn.LIST["schema"], bn.LIST["version"]) == ("openinterests-binance-usdm/1", 1)
    assert {c: bn.symbol(c) for c in ("TAO", "AVAX", "SUI", "BTC", "kPEPE")} == {
        "TAO": "TAOUSDT", "AVAX": "AVAXUSDT", "SUI": "SUIUSDT", "BTC": "BTCUSDT", "kPEPE": "1000PEPEUSDT"}
    assert all(s.endswith("USDT") for s in bn.LIST["symbols"].values())
    assert not set(bn.LIST["unmapped"]) & set(bn.LIST["symbols"]) and len(bn.LIST["symbols"]) == 173


def test_other_dexes_and_unmapped_coins_have_no_source():
    for coin in ("xyz:TSLA", "mkts:USBOND", "para:BTC", "CASHCAT", "NOSUCH"):
        assert bn.symbol(coin) is None and bn.name(coin) is None
        with pytest.raises(bn.Unavailable, match="no Binance USDⓈ-M equivalent"):
            bn.deltas(coin, "4h", 0, NOON, get=lambda url: pytest.fail("no request without a source"))


def test_the_source_is_named_with_its_symbol_and_its_coverage():
    assert bn.name("TAO") == "Binance USDⓈ-M TAOUSDT"
    assert bn.coverage() == ("Binance USDⓈ-M list v1 of 2026-10-07: 173 Hyperliquid contracts of the first market; "
                             "other dexes and unmapped coins have an undecidable CVD")


def _klines(symbol):
    """The fixture's rows as Binance serves them (twelve fields)."""
    return [[t, "1", "2", "0.5", "1.5", vol, t + 14_399_999, "0", 10, buy, "0", "0"]
            for t, buy, vol in F["binance_usdm"][symbol]]


def test_the_klines_read_into_the_net_taker_delta_of_closed_candles():
    asked = []

    def get(url):
        asked.append(url)
        return json.loads(json.dumps(_klines("TAOUSDT")))
    got = bn.deltas("TAO", "4h", F["start_ms"], NOON, get=get)
    assert got == deltas("TAO") and len(asked) == 1
    assert asked[0] == ("https://fapi.binance.com/fapi/v1/klines?symbol=TAOUSDT&interval=4h"
                        f"&startTime={F['start_ms']}&endTime={NOON - 1}&limit=1500")
    forming = bn.deltas("TAO", "4h", F["start_ms"], NOON - 3_600_000, get=get)      # 11:00: the 08:00 candle forms
    assert max(forming) == NOON - 8 * 3_600_000 and NOON - 4 * 3_600_000 not in forming


def test_a_klines_failure_is_unavailable_and_named():
    def down(url):
        raise OSError("timed out")
    with pytest.raises(bn.Unavailable, match=r"^Binance USDⓈ-M TAOUSDT klines not served \(OSError\)$"):
        bn.deltas("TAO", "4h", 0, NOON, get=down)
    with pytest.raises(bn.Unavailable, match="klines not served"):
        bn.deltas("TAO", "4h", 0, NOON, get=lambda url: [[1, "x"]])
