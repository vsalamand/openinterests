"""ORDERS IS THE ASSET'S ORDER HISTORY (manual trade mandate §0decies, M5; Vincent, 2026-11-08: « les anciens ordres sont
dans la section Orders, avec un statut cancel, comme sur Hyperliquid »): every order sent on the asset, newest first —
Time, Type, Entry, Stop, Target, Size, Status (Open, Filled, Cancelled; a part filled said with it) —; the tab's count
the orders still open."""
from __future__ import annotations

import re
from decimal import Decimal as D

from tests.test_asset_page import _confirmed, scene, text
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _orders(s):
    page = s.desk.asset_page("avax", "0")
    pane = text(page.split('data-panel="Orders"')[1].split('data-panel="History"')[0])
    count = re.search(r'data-tab="Orders"[^>]*>Orders(?:<span class="tc">(\d+)</span>)?', page)
    return pane, int(count.group(1) or 0) if count else 0


def test_an_order_resting_is_open_in_the_history(tmp_path, sdk_types):
    s = scene(tmp_path)
    _confirmed(s)
    pane, count = _orders(s)
    assert "Time Type Entry Stop Target Size Status" in pane, pane
    #: NO WORD FOR AN ORDER RESTING (Vincent, 2026-11-21: « on s'en fout de on the book »)
    assert re.search(r"\d\d:\d\d Limit buy \$10\.200 \$10\.000 \$12\.000 250 AVAX", pane) and "On the book" not in pane, pane
    assert count == 1


def test_a_cancelled_order_stays_cancelled_under_the_next_one(tmp_path, sdk_types):
    s = scene(tmp_path)
    plan = _confirmed(s)
    assert s.desk.press(plan, "cancel")["ok"]
    for _ in range(4):
        s.tn.cycle()
    s.tn.cycle(dt=60)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "9.9", "target": "12"})
    st = s.desk.approve_asset("AVAX")["state"]
    assert s.desk.press(st["plan_id"], "confirm", quote_at=st["quote"]["id"])["ok"], st
    s.tn.cycle(dt=2)
    s.tn.cycle()
    pane, count = _orders(s)
    rows = re.findall(r"\d\d:\d\d Limit buy \$10\.200 (\$[\d.]+) \$12\.000 ([\d.]+) AVAX( Cancelled)?", pane)
    assert rows == [("$9.9000", "166.66", ""), ("$10.000", "250", " Cancelled")], pane
    assert count == 1


def test_a_part_filled_is_said_with_its_status_and_a_whole_fill_is_filled(tmp_path, sdk_types):
    s = scene(tmp_path)
    _confirmed(s)
    [entry] = [o for o in s.tn.book.resting.values() if not o["reduce_only"] and o.get("coin") == "AVAX"]
    s.tn.book.fill_part(entry["cloid"], D("100"), D("10.2"))
    for _ in range(2):
        s.tn.cycle()
    pane, count = _orders(s)
    assert "250 AVAX 100 filled" in pane and count == 1, pane
    s.fill_at("10.2")
    pane, count = _orders(s)
    assert "250 AVAX Filled" in pane and count == 0, pane


def test_an_order_the_exchange_rejected_says_rejected():
    """Independent review of #1225 (MINOR): Hyperliquid's Order History says « Rejected », never « Cancelled », for an
    order it refused — read from the executor's own « closed · rejected » line."""
    from openinterests.app import web_decide
    ended = dict(qty=D("250"), filled=D(0), events={"sent", "closed"}, closed={"outcome": "not filled"}, limit=True)
    assert web_decide.order_status(**ended, rejected=True) == "Rejected"
    assert web_decide.order_status(**ended, rejected=False) == "Cancelled"
    assert web_decide.order_status(qty=D("250"), filled=D("100"), events={"sent", "entry_end"}, closed={}, limit=True,
                                   rejected=False) == "Cancelled · 100 filled"


def test_a_market_order_is_never_open():
    """Confirmation review of #1225 (IMPORTANT): an IOC filled in part stayed « Open · 47.98 filled » for ever and was
    counted open — the exchange holds nothing of its rest."""
    from openinterests.app import web_decide
    ioc = dict(qty=D("100"), events={"sent", "entry"}, closed={}, limit=False, rejected=False)
    assert web_decide.order_status(**ioc, filled=D("47.98")) == "Cancelled · 47.98 filled"
    assert web_decide.order_status(**ioc, filled=D("100")) == "Filled"
    assert web_decide.order_status(**ioc, filled=D(0)) == "Sent"


def test_a_market_order_the_exchange_rejects_reads_rejected_in_the_tab(tmp_path, sdk_types):
    """Confirmation review of #1225: the executor's journal is not a chained registry — read as one it was empty, and a
    rejected order showed « Cancelled ». The whole scene now: Hyperliquid refuses a Market buy, Orders says Rejected."""
    s = scene(tmp_path)
    s.tn.book.reject_next = "Insufficient margin to place order."
    s.desk.prepare("AVAX", {"kind": "market", "stop": "10", "target": "12"})
    q = s.desk.asset("AVAX")["figures"]["quote"]
    assert s.desk.place("AVAX", q["id"])["ok"]
    for _ in range(3):
        s.tn.cycle()
    pane, count = _orders(s)
    assert re.search(r"Market buy Market \$10\.000 \$12\.000 [\d.]+ AVAX Rejected", pane), pane
    assert count == 0
