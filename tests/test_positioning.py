"""Daily positioning snapshot (docs/INTRADAY-2.2-SELECTION.md) — the
funding/OI/L-S percentile confluence axis."""
from __future__ import annotations

from openinterests.intraday.positioning import (
    _funding_pctile, _percentile_rank, daily_positioning_snapshot,
)

D = 1786406400  # 2026-08-11T00:00Z


def test_percentile_rank_is_the_inverse_of_pct_of():
    assert _percentile_rank([1, 2, 3, 4, 5], 3) == 40.0
    assert _percentile_rank([1, 2, 3, 4, 5], 10) == 100.0
    assert _percentile_rank([], 3) is None
    assert _percentile_rank([1, 2, 3], None) is None


def test_funding_pctile_reads_only_the_latest_settled_pre_today_rate():
    funding = [{"t": D - (i + 1) * 8 * 3600, "fr": 0.0001} for i in range(80)]
    funding.append({"t": D - 3600, "fr": 0.008})   # elevated, before today
    funding.append({"t": D + 3600, "fr": 0.09})    # AFTER today: must not leak in
    assert _funding_pctile(funding, D) == 98.8      # the pre-today outlier wins
    assert _funding_pctile(funding[:59], D) is None  # under the 60-row floor


def test_daily_positioning_snapshot_is_cached_per_utc_day(tmp_path):
    calls = {"oi": 0, "ls": 0}

    def oi_fetcher(period, from_ts, to_ts, symbol):
        calls["oi"] += 1
        return [{"t": from_ts + i * 86400, "oi_btc": 100000.0 + i}
                for i in range(31)]

    def ls_fetcher(period, limit, symbol):
        calls["ls"] += 1
        return [1.0 + i * 0.05 for i in range(limit)]

    cache = tmp_path / "pos.json"
    s1 = daily_positioning_snapshot("BTC", D, [], oi_fetcher=oi_fetcher,
                                    ls_fetcher=ls_fetcher, cache_path=cache)
    assert s1["oi_pctile"] == 100.0 and s1["ls_pctile"] == 100.0
    assert calls == {"oi": 1, "ls": 1}
    # Same UTC day, later timestamp: cached, no re-fetch.
    daily_positioning_snapshot("BTC", D + 3600, [], oi_fetcher=oi_fetcher,
                               ls_fetcher=ls_fetcher, cache_path=cache)
    assert calls == {"oi": 1, "ls": 1}
    # Next day: re-fetches.
    from openinterests.intraday.session import DAY_S
    daily_positioning_snapshot("BTC", D + DAY_S, [], oi_fetcher=oi_fetcher,
                               ls_fetcher=ls_fetcher, cache_path=cache)
    assert calls == {"oi": 2, "ls": 2}


def test_a_fetch_failure_degrades_only_its_own_axis(tmp_path):
    def broken(*a, **k):
        raise RuntimeError("fapi down")

    snap = daily_positioning_snapshot(
        "BTC", D, [], oi_fetcher=broken, ls_fetcher=broken,
        cache_path=tmp_path / "pos.json")
    assert snap == {"funding_pctile": None, "oi_pctile": None,
                    "ls_pctile": None}
