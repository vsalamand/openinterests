"""THE GESTURES' SHEETS — LOT 4 (swing trader experience mandate §1, 2bis, D2): on the page, Move stop, Move Target and
Reduce show their figures « after » before Confirm — the same words as the page —; Confirm within a minute writes the
request the trader checks again; a refused figure disables Confirm; Keep sends nothing."""
from __future__ import annotations

from decimal import Decimal as D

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
    assert st["move"]["refused"] is None and got["New stop"] == "$3.3000" and got["Stop resting"] == "$3.1800"
    assert set(got) == {"Stop resting", "New stop", "At the stop after", "To the stop after", "Initial risk"}
    assert got["At the stop after"].replace("\u2060", "").endswith(" · max −$100.00"), got["At the stop after"]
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
    assert st["move"]["refused"].startswith("A stop at 3.60 is on the wrong side of the price")
    assert not d.press(PID, "move_confirm")["ok"] and requests(tn) == []
    d.press(PID, "move_target", value="3.90")
    assert d.press(PID, "move_keep")["ok"] and requests(tn) == []
    assert not d.press(PID, "move_confirm")["ok"]               # nothing pending any more


def test_reduce_by_a_quarter_shows_what_is_left_and_its_stop(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.cycle()
    d = desk(tn)
    got = rows(d.press(PID, "reduce", value="0.25")["state"])
    assert got["Reduce"] == "25 % · 90.25 COINA" and got["Left"] == "270.75 COINA"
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
    after = st["card"]["after"]
    assert "this trade \u2212\u2060$" in after and not after.startswith("not read")
    #: NEVER CUT BETWEEN A SIGN AND ITS DIGITS: a word joiner after every minus
    assert after.count("\u2212") == after.count("\u2212\u2060") >= 1
