from __future__ import annotations

from openinterests.data.compute.orderbook import build_orderbook_walls


def _snap(bids, asks):
    return {"bids": bids, "asks": asks}


def test_wall_present_in_all_snapshots_is_stable_with_correct_avg():
    # mid = (100000 + 100010) / 2 = 100005; a 10 BTC bid wall at 100000 in
    # every one of 5 snapshots -> seen=5, stable True, avg = 10.0.
    snap = _snap([["100000", "10"]], [["100010", "1"]])
    snapshots = [snap] * 5
    out = build_orderbook_walls(snapshots)
    assert out["samples"] == 5
    wall = out["bid_walls"][0]
    assert wall["price"] == 100000
    assert wall["btc"] == 10.0
    assert wall["seen"] == 5
    assert wall["stable"] is True


def test_wall_present_in_only_two_of_five_is_unstable_with_time_weighted_avg():
    present = _snap([["100000", "10"]], [["100010", "1"]])
    absent = _snap([["99000", "1"]], [["100010", "1"]])  # no 100000 bucket
    snapshots = [present, present, absent, absent, absent]
    out = build_orderbook_walls(snapshots)
    wall = next(w for w in out["bid_walls"] if w["price"] == 100000)
    assert wall["seen"] == 2
    assert wall["stable"] is False
    assert wall["btc"] == 4.0  # (10 + 10) / 5 -- absent snapshots count as 0


def test_levels_outside_range_are_excluded():
    # mid = 100005; a level 10% away from mid falls outside +/-5% and must
    # not appear in the walls at all.
    snap = _snap([["100000", "10"], ["90000", "500"]], [["100010", "1"]])
    out = build_orderbook_walls([snap])
    prices = [w["price"] for w in out["bid_walls"]]
    assert 90000 not in prices


def test_top_three_ordering_by_btc_descending():
    # Only 3 walls per side ever leave build_orderbook_walls — the same
    # count the appendix renders (audit.py). A 4th would be a real wall
    # with nowhere in the rendered table to verify it against (B-15).
    bids = [
        ["100000", "5"],
        ["99900", "20"],
        ["99800", "1"],
        ["99700", "15"],
        ["99600", "8"],
    ]
    snap = _snap(bids, [["100010", "1"]])
    out = build_orderbook_walls([snap])
    assert len(out["bid_walls"]) == 3
    btcs = [w["btc"] for w in out["bid_walls"]]
    assert btcs == sorted(btcs, reverse=True)
    assert btcs[0] == 20.0


def test_returns_none_on_empty_snapshots():
    assert build_orderbook_walls([]) is None


def test_mid_is_mean_of_per_snapshot_mids():
    snap_a = _snap([["100000", "1"]], [["100010", "1"]])   # mid 100005
    snap_b = _snap([["101000", "1"]], [["101010", "1"]])   # mid 101005
    out = build_orderbook_walls([snap_a, snap_b])
    assert out["mid"] == (100005 + 101005) / 2


def test_top_wall_scalars_reflect_largest_wall_each_side():
    snap = _snap(
        [["100000", "5"], ["99900", "20"]],
        [["100100", "3"], ["100200", "12"]],
    )
    out = build_orderbook_walls([snap])
    assert out["top_bid_wall_price"] == 99900
    assert out["top_bid_wall_btc"] == 20.0
    assert out["top_bid_wall_stable"] is True
    assert out["top_ask_wall_price"] == 100200
    assert out["top_ask_wall_btc"] == 12.0
    assert out["top_ask_wall_stable"] is True


def test_snapshot_with_empty_side_is_skipped_but_others_still_used():
    # A snapshot with an empty bids side has no best bid -> mid can't be
    # computed for it, so it's skipped entirely; the remaining usable
    # snapshot still produces walls.
    unusable = _snap([], [["100010", "1"]])
    usable = _snap([["100000", "5"]], [["100010", "1"]])
    out = build_orderbook_walls([unusable, usable])
    assert out is not None
    assert out["bid_walls"][0]["price"] == 100000


def test_top_wall_scalars_none_when_all_snapshots_missing_bids():
    # Every snapshot is missing a usable bid side -> no mid can be computed
    # for any of them -> the whole result is None (no usable snapshot).
    unusable = _snap([], [["100010", "1"]])
    out = build_orderbook_walls([unusable, unusable])
    assert out is None


def test_bucket_and_range_are_tunable():
    snap = _snap([["100050", "10"], ["100000", "5"]], [["100200", "1"]])
    out = build_orderbook_walls([snap], bucket=50)
    # bucket=50 keeps 100050 and 100000 as distinct buckets
    prices = {w["price"] for w in out["bid_walls"]}
    assert {100050, 100000} <= prices


# --- B-08: one price cannot be both walls (panel 2026-08-07, ETH) ---------
def test_a_price_that_appears_on_both_sides_keeps_only_the_heavier_wall():
    """The reader was shown "bid wall 1,900 / ask wall 1,900", one flagged
    crossed and never purged. Bucketing put a bid at 1,899 and an ask at
    1,901 on the same grid point — a printing artefact, not a signal."""
    snap = _snap([["1899", "50"]], [["1901", "5"]])
    out = build_orderbook_walls([snap] * 3, bucket=100)
    bids = [w["price"] for w in out["bid_walls"]]
    asks = [w["price"] for w in out["ask_walls"]]
    assert not (set(bids) & set(asks)), (bids, asks)
    assert 1900 in bids and 1900 not in asks     # the heavier side keeps it


def test_a_moving_book_never_loses_a_real_wall():
    """The first version of the purge filtered against the AVERAGE mid: the
    walls are time-averaged over snapshots while the mid is one number, so
    a book that drifted during the window lost legitimate walls."""
    present = _snap([["100000", "10"]], [["100010", "1"]])
    moved = _snap([["99000", "1"]], [["100010", "1"]])
    out = build_orderbook_walls([present, present, moved, moved, moved])
    assert any(w["price"] == 100000 for w in out["bid_walls"])
