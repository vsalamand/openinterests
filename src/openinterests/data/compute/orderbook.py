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
    # Exactly the count the appendix renders (3, `renderers/audit.py`) — a
    # 4th wall living in state but never rendered is a real number the
    # prose could still cite with nothing to verify it against (B-15,
    # weekly review 2026-08-09: confirmed live-exploitable via
    # copywriter_view/pointer_index, which don't truncate either).
    return rows[:3]


def _purge_crossed(bid_walls: list, ask_walls: list, mid: float) -> tuple:
    """One price cannot be a bid wall AND an ask wall.

    Bucketing rounds prices onto a grid, so on a tight book a bid at 1,899
    and an ask at 1,901 both land on 1,900 — which the brief published as
    "bid wall and ask wall at 1,900", one of them flagged crossed and never
    purged (panel 2026-08-07, ETH). That is a printing artefact, not a weak
    signal: drop it at the source instead of asking the model to reason
    around it. The bucket belongs to the heavier side.

    Deliberately NOT filtered: a wall sitting the "wrong" side of the mid.
    The walls are time-averaged over several snapshots while the mid is a
    single average, so a book that moved during the window would lose real
    walls — the first version of this function did exactly that.
    """
    bids, asks = list(bid_walls), list(ask_walls)
    for px in {w["price"] for w in bids} & {w["price"] for w in asks}:
        b = next(w for w in bids if w["price"] == px)
        a = next(w for w in asks if w["price"] == px)
        loser, side = (b, bids) if b["btc"] < a["btc"] else (a, asks)
        side.remove(loser)
    return bids, asks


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
    bid_walls, ask_walls = _purge_crossed(bid_walls, ask_walls, mid)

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
