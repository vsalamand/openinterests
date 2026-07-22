"""Time-weighted order-book walls (anti-spoofing) -- ported verbatim from
`BTCEdge/scripts/orderbook_walls_tw.py`.

Method: sample the book N times, bucket levels within +/-`rng` of each
snapshot's mid into `bucket`-sized price buckets, and time-weight-average the
qty per bucket across snapshots (an absent snapshot counts as 0). A wall's
`seen == samples` -> `stable`: the persistence signal that distinguishes real
liquidity from spoofing (an order posted and cancelled before execution).

PURE: no I/O, no sleep. `snapshots` is a list of already-fetched depth dicts
(see adapters/binance.fetch_depth_samples).
"""
from __future__ import annotations

from collections import Counter, defaultdict


def _walls_for_side(acc_side: dict, samples: int) -> list:
    rows = []
    for p, qs in acc_side.items():
        avg = sum(qs) / samples
        seen = len(qs)
        rows.append({"price": p, "btc": avg, "seen": seen, "stable": seen == samples})
    rows.sort(key=lambda w: -w["btc"])
    return rows[:4]


def build_orderbook_walls(snapshots: list, *, bucket=100, rng=0.05) -> "dict | None":
    samples = len(snapshots)
    if samples == 0:
        return None

    acc = {"bids": defaultdict(list), "asks": defaultdict(list)}
    mids = []

    for snap in snapshots:
        bids = snap.get("bids") if snap else None
        asks = snap.get("asks") if snap else None
        if not bids or not asks:
            continue
        mid = (float(bids[0][0]) + float(asks[0][0])) / 2
        mids.append(mid)
        for side, levels in (("bids", bids), ("asks", asks)):
            bucketed = Counter()
            for px, qty in levels:
                px, qty = float(px), float(qty)
                if abs(px - mid) / mid <= rng:
                    bucketed[round(px / bucket) * bucket] += qty
            for p, q in bucketed.items():
                acc[side][p].append(q)

    if not mids:
        return None

    bid_walls = _walls_for_side(acc["bids"], samples)
    ask_walls = _walls_for_side(acc["asks"], samples)
    mid = sum(mids) / len(mids)

    top_bid = bid_walls[0] if bid_walls else None
    top_ask = ask_walls[0] if ask_walls else None

    return {
        "mid": mid,
        "samples": samples,
        "bid_walls": bid_walls,
        "ask_walls": ask_walls,
        "top_bid_wall_price": top_bid["price"] if top_bid else None,
        "top_bid_wall_btc": top_bid["btc"] if top_bid else None,
        "top_bid_wall_stable": top_bid["stable"] if top_bid else None,
        "top_ask_wall_price": top_ask["price"] if top_ask else None,
        "top_ask_wall_btc": top_ask["btc"] if top_ask else None,
        "top_ask_wall_stable": top_ask["stable"] if top_ask else None,
    }
