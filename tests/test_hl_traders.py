from __future__ import annotations

from analysis.hl_traders import full_fills, GENESIS_MS
from openinterests.data.http import HttpError


def _fill(t, coin="BTC"):
    return {"time": t, "coin": coin}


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
