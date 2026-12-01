"""ONE RULE FOR A SPOT CVD OVER A WINDOW (framing 83 §6 step 2; Vincent's O74, 2026-11-30): a venue present on part of
the window is never summed with one present on all of it; the delta and the volume are summed on the same candles; a
missing candle is « not read », never zero; a market on Coinbase alone is named « Coinbase », never the sum."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.market.spot import flow, store

H = 3_600_000
OPENS = [10 * H + i * H for i in range(4)]


def full(delta, vol, opens=OPENS, skip=()):
    return {t: (D(delta), D(vol)) for t in opens if t not in skip}


def test_both_venues_whole_sum_delta_and_volume_on_the_same_hours():
    got = flow.window({"binance-spot": full("10", "100"), "coinbase": full("-2", "50")}, OPENS)
    assert got == {"delta": D(32), "volume": D(600), "venues": ["binance-spot", "coinbase"],
                   "name": "Binance spot + Coinbase"}


def test_an_hour_missing_on_coinbase_is_binance_spot_alone_named_never_a_partial_sum():
    got = flow.window({"binance-spot": full("10", "100"), "coinbase": full("-2", "50", skip=(OPENS[1],))}, OPENS)
    assert got == {"delta": D(40), "volume": D(400), "venues": ["binance-spot"], "name": "Binance spot"}


def test_a_coinbase_read_that_failed_is_binance_spot_alone_named():
    got = flow.window({"binance-spot": full("10", "100"), "coinbase": "store unreadable"}, OPENS)
    assert got["name"] == "Binance spot" and got["delta"] == D(40)


def test_an_hour_missing_on_binance_is_not_read_never_zero_never_coinbase_alone():
    got = flow.window({"binance-spot": full("10", "100", skip=(OPENS[-1],)), "coinbase": full("-2", "50")}, OPENS)
    assert got == "an hour missing in the window"
    assert flow.window({"binance-spot": "Binance spot BTCUSDT klines not served (URLError)",
                        "coinbase": full("-2", "50")}, OPENS) == "Binance spot BTCUSDT klines not served (URLError)"


def test_a_market_on_coinbase_alone_is_named_coinbase_or_not_read():
    assert flow.window({"coinbase": full("-2", "50")}, OPENS) == {"delta": D(-8), "volume": D(200),
                                                                   "venues": ["coinbase"], "name": "Coinbase"}
    assert flow.window({"coinbase": full("-2", "50", skip=(OPENS[0],))}, OPENS) == "an hour missing in the window"


def test_binance_spot_alone_when_coinbase_does_not_read_the_market():
    assert flow.window({"binance-spot": full("1", "3")}, OPENS)["name"] == "Binance spot"


def test_no_venue_is_not_read_with_its_reason():
    assert flow.window({}, OPENS) == flow.NO_VENUE


def test_the_unit_is_written():
    assert "USD" in flow.UNIT and "USDT" in flow.UNIT


def test_coinbase_s_store_reads_as_dollar_delta_and_volume(tmp_path):
    store.append(tmp_path, [store.measure("coinbase", "ZRO-USD", "1h", OPENS[0], volume="3", quote_volume="30",
                                          taker_buy="2", taker_sell="1", taker_buy_quote="20.5",
                                          taker_sell_quote="9.5", trades=4)], now_ms=OPENS[0] + 2 * H)
    assert flow.coinbase_series(tmp_path, "ZRO-USD", "1h") == {OPENS[0]: (D("11.0"), D("30"))}
