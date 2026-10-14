"""BINANCE SPOT KLINES (swing product mandate, lot 5): the taker fields read per closed candle, the
history from the first candle served, bounded per request and per run, resumable by a cursor, paced
within the weight limit read from exchangeInfo; a hole recorded as a gap, never filled. Recorded
rows only, no network."""
from __future__ import annotations

from urllib.parse import parse_qs, urlsplit

import pytest

from openinterests.research.spot import binance as bs
from openinterests.research.spot import store

H = 3_600_000
D = 24 * H
#: 2017-08-17 00:00 UTC, the day BTCUSDT opens on Binance spot.
LISTED = 1_502_928_000_000
INFO = {"rateLimits": [{"rateLimitType": "REQUEST_WEIGHT", "interval": "MINUTE", "intervalNum": 1, "limit": 6000},
                       {"rateLimitType": "RAW_REQUESTS", "interval": "MINUTE", "intervalNum": 5, "limit": 300000}]}
#: A real 1h BTCUSDT row of 2017-08-17 (GET /api/v3/klines?symbol=BTCUSDT&interval=1h&startTime=0&limit=1).
REAL = [1502942400000, "4261.48000000", "4313.62000000", "4261.32000000", "4308.83000000", "47.18100900",
        1502945999999, "202366.13839304", 171, "35.16050300", "150952.47794304", "0"]


def _row(t, step):
    return [t, "1", "1", "1", "1", "10", t + step - 1, "1000", 5, "6", "600", "0"]


class Venue:
    """Binance spot, recorded: daily candles from the listing to `last`, without `holes`."""

    def __init__(self, last, holes=()):
        self.asked, self.last, self.holes = [], last, set(holes)

    def __call__(self, url):
        self.asked.append(url)
        if url == bs.INFO:
            return INFO
        q = {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}
        step = store.PERIODS[q["interval"]]
        start = max(int(q["startTime"]), LISTED)
        start += -start % step
        opens = [t for t in range(start, self.last + 1, step) if t not in self.holes]
        return [_row(t, step) for t in opens[: int(q["limit"])]]


def test_the_taker_fields_are_read_from_a_real_row():
    assert bs.values(REAL) == {"volume": "47.18100900", "quote_volume": "202366.13839304",
                               "taker_buy": "35.16050300", "taker_sell": "12.02050600",
                               "taker_buy_quote": "150952.47794304", "taker_sell_quote": "51413.66045000",
                               "trades": 171}


def test_the_weight_limit_is_read_from_exchange_info_and_the_run_keeps_a_quarter():
    assert bs.weight_per_minute(lambda url: INFO) == 6000
    assert bs.pause(6000) == pytest.approx(0.08)          # 750 klines requests a minute: 1 500 weight of 6 000


def test_the_history_backfills_from_the_listing_page_by_page_and_resumes(tmp_path, monkeypatch):
    monkeypatch.setattr(bs, "LIMIT", 10)                   # pages of ten candles instead of 1 000
    now = LISTED + 25 * D + 5 * H                          # the 26th day is forming
    venue = Venue(last=LISTED + 25 * D)
    pauses = []
    got = bs.collect(tmp_path, now_ms=now, get=venue, sleep=pauses.append, max_requests=2, pairs=["BTCUSDT"])
    assert got["requests"] == 2 and got["failed"] == [] and got["weight_limit"] == 6000
    assert parse_qs(urlsplit(venue.asked[1]).query)["startTime"] == ["0"]          # as far as the source allows
    assert parse_qs(urlsplit(venue.asked[2]).query)["startTime"] == [str(LISTED + 10 * D)]
    assert len(store.read(tmp_path, "binance-spot", "1d", "BTCUSDT")[0]) == 20
    bs.collect(tmp_path, now_ms=now, get=venue, sleep=pauses.append, max_requests=2000, pairs=["BTCUSDT"])
    days, gaps = store.read(tmp_path, "binance-spot", "1d", "BTCUSDT")
    assert sorted(days) == [LISTED + i * D for i in range(25)] and gaps == []          # the forming day is not
    assert store.cursor(tmp_path, "binance-spot", "1d", "BTCUSDT") == {"next_open_ms": LISTED + 25 * D}
    assert pauses and all(p == pytest.approx(0.08) for p in pauses)
    asked = len(venue.asked)
    bs.collect(tmp_path, now_ms=now, get=venue, sleep=pauses.append, max_requests=2000, pairs=["BTCUSDT"])
    assert [u for u in venue.asked[asked:] if "interval=1d" in u] == []               # nothing closed since


def test_a_hole_is_a_gap_recorded_once_and_never_filled(tmp_path):
    venue = Venue(last=LISTED + 6 * D, holes={LISTED + 2 * D, LISTED + 3 * D})
    bs.collect(tmp_path, now_ms=LISTED + 7 * D, get=venue, sleep=lambda s: None, pairs=["BTCUSDT"])
    days, gaps = store.read(tmp_path, "binance-spot", "1d", "BTCUSDT")
    assert sorted(days) == [LISTED, LISTED + D, LISTED + 4 * D, LISTED + 5 * D, LISTED + 6 * D]
    assert gaps == [store.gap("binance-spot", "BTCUSDT", "1d", LISTED + 2 * D, LISTED + 4 * D, bs.WHY)]


def test_a_failure_is_named_and_the_other_series_go_on(tmp_path):
    venue = Venue(last=LISTED + 2 * D)

    def get(url):
        if "ETHUSDT" in url:
            raise OSError("timed out")
        return venue(url)
    got = bs.collect(tmp_path, now_ms=LISTED + 3 * D, get=get, sleep=lambda s: None, pairs=["ETHUSDT", "BTCUSDT"])
    assert got["failed"] == ["ETHUSDT 1d (OSError)", "ETHUSDT 4h (OSError)", "ETHUSDT 1h (OSError)"]
    assert len(store.read(tmp_path, "binance-spot", "1d", "BTCUSDT")[0]) == 3
    assert store.cursor(tmp_path, "binance-spot", "1d", "ETHUSDT") is None
