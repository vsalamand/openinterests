"""COINBASE CANDLES (swing product mandate, lot 5): the volume of every settled period, kept current
forward and backfilled backward to the start of the product's history; a settled period without a
candle recorded as a gap, never filled; a period not settled never judged. Recorded answers only."""
from __future__ import annotations

from urllib.parse import parse_qs, urlsplit

from openinterests.research.spot import coinbase as cb
from openinterests.research.spot import comparable as cmp
from openinterests.research.spot import store

H = 3_600_000
#: 2022-10-13 16:00 UTC, HBAR-USD's first hour on Coinbase (measured 2026-10-13).
LISTED = 1_665_676_800_000
#: A real FOUR_HOUR answer of 2026-10-13 (BTC-USD, trimmed to one candle).
REAL = {"candles": [{"start": "1791878400", "low": "83041.42", "high": "84070.33", "open": "83758.94",
                     "close": "83250.07", "volume": "506.50643977"}]}


class Venue:
    """Coinbase, recorded: one candle per hour from LISTED to `last`, without `holes`; newest first."""

    def __init__(self, last, holes=()):
        self.asked, self.last, self.holes = [], last, set(holes)

    def __call__(self, url):
        self.asked.append(url)
        q = {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}
        step = 4 * H if q["granularity"] == "FOUR_HOUR" else H
        first, end = int(q["start"]) * 1000, int(q["end"]) * 1000
        opens = [t for t in range(max(first, LISTED), min(end, self.last) + 1, step) if t not in self.holes]
        return {"candles": [{"start": str(t // 1000), "volume": "2.5"} for t in reversed(opens)]}


def test_a_real_answer_reads_the_volume_of_the_period():
    got = cb._served(lambda url: REAL, "BTC-USD", "4h", 1_791_878_400_000, 1_791_892_800_000)
    assert got == {1_791_878_400_000: {"volume": "506.50643977"}}


def test_the_history_backfills_to_the_listing_and_the_series_stays_current(tmp_path, monkeypatch):
    monkeypatch.setattr(cb, "WINDOW", 10)
    now = LISTED + 25 * H + 30 * 60_000                       # 17:30 next day: the 17:00 hour is forming
    venue = Venue(last=now)
    got = cb.collect(tmp_path, now_ms=now, get=venue, sleep=lambda s: None, products=["HBAR-USD"])
    assert got["failed"] == []
    hours, gaps = store.read(tmp_path, "coinbase-candles", "1h", "HBAR-USD")
    assert sorted(hours) == [LISTED + i * H for i in range(25)] and gaps == []
    assert hours[LISTED]["volume"] == "2.5" and hours[LISTED]["taker_buy"] is None
    state = store.cursor(tmp_path, "coinbase-candles", "1h", "HBAR-USD")
    assert state == {"next_open_ms": LISTED + 25 * H, "back_open_ms": LISTED, "back_done": True}
    asked, venue.last = len(venue.asked), now + 2 * H
    cb.collect(tmp_path, now_ms=now + 2 * H, get=venue, sleep=lambda s: None, products=["HBAR-USD"])
    assert [u for u in venue.asked[asked:] if "ONE_HOUR" in u] == [
        cb.CANDLES.format("HBAR-USD", (LISTED + 25 * H) // 1000, (LISTED + 27 * H) // 1000, "ONE_HOUR")]
    assert len(store.read(tmp_path, "coinbase-candles", "1h", "HBAR-USD")[0]) == 27


def test_a_settled_period_without_a_candle_is_a_gap_never_filled(tmp_path):
    now = LISTED + 10 * H + 4 * 60_000                        # 4 minutes after 02:00: the 01:00 hour not settled
    venue = Venue(last=now, holes={LISTED + 3 * H, LISTED + 4 * H, LISTED + 9 * H})
    cb.collect(tmp_path, now_ms=now, get=venue, sleep=lambda s: None, products=["HBAR-USD"], max_requests=3)
    hours, gaps = store.read(tmp_path, "coinbase-candles", "1h", "HBAR-USD")
    assert LISTED + 9 * H not in hours and LISTED + 8 * H in hours
    assert gaps == [store.gap("coinbase-candles", "HBAR-USD", "1h", LISTED + 3 * H, LISTED + 5 * H, cb.WHY)]
    reading = cmp.at(tmp_path, "coinbase-candles", "HBAR-USD", "1h", LISTED + 4 * H)
    assert (reading["source"], reading["delta"], reading["why"]) == (
        "Coinbase candles HBAR-USD", None, "gap: no candle served by Coinbase")
    cb.collect(tmp_path, now_ms=now + 2 * 60_000, get=venue, sleep=lambda s: None, products=["HBAR-USD"])
    assert store.read(tmp_path, "coinbase-candles", "1h", "HBAR-USD")[1][-1] == store.gap(
        "coinbase-candles", "HBAR-USD", "1h", LISTED + 9 * H, LISTED + 10 * H, cb.WHY)     # settled now


def test_the_candles_carry_no_taker_side(tmp_path):
    m = store.measure("coinbase-candles", "BTC-USD", "4h", 0, volume="506.5")
    assert cmp.venue_delta(m)["why"] == "no taker side in these candles"
