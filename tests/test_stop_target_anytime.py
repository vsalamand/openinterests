"""A STOP AND A TARGET SET, MOVED OR REMOVED AT ANY TIME (Vincent, 2026-11-29: « Un stop ou une target sont optionnels et
peuvent être supprimés après une entrée, même si un trader est en position » ; « Un stop et une target peuvent être
modifiés à tout moment. Même en pending order ou en position » — capital contract R8 corrected, §1.2, §2.1; framing 74,
§4.3). R8 forced in the tests (`revision.CONTRACT`); the code's switch R8 since 2026-11-29.

ON A POSITION HELD, A MANUAL TRADE — any position, opened here or elsewhere:
- « Remove stop » (R8 only) and « Remove Target » (R7 too): THE ACTION, WRITTEN — one `cancel`, the oid Hyperliquid lists
  for that trigger of the position, on its market, nothing else cancelled; « Stop removed », « Target removed »; its
  record without it;
- « Move stop » under R8 bounded by the price's side alone, never by the risk recorded, never refused for want of one.
A STRATEGY'S TRADE (taken from an idea): its stop never removed, its move bounded by its risk as today.
AN ORDER ON THE BOOK, NOTHING FILLED: its stop set (R8), moved (as today: its size the risk confirmed at the new prices),
removed (R8: its size kept, at most the trading capital ÷ the price); its Target set, moved, removed (R7 too) —
« Cancel », then the limit placed again, the stop first, then the limit with its Target attached in one `order`.
A LIMIT FILLED IN PART: « Move stop » refused as today (`AFTER_ENTRY`) — a stated limit."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.account import files as account_files
from openinterests.orders import relay as RL
from openinterests.orders import revision
from tests.profile_scene import set_profile
from tests.test_orders_manage import play
from tests.test_orders_relay import A, enable, t  # noqa: F401 — the fixture
from tests.test_orders_sequences import kinds, own, run
from tests.test_ticket_optional_levels import _desk
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


@pytest.fixture
def r8(monkeypatch):
    monkeypatch.setattr(revision, "CONTRACT", "R8")


def _held(t, **plan):  # noqa: F811
    """A market placed here, its stop 10 and its Target 12 (the position's), 1.5 held at 10.5."""
    _desk(t, **plan)
    assert run(t, "enter") == (200, {"done": True, "say": None})
    t.hl_.entry = D("10.5")
    t.hl_.sent.clear()


def _oid(t, tpsl):
    (oid,) = [k for k, v in t.hl_.resting.items() if v.get("tpsl") == tpsl]
    return oid


def _cancels(t):
    return [(c["a"], c["o"]) for p in t.hl_.sent for c in p["action"].get("cancels", ())]


def _elsewhere(t):  # noqa: F811
    enable(t)
    t.hl_.sent.clear()
    t.hl_.position, t.hl_.entry = D("2"), D("10.5")
    t.hl_.resting = {7: {"c": "0x" + "1" * 32, "tpsl": "sl", "px": "10", "b": False, "pos": True, "sz": "0.0"},
                     8: {"c": "0x" + "2" * 32, "tpsl": "tp", "px": "12", "b": False, "pos": True, "sz": "0.0"}}


# -- a position held: Remove stop, Remove Target ----------------------------------------------------------------------

def test_r8_remove_stop_cancels_the_position_s_stop_alone_by_its_oid(t, r8):  # noqa: F811
    _held(t)
    sl, tp = _oid(t, "sl"), _oid(t, "tp")
    assert play(t, "remove_stop") == (200, {"done": True, "say": "Stop removed"})
    assert kinds(t) == ["cancel"] and _cancels(t) == [(1, sl)]
    assert list(t.hl_.resting) == [tp] and t.hl_.position == D("1.5")
    rec = own(t).opened("AVAX")
    assert rec["stop"] is None and rec["risk"] is None and rec["stop_cloid"] is None and rec["target"] == "12"


def test_remove_target_cancels_the_position_s_target_alone_under_r7_too(t):  # noqa: F811
    _held(t)
    sl, tp = _oid(t, "sl"), _oid(t, "tp")
    assert play(t, "remove_target") == (200, {"done": True, "say": "Target removed"})
    assert kinds(t) == ["cancel"] and _cancels(t) == [(1, tp)] and list(t.hl_.resting) == [sl]
    assert own(t).opened("AVAX")["target"] is None and own(t).opened("AVAX")["stop"] == "10"


def test_under_r7_remove_stop_is_refused_nothing_sent(t, r7):  # noqa: F811
    _held(t)
    assert play(t, "remove_stop") == (409, {"say": RL.STOP_REQUIRED})
    assert t.hl_.sent == []


def test_r8_a_strategy_s_stop_is_never_removed(t, r8):  # noqa: F811
    _held(t, idea="an-idea")
    assert own(t).opened("AVAX")["idea"] == "an-idea"
    assert play(t, "remove_stop") == (409, {"say": RL.STRATEGY_STOP})
    assert t.hl_.sent == []


@pytest.mark.parametrize("gesture, tpsl", (("remove_stop", "sl"), ("remove_target", "tp")))
def test_r8_a_position_opened_elsewhere_has_its_trigger_removed_r8_1_2(t, r8, gesture, tpsl):  # noqa: F811
    _elsewhere(t)
    oid = _oid(t, tpsl)
    assert play(t, gesture)[0] == 200
    assert _cancels(t) == [(1, oid)] and oid not in t.hl_.resting and len(t.hl_.resting) == 1
    assert own(t).opened("AVAX") is None


@pytest.mark.parametrize("gesture", ("remove_stop", "remove_target"))
def test_nothing_to_remove_nothing_sent(t, r8, gesture):  # noqa: F811
    _held(t)
    t.hl_.resting = {}
    assert play(t, gesture)[0] == 409 and t.hl_.sent == []
    t.hl_.position = D(0)
    assert play(t, gesture)[0] == 409 and t.hl_.sent == []


def test_the_line_offers_remove_stop_under_r8_only_never_a_strategy_s_and_remove_target_always(r8):
    assert RL.line_gestures(None, [])["remove_stop"] is True                         # opened elsewhere
    assert RL.line_gestures({"stop": "10"}, [])["remove_stop"] is True
    assert RL.line_gestures({"stop": "10", "idea": "i"}, [])["remove_stop"] is False
    revision.CONTRACT = "R7"
    assert RL.line_gestures({"stop": "10"}, [])["remove_stop"] is False
    assert RL.line_gestures({"stop": "10"}, [])["remove_target"] is True


# -- a position held: Move stop under R8 --------------------------------------------------------------------------------

def test_r8_move_stop_of_a_manual_trade_is_bounded_by_the_price_s_side_alone(t, r8):  # noqa: F811
    _held(t)
    #: 1.5 × (10.5 − 8) = 3.75, far above the risk confirmed (0.75): moved
    assert play(t, "move_stop", price="8")[1]["say"] == "Stop updated"
    assert play(t, "move_stop", price="10.6")[1]["say"].startswith("Wrong side of the price")


def test_under_r7_move_stop_keeps_its_risk_bound(t, r7):  # noqa: F811
    _held(t)
    status, r = play(t, "move_stop", price="8")
    assert status == 409 and "risk per trade" in r["say"]


def test_r8_move_stop_of_a_position_opened_elsewhere_needs_no_risk_read(t, r8):  # noqa: F811
    _elsewhere(t)
    assert play(t, "move_stop", price="9")[1]["say"] == "Stop updated"


def test_r8_a_strategy_s_move_stop_keeps_its_risk_bound(t, r8):  # noqa: F811
    _held(t, idea="an-idea")
    status, r = play(t, "move_stop", price="8")
    assert status == 409 and "risk per trade" in r["say"]


# -- an order on the book ---------------------------------------------------------------------------------------------

def _resting(t, **plan):  # noqa: F811
    _desk(t, limit="10.2", gtc=True, **plan)
    assert run(t, "enter") == (200, {"done": True, "say": None})
    t.hl_.sent.clear()


def _placed(t, i):
    a = t.hl_.sent[i]["action"]
    return a.get("grouping"), [(w["t"].get("trigger", {}).get("tpsl") or w["t"]["limit"]["tif"], w["p"], w["s"])
                               for w in a["orders"]]


def test_r8_remove_stop_of_an_order_on_the_book_keeps_its_size(t, r8):  # noqa: F811
    _resting(t)
    assert play(t, "modify", key="stop", remove=True)[1]["say"] == "Order updated"
    assert kinds(t)[:1] == ["cancel"] and kinds(t)[-1] == "order/normalTpsl"
    assert _placed(t, len(t.hl_.sent) - 1) == ("normalTpsl", [("Gtc", "10.2", "1.5"), ("tp", "12", "1.5")])
    assert sorted(v.get("tpsl", "limit") for v in t.hl_.resting.values()) == ["limit", "tp"]
    rec = own(t).opened("AVAX")
    assert (rec["limit"], rec["qty"], rec["stop"]) == ("10.2", "1.5", None)


def test_r8_remove_stop_of_an_order_on_the_book_above_the_trading_capital_is_refused(t, r8):  # noqa: F811
    with account_files.account(A):
        set_profile(t.root, "15")
    _resting(t)
    assert play(t, "modify", key="stop", remove=True) == (409, {"say": "Max $15"})
    assert t.hl_.sent == []


def test_r8_a_stop_set_on_an_order_without_one_is_bounded_as_at_the_entry(t, r8):  # noqa: F811
    """Its size kept, its loss at the stop at most the Profile's max loss — above it « Max $x », nothing sent."""
    with account_files.account(A):
        set_profile(t.root, "10000", risk=("usd", "0.5"))
    _resting(t, stop=None)
    assert play(t, "modify", key="stop", price="9.8") == (409, {"say": "Max $0.50"})     # 1.5 × 0.4 = 0.60
    assert t.hl_.sent == []
    assert play(t, "modify", key="stop", price="9.9")[1]["say"] == "Order updated"        # 1.5 × 0.3 = 0.45
    assert own(t).opened("AVAX")["stop"] == "9.9" and own(t).opened("AVAX")["qty"] == "1.5"


def test_r8_an_account_with_only_a_watchlist_in_its_profile_manages_an_order_s_stop(t, r8):  # noqa: F811
    """The adversarial review of 7c1d3e70, finding B: the star creates a profile.json without a capital; read, it bounds
    as no file does (no capital set), never « the Profile is not read »."""
    from openinterests.app import watchlist
    _resting(t, stop=None)
    with account_files.account(A):
        watchlist.star(t.root, "BTC", True, base=None, at_ms=1)
    assert play(t, "modify", key="stop", price="9.9")[1]["say"] == "Order updated"
    assert play(t, "modify", key="stop", price="9.8")[1]["say"] == "Order updated"
    assert play(t, "modify", key="stop", remove=True)[1]["say"] == "Order updated"
    assert play(t, "modify", key="entry", price="10.3")[1]["say"] == "Order updated"
    assert own(t).opened("AVAX")["limit"] == "10.3" and own(t).opened("AVAX")["stop"] is None


def test_under_r7_an_order_s_stop_is_never_removed(t, r7):  # noqa: F811
    _resting(t)
    assert play(t, "modify", key="stop", remove=True) == (409, {"say": RL.STOP_REQUIRED})
    assert t.hl_.sent == []


def test_r8_a_strategy_s_order_keeps_its_stop(t, r8):  # noqa: F811
    _resting(t, idea="an-idea")
    assert play(t, "modify", key="stop", remove=True) == (409, {"say": RL.STRATEGY_STOP})


def test_an_order_s_target_removed_then_set_again_under_r7(t):  # noqa: F811
    _resting(t)
    assert play(t, "modify", key="target", remove=True)[1]["say"] == "Order updated"
    assert _placed(t, len(t.hl_.sent) - 1) == (None, [("Gtc", "10.2", "1.5")]) or \
        _placed(t, len(t.hl_.sent) - 1) == ("na", [("Gtc", "10.2", "1.5")])
    assert own(t).opened("AVAX")["target"] is None and own(t).opened("AVAX")["stop"] == "10"
    t.hl_.sent.clear()
    assert play(t, "modify", key="target", price="12.5")[1]["say"] == "Order updated"
    assert _placed(t, len(t.hl_.sent) - 1) == ("normalTpsl", [("Gtc", "10.2", "1.5"), ("tp", "12.5", "1.5")])
    assert own(t).opened("AVAX")["target"] == "12.5"


def test_an_order_s_level_on_the_wrong_side_of_its_limit_is_refused(t):  # noqa: F811
    _resting(t, target=None)
    assert play(t, "modify", key="target", price="10")[1]["say"] == "The stop and the Target must be either side of the entry."
    assert t.hl_.sent == []


def test_its_step_is_judged_on_the_position_its_press_confirmed():
    """« Remove stop », « Remove Target »: its cancel relayed only on the position its press confirmed (`on_position`,
    the relay's « Position changed »)."""
    from openinterests.orders import sequences as SQ
    assert SQ.on_position(dict(SQ.remove("AVAX", True, "stop", 7, 1), confirmed=["1.5", "10.5"]))


# -- the adversarial review of these gestures (head b9da675e), each finding a test ------------------------------------

def test_an_interrupted_removal_dies_with_its_page_never_signed_by_a_later_press(t):  # noqa: F811
    """Finding 1: « Remove Target » prepared, never signed nor relayed (its page gone), then — past its life — « Move
    stop » pressed: never the old cancel handed back to sign, never « Target removed »; the press asked is the one done."""
    from tests.test_orders_relay import call
    _held(t)
    tp = _oid(t, "tp")
    first = call(t, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "remove_target", "gid": "a" * 32})
    assert first[0] == 200 and first[1].get("id")
    t.clock_.t += 120
    assert play(t, "move_stop", price="10.2")[1]["say"] == "Stop updated"
    assert _cancels(t) == [] and tp in t.hl_.resting


def test_a_strategy_s_order_keeps_its_idea_through_a_cancel_and_re_place(t, r8):  # noqa: F811
    """Finding 2: « Remove Target » on a strategy's order on the book re-places it — its record still the idea's: its
    stop never removable after (R8 §1.2)."""
    _resting(t, idea="an-idea")
    assert play(t, "modify", key="target", remove=True)[1]["say"] == "Order updated"
    assert own(t).opened("AVAX").get("idea") == "an-idea"
    assert play(t, "modify", key="stop", remove=True) == (409, {"say": RL.STRATEGY_STOP})


def test_under_r7_a_stopless_order_is_never_cancelled_to_be_placed_again_without_its_stop(t, r8):  # noqa: F811
    """Finding 3: an order without a stop placed under R8, R8 then reverted: « Set › Target » refused before anything is
    cancelled — never a cancel then a placement R7 refuses, the account's sequence stuck."""
    _resting(t, stop=None, target=None)
    revision.CONTRACT = "R7"
    assert play(t, "modify", key="target", price="12") == (409, {"say": RL.STOP_REQUIRED})
    assert t.hl_.sent == [] and [v for v in t.hl_.resting.values() if "orig" in v]


def test_a_trigger_moved_elsewhere_before_its_removal_is_never_said_removed(t, r8):  # noqa: F811
    """Finding 4: the Target moved from another client before the removal's fetch (a new oid): nothing of ours sent —
    never « Target removed », its record kept."""
    from tests.test_orders_relay import call
    _held(t)
    tp = _oid(t, "tp")
    x = call(t, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "remove_target", "gid": "c" * 32})[1]
    assert x.get("id")
    t.hl_.resting[tp + 100] = dict(t.hl_.resting.pop(tp), px="13")
    end = play(t, "remove_target", gid="c" * 32)
    assert end[1].get("say") != "Target removed" and tp + 100 in t.hl_.resting
    assert own(t).opened("AVAX")["target"] is not None


def test_of_several_take_profits_the_one_shown_is_the_one_removed(t):  # noqa: F811
    """Finding 5: a ladder of Targets placed elsewhere — the removal names the price the line shows, that order alone."""
    _elsewhere(t)
    t.hl_.resting[9] = {"c": "0x" + "3" * 32, "tpsl": "tp", "px": "13", "b": False, "pos": True, "sz": "0.0"}
    assert play(t, "remove_target", price="13")[0] == 200
    assert _cancels(t) == [(1, 9)] and 8 in t.hl_.resting
