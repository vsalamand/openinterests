"""ETF net-flow block (clock-free).

Manual operator input is the primary path; a best-effort auto-fetch is the
fallback; when neither is available the block still renders with an honest
`unavailable` status so the read can say "ETF flow not scored".

`build_etf(manual, auto, now_ts)` always returns a dict carrying at least a
`status`. A manual entry older than 2 days is downgraded to `stale` and its
number dropped -- never report a week-old flow as today's.
"""
from __future__ import annotations

from datetime import datetime, timezone

_STALE_AFTER = 2 * 86400  # more than 2 days old -> stale


def _parse_date_ts(date: str) -> "int | None":
    try:
        return int(datetime.strptime(date, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())
    except (ValueError, TypeError):
        return None


def build_etf(manual, auto, now_ts: int) -> dict:
    if isinstance(manual, dict):
        ts = _parse_date_ts(manual.get("date"))
        if ts is not None and (now_ts - ts) > _STALE_AFTER:
            out = {k: v for k, v in manual.items() if k != "net_musd"}
            out["status"] = "stale"
            out["note"] = (manual.get("note") or "") + " (stale)"
            return out
        out = dict(manual)
        if "status" not in out:
            out["status"] = "manual" if out.get("net_musd") is not None else "unavailable"
        return out

    if isinstance(auto, dict):
        return auto

    return {"status": "unavailable", "source": None, "net_musd": None,
            "note": "no verified free source"}
