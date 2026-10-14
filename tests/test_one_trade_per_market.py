"""ONE TRADE PER MARKET, NAMED — Vincent, 2026-10-14 (lot 4 mock-up, revision 2): two recommendations on one market
compete; once a trade occupies the market the other order is refused, and the refusal SAYS THE RULE. One family of
words, wherever it is produced: the trader's state (the page's status « Not takeable · … » and Telegram's « ⛔ Not
executable now: … ») and the trader's own check at the send (« no trade »).

Written before the change: the words were « a trade (#59) is active on INJ » and « a position is already open on
RSR: one trade at a time »."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research.momentum_breakout import testnet as tn

from tests.test_momentum_testnet_trader import opened, add_second_plan, OTHER
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the SDK types the trader signs with

PLAN = {"instrument": "RSR", "status": "active", "entry_window": {"state": "waiting"}, "initial_stop": "0.0019",
        "target": {"price": "0.0031"}}


def why(**kw):
    args = dict(plan=PLAN, mark=D("0.002"), positions=[], open_orders=[], undetermined=False, in_flight=[])
    return tn.why_no_trade(**{**args, **kw})


def test_at_the_send_a_position_on_the_market_names_the_rule_and_the_open_trade():
    assert why(positions=[{"coin": "RSR", "net": 100}], numbers={"RSR": 82}) == "one trade per market · #82 open on RSR"


def test_without_the_open_trade_s_number_the_position_is_named():
    assert why(positions=[{"coin": "RSR", "net": -5}]) == "one trade per market · a position is open on RSR"


def test_a_live_order_on_the_market_names_the_rule_too():
    assert why(open_orders=[{"coin": "RSR"}]) == "one trade per market · an order is live on RSR"


def test_the_no_trade_message_reads_like_the_card_and_the_page():
    """Vincent, 2026-10-14 (« ok sur tout »): « Nothing was sent: one trade per market · #82 open on RSR. »"""
    text = tn.no_trade(82, "RSR", why_text=why(positions=[{"coin": "RSR", "net": 100}], numbers={"RSR": 82}))
    assert text.endswith("Nothing was sent: one trade per market · #82 open on RSR.")


def test_another_market_s_position_refuses_nothing():
    assert why(positions=[{"coin": "INJ", "net": 15}], numbers={"INJ": 59}) is None


def test_the_trader_s_state_and_its_send_check_say_the_rule(tmp_path, sdk_types):
    tn_ = opened(tmp_path)
    add_second_plan(tn_)
    out = tn_.sc.press("a", OTHER)
    #: the page's status and Telegram read the trader's state: « one trade per market · #1 open on COINA »
    assert "one trade per market · #1 open on COINA" in out["reponse"]
    assert "is active on" not in out["reponse"]
