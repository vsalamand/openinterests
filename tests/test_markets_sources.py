"""MARKETS' OTHER SOURCES (manual trade process mandate, revision 6, §0quinquies.12): a metric read on Binance futures or
Coinbase by the connectors restored from the tag, valued by the Builder's same judge on that source's candles; Open
interest and funding from Binance's own series; a value not read absent with its reason."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.research.strategies import evaluate as ev
from openinterests.research.strategies import markets_facts as mf
from openinterests.research.strategies import markets_sources as ms

H = 3_600_000
NOW = 1_793_000_000_000 // (24 * H) * (24 * H) + 30 * 60_000


def kline(t_ms, c, v=10):
    """Binance's kline row: [open time, o, h, l, c, volume, close time, quote, n, taker buy base, taker buy quote, _]."""
    return [t_ms, str(c), str(c + 1), str(c - 1), str(c), str(v), t_ms + 1, "0", 1, str(v * 0.6), "0", "0"]


def binance_getter(url, headers=None, timeout=25):
    if "/klines" in url:
        iv = url.split("interval=")[1].split("&")[0]
        step = ms.STEP[iv]
        end = int(url.split("endTime=")[1].split("&")[0])
        last = end // step * step
        n = (last - int(url.split("startTime=")[1].split("&")[0])) // step if "startTime=" in url else 60
        return [kline(last - (n - i) * step, 100 + i + (last // step) % 3, 10 + i % 4) for i in range(n + 1)]
    if "openInterestHist" in url:
        end = int(url.split("endTime=")[1].split("&")[0]) // H * H
        n = (end - int(url.split("startTime=")[1].split("&")[0])) // H
        return [{"timestamp": end - (n - i) * H, "sumOpenInterestValue": str(1_000_000 + 1000 * i),
                 #: THE CONTRACTS DO NOT MOVE AS THE DOLLARS DO (metrics mandate §1.2): the price moved too
                 "sumOpenInterest": str(500 + i)}
                for i in range(n + 1)]
    if "fundingRate" in url:
        end = int(url.split("endTime=")[1].split("&")[0]) // (8 * H) * (8 * H)
        return [{"fundingTime": end - 8 * H, "fundingRate": "0.0001"}, {"fundingTime": end, "fundingRate": "0.00024"}]
    raise AssertionError(url)


def test_binance_futures_values_are_the_builder_s_judge_on_binance_candles():
    got = ms.binance_perps("AVAX", NOW, {"price_change", "volume_change", "oi", "oi_change", "funding"},
                           getter=binance_getter)
    v = got["values"]
    #: THE SAME JUDGE ON THE SAME CANDLES, shaped as Hyperliquid's
    candles = {iv: ms._shape([dict(t=r[0], o=r[1], h=r[2], l=r[3], c=r[4], vb=r[9], vs=float(r[5]) - float(r[9]))
                              for r in binance_getter(f"x/klines?interval={iv}&startTime={NOW - ms.DEPTH[iv] * ms.STEP[iv]}&endTime={NOW}&")], ms.STEP[iv], NOW)
               for iv in ("1h", "4h", "1d")}
    r = ev.Reading(coin="AVAX", signal_candle_ms=NOW // (4 * H) * 4 * H - 4 * H, at_ms=NOW, daily=candles["1d"],
                   four_hours=candles["4h"], candles={"1h": candles["1h"]}, closed_at_ms=NOW // H * H)
    #: ONE DEFINITION PER WINDOW (D5, lot L2): Binance's values are Markets' own on Binance's candles — the last N
    #: closed hours for a change, the Builder's judge for what it still values (the 30-day price)
    want, reasons = mf.facts_of(r, "not read")
    for m in ("price_change", "volume_change"):
        for w in set(want.get(m, {})) | {k.split("|")[1] for k in reasons if k.startswith(m + "|")}:
            if w in want.get(m, {}):
                assert v[m][w] == want[m][w], (m, w)
            else:
                assert f"{m}|{w}" in got["unknown"]
    assert "4h" in v["price_change"] and "24h" in v["volume_change"]
    #: OPEN INTEREST: its last dollar value; ITS CHANGE IN CONTRACTS (metrics mandate §1.2, D1: one definition on every
    #: venue, the number of open contracts — Hyperliquid's own), against the contracts w hours before, from the same read
    #: MARKETS' WINDOWS ON BINANCE TOO (lot L3): the 7d changes read, 72h retired
    assert "7d" in v["price_change"] and "7d" in v["volume_change"] and set(v["oi_change"]) == {"1h", "4h", "24h", "7d"}
    assert D(v["oi"][""]) == D("1175000") and D(v["oi_change"]["24h"]) == (D("675") / D("651") - 1) * 100
    assert D(v["oi_change"]["1h"]) == (D("675") / D("674") - 1) * 100
    assert D(v["oi_change"]["7d"]) == (D("675") / D("507") - 1) * 100
    #: FUNDING PER HOUR, as Hyperliquid's: its last rate over its interval's hours
    assert D(v["funding"][""]) == D("0.00024") / 8


def test_coinbase_gives_price_and_spot_volume_and_a_market_without_a_pair_says_so():
    def getter(url, headers=None, timeout=25):
        g = int(url.split("granularity=")[1])
        last = NOW // (g * 1000) * (g * 1000)
        return [[(last - (299 - i) * g * 1000) // 1000, 9, 11, 10, 10 + (i % 5) / 10, 100 + i] for i in range(300)][::-1]
    got = ms.coinbase_spot("SOL", NOW, {"price_change", "spot_volume_change"}, getter=getter)
    assert set(got["values"]) == {"price_change", "spot_volume_change"}
    assert "Coinbase SOL-USD" not in str(got["unknown"].get("price_change|1h", ""))
    with pytest.raises(ms.Unread):
        ms.binance_perps("NOPEXYZ", NOW, {"funding"}, getter=binance_getter)


def test_the_pass_reads_only_the_sources_a_column_asks(tmp_path):
    from tests.test_markets_facts import Reader, perps_rows, spot_rows
    asked = []

    def binance(coin, now_ms, want):
        asked.append((coin, sorted(want)))
        return {"values": {"funding": {"": "0.00003"}}, "unknown": {}}
    config = {"columns": [{"metric": "oi"}, {"metric": "funding", "source": "Binance", "window": "%/yr"},
                          {"metric": "price_change", "window": "24h"}]}
    assert mf.asked(config) == {"Binance": {"funding"}}
    doc = mf.run(tmp_path, ["AVAX"], now_ms=NOW, read=Reader(), daily_read=Reader(), spot_rows=spot_rows,
                 perps_rows=perps_rows, sources=mf.asked(config), readers={"Binance": binance})
    assert asked == [("AVAX", ["funding"])] and doc["markets"]["AVAX"]["src"]["Binance"] == {"funding": {"": "0.00003"}}
