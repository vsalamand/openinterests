"""Top-trader long/short positioning + quarterly basis.

Ported from `BTCEdge/scripts/positioning_extras.py`:
- divergence: top-trader ACCOUNT ratio vs POSITION ratio disagreeing on side
  (accounts = retail-ish account count, positions = size-weighted / big capital).
- basis: nearest liquid quarterly future's annualized carry vs spot.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

def _quarterly_re(symbol: str):
    return re.compile(re.escape(symbol) + r"_(\d{6})$")


def _divergence(account: float, position: float) -> bool:
    return (account > 1) != (position > 1) or abs(account - position) > 0.5


def _nearest_quarterly(futures_prices: list, spot: "float | None", now_ts: int,
                       symbol_base: str = "BTCUSDT"):
    """Return (symbol, days, annualized_pct) for the nearest quarterly >3 days
    out, or (None, None, None) if none qualify."""
    if not spot:
        return None, None, None
    now = datetime.fromtimestamp(now_ts, tz=timezone.utc)
    candidates = []
    for row in futures_prices or []:
        symbol = row.get("symbol", "")
        m = _quarterly_re(symbol_base).match(symbol)
        if not m:
            continue
        expiry = datetime.strptime(m.group(1), "%y%m%d").replace(tzinfo=timezone.utc)
        days = (expiry - now).days
        if days <= 3:
            continue
        price = float(row["price"])
        ann = (price / spot - 1) * 365 / days
        candidates.append((symbol, days, ann))
    if not candidates:
        return None, None, None
    symbol, days, ann = min(candidates, key=lambda c: c[1])
    return symbol, days, round(100 * ann, 2)


def build_positioning(ls: dict, futures_prices: list, spot: "float | None", now_ts: int,
                      symbol_base: str = "BTCUSDT") -> dict:
    account = ls.get("account")
    position = ls.get("position")
    glob = ls.get("global")

    symbol, days, basis_pct = _nearest_quarterly(futures_prices, spot, now_ts,
                                                 symbol_base=symbol_base)

    return {
        "ls_account": round(account, 2) if account is not None else None,
        "ls_position": round(position, 2) if position is not None else None,
        "ls_global": round(glob, 2) if glob is not None else None,
        "ls_divergence": _divergence(account, position) if account is not None and position is not None else None,
        "basis_annualized_pct": basis_pct,
        "basis_days": days,
        "basis_symbol": symbol,
    }
