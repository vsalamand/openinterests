"""Smart-money archiver (docs/INTRADAY-2.2-SELECTION.md, comex amendment
#5, Vincent's go 2026-08-09). Archive-only, read-only, no keys — every
test here drives fake getter/poster callables, zero network."""
from __future__ import annotations

import json

from openinterests.intraday import smart_money as sm


def _leaderboard(rows):
    return lambda url: {"leaderboardRows": rows}


def _row(addr, roi, value=200_000.0):
    return {"ethAddress": addr, "accountValue": str(value),
            "windowPerformances": [["day", {"roi": "0"}],
                                   ["month", {"roi": str(roi)}]]}


def test_top_intraday_accounts_filters_by_size_and_sorts_by_month_roi():
    rows = [_row("0xA", roi=0.10), _row("0xB", roi=0.40),
            _row("0xC", roi=0.25, value=50_000.0),   # under MIN_ACCOUNT_USD
            _row("0xD", roi=0.30)]
    out = sm.top_intraday_accounts(getter=_leaderboard(rows), top_n=2)
    assert out == ["0xB", "0xD"]                      # ranked, size-filtered


def test_refresh_accounts_uses_the_weekly_cache_then_refetches(tmp_path):
    cache = tmp_path / "accounts.json"
    calls = {"n": 0}

    def getter(url):
        calls["n"] += 1
        return {"leaderboardRows": [_row("0xFRESH", roi=0.5)]}

    a1 = sm.refresh_accounts(1_000_000, getter=getter, cache_path=cache)
    assert a1 == ["0xFRESH"] and calls["n"] == 1
    # Same week: no re-fetch.
    a2 = sm.refresh_accounts(1_000_100, getter=getter, cache_path=cache)
    assert a2 == a1 and calls["n"] == 1
    # Past the 7-day window: re-fetches.
    sm.refresh_accounts(1_000_000 + sm.ACCOUNTS_REFRESH_S + 1,
                        getter=getter, cache_path=cache)
    assert calls["n"] == 2


def test_refresh_accounts_falls_back_to_the_stale_cache_on_a_bad_fetch(tmp_path):
    cache = tmp_path / "accounts.json"
    cache.write_text(json.dumps({"ts": 0, "accounts": ["0xOLD"]}),
                     encoding="utf-8")

    def broken_getter(url):
        raise RuntimeError("leaderboard down")

    out = sm.refresh_accounts(sm.ACCOUNTS_REFRESH_S + 10,
                              getter=broken_getter, cache_path=cache)
    assert out == ["0xOLD"]                            # never blocks a poll


def _position(coin, szi, value):
    return {"position": {"coin": coin, "szi": str(szi),
                         "positionValue": str(value)}}


def test_poll_positions_nets_long_and_short_and_skips_other_coins():
    def poster(url, body):
        addr = body["user"]
        if addr == "0xLONG":
            return {"assetPositions": [_position("BTC", 1.5, 100_000.0)]}
        if addr == "0xSHORT":
            return {"assetPositions": [_position("BTC", -0.5, 30_000.0),
                                       _position("ETH", 2.0, 5_000.0)]}
        raise RuntimeError("account fetch failed")

    snap = sm.poll_positions(["0xLONG", "0xSHORT", "0xDEAD"], "BTC",
                             poster=poster)
    assert snap["coin"] == "BTC"
    assert snap["long_usd"] == 100_000.0
    assert snap["short_usd"] == 30_000.0
    assert snap["net_usd"] == 70_000.0
    assert snap["n_positions"] == 2               # 0xDEAD skipped, ETH excluded


def test_maybe_archive_respects_the_poll_interval(tmp_path):
    last = tmp_path / "last-poll"
    snap = tmp_path / "snap.jsonl"
    accounts = tmp_path / "accounts.json"
    accounts.write_text(json.dumps({"ts": 0, "accounts": ["0xA"]}),
                        encoding="utf-8")

    def getter(url):
        raise AssertionError("must not refresh accounts inside the cooldown")

    def poster(url, body):
        return {"assetPositions": []}

    out = sm.maybe_archive(1_000_000, getter=getter, poster=poster,
                           last_poll_path=last, snapshot_path=snap,
                           accounts_cache=accounts)
    assert out is not None and len(out) == len(sm.COINS)
    assert last.read_text(encoding="utf-8").strip() == "1000000"
    lines = snap.read_text(encoding="utf-8").splitlines()
    assert len(lines) == len(sm.COINS)

    # Inside the cooldown: skips, appends nothing new.
    skipped = sm.maybe_archive(1_000_100, getter=getter, poster=poster,
                               last_poll_path=last, snapshot_path=snap,
                               accounts_cache=accounts)
    assert skipped is None
    assert len(snap.read_text(encoding="utf-8").splitlines()) == len(lines)

    # Past the interval: polls again.
    again = sm.maybe_archive(1_000_000 + sm.POLL_INTERVAL_S + 1,
                             getter=getter, poster=poster,
                             last_poll_path=last, snapshot_path=snap,
                             accounts_cache=accounts)
    assert again is not None
    assert len(snap.read_text(encoding="utf-8").splitlines()) == 2 * len(lines)


def test_maybe_archive_skips_quietly_with_no_tracked_accounts(tmp_path):
    last = tmp_path / "last-poll"
    snap = tmp_path / "snap.jsonl"
    accounts = tmp_path / "accounts.json"

    def getter(url):
        return {"leaderboardRows": []}      # nobody clears the size filter

    out = sm.maybe_archive(1_000_000, getter=getter,
                           poster=lambda *a: {"assetPositions": []},
                           last_poll_path=last, snapshot_path=snap,
                           accounts_cache=accounts)
    assert out is None
    assert not snap.exists()
