"""Liquidation ESTIMATE map (not observed) -- ported verbatim from
`BTCEdge/scripts/liq_estimate.py`.

Method: attribute each hourly OI *build* (delta > 0) to longs or shorts by
that hour's price direction, project the added notional onto standard
leverage tiers (10x/25x/50x/100x, 0.5% maintenance margin), and cluster the
resulting liquidation prices into $250 buckets.

This is an ESTIMATE, not an observed liquidation feed -- there is no free
observed source. Every state block this produces carries `estimate: True`,
and every rendered reading built from it MUST say "estimate" (see
renderers/audit.py). Never present these clusters as observed liquidations.
"""
from __future__ import annotations

from collections import Counter

TIERS = [(10, 0.40), (25, 0.30), (50, 0.20), (100, 0.10)]
MM = 0.005
BUCKET = 250


def _top5(counter: Counter) -> list:
    return [{"price": p, "btc": q} for p, q in sorted(counter.items(), key=lambda x: -x[1])[:5]]


def build_liquidations(oi_1h: list, candles_1h: list, spot: float) -> "dict | None":
    if not oi_1h or len(oi_1h) < 2 or not candles_1h:
        return None

    px = {c["t"]: (float(c["o"]), float(c["c"])) for c in candles_1h}

    long_liq: Counter = Counter()
    short_liq: Counter = Counter()
    for i in range(1, len(oi_1h)):
        t = oi_1h[i]["t"]
        d = oi_1h[i]["oi_btc"] - oi_1h[i - 1]["oi_btc"]
        if d <= 0 or t not in px:
            continue
        o, c = px[t]
        entry = (o + c) / 2
        is_long = c >= o
        for lev, w in TIERS:
            qty = d * w
            if is_long:
                lp = entry * (1 - 1 / lev + MM)
                if lp < spot:
                    long_liq[round(lp / BUCKET) * BUCKET] += qty
            else:
                lp = entry * (1 + 1 / lev - MM)
                if lp > spot:
                    short_liq[round(lp / BUCKET) * BUCKET] += qty

    long_clusters = _top5(long_liq)
    short_clusters = _top5(short_liq)

    return {
        "estimate": True,
        "spot": spot,
        "long_clusters": long_clusters,
        "short_clusters": short_clusters,
        "top_long_price": long_clusters[0]["price"] if long_clusters else None,
        "top_long_btc": long_clusters[0]["btc"] if long_clusters else None,
        "top_short_price": short_clusters[0]["price"] if short_clusters else None,
        "top_short_btc": short_clusters[0]["btc"] if short_clusters else None,
    }
