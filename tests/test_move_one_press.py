"""MOVE STOP AND MOVE TARGET IN ONE PRESS (manual trade mandate §0decies, M7; Vincent, 2026-11-08: no old → new step,
the web's standard): Confirm in the price window sends; the page then follows the request until the exchange holds the
new price — « done » — or the trader refused it, its reason said. The position as the page showed it is checked at the
press: changed since, nothing is sent and its new figures are shown."""
from __future__ import annotations

from decimal import Decimal as D

from tests.test_gestures_one_press import _cycle, _partly, _requests, _stops
from tests.test_asset_page import scene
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
    assert s.desk.move_status(plan_id, got["request"]) == {"state": "done", "say": ""}


def test_a_position_changed_since_it_was_shown_sends_nothing(tmp_path, sdk_types):
    from openinterests.research.momentum_breakout import web_decide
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
    assert s.desk.move_status(plan_id, got["request"]) == {"state": "done", "say": ""}
