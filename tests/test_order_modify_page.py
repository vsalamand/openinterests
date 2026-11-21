"""MODIFY AN ORDER ON THE BOOK, FROM ITS PAGE (manual trade mandate §0decies, lot B3): Entry, Stop and Target open the
price window; the size the Profile gives at the new prices said before Confirm (the size follows the risk, M2);
Confirm asks it, and the page follows the request until the exchange holds the new order — then the block, the chart
and Orders say it (the old version « Cancelled », the new « Open », as Hyperliquid's Order History)."""
from __future__ import annotations

import pytest
import re
from decimal import Decimal as D

from tests.test_asset_page import _confirmed, browser, scene, text  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _block(s):
    page = s.desk.asset_page("avax", "0")
    return text(page.split('id="oiprep"')[1].split(">", 1)[1].split('<div class="dpos">')[0])


def _orders(s):
    page = s.desk.asset_page("avax", "0")
    return text(page.split('data-panel="Orders"')[1].split('data-panel="History"')[0])


def test_the_window_says_the_size_the_profile_gives_at_the_new_price(tmp_path, sdk_types):
    s = scene(tmp_path)
    plan = _confirmed(s)
    got = s.desk.modify_preview(plan, "stop", "9.9")
    assert got["ok"] and D(got["qty"]) == D("166.66") and got["size"] == "166.66 AVAX · $1,700", got
    assert got["rr"] == "6.0"


def test_a_stop_changed_is_followed_until_the_exchange_holds_it_then_the_page_says_it(tmp_path, sdk_types):
    s = scene(tmp_path)
    plan = _confirmed(s)
    got = s.desk.modify_order(plan, "stop", "9.9")
    assert got["ok"] and got["request"], got
    assert s.desk.modify_status(plan, got["request"])["state"] == "pending"
    s.tn.cycle()
    st = s.desk.modify_status(plan, got["request"])
    assert st["state"] == "done" and st["line"] == "Stop $9.9000 · 166.66 AVAX", st
    block = _block(s)
    assert "Stop $9.9000" in block and "Size 166.66 AVAX · $1,700" in block and "Risk $50.00" in block, block
    assert "RR 6.0" in block and "at fill" not in block
    rows = re.findall(r"Limit buy \$10\.200 (\$[\d.]+) \$12\.000 ([\d.]+) AVAX (On the book|Cancelled)", _orders(s))
    assert rows == [("$9.9000", "166.66", "On the book"), ("$10.000", "250", "Cancelled")], _orders(s)


def test_the_target_alone_keeps_the_size(tmp_path, sdk_types):
    s = scene(tmp_path)
    plan = _confirmed(s)
    assert D(s.desk.modify_preview(plan, "target", "13")["qty"]) == D("250")
    got = s.desk.modify_order(plan, "target", "13")
    s.tn.cycle()
    assert s.desk.modify_status(plan, got["request"])["state"] == "done"
    assert "Target $13.000" in _block(s) and "RR 14.0" in _block(s)


def test_the_entry_changed_gives_the_profile_s_size_at_it(tmp_path, sdk_types):
    s = scene(tmp_path)
    plan = _confirmed(s)
    got = s.desk.modify_preview(plan, "entry", "10.3")
    assert D(got["qty"]) == D("166.66") and got["rr"] == "5.7", got
    req = s.desk.modify_order(plan, "entry", "10.3")
    s.tn.cycle()
    assert s.desk.modify_status(plan, req["request"])["state"] == "done"
    assert "Entry $10.300" in _block(s)


def test_one_change_at_a_time_and_a_refusal_is_the_status(tmp_path, sdk_types):
    s = scene(tmp_path)
    plan = _confirmed(s)
    first = s.desk.modify_order(plan, "stop", "9.9")
    again = s.desk.modify_order(plan, "target", "13")
    assert again["ok"] is False and again["say"] == "A change is under way."
    s.tn.book.reject_modify = True
    s.tn.cycle()
    st = s.desk.modify_status(plan, first["request"])
    assert st["state"] == "refused" and "Cannot modify" in st["say"], st
    assert "Stop $10.000" in _block(s)


def test_an_order_filled_in_part_is_not_changed_from_the_page(tmp_path, sdk_types):
    s = scene(tmp_path)
    plan = _confirmed(s)
    [entry] = [o for o in s.tn.book.resting.values() if not o["reduce_only"] and o["coin"] == "AVAX"]
    s.tn.book.fill_part(entry["cloid"], D("100"), D("10.2"))
    s.tn.cycle()
    got = s.desk.modify_order(plan, "stop", "9.9")
    assert got["ok"] is False and "filled" in got["say"].lower(), got


@pytest.mark.render
@pytest.mark.journey
def test_on_the_page_the_order_s_stop_is_changed_in_its_window_with_its_size_then_a_toast(tmp_path, sdk_types, browser):
    """The journey (§0decies, reviews/48 m1–m4): the order's Stop opens the window; a price typed says its size under
    the field; Confirm loads; the trader's cycle; the toast « Order updated »; the block at the new stop and size."""
    import re as _re
    from tests.test_asset_page import Served
    s = scene(tmp_path)
    _confirmed(s)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(_re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.click('#oiprep [data-menu="stop"]')
    p.fill(".pm .pin", "9.9")
    p.wait_for_function("() => /Size 166\\.66 AVAX/.test((document.querySelector('.pm .psz') || {}).textContent || '')")
    #: THE CHANGE ASKED BEFORE THE TRADER'S CYCLE (Fable's review of 2026-11-20): the spinner shows at the click, before
    #: the request is written — a cycle run first found nothing to apply, and the page waited for its 30 s
    with p.expect_response("**/api/modify_order"):
        p.click(".pm .pgo")
    p.wait_for_selector(".pm .pgo .oisp")
    s.tn.cycle()
    p.wait_for_selector(".oitoast", timeout=20000)
    assert text(p.inner_html(".oitoast")) == "Order updated Stop $9.9000 · 166.66 AVAX", p.inner_html(".oitoast")
    p.wait_for_function("() => /Stop \\$9\\.9000/.test(document.getElementById('oiprep').innerText.replace(/\\s+/g, ' '))")
    assert "Size 166.66 AVAX · $1,700" in text(p.inner_html("#oiprep"))
    srv.server.shutdown()


def test_a_stop_beyond_the_liquidation_is_refused_in_the_window_before_confirm(tmp_path, sdk_types):
    """Consolidated review of lot B (BLOCKER) and §0decies M2: a level the order's leverage cannot hold is said in the
    window, never sent."""
    s = scene(tmp_path)
    plan = _confirmed(s)
    got = s.desk.modify_preview(plan, "stop", "9")
    assert got["ok"] is False and "liquidation" in got["say"], got
    assert s.desk.modify_order(plan, "stop", "9")["ok"] is False
