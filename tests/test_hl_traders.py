from __future__ import annotations

from analysis.hl_traders import full_fills, GENESIS_MS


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
