from __future__ import annotations

from analysis.hl_traders import full_fills, label_trailing_pnl, GENESIS_MS
from openinterests.data.http import HttpError


def _fill(t, coin="BTC"):
    return {"time": t, "coin": coin}


def _trip(open_t, close_t, net):
    return {"open_t": open_t, "close_t": close_t, "net": net}


def test_full_fills_pages_forward_past_the_2000_cap():
    # Probe 2026-08-11: userFillsByTime serves ASCENDING from startTime,
    # page-capped at 2000 — a full-lifetime read needs `startTime =
    # last_fill_time + 1` on each call, not a single shot.
    page1 = [_fill(GENESIS_MS + i) for i in range(2000)]
    page2 = [_fill(GENESIS_MS + 2000 + i) for i in range(500)]
    calls = []

    def poster(url, body):
        calls.append(body)
        start = body["startTime"]
        if start == GENESIS_MS:
            return page1
        if start == GENESIS_MS + 2000:
            return page2
        return []

    out = full_fills("0xabc", poster=poster, sleep=lambda s: None)
    assert len(out) == 2500
    assert out[0]["time"] == GENESIS_MS
    assert out[-1]["time"] == GENESIS_MS + 2499
    assert len(calls) == 2  # short second page stopped pagination


def test_full_fills_stops_on_a_single_short_page():
    def poster(url, body):
        return [_fill(GENESIS_MS + i) for i in range(37)]

    out = full_fills("0xabc", poster=poster)
    assert len(out) == 37


def test_full_fills_stops_on_an_empty_page():
    def poster(url, body):
        return []

    out = full_fills("0xabc", poster=poster)
    assert out == []


def test_full_fills_advances_the_cursor_past_the_page_max_not_duplicating():
    # Two fills share the exact same millisecond at the page boundary —
    # the next call must start AFTER that ms, not re-fetch it.
    tied_ms = GENESIS_MS + 1999
    page1 = [_fill(GENESIS_MS + i) for i in range(1999)] + [
        _fill(tied_ms), _fill(tied_ms)]
    seen_starts = []

    def poster(url, body):
        seen_starts.append(body["startTime"])
        if body["startTime"] == GENESIS_MS:
            return page1
        return []

    out = full_fills("0xabc", poster=poster)
    assert len(out) == 2001
    assert seen_starts[1] == tied_ms + 1


def test_full_fills_respects_the_page_cap_as_a_runaway_backstop():
    def poster(url, body):
        # Always a full page: an adversarial/buggy server that never
        # returns a short page must not loop forever.
        return [_fill(body["startTime"] + i) for i in range(2000)]

    out = full_fills("0xabc", poster=poster, page_cap=3)
    assert len(out) == 6000


def test_full_fills_retries_429_with_backoff_then_succeeds():
    # Run 2026-08-11 (150 accounts, --full-history): deep pagination
    # back-to-back across many accounts tripped HL's rate limit, and the
    # caller's bare except-continue silently dropped every throttled
    # account — a "0 found" run that was actually mostly 429s in
    # disguise. This is the fix: retry on 429, still raise on anything
    # else immediately (a real failure must not hide behind a retry).
    calls, sleeps = [], []

    def poster(url, body):
        calls.append(body["startTime"])
        if len(calls) <= 2:
            raise HttpError("POST ... failed: HTTP Error 429: Too Many Requests")
        return [_fill(GENESIS_MS + i) for i in range(37)]

    out = full_fills("0xabc", poster=poster, sleep=lambda s: sleeps.append(s))
    assert len(out) == 37
    assert len(calls) == 3        # 2 failures + 1 success, same startTime
    assert sleeps == [2, 4]       # exponential backoff before each retry


def test_full_fills_does_not_retry_a_non_429_error():
    def poster(url, body):
        raise HttpError("POST ... failed: HTTP Error 500: Internal Server Error")

    try:
        full_fills("0xabc", poster=poster, sleep=lambda s: None)
        assert False, "expected HttpError to propagate"
    except HttpError:
        pass


def test_full_fills_raises_after_exhausting_retries():
    def poster(url, body):
        raise HttpError("HTTP Error 429: Too Many Requests")

    try:
        full_fills("0xabc", poster=poster, sleep=lambda s: None, max_retries=2)
        assert False, "expected HttpError to propagate after exhausting retries"
    except HttpError:
        pass


# --- label_trailing_pnl (point-in-time cohorts, 2026-08-11) ----------------

def test_label_trailing_pnl_marks_none_without_enough_history():
    trips = [_trip(1000, 1010, 5.0)]
    out = label_trailing_pnl(trips, window_s=1000, min_trailing_trips=3)
    assert out[0]["trailing_cohort"] is None


def test_label_trailing_pnl_winner_from_positive_trailing_net():
    trips = [
        _trip(100, 110, 10.0),
        _trip(200, 210, -3.0),
        _trip(300, 310, 8.0),
        _trip(500, 510, -100.0),  # the trip being labeled; its own net must not count
    ]
    out = label_trailing_pnl(trips, window_s=1000, min_trailing_trips=3)
    target = next(t for t in out if t["open_t"] == 500)
    assert target["trailing_cohort"] == "winner"  # 10 - 3 + 8 = +15


def test_label_trailing_pnl_loser_from_negative_trailing_net():
    trips = [
        _trip(100, 110, -10.0),
        _trip(200, 210, -3.0),
        _trip(300, 310, 2.0),
        _trip(500, 510, 1000.0),
    ]
    out = label_trailing_pnl(trips, window_s=1000, min_trailing_trips=3)
    target = next(t for t in out if t["open_t"] == 500)
    assert target["trailing_cohort"] == "loser"  # -10 - 3 + 2 = -11


def test_label_trailing_pnl_excludes_trips_outside_the_window():
    trips = [
        _trip(0, 10, 1000.0),      # far in the past, outside a 100s window
        _trip(400, 410, 5.0),
        _trip(420, 430, 3.0),
        _trip(440, 450, 2.0),
        _trip(500, 510, -1.0),
    ]
    out = label_trailing_pnl(trips, window_s=100, min_trailing_trips=3)
    target = next(t for t in out if t["open_t"] == 500)
    # window is [400, 500): the three recent trips only, net +10 -- the
    # ancient +1000 trip must not rescue an otherwise-losing window.
    assert target["trailing_cohort"] == "winner"


def test_label_trailing_pnl_has_no_lookahead():
    trips = [
        _trip(100, 110, 5.0),
        _trip(200, 210, 3.0),
        _trip(300, 310, 2.0),
        _trip(400, 410, -1000.0),   # closes AFTER the target opens
        _trip(350, 360, -1.0),      # target: opens at 350
    ]
    out = label_trailing_pnl(trips, window_s=1000, min_trailing_trips=3)
    target = next(t for t in out if t["open_t"] == 350)
    # a trip that closes after the target opens must never count toward
    # the target's trailing record, however large its net.
    assert target["trailing_cohort"] == "winner"  # 5 + 3 + 2 = +10
