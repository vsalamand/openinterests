"""THE GESTURES' SHEETS — LOT 4 (swing trader experience mandate §1, 2bis, D2): on the page, Move stop, Move Target and
Reduce show their figures « after » before Confirm — the same words as the page —; Confirm within a minute writes the
request the trader checks again; a refused figure disables Confirm; Keep sends nothing."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.research.machine.l4 import registry
from openinterests.research.momentum_breakout import moves as mv
from tests.momentum_v3_example import PID
from tests.test_momentum_testnet_trader import opened
from tests.test_momentum_web_decide import desk
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def requests(tn):
    got = registry.read(tn.sc.approval / mv.REQUESTS)
    return list(got.get("lines") or ())


def rows(st):
    return {r[0]: r[1] for r in st["move"]["rows"]}


def test_move_stop_shows_its_figures_after_then_confirm_asks_the_trader(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.cycle()
    d = desk(tn)
    st = d.press(PID, "move_stop", value="3.30")["state"]
    got = rows(st)
    #: THE CHANGE AND ITS EFFECT ONLY (Vincent, 2026-10-18): the stop old → new, the result at the new stop from the entry
    assert st["move"]["refused"] is None and list(got) == ["Stop", "At the stop"]
    assert got["Stop"] == "$3.1800 → $3.3000"
    assert got["At the stop"].replace("\u2060", "") == "−$54.15"          # 361 × (3.30 − 3.45)
    assert requests(tn) == []                                  # nothing asked before Confirm
    out = d.press(PID, "move_confirm")
    assert out["ok"] and [(l["event"], l["stop"]) for l in requests(tn)] == [(mv.STOP_MOVE, "3.30")]
    tn.cycle()
    assert sorted(D(str(o["trigger"])) for o in tn.book.resting.values() if o["trigger"] is not None) == [D("3.3")]


def test_a_refused_figure_disables_confirm_and_keep_sends_nothing(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.cycle()
    d = desk(tn)
    st = d.press(PID, "move_stop", value="3.60")["state"]       # above the price: it would sell at once
    assert st["move"]["refused"] == "Wrong side of the price 3.45"
    assert not d.press(PID, "move_confirm")["ok"] and requests(tn) == []
    d.press(PID, "move_target", value="3.90")
    assert d.press(PID, "move_keep")["ok"] and requests(tn) == []
    assert not d.press(PID, "move_confirm")["ok"]               # nothing pending any more


def test_reduce_by_a_quarter_shows_what_is_left_and_its_stop(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.cycle()
    d = desk(tn)
    got = rows(d.press(PID, "reduce", value="0.25")["state"])
    assert list(got) == ["Reduce", "Left", "At the stop"]
    assert got["Reduce"] == "90.25 COINA · 25 %" and got["Left"] == "270.75 COINA"
    assert got["At the stop"].replace("\u2060", "") == "−$73.10"         # 270.75 × (3.18 − 3.45)
    assert d.press(PID, "move_confirm")["ok"] and requests(tn)[-1]["fraction"] == "0.25"


def test_a_confirm_after_a_minute_asks_nothing(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.cycle()
    d = desk(tn)
    now = [1_000_000.0]
    d.clock = lambda: now[0]
    d.press(PID, "move_stop", value="3.30")
    now[0] += 61
    assert not d.press(PID, "move_confirm")["ok"] and requests(tn) == []


def test_at_the_stops_after_is_the_book_at_its_stops_plus_this_trade_at_its_limit_and_stop():
    """D1: one signed line at Approve and Confirm — the positions at their resting stops, read on Testnet, plus this
    trade from its limit to its stop."""
    state = {"assetPositions": [{"position": {"coin": "A", "szi": "10", "entryPx": "100"}},
                                {"position": {"coin": "B", "szi": "-5", "entryPx": "50"}},
                                {"position": {"coin": "C", "szi": "3", "entryPx": "20"}}]}
    orders = [{"coin": "A", "isTrigger": True, "reduceOnly": True, "triggerPx": "95", "sz": "10"},
              {"coin": "B", "isTrigger": True, "reduceOnly": True, "triggerPx": "53", "sz": "5"},
              {"coin": "C", "isTrigger": False, "reduceOnly": True, "triggerPx": "0", "sz": "3"}]
    assert mv.at_the_stops(state, orders) == D("-65")              # A −50, B −15, C no stop resting: nothing
    assert mv.this_trade(short=False, qty=361, limit="3.4569", stop="3.18") == D("-99.9609")
    assert mv.this_trade(short=True, qty=10, limit="50", stop="52") == D("-20")


def test_the_trade_card_reads_the_line_with_its_quote(tmp_path, sdk_types):
    from tests.test_momentum_testnet_trader import TN
    tn = TN(tmp_path)
    tn.notify()
    st = desk(tn).state(PID)
    #: NOTHING ELSE RESTS: the row would repeat Risk — none
    assert st["card"]["after"] == ""


def test_at_the_stops_after_is_the_book_s_total_with_another_stop_resting_and_says_an_unread_book():
    """THE BOOK'S TOTAL ALONE — this trade's own is Risk —, never cut between its sign and its digits; unread: said."""
    from types import SimpleNamespace
    from openinterests.research.momentum_breakout import web_decide
    book = {"clearinghouseState": {"assetPositions": [{"position": {"coin": "B", "szi": "10", "entryPx": "100"}}]},
            "frontendOpenOrders": [{"coin": "B", "isTrigger": True, "reduceOnly": True, "triggerPx": "95", "sz": "10"}]}
    desk = SimpleNamespace(_account=lambda: "0xabc", service=SimpleNamespace(_testnet_info=lambda b: book[b["type"]]))
    f, q = {"initial_stop": "3.18", "direction": "long", "side": "long"}, {"qty": "100", "limit_px": "3.45", "stop": "3.18"}
    assert web_decide.stops_after(desk, f, q) == "\u2212\u2060$77.00"            # −50 at B's stop, −27 this trade
    def broken(_b):
        raise OSError("Testnet unreachable")
    desk.service._testnet_info = broken
    assert web_decide.stops_after(desk, f, q) == "Not read"


def test_move_target_shows_the_target_old_to_new_and_close_what_it_closes(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.cycle()
    d = desk(tn)
    got = rows(d.press(PID, "move_target", value="3.90")["state"])
    assert got == {"Target": got["Target"]} and got["Target"].endswith("→ $3.9000")
    d.press(PID, "move_keep")
    st = d.press(PID, "close")["state"]
    assert st["close"] == "confirming" and st["close_rows"] == [["Close", "361 COINA · Long", ""]]


@pytest.mark.render
def test_an_empty_figure_has_no_row_in_a_browser():
    """Seen on the screens: the empty row stayed (a flex row ignores `hidden`) — the real panel, its state answered."""
    pytest.importorskip("playwright.sync_api")
    import json
    from playwright.sync_api import sync_playwright
    from openinterests.research.momentum_breakout import market, ui, web
    page_html = ('<!doctype html><html><head><meta charset="utf-8"><style>' + ui.CSS + market.CSS + '</style></head><body>'
                 '<div class="v6"><div class="tb"><div class="hr"><span>Risk</span><b data-q="risk">$99.96</b></div>'
                 '<div class="hr"><span>At the stops after</span><b class="oi-sk" aria-busy="true" data-q="after"></b></div>'
                 + web.decision_panel({"plan_id": "x"}) + '</div></div></body></html>')
    state = {"panel": "confirming", "card": {"risk": "$99.96", "after": ""}, "quote": {"id": "q"}}

    def answer(route):
        if "/api/state" in route.request.url:
            return route.fulfill(status=200, content_type="application/json", body=json.dumps(state))
        return route.fulfill(status=200, content_type="text/html", body=page_html)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page()
        page.route("http://desk.test/**", answer)
        page.goto("http://desk.test/trade/1/")
        page.wait_for_function("!document.querySelector('[data-q=after]').classList.contains('oi-sk')", timeout=5000)
        shown = page.evaluate("document.querySelector('[data-q=after]').closest('.hr').offsetParent !== null")
        b.close()
    assert shown is False
