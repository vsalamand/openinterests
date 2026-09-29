"""HYPERLIQUID ASSET CONTEXTS, CAPTURED EVERY 5 MINUTES — Momentum Breakout
Swing, mandate §3bis (`docs/machine/MOMENTUM-BREAKOUT-SWING-MANDATE.md`).

WHAT ONE CAPTURE HOLDS
----------------------
One `metaAndAssetCtxs` read: for every listed perpetual, `openInterest`
(in contracts, not dollars), `markPx`, `oraclePx`, `funding` (hourly) and
`dayNtlVlm`, as Hyperliquid serves them, with the read instant. A delisted
perpetual is not captured. A perpetual whose value cannot be read is left
out of that capture and named in `invalid`: its absence later reads as
missing history, never as a default.

WHY IT EXISTS
-------------
Hyperliquid serves no open-interest history. The filter compares the open
interest of the scan's own read, at instant t, with the capture closest to
t − 72 h, admitted only within ±10 minutes (`open_interest_at`).

ROLLING WINDOW
--------------
One gzip file per UTC day, `asset-ctx-YYYY-MM-DD.jsonl.gz`, one JSON line
per capture. `prune` keeps today and the seven previous days: raw data
roll; the decision values a scan draws from them are kept with its plans.
"""
from __future__ import annotations

import gzip
import json
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

from openinterests.research.paper.market import Unavailable, post_json

SOURCE = "metaAndAssetCtxs"
#: The five values kept, in this order.
FIELDS = ("openInterest", "markPx", "oraclePx", "funding", "dayNtlVlm")
RETENTION_DAYS = 7
D_MINUS_3_MS = 72 * 3600 * 1000
ADMITTED_MS = 10 * 60 * 1000
PREFIX, SUFFIX = "asset-ctx-", ".jsonl.gz"


def _value(field: str, text) -> "str | None":
    """The value as served, if it is a finite number within its field's range."""
    if not isinstance(text, str):
        return None
    try:
        number = Decimal(text)
    except InvalidOperation:
        return None
    if not number.is_finite():
        return None
    if field in ("markPx", "oraclePx") and number <= 0:
        return None
    if field in ("openInterest", "dayNtlVlm") and number < 0:
        return None
    return text


def read(*, post=post_json, clock=time.time) -> dict:
    """One capture, or `Unavailable` when the answer is not understood."""
    try:
        answer = post({"type": SOURCE})
    except Unavailable:
        raise
    except Exception as exc:                            # noqa: BLE001
        raise Unavailable(f"{SOURCE}: {type(exc).__name__}") from None
    t_ms = int(clock() * 1000)
    if not (isinstance(answer, list) and len(answer) == 2
            and isinstance(answer[0], dict) and isinstance(answer[1], list)
            and isinstance(answer[0].get("universe"), list)):
        raise Unavailable(f"{SOURCE}: answer not understood")
    universe, contexts = answer[0]["universe"], answer[1]
    if len(universe) != len(contexts) or not universe:
        raise Unavailable(f"{SOURCE}: {len(universe)} perpetuals, {len(contexts)} contexts")
    ctx, invalid = {}, []
    for listing, context in zip(universe, contexts):
        name = listing.get("name") if isinstance(listing, dict) else None
        if not isinstance(name, str) or not name:
            raise Unavailable(f"{SOURCE}: a perpetual without a name")
        if listing.get("isDelisted"):
            continue
        values = [_value(f, context.get(f)) if isinstance(context, dict) else None
                  for f in FIELDS]
        if None in values:
            invalid.append(name)
        else:
            ctx[name] = values
    return {"t_ms": t_ms, "source": SOURCE, "ctx": ctx, "invalid": sorted(invalid)}


def _day(t_ms: int) -> str:
    return datetime.fromtimestamp(t_ms / 1000, timezone.utc).strftime("%Y-%m-%d")


def append(root, capture: dict) -> Path:
    """Append one capture to its UTC day's file."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    path = root / f"{PREFIX}{_day(capture['t_ms'])}{SUFFIX}"
    with gzip.open(path, "at") as f:
        f.write(json.dumps(capture, separators=(",", ":")) + "\n")
    return path


def prune(root, *, now_ms: int) -> list:
    """Remove the day files older than the window; return their names."""
    oldest = (datetime.fromtimestamp(now_ms / 1000, timezone.utc).date()
              - timedelta(days=RETENTION_DAYS)).isoformat()
    removed = []
    for path in sorted(Path(root).glob(f"{PREFIX}*{SUFFIX}")):
        if path.name[len(PREFIX):-len(SUFFIX)] < oldest:
            path.unlink()
            removed.append(path.name)
    return removed


def _captures(root, first_ms: int, last_ms: int):
    """Every capture read between two instants, from the day files they span."""
    days = {_day(first_ms), _day(last_ms)}
    for day in sorted(days):
        path = Path(root) / f"{PREFIX}{day}{SUFFIX}"
        if not path.exists():
            continue
        with gzip.open(path, "rt") as f:
            for line in f:
                capture = json.loads(line)
                if first_ms <= capture["t_ms"] <= last_ms:
                    yield capture


def open_interest_at(root, coin: str, target_ms: int) -> "tuple | None":
    """(open interest, read instant) of the capture closest to `target_ms`,
    admitted within ±10 minutes; the earlier one at equal distance; None
    when no capture of `coin` is admitted."""
    best = None
    for capture in _captures(root, target_ms - ADMITTED_MS, target_ms + ADMITTED_MS):
        values = capture["ctx"].get(coin)
        if values is None:
            continue
        key = (abs(capture["t_ms"] - target_ms), capture["t_ms"])
        if best is None or key < best[0]:
            best = (key, Decimal(values[0]), capture["t_ms"])
    return None if best is None else (best[1], best[2])
