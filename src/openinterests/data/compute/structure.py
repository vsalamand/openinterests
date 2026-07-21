from __future__ import annotations

from collections import Counter


def ema(vals: list, n: int) -> list:
    """EMA seeded with the SMA of the first n values (ported from BTCEdge)."""
    if len(vals) < n:
        return []
    k = 2 / (n + 1)
    out = [sum(vals[:n]) / n]
    for v in vals[n:]:
        out.append(v * k + out[-1] * (1 - k))
    return out


def vprofile(candles: list, bucket: int = 100, va: float = 0.70) -> dict:
    """Volume profile POC + value-area boundaries. Typical price = (h+l+c)/3,
    weighted by total volume (buy+sell). Ported from BTCEdge structure.py."""
    buckets: Counter = Counter()
    for c in candles:
        tp = (float(c["h"]) + float(c["l"]) + float(c["c"])) / 3
        vol = float(c.get("vb", 0)) + float(c.get("vs", 0))
        buckets[round(tp / bucket) * bucket] += vol
    if not buckets:
        return {"poc": None, "val": None, "vah": None}
    total = sum(buckets.values())
    poc = max(buckets, key=buckets.get)
    keys = sorted(buckets)
    i = keys.index(poc)
    lo = hi = i
    acc = buckets[poc]
    while acc < va * total:
        below = buckets[keys[lo - 1]] if lo > 0 else -1
        above = buckets[keys[hi + 1]] if hi < len(keys) - 1 else -1
        if above >= below and above >= 0:
            hi += 1; acc += buckets[keys[hi]]
        elif below >= 0:
            lo -= 1; acc += buckets[keys[lo]]
        else:
            break
    return {"poc": poc, "val": keys[lo], "vah": keys[hi]}


def _ema_last(closes: list, n: int):
    e = ema(closes, n)
    return round(e[-1]) if e else None


def build_structure(spot: float, candles_1d: list, candles_4h: list,
                    candles_1h_week: list) -> dict:
    """Assemble the `structure` block from MMT candles."""
    prior_day = candles_1d[-2] if len(candles_1d) >= 2 else candles_1d[-1]
    latest_day = candles_1d[-1]
    closes_1d = [float(c["c"]) for c in candles_1d]
    vp = vprofile(candles_1h_week, bucket=100, va=0.70)
    return {
        "spot_usd": spot,
        "pdh": float(prior_day["h"]),
        "pdl": float(prior_day["l"]),
        "day_low": float(latest_day["l"]),
        "day_high": float(latest_day["h"]),
        "last_4h_closes": [round(float(c["c"])) for c in candles_4h[-3:]],
        "vp_week": vp,
        "ema_1d": {"20": _ema_last(closes_1d, 20),
                   "50": _ema_last(closes_1d, 50),
                   "200": _ema_last(closes_1d, 200)},
    }
