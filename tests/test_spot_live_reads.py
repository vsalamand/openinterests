"""THE SPOT VALUES OF THE TRADE PAGE'S OVERVIEW, READ (Vincent, 2026-10-13, reviews 17-designer-review v3):
Spot — CVD 24h, the six closed 4h candles of Binance spot, Σ (2 × taker buy quote − quote volume) in dollars;
Book ±5 %, (bids − asks) ÷ (bids + asks) within 5 % of each venue's mid, Binance spot and Coinbase summed. Public read-only calls, short timeouts, one cache file in the production root read
again after five minutes, bounded to the markets asked; a market with no spot venue reads nothing; any failure
is « unknown » (None), never a zero."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.market.spot import live as pos

H4 = 4 * 3_600_000
NOW = 1791898800000                                         # 13 Oct 14:20 UTC
LAST_CLOSE = NOW // H4 * H4                                 # 12:00 UTC


def kline(open_ms, quote, taker_quote):
    """A Binance kline row: only the fields the CVD reads matter (7: quote volume, 10: taker buy quote)."""
    return [open_ms, "1", "1", "1", "1", "0", open_ms + H4 - 1, str(quote), 0, "0", str(taker_quote), "0"]


def klines():
    rows = [kline(LAST_CLOSE - (7 - i) * H4, 100, 40) for i in range(7)]       # seven closed: −20 each
    rows[-1] = kline(LAST_CLOSE - H4, 100, 70)                                   # the last closed: +40
    return rows + [kline(LAST_CLOSE, 1e9, 1e9)]                                  # the candle still forming


def binance_book():
    return {"bids": [["9.9", "100"], ["9.6", "100"], ["9.4", "1000"]],          # 9.4 is beyond 5 % of the mid 10
            "asks": [["10.1", "50"], ["10.4", "50"], ["10.6", "1000"]]}


def coinbase_book():
    return {"bids": [["19.9", "10", 1], ["18.5", "100", 1]], "asks": [["20.1", "5", 1], ["21.5", "100", 1]]}  # reaching ±5 %


def fake(calls, fail=()):
    def get(url):
        calls.append(url)
        if any(f in url for f in fail):
            raise OSError("down")
        if "klines" in url:
            return klines()
        if "api/v3/depth" in url:
            return binance_book()
        if "coinbase" in url:
            return coinbase_book()
        raise AssertionError(url)
    return get


def test_cvd_is_the_six_closed_candles_in_dollars_the_forming_one_never():
    got = pos.read("/nonexistent-root", ["ZRO"], now_ms=NOW, get=fake([]), cache=False)["ZRO"]
    #: five at 2 × 40 − 100 = −20, the last at 2 × 70 − 100 = +40
    #: no Coinbase window in the (absent) spot store: Binance spot alone, named (tests/test_spot_cvd_aggregated.py)
    assert got["cvd"] == {"usd": "-60", "volume": "600", "close_ms": LAST_CLOSE, "venues": ["binance-spot"]}


def test_book_is_the_imbalance_within_five_percent_both_venues_summed():
    got = pos.read("/nonexistent-root", ["ZRO"], now_ms=NOW, get=fake([]), cache=False)["ZRO"]
    bids = D("9.9") * 100 + D("9.6") * 100 + D("19.9") * 10
    asks = D("10.1") * 50 + D("10.4") * 50 + D("20.1") * 5
    assert D(got["book"]["imbalance"]) == ((bids - asks) / (bids + asks)).quantize(D("0.0001"))
    assert got["book"]["at_ms"] == NOW and (D(got["book"]["bids"]), D(got["book"]["asks"])) == (
        bids.quantize(D(1)), asks.quantize(D(1)))


def test_a_market_without_a_spot_venue_reads_nothing():
    calls = []
    got = pos.read("/nonexistent-root", ["xyz:SPCX"], now_ms=NOW, get=fake(calls), cache=False)
    assert calls == [] and got["xyz:SPCX"] == {"covered": False, "cvd": None, "book": None}


@pytest.mark.parametrize("down", ["coinbase", "api/v3/depth"])
def test_one_venue_down_leaves_the_book_unknown_never_a_partial_sum(down):
    got = pos.read("/nonexistent-root", ["ZRO"], now_ms=NOW, get=fake([], fail=(down,)), cache=False)["ZRO"]
    assert got["book"] is None and got["cvd"] is not None


def test_the_cache_is_read_again_after_five_minutes_and_keeps_a_value_s_own_instant(tmp_path):
    calls = []
    pos.read(tmp_path, ["ZRO"], now_ms=NOW, get=fake(calls))
    n = len(calls)
    pos.read(tmp_path, ["ZRO"], now_ms=NOW + 4 * 60_000, get=fake(calls))
    assert len(calls) == n and (tmp_path / pos.CACHE).exists()
    #: five minutes on, every source down: the last good values stay, each with its own instant
    got = pos.read(tmp_path, ["ZRO"], now_ms=NOW + 5 * 60_000, get=fake(calls, fail=("http",)))["ZRO"]
    assert len(calls) > n and got["book"]["at_ms"] == NOW and got["cvd"]["close_ms"] == LAST_CLOSE


def test_the_reads_are_bounded_to_the_markets_asked():
    calls = []
    pos.read("/nonexistent-root", ["ZRO", "IO"] + [f"C{i}" for i in range(40)], now_ms=NOW, get=fake(calls), cache=False)
    assert {u.split("symbol=")[-1].split("&")[0] for u in calls if "binance" in u} == {"ZROUSDT", "IOUSDT"}
    assert len(calls) == 6
