"""THE TRADER'S RELIABILITY, LOT 1A (swing trader experience mandate §2, §4, §7.2 – 7.3): the free margin read on the
order's DEX; after the fill, a margin that cannot be read is written « not read » — never « holds », never a close —
and read again next cycle; the sale at the Target placed again from Hyperliquid's own state when none rests, one at
most, never once it has executed."""
from __future__ import annotations

from decimal import Decimal

from tests.test_momentum_testnet_trader import TN, opened
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

D = Decimal


# -- the free margin, on the order's DEX ------------------------------------------------------------------------------

def test_the_free_margin_is_the_order_s_dex_s(tmp_path, sdk_types):
    tn = TN(tmp_path)
    tn.book.dex_withdrawable = {"xyz": D("5")}
    assert tn.trader._free_margin("xyz:HOOD") == D("5")
    assert tn.trader._free_margin("COINA") == D("1000")


def test_the_send_reads_the_free_margin_of_its_own_market(tmp_path, sdk_types, monkeypatch):
    tn = TN(tmp_path)
    asked = []
    real = tn.trader._free_margin
    monkeypatch.setattr(tn.trader, "_free_margin", lambda coin: asked.append(coin) or real(coin))
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    assert asked == ["COINA"] and tn.held() == 361


# -- after the fill: three states, never « holds » unread ------------------------------------------------------------

def test_an_unread_margin_is_written_not_read_never_holds_never_a_close_then_read_again(tmp_path, sdk_types):
    tn = TN(tmp_path)
    tn.notify()
    tn.confirm()
    real = tn.book._position
    tn.book._position = lambda c, n: {k: v for k, v in real(c, n).items() if k != "leverage"}
    tn.cycle(dt=2)
    tn.cycle()
    [c] = tn.log("margin_checked")                               # written once while it stays unread
    assert (c["holds"], c["why"]) == (None, "not read")
    assert not tn.log("close") and tn.held() == 361 and tn.stops()
    assert not [m for m in tn.sent if "the position is closed" in m]
    assert not _targets(tn)                                      # never « holds »: nothing placed on it
    tn.book._position = real
    tn.cycle()
    assert [c["holds"] for c in tn.log("margin_checked")] == [None, True]
    assert len(_targets(tn)) == 1


# -- the sale at the Target, from Hyperliquid's own state --------------------------------------------------------------

def _targets(tn):
    return {oid: o for oid, o in tn.book.resting.items() if o["trigger"] is None and o["reduce_only"]}


def _target_orders(tn):
    return [c for c in tn.book.calls if c["verb"] == "order" and c["reduce_only"] and "limit" in c["type"]
            and c["type"]["limit"]["tif"] == "Gtc"]


def test_a_target_sale_cancelled_by_hand_is_placed_again_once_with_an_alert(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.cycle()
    [(oid, o)] = _targets(tn).items()
    del tn.book.resting[oid]                                     # cancelled on Hyperliquid, the journal unaware
    tn.book.status[o["cloid"]] = ["canceled", oid, 0]
    tn.cycle()
    assert len(_target_orders(tn)) == 2 and len(_targets(tn)) == 1
    [alert] = [m for m in tn.sent if "Target sale not resting" in m]
    assert "Target sale not resting · placed again for 361 at " in alert
    for _ in range(3):
        tn.cycle()
    assert len(_target_orders(tn)) == 2 and len(_targets(tn)) == 1


def test_a_target_sale_resting_is_never_doubled(tmp_path, sdk_types):
    tn = opened(tmp_path)
    for _ in range(4):
        tn.cycle()
    assert len(_target_orders(tn)) == 1 and len(_targets(tn)) == 1


def test_a_target_sale_that_executed_is_never_placed_again(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.cycle()
    [(oid, o)] = _targets(tn).items()
    tn.book._fill("COINA", oid, "A", D(100), o["limit"])        # partly sold at the Target, then cancelled
    del tn.book.resting[oid]
    tn.book.status[o["cloid"]] = ["canceled", oid, 0]
    for _ in range(3):
        tn.cycle()
    assert len(_target_orders(tn)) == 1 and not _targets(tn)
    assert not [m for m in tn.sent if "Target sale not resting" in m]


def test_the_campaign_review_counts_a_margin_not_read_as_no_fault():
    """« holds: null » is a margin not read, never a fault the review would report (swing mandate, lot 1a)."""
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location(
        "campaign_review_1a", Path(__file__).resolve().parents[1] / "scripts" / "machine" / "campaign_review.py")
    cr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cr)
    t = {"res": None, "recorded": None, "entry_fills": [1], "outcome": "target", "at_ms": 2, "entry_qty": None,
         "quantity": None, "entry_avg": None, "limit": None, "stop": None, "side": "long",
         "orders": [{"trigger_px": "1"}], "messages": {}, "approve_ms": 1, "confirm_ms": 1, "decision": "approuvée",
         "margin": [{"event": "margin", "at_ms": 1}, {"event": "margin_checked", "holds": None, "why": "not read"},
                    {"event": "margin_checked", "holds": True, "why": None}]}
    got = cr.anomalies(t, fills_read=True, funding_read=True, first_margin_ms=1)
    assert not [x for x in got if "marge relue non conforme" in x]
    t["margin"][1] = {"event": "margin_checked", "holds": False, "why": "the position is in cross margin"}
    assert [x for x in cr.anomalies(t, fills_read=True, funding_read=True, first_margin_ms=1)
            if "marge relue non conforme : the position is in cross margin" in x]
