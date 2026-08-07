from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

_HORIZON = timedelta(hours=72)
_KEEP_IMPACT = {"High", "Medium"}


# --- ported verbatim from BTCEdge/scripts/macro_and_premium.py ---
def rets(closes, n):
    c = closes[-(n + 1):]
    return [c[i] / c[i - 1] - 1 for i in range(1, len(c))]


def pearson(a, b):
    n = min(len(a), len(b))
    a, b = a[-n:], b[-n:]
    ma, mb = sum(a) / n, sum(b) / n
    cov = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    va = math.sqrt(sum((x - ma) ** 2 for x in a))
    vb = math.sqrt(sum((y - mb) ** 2 for y in b))
    return cov / (va * vb) if va and vb else float("nan")


def _corr(btc_closes, series):
    if not series:
        return None
    try:
        c = pearson(rets(btc_closes, 30), rets(series, 30))
    except (ZeroDivisionError, ValueError):
        return None
    if c is None or math.isnan(c):
        return None
    return round(c, 2)


def _format_events(ff_events, now_ts, structured: "list | None" = None):
    now = datetime.fromtimestamp(now_ts, tz=timezone.utc)
    horizon = now + _HORIZON
    out = []
    for ev in ff_events or []:
        try:
            if not isinstance(ev, dict):
                continue
            if ev.get("country") != "USD" or ev.get("impact") not in _KEEP_IMPACT:
                continue
            dt = datetime.fromisoformat(ev["date"])
            if dt.tzinfo is None:
                continue
            dt = dt.astimezone(timezone.utc)
            if dt < now or dt > horizon:
                continue
            label = f"{dt:%b %d %H:%M} UTC {ev.get('title', '')}"
            bits = []
            if ev.get("forecast"):
                bits.append(f"cons {ev['forecast']}")
            if ev.get("previous"):
                bits.append(f"prior {ev['previous']}")
            if bits:
                label += f" ({', '.join(bits)})"
            out.append(label)
            if structured is not None:
                structured.append({"label": label, "ts": int(dt.timestamp())})
        except Exception:
            continue
    return "; ".join(out) if out else None


def last_friday_of_month(dt: datetime) -> datetime:
    """Deribit monthly options expiry day: the month's last Friday, 08:00 UTC."""
    if dt.month == 12:
        nxt = dt.replace(year=dt.year + 1, month=1, day=1)
    else:
        nxt = dt.replace(month=dt.month + 1, day=1)
    d = nxt - timedelta(days=1)
    while d.weekday() != 4:
        d -= timedelta(days=1)
    return d.replace(hour=8, minute=0, second=0, microsecond=0)


def _expiry_event(now_ts) -> "str | None":
    """Deterministic calendar fact the ForexFactory feed does not carry: the
    Deribit MONTHLY expiry recomposes the dealers' gamma landscape at
    settlement, so the flip quoted the same morning can be stale by 08:00 UTC
    (reader panel 2026-07-31 caught a brief missing it on expiry day)."""
    now = datetime.fromtimestamp(now_ts, tz=timezone.utc)
    exp = last_friday_of_month(now)
    days = (exp.date() - now.date()).days
    if not 0 <= days <= 2:
        return None
    label = f"{exp.strftime('%b')} {exp.day}"
    return (f"{label} 08:00 UTC Deribit monthly options expiry "
            "(gamma repositioning after settlement)")


def build_macro(btc_closes, nq_closes, dxy_closes, ff_events, now_ts) -> dict:
    dated: list = []
    events = _format_events(ff_events, now_ts, structured=dated)
    expiry = _expiry_event(now_ts)
    if expiry:
        events = f"{events}; {expiry}" if events else expiry
    # The NEXT catalyst, structured. The events string is chronological but
    # prose picked from it freely, and three rounds running the brief named
    # tomorrow's payrolls while the day's own claims print was nine hours
    # away (panel 2026-08-05→07). A renderer cannot pick wrong; a model can.
    dated.sort(key=lambda e: e["ts"])
    nxt = dated[0] if dated else None
    return {
        "corr_nq": _corr(btc_closes, nq_closes),
        "corr_dxy": _corr(btc_closes, dxy_closes),
        "events": events,
        "next_event": nxt["label"] if nxt else None,
        "next_event_ts": nxt["ts"] if nxt else None,
    }


# --- ported from BTCEdge/scripts/stablecoins.py ---
def _total(row):
    return row["totalCirculating"].get("peggedUSD", 0)


def build_stablecoins(history) -> "dict | None":
    if not history or len(history) < 31:
        return None
    cur, d7, d30 = _total(history[-1]), _total(history[-8]), _total(history[-31])
    if not d7 or not d30:
        return None
    out = {
        "total_usd": round(cur),
        "change_7d_pct": round(100 * (cur / d7 - 1), 2),
        "change_30d_pct": round(100 * (cur / d30 - 1), 2),
    }
    z = _change_7d_z(history)
    if z is not None:
        out["change_7d_z"] = z
    return out


def _change_7d_z(history) -> "float | None":
    """Z-score of the current 7-day supply drift against the trailing ~90 days
    of 7-day drifts — is this week's move signal or normal variance? (Reader
    panel: a raw -0.87% carries no meaning without the distribution.)"""
    import statistics

    totals = [_total(h) for h in history[-98:]]
    changes = [100 * (totals[i] / totals[i - 7] - 1)
               for i in range(7, len(totals)) if totals[i - 7]]
    if len(changes) < 30:
        return None
    sd = statistics.pstdev(changes[:-1])
    if not sd:
        return None
    return round((changes[-1] - statistics.mean(changes[:-1])) / sd, 2)
