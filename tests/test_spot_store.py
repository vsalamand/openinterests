"""THE SPOT STORE AND THE COMPARABLE DEFINITION (swing product mandate, lot 5, Annexe B): one store
where every measure names its venue, period, close instant and gaps; a gap recorded, never filled;
no measure on an unclosed candle; a normalized taker delta per venue and their volume-weighted sum
named as such; perps and spot of one closed candle at one instant; a period without comparable open
interest said, never zero."""
from __future__ import annotations

from decimal import Decimal

import pytest

from openinterests.research.momentum_breakout import capture
from openinterests.research.spot import comparable as cmp
from openinterests.research.spot import store

H = 3_600_000
#: 2026-10-12 08:00:00 UTC.
T0 = 1_791_792_000_000


def _vals(buy, sell, usd="100"):
    return {"volume": str(buy + sell), "quote_volume": usd, "taker_buy": str(buy), "taker_sell": str(sell),
            "trades": 3}


def test_a_gap_is_recorded_never_filled_and_the_edge_waits(tmp_path):
    served = {T0: _vals(3, 1), T0 + 8 * H: _vals(1, 1), T0 + 12 * H: _vals(2, 2)}   # 04:00-08:00 hole
    records, nxt = store.assemble("binance-spot", "SUIUSDT", "4h", served, start_ms=T0, now_ms=T0 + 17 * H,
                                  why="not served by Binance spot")
    assert [r.get("open_ms", r.get("gap_from_ms")) for r in records] == [T0, T0 + 4 * H, T0 + 8 * H, T0 + 12 * H]
    assert records[1] == {"venue": "binance-spot", "market": "SUIUSDT", "period": "4h", "gap_from_ms": T0 + 4 * H,
                          "gap_to_ms": T0 + 8 * H, "why": "not served by Binance spot"}
    assert nxt == T0 + 16 * H                      # 16:00 not served yet: no gap, the next read starts there
    store.append(tmp_path, records, now_ms=T0 + 17 * H)
    measures, gaps = store.read(tmp_path, "binance-spot", "4h", "SUIUSDT")
    assert sorted(measures) == [T0, T0 + 8 * H, T0 + 12 * H] and len(gaps) == 1
    assert measures[T0]["close_ms"] == T0 + 4 * H and measures[T0]["venue"] == "binance-spot"
    hole = cmp.at(tmp_path, "binance-spot", "SUIUSDT", "4h", T0 + 8 * H)
    assert (hole["delta"], hole["why"]) == (None, "gap: not served by Binance spot")
    never = cmp.at(tmp_path, "binance-spot", "SUIUSDT", "4h", T0 + 20 * H)
    assert (never["delta"], never["why"]) == (None, "not collected")


def test_no_measure_on_an_unclosed_candle(tmp_path):
    served = {T0: _vals(1, 1), T0 + 4 * H: _vals(1, 1)}
    records, nxt = store.assemble("binance-spot", "BTCUSDT", "4h", served, start_ms=T0, now_ms=T0 + 8 * H - 1,
                                  why="not served")
    assert [r["open_ms"] for r in records] == [T0] and nxt == T0 + 4 * H
    forming = store.measure("binance-spot", "BTCUSDT", "4h", T0 + 4 * H, **_vals(1, 1))
    with pytest.raises(store.Unclosed, match="no measure on an unclosed candle"):
        store.append(tmp_path, records + [forming], now_ms=T0 + 8 * H - 1)
    assert store.read(tmp_path, "binance-spot", "4h", "BTCUSDT") == ({}, [])     # nothing of the batch
    store.append(tmp_path, [forming], now_ms=T0 + 8 * H)                          # closed at its instant


def test_a_record_written_twice_reads_once_and_the_cursor_resumes(tmp_path):
    rec = store.measure("coinbase", "BTC-USD", "1h", T0, **_vals(1, 2))
    store.append(tmp_path, [rec], now_ms=T0 + H)
    store.append(tmp_path, [rec], now_ms=T0 + H)
    assert list(store.read(tmp_path, "coinbase", "1h", "BTC-USD")[0]) == [T0]
    assert store.cursor(tmp_path, "coinbase", "1h", "BTC-USD") is None
    store.set_cursor(tmp_path, "coinbase", "1h", "BTC-USD", {"next_open_ms": T0 + H})
    assert store.cursor(tmp_path, "coinbase", "1h", "BTC-USD") == {"next_open_ms": T0 + H}


def test_the_delta_is_normalized_by_the_candle_volume_per_venue():
    m = store.measure("binance-spot", "HBARUSDT", "1h", T0, **_vals(Decimal("7.5"), Decimal("2.5"), "19"))
    got = cmp.venue_delta(m)
    assert got == {"source": "Binance spot HBARUSDT", "venue": "binance-spot", "period": "1h", "close_ms": T0 + H,
                   "volume_usd": Decimal("19"), "delta": Decimal("0.5"), "why": None}
    sideless = store.measure("coinbase", "HBAR-USD", "1h", T0, volume="10", quote_volume="7")
    assert cmp.venue_delta(sideless)["why"] == "Coinbase candles carry no taker side"
    assert cmp.venue_delta(store.measure("coinbase", "X-USD", "1h", T0, **_vals(0, 0)))["why"] == \
        "no volume in this candle"


def test_the_spot_reading_is_a_named_volume_weighted_sum_and_each_venue_reads_alone(tmp_path):
    store.append(tmp_path, [store.measure("binance-spot", "HBARUSDT", "1h", T0, **_vals(3, 7, "300")),
                            store.measure("coinbase", "HBAR-USD", "1h", T0, **_vals(9, 1, "100"))], now_ms=T0 + H)
    got = cmp.spot(tmp_path, "HBAR", "1h", T0 + H)
    assert [(v["source"], v["delta"]) for v in got["venues"]] == [
        ("Binance spot HBARUSDT", Decimal("-0.4")), ("Coinbase HBAR-USD", Decimal("0.8"))]
    assert got["weighted"] == {"name": "Spot, volume-weighted sum of Binance spot HBARUSDT and Coinbase HBAR-USD",
                               "delta": Decimal("-0.1"), "volume_usd": Decimal("400"), "why": None}
    alone = cmp.spot(tmp_path, "HBAR", "1h", T0 + 2 * H)
    assert alone["weighted"]["delta"] is None and alone["weighted"]["why"] == "no spot venue has a delta"
    assert cmp.spot(tmp_path, "XMR", "1h", T0 + H)["coverage"] == "not covered by Binance/Coinbase"


def test_perps_and_spot_deltas_of_one_closed_candle_share_an_instant(tmp_path):
    perps_row = [T0, "1", "2", "0.5", "1.5", "10", T0 + 4 * H - 1, "1000", 99, "6", "600", "0"]
    perps = cmp.perps_delta(perps_row, "4h", "SUIUSDT")
    assert (perps["source"], perps["delta"], perps["close_ms"]) == ("Binance USDⓈ-M SUIUSDT", Decimal("0.2"), T0 + 4 * H)
    store.append(tmp_path, [store.measure("binance-spot", "SUIUSDT", "4h", T0, **_vals(1, 3))], now_ms=T0 + 4 * H)
    spot = cmp.spot(tmp_path, "SUI", "4h", perps["close_ms"])
    assert spot["venues"][0]["close_ms"] == perps["close_ms"] and spot["venues"][0]["delta"] == Decimal("-0.5")


def test_a_period_without_comparable_open_interest_is_said_never_zero(tmp_path):
    cap = {"t_ms": T0 + 2 * 60_000, "ctx": {"SUI": ["1000", "2", "2", "0.0001", "5"]}, "invalid": []}
    capture.append(tmp_path, cap)
    capture.append(tmp_path, {**cap, "t_ms": T0 + 4 * H - 60_000, "ctx": {"SUI": ["1100", "2", "2", "0", "5"]}})
    assert cmp.open_interest(tmp_path, "SUI", T0, T0 + 4 * H) == {
        "open": Decimal("1000"), "close": Decimal("1100"), "change": Decimal("100"), "why": None}
    for coin, start in (("SUI", T0 - 4 * H), ("BTC", T0)):          # no capture at the open; no capture of BTC
        got = cmp.open_interest(tmp_path, coin, start, start + 4 * H)
        assert got == {"open": None, "close": None, "change": None, "why": cmp.NO_OI} and got["change"] != 0
