"""MOVE STOP AND MOVE TARGET IN ONE PRESS (manual trade mandate §0decies, M7; Vincent, 2026-11-08: no old → new step,
the web's standard): Confirm in the price window sends; the page then follows the request until the exchange holds the
new price — « done » — or the trader refused it, its reason said. The position as the page showed it is checked at the
press: changed since, nothing is sent and its new figures are shown."""
from __future__ import annotations

from decimal import Decimal as D

from tests.test_gestures_one_press import _cycle, _partly, _requests, _stops
from tests.test_asset_page import browser, scene  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def test_one_press_sends_the_stop_and_its_status_follows_until_the_exchange_holds_it(tmp_path, sdk_types):
    s = scene(tmp_path)
    plan_id, _entry = _partly(s)
    got = s.desk.move(plan_id, "move_stop", "10.1", shown="100")
    assert got["ok"] and got["request"], got
    assert [r["stop"] for r in _requests(s)] == ["10.1"]                  # sent at the first press
    assert s.desk.move_status(plan_id, got["request"])["state"] == "pending"
    _cycle(s)
    assert _stops(s) == [(D("10.1"), D("100"))]
    assert s.desk.move_status(plan_id, got["request"])["state"] == "done"


def test_a_position_changed_since_it_was_shown_sends_nothing(tmp_path, sdk_types):
    from openinterests.app import web_decide
    s = scene(tmp_path)
    plan_id, entry = _partly(s)
    s.tn.book.fill_part(entry["cloid"], D("50"), D("10.2"))             # 150 held now, 100 shown
    _cycle(s)
    got = s.desk.move(plan_id, "move_stop", "10.1", shown="100")
    assert got["ok"] is False and got["say"] == web_decide.NEW_FIGURES
    assert _requests(s) == []
    assert s.desk.move(plan_id, "move_stop", "10.1", shown="150")["ok"]
    assert [r["stop"] for r in _requests(s)] == ["10.1"]


def test_a_stop_on_the_wrong_side_is_refused_at_the_press_its_reason_said(tmp_path, sdk_types):
    s = scene(tmp_path)
    plan_id, _entry = _partly(s)
    got = s.desk.move(plan_id, "move_stop", "11", shown="100")            # above the price now, for a Long
    assert got["ok"] is False and got["say"]
    assert _requests(s) == []


def test_a_refusal_by_the_trader_is_the_status(tmp_path, sdk_types):
    s = scene(tmp_path)
    plan_id, _entry = _partly(s)
    got = s.desk.move(plan_id, "move_stop", "10.1", shown="100")
    assert got["ok"]
    #: the price goes through the new stop before the trader's cycle (no trade, the mark alone): it refuses, in its words
    s.tn.book.marks["AVAX"], s.tn.main.mids["AVAX"] = D("10.05"), "10.05"
    _cycle(s)
    st = s.desk.move_status(plan_id, got["request"])
    assert st["state"] == "refused" and st["say"], st


def test_one_press_moves_the_target_and_its_status_follows(tmp_path, sdk_types):
    s = scene(tmp_path)
    plan_id, _entry = _partly(s)
    got = s.desk.move(plan_id, "move_target", "12.5", shown="100")
    assert got["ok"] and got["request"]
    assert s.desk.move_status(plan_id, got["request"])["state"] == "pending"
    _cycle(s, 3)
    assert s.desk.move_status(plan_id, got["request"])["state"] == "done"


def test_the_target_is_done_only_when_the_exchange_holds_the_sale_at_its_new_price(tmp_path, sdk_types):
    """Independent review of #1225 (BLOCKER): « done » read the trader's own line and any sale resting — the old one,
    its cancel not answered, made a Target « updated » the exchange did not hold."""
    s = scene(tmp_path)
    plan_id, _entry = _partly(s)
    old = {o["cloid"] for o in s.tn.book.resting.values() if o["coin"] == "AVAX" and o["reduce_only"] and o["trigger"] is None}
    assert old                                                           # the Target's sale for what filled
    s.tn.book.cancel_noop |= old                                         # its cancel does nothing
    got = s.desk.move(plan_id, "move_target", "12.5", shown="100")
    _cycle(s, 3)
    assert s.desk.move_status(plan_id, got["request"])["state"] == "pending"


def test_a_stop_the_exchange_rounds_is_done_at_its_rounded_price_and_says_it(tmp_path, sdk_types):
    """Independent review of #1225 (IMPORTANT): a stop typed 10.1234 rests at 10.124 (rounded up for a Long's sale);
    it is done, and the toast says the price held."""
    s = scene(tmp_path)
    plan_id, _entry = _partly(s)
    got = s.desk.move(plan_id, "move_stop", "10.1234", shown="100")
    _cycle(s, 2)
    st = s.desk.move_status(plan_id, got["request"])
    assert st["state"] == "done" and st["price"] == "10.124", st


def test_one_change_at_a_time(tmp_path, sdk_types):
    """Independent review of #1225 (IMPORTANT; §0decies M3, « un seul changement à la fois »): a second move while the
    first is not answered is refused; once answered, the next one goes."""
    s = scene(tmp_path)
    plan_id, _entry = _partly(s)
    assert s.desk.move(plan_id, "move_stop", "10.1", shown="100")["ok"]
    got = s.desk.move(plan_id, "move_target", "12.5", shown="100")
    assert got["ok"] is False and got["say"] == "A change is under way.", got
    _cycle(s)
    assert s.desk.move(plan_id, "move_target", "12.5", shown="100")["ok"]


def _page(s, tmp_path, browser):
    import re
    from tests.test_asset_page import Served
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    return srv, p


def test_the_page_never_loads_for_ever_when_the_status_does_not_answer(tmp_path, sdk_types, browser):
    """Independent review of #1225 (IMPORTANT): a failed read polled again without its deadline — the button loaded for
    ever. The deadline counts every read, failed or not; then the toast says what the page reads held."""
    s = scene(tmp_path)
    plan_id, _entry = _partly(s)
    srv, p = _page(s, tmp_path, browser)
    p.evaluate("() => { window.oiMoveWait = 1500; }")
    p.route("**/api/move_status", lambda r: r.abort())
    p.click('#oiprep [data-menu="stop"]')
    p.fill(".pm .pin", "10.1")
    p.click(".pm .pgo")
    p.wait_for_selector(".oitoast.no", timeout=15000)
    assert p.inner_text(".oitoast.no b") == "Stop not updated yet"
    assert "Stop held: $10.000" in p.inner_text(".oitoast.no span"), p.inner_text(".oitoast.no")
    assert not p.query_selector(".pm .pgo .oisp")
    srv.server.shutdown()


def test_a_second_change_while_one_runs_is_refused_on_the_page(tmp_path, sdk_types, browser):
    """§0decies M3 (independent review of #1225): Cancel then the window again, Confirm while the first change runs — refused,
    said; the first one's answer never closes the second window."""
    s = scene(tmp_path)
    plan_id, _entry = _partly(s)
    srv, p = _page(s, tmp_path, browser)
    p.click('#oiprep [data-menu="stop"]')
    p.fill(".pm .pin", "10.1")
    p.click(".pm .pgo")
    p.wait_for_selector(".pm .pgo .oisp")
    #: NO × IN THE TICKET'S EDITOR (mock-up 1796555864-7b22, C6, GO and « Ok » of 2026-12-06): Cancel closes it
    p.click(".pm .pno")
    p.click('#oiprep [data-menu="target"]')
    p.fill(".pm .pin", "12.5")
    p.click(".pm .pgo")
    p.wait_for_selector(".oitoast.no")
    assert p.inner_text(".oitoast.no span") == "A change is under way."
    assert len(_requests(s)) == 1
    srv.server.shutdown()


def test_the_stop_is_done_only_when_it_is_the_one_stop_on_the_book(tmp_path, sdk_types):
    """Confirmation review of #1225 (BLOCKER): raised to 10.1, then lowered to 10.05 with the old one's cancel doing
    nothing — two stops rested, the higher triggering first, and « done » at 10.05 was said."""
    s = scene(tmp_path)
    plan_id, _entry = _partly(s)
    got = s.desk.move(plan_id, "move_stop", "10.1", shown="100")
    _cycle(s, 2)
    assert s.desk.move_status(plan_id, got["request"])["state"] == "done"
    held = {o["cloid"] for o in s.tn.book.resting.values() if o["coin"] == "AVAX" and o["trigger"] is not None}
    s.tn.book.cancel_noop |= held
    got = s.desk.move(plan_id, "move_stop", "10.05", shown="100")
    assert got["ok"], got
    _cycle(s, 3)
    assert s.desk.move_status(plan_id, got["request"])["state"] == "pending"
