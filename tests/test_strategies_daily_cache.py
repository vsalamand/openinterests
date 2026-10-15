"""THE CLOSED DAILY CANDLES KEPT FOR THE DAY (2026-10-15): a fake Hyperliquid serving `candleSnapshot` as the venue
does (probed 2026-10-15: every candle whose period meets [start, end], the closed ones kept by `candles.read`), and
every answer of the cache compared with that venue's own answer at the same instant — the same candles, figure for
figure — while the reads it spends are counted."""
from __future__ import annotations

import gzip
import json
from decimal import Decimal as D

import pytest

from openinterests.research.strategies import daily_cache as dc

DAY, H4 = dc.DAY, 4 * 3_600_000
D0 = 20_000 * DAY                                      # a UTC midnight


class Venue:
    """Daily candles of each coin from its listing day, read as `candles.read` reads them; `fix` corrects one."""

    def __init__(self, listed=None):
        self.listed = listed or {"BTC": D0 - 4000 * DAY, "NEW": D0 - 40 * DAY}
        self.fixed, self.reads = {}, []

    def candle(self, coin, t):
        base = D(1000 + (t - self.listed[coin]) // DAY)
        k = {"t": t, "o": base, "h": base + 5, "l": base - 5, "c": base + 1, "v": D("12.50")}
        return dict(k, **self.fixed.get((coin, t), {}))

    def read(self, coin, interval, start, now, *, pacer=None):
        assert interval == "1d"
        self.reads.append((coin, start, now))
        first = max(start // DAY * DAY, self.listed[coin])          # the candle the start falls in, or the listing
        return [self.candle(coin, t) for t in range(first, now, DAY) if t + DAY - 1 < now]


def served(cache, venue, coin, days, now):
    got = cache(coin, "1d", now - days * DAY, now)
    n = len(venue.reads)
    truth = venue.read(coin, "1d", now - days * DAY, now)
    venue.reads[n:] = []                                             # the truth is not a read of the cache
    assert [(k["t"], *map(str, (k["o"], k["h"], k["l"], k["c"], k["v"]))) for k in got] == [
        (k["t"], *map(str, (k["o"], k["h"], k["l"], k["c"], k["v"]))) for k in truth]
    return got


def test_a_closed_daily_candle_is_never_read_again_within_the_day(tmp_path):
    venue = Venue()
    cache = dc.reader(tmp_path, venue.read)
    for close in range(D0, D0 + DAY, H4):                           # the six 4h closes of a day
        served(cache, venue, "BTC", 800, close + 120_000)
    assert len(venue.reads) == 1


def test_the_full_history_and_the_800_days_share_one_series_per_market(tmp_path):
    venue = Venue()
    cache = dc.reader(tmp_path, venue.read)
    now = D0 + 120_000
    served(cache, venue, "BTC", 310, now)
    served(cache, venue, "BTC", 800, now)                           # reaches further back: read
    served(cache, venue, "BTC", 3000, now)                          # further still: read
    assert len(venue.reads) == 3
    for days in (310, 800, 3000):
        served(cache, venue, "BTC", days, now + 4 * H4)              # all served from the one series
    assert len(venue.reads) == 3


def test_the_next_day_reads_its_last_days_only_and_appends_them(tmp_path):
    venue = Venue()
    cache = dc.reader(tmp_path, venue.read)
    served(cache, venue, "BTC", 3000, D0 + 120_000)
    for day in range(1, 4):                                          # three day boundaries in a row
        now = D0 + day * DAY + 120_000
        before = len(venue.reads)
        served(cache, venue, "BTC", 800, now)
        served(cache, venue, "BTC", 3000, now)
        [(_c, start, _n)] = venue.reads[before:]                     # one read for both windows
        assert start == (D0 + (day - dc.TAIL_DAYS) * DAY) and (now - start) // DAY + 1 <= dc.TAIL_DAYS + 1


def test_a_corrected_candle_in_the_overlap_is_seen_and_the_window_read_again(tmp_path):
    venue = Venue()
    cache = dc.reader(tmp_path, venue.read)
    served(cache, venue, "BTC", 800, D0 + 120_000)
    venue.fixed[("BTC", D0 - DAY)] = {"c": D("1999.5")}               # yesterday's candle, corrected upstream
    now = D0 + DAY + 120_000
    got = served(cache, venue, "BTC", 800, now)
    assert got[-2]["c"] == D("1999.5")
    #: the tail (two days kept, the new one), then the whole series again, from its first day
    assert [r[1] for r in venue.reads[1:]] == [D0 - 2 * DAY, D0 - 800 * DAY]
    served(cache, venue, "BTC", 800, now + H4)                       # kept corrected: nothing read
    assert len(venue.reads) == 3


def test_the_same_figure_written_otherwise_is_a_correction(tmp_path):
    venue = Venue()
    cache = dc.reader(tmp_path, venue.read)
    served(cache, venue, "BTC", 800, D0 + 120_000)
    base = venue.candle("BTC", D0 - 2 * DAY)["v"]
    venue.fixed[("BTC", D0 - 2 * DAY)] = {"v": D(f"{base}0")}         # 12.50 → 12.500: equal, not the same text
    got = served(cache, venue, "BTC", 800, D0 + DAY + 120_000)
    assert str(got[-3]["v"]) == "12.500" and len(venue.reads) == 3


def test_a_series_is_read_whole_again_every_refresh_days(tmp_path):
    venue = Venue()
    cache = dc.reader(tmp_path, venue.read)
    served(cache, venue, "BTC", 800, D0 + 120_000)
    for day in range(1, dc.REFRESH_DAYS + 1):
        served(cache, venue, "BTC", 800, D0 + day * DAY + 120_000)
    spans = [(now - start) // DAY for _c, start, now in venue.reads]
    #: the first read, a tail a day, then the whole series again from its first day
    assert spans[0] == 800 and all(s <= dc.TAIL_DAYS for s in spans[1:-1]) and len(spans) == dc.REFRESH_DAYS + 1
    assert venue.reads[-1][1] == D0 - 800 * DAY


def test_a_day_not_served_yet_is_read_again_at_the_next_close(tmp_path):
    venue = Venue()
    lagging = venue.read
    cache = dc.reader(tmp_path, lambda c, i, s, n, pacer=None: [k for k in lagging(c, i, s, n) if k["t"] < D0 - DAY])
    got = cache("BTC", "1d", D0 + 120_000 - 800 * DAY, D0 + 120_000)
    assert got[-1]["t"] == D0 - 2 * DAY                              # the venue had not served the last day
    cache = dc.reader(tmp_path, venue.read)                          # it serves it now
    served(cache, venue, "BTC", 800, D0 + H4 + 120_000)
    assert len(venue.reads) == 2


def test_a_market_listed_within_the_window_and_a_late_one(tmp_path):
    venue = Venue()
    cache = dc.reader(tmp_path, venue.read)
    for day in range(3):
        for close in (0, H4):
            served(cache, venue, "NEW", 800, D0 + day * DAY + close + 120_000)
    assert len(venue.reads) == 3                                     # one full read, then one tail a day


def test_an_unreadable_file_is_read_again_and_other_intervals_pass_through(tmp_path):
    venue = Venue()
    cache = dc.reader(tmp_path, venue.read)
    served(cache, venue, "BTC", 800, D0 + 120_000)
    path = tmp_path / dc.DIR / "BTC.json.gz"
    path.write_bytes(gzip.compress(b"{not json"))
    served(cache, venue, "BTC", 800, D0 + H4 + 120_000)
    assert len(venue.reads) == 2 and json.loads(gzip.decompress(path.read_bytes()))["coin"] == "BTC"
    seen = []
    other = dc.reader(tmp_path, lambda *a, **k: seen.append(a) or [])
    assert other("BTC", "4h", 0, D0) == [] and seen == [("BTC", "4h", 0, D0)]


@pytest.mark.parametrize("coin", ["xyz:GOLD", "BTC"])
def test_a_hip3_name_is_kept_under_a_file_name(tmp_path, coin):
    venue = Venue({coin: D0 - 900 * DAY})
    cache = dc.reader(tmp_path, venue.read)
    served(cache, venue, coin, 800, D0 + 120_000)
    served(cache, venue, coin, 800, D0 + H4 + 120_000)
    assert len(venue.reads) == 1 and len(list((tmp_path / dc.DIR).iterdir())) == 1


def test_a_market_s_whole_history_serves_a_longer_window_without_a_read(tmp_path):
    """A series that starts after its read's first day is the market's whole history: 3 000 days read nothing more."""
    venue = Venue()
    cache = dc.reader(tmp_path, venue.read)
    served(cache, venue, "NEW", 800, D0 + 120_000)
    served(cache, venue, "NEW", 3000, D0 + H4 + 120_000)
    assert len(venue.reads) == 1
    served(cache, venue, "BTC", 800, D0 + 120_000)
    served(cache, venue, "BTC", 3000, D0 + H4 + 120_000)                # BTC's history is longer: read
    assert len(venue.reads) == 3


def test_a_read_ending_earlier_is_served_its_own_days_and_a_missing_day_stays_missing(tmp_path):
    venue = Venue()
    cache = dc.reader(tmp_path, venue.read)
    served(cache, venue, "BTC", 800, D0 + 120_000)
    gone = D0 + DAY
    real = venue.candle
    venue.candle = lambda coin, t: None if t == gone else real(coin, t)
    plain = venue.read
    venue.read = lambda c, i, s, n, pacer=None: [k for k in plain(c, i, s, n) if k is not None]
    cache = dc.reader(tmp_path, venue.read)
    for day in (1, 2, 3):                                             # the venue never serves D0 + 1 day
        served(cache, venue, "BTC", 800, D0 + day * DAY + 120_000)
    served(cache, venue, "BTC", 800, D0 + DAY + 120_000)                # an earlier end: its own days only
