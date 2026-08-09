"""Daily positioning snapshot — the funding/OI/L-S percentile axis of the
intraday-2.2 confluence score (docs/INTRADAY-2.2-SELECTION.md).

"Daily snapshot" per the spec (not 5m-resolution): one HTTP call each for
OI and L/S history, refreshed once per UTC day and cached — cheap enough
that the */5 scan cron can call this every pass with no extra cost past
the first pass of the day.
"""
from __future__ import annotations

import bisect
import json
from pathlib import Path

from openinterests.intraday import session as S

CACHE_DIR = Path("data")
OI_LS_TRAIL_DAYS = 30
MIN_TRAIL_ROWS = 15


def _percentile_rank(sorted_vals: list, x: "float | None") -> "float | None":
    """Where `x` sits in [0, 100] against a pre-sorted distribution — the
    inverse of `session.pct_of` (value -> percentile, not percentile ->
    value). None on an empty distribution or a missing value."""
    if not sorted_vals or x is None:
        return None
    i = bisect.bisect_left(sorted_vals, x)
    return round(100 * i / len(sorted_vals), 1)


def _funding_pctile(funding: list, today: int) -> "float | None":
    """Latest settled rate's |value| against its trailing 90d distribution
    — the same window `intraday.context.funding_ctx_for` uses, but read
    as a single percentile RANK rather than a per-event threshold."""
    trail = sorted(abs(r["fr"]) for r in funding
                   if today - 90 * S.DAY_S <= r["t"] < today)
    latest = next((r["fr"] for r in reversed(funding) if r["t"] < today),
                  None)
    if latest is None or len(trail) < 60:
        return None
    return _percentile_rank(trail, abs(latest))


def daily_positioning_snapshot(asset: str, now_ts: int, funding: list, *,
                               oi_fetcher=None, ls_fetcher=None,
                               cache_path: "Path | None" = None) -> dict:
    """{"funding_pctile", "oi_pctile", "ls_pctile"}, refreshed once per
    UTC day. `funding` is the caller's already-fetched funding history
    (no extra call). A fetch failure on OI/L-S degrades that axis to
    None (unjudgeable) — it never blocks the scan pass."""
    symbol = f"{asset}USDT"
    today = S.day_of(now_ts)
    cache_path = cache_path or (CACHE_DIR / f".positioning_{asset}.json")
    if cache_path.exists():
        try:
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            if cached.get("day") == today:
                return cached["snapshot"]
        except (json.JSONDecodeError, OSError):
            pass

    snap = {"funding_pctile": _funding_pctile(funding, today)}

    try:
        from openinterests.data.adapters.binance import fetch_oi_hist
        oi_fetcher = oi_fetcher or fetch_oi_hist
        rows = sorted(
            oi_fetcher(period="1d", from_ts=today - (OI_LS_TRAIL_DAYS + 1) * S.DAY_S,
                      to_ts=today, symbol=symbol),
            key=lambda r: r["t"])
        vals = [r["oi_btc"] for r in rows]
        snap["oi_pctile"] = (_percentile_rank(sorted(vals[:-1]), vals[-1])
                             if len(vals) >= MIN_TRAIL_ROWS else None)
    except Exception:  # noqa: BLE001 — one axis degrading never blocks the scan
        snap["oi_pctile"] = None

    try:
        from openinterests.data.adapters.binance import fetch_long_short_hist
        ls_fetcher = ls_fetcher or fetch_long_short_hist
        vals = ls_fetcher(period="1d", limit=OI_LS_TRAIL_DAYS + 1, symbol=symbol)
        snap["ls_pctile"] = (_percentile_rank(sorted(vals[:-1]), vals[-1])
                             if len(vals) >= MIN_TRAIL_ROWS else None)
    except Exception:  # noqa: BLE001
        snap["ls_pctile"] = None

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps({"day": today, "snapshot": snap}),
                          encoding="utf-8")
    return snap
