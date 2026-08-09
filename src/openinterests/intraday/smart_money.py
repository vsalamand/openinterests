"""Smart-money archiver — the intraday-2.2 forward lab's 7th (ablation-
only) axis, capture-or-lose (docs/INTRADAY-2.2-SELECTION.md, comex
amendment #5, Vincent's go 2026-08-09).

The tracked cohort: top HL accounts by trailing month ROI with meaningful
size (the same first-pass filter `analysis/hl_traders.py`'s on-chain
study used) — refreshed weekly, capped small (~10) to keep the poll at
the spec's own budget ("~10 requests/15min, all public, no keys").

Every ~15 minutes, ONE net-position snapshot per tracked coin is appended
to `data/hl_smart.jsonl` — never a diff computed live: the archive is
raw snapshots, like `market_history.jsonl`, and "Δnet position over the
60min before a trigger" (the axis this feeds) is derived from consecutive
snapshots at READ time, not guessed at capture time. Archives only —
this module NEVER enters the confluence score itself until its own
ablation on forward fills (comex amendment #5): until then it is pure
instrumentation, ARCHIVE-ONLY BY DESIGN.
"""
from __future__ import annotations

import json
from pathlib import Path

from openinterests.data.http import get_json, post_json

HL = "https://api.hyperliquid.xyz/info"
LEADERBOARD = "https://stats-data.hyperliquid.xyz/Mainnet/leaderboard"

ACCOUNTS_CACHE = Path("data/hl_smart_accounts.json")
ACCOUNTS_REFRESH_S = 7 * 86400
SNAPSHOT_PATH = Path("data/hl_smart.jsonl")
LAST_POLL_PATH = Path("data/.hl_smart-last-poll")
POLL_INTERVAL_S = 15 * 60

TOP_N = 10
MIN_ACCOUNT_USD = 100_000
COINS = ("BTC", "ETH")


def _month_roi(row: dict) -> float:
    for w in row.get("windowPerformances") or []:
        if isinstance(w, (list, tuple)) and len(w) == 2 and w[0] == "month":
            try:
                return float(w[1].get("roi") or 0)
            except (TypeError, ValueError, AttributeError):
                return 0.0
    return 0.0


def _account_value(row: dict) -> float:
    try:
        return float(row.get("accountValue") or 0)
    except (TypeError, ValueError):
        return 0.0


def top_intraday_accounts(*, getter=get_json, top_n: int = TOP_N,
                          min_usd: float = MIN_ACCOUNT_USD) -> list:
    """Top `top_n` addresses by trailing month ROI, above `min_usd` —
    the same selection `analysis/hl_traders.py`'s on-chain study used as
    its first-pass filter, capped small for the live poll budget."""
    data = getter(LEADERBOARD)
    rows = data.get("leaderboardRows") if isinstance(data, dict) else data
    rows = [r for r in (rows or [])
            if isinstance(r, dict) and r.get("ethAddress")
            and _account_value(r) >= min_usd]
    rows.sort(key=_month_roi, reverse=True)
    return [r["ethAddress"] for r in rows[:top_n]]


def refresh_accounts(now_ts: int, *, getter=get_json,
                     cache_path: Path = ACCOUNTS_CACHE,
                     refresh_s: int = ACCOUNTS_REFRESH_S,
                     top_n: int = TOP_N) -> list:
    """The tracked address list, refreshed weekly. A stale or missing
    cache re-fetches; a fetch failure falls back to the stale cache
    (never blocks a poll on a flaky leaderboard call)."""
    cached = None
    if cache_path.exists():
        try:
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            cached = None
    if cached and now_ts - cached.get("ts", 0) < refresh_s:
        return cached["accounts"]
    try:
        accounts = top_intraday_accounts(getter=getter, top_n=top_n)
    except Exception:  # noqa: BLE001 — a bad refresh keeps the old list
        if cached:
            return cached["accounts"]
        return []
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps({"ts": now_ts, "accounts": accounts}),
                          encoding="utf-8")
    return accounts


def poll_positions(accounts: list, coin: str, *, poster=post_json) -> dict:
    """One snapshot: net + gross notional of the tracked cohort's `coin`
    positions, right now. One account's failure never drops the rest."""
    net = long_usd = short_usd = 0.0
    n = 0
    for addr in accounts:
        try:
            st = poster(HL, {"type": "clearinghouseState", "user": addr})
        except Exception:  # noqa: BLE001
            continue
        for ap in (st or {}).get("assetPositions") or []:
            pos = ap.get("position") or {}
            if pos.get("coin") != coin:
                continue
            try:
                szi = float(pos.get("szi"))
                value = abs(float(pos.get("positionValue") or 0))
            except (TypeError, ValueError):
                continue
            if not szi:
                continue
            n += 1
            if szi > 0:
                net += value
                long_usd += value
            else:
                net -= value
                short_usd += value
    return {"coin": coin, "net_usd": round(net, 2),
            "long_usd": round(long_usd, 2), "short_usd": round(short_usd, 2),
            "n_positions": n}


def maybe_archive(now_ts: int, *, coins: tuple = COINS, getter=None,
                  poster=None, last_poll_path: Path = LAST_POLL_PATH,
                  snapshot_path: Path = SNAPSHOT_PATH,
                  accounts_cache: Path = ACCOUNTS_CACHE,
                  poll_interval_s: int = POLL_INTERVAL_S) -> "list | None":
    """Called every scan pass; internally throttled to ~POLL_INTERVAL_S.
    Returns the snapshots written, or None when it was too soon to poll —
    the caller (a $0, no-LLM cron) never needs to track the interval
    itself. `getter`/`poster` fall back to the real HTTP calls on None,
    like every other fetcher in this codebase — a caller forwarding its
    own optional param straight through (scan_once's `smart_getter`)
    must not silently turn "use the real one" into "call None"."""
    getter = getter or get_json
    poster = poster or post_json
    if last_poll_path.exists():
        try:
            last = int(last_poll_path.read_text(encoding="utf-8").strip())
        except (ValueError, OSError):
            last = 0
        if now_ts - last < poll_interval_s:
            return None
    accounts = refresh_accounts(now_ts, getter=getter,
                                cache_path=accounts_cache)
    if not accounts:
        return None
    snaps = []
    snapshot_path.parent.mkdir(parents=True, exist_ok=True)
    with snapshot_path.open("a", encoding="utf-8") as f:
        for coin in coins:
            snap = poll_positions(accounts, coin, poster=poster)
            snap["ts"] = now_ts
            f.write(json.dumps(snap, sort_keys=True) + "\n")
            snaps.append(snap)
    last_poll_path.parent.mkdir(parents=True, exist_ok=True)
    last_poll_path.write_text(str(now_ts), encoding="utf-8")
    return snaps
