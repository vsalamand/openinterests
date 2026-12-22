"""THE ORDER SHOWN IS THE ORDER MOVED, OR NOTHING MOVES AND IT IS SAID (2026-12-22: « Move stop » and « Move Target » sent
a price alone, the relay picked the order again at the press — another one when the one shown had filled or was
cancelled since; of two Targets at one price, any; a stop of a fixed size never). The page names it, `shown`: `{"oid",
"px", "sz"}` as Hyperliquid lists it. A page still open from before names none: today's choice.

Over Hyperliquid's double (`tests/test_orders_relay.Hyperliquid`), the page's loop played, longs and shorts."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.orders import relay as RL
from openinterests.orders import sequences as SQ
from tests.test_orders_manage import held, own, play, s  # noqa: F401 — the fixture
from tests.test_orders_relay import call, fetch, sign, t, unsettled  # noqa: F401 — the fixture

SIDES = pytest.mark.parametrize("long", (True, False), ids=("long", "short"))
ROLES = pytest.mark.parametrize("role", ("stop", "target"))
#: WHERE THE ORDERS REST AND WHERE ONE IS MOVED, the price 10.5
AT = {(True, "stop"): ("10", "10.2"), (True, "target"): ("12", "12.5"),
      (False, "stop"): ("11", "10.8"), (False, "target"): ("9", "8.5")}
GID = "f" * 32


def scene(s, long, *orders, size="2"):
    """A position of `size` held from 10.5, `orders` resting: `(oid, role, px or None, size or None: the position's)`."""
    s.hl_.position, s.hl_.entry = D(size) * (1 if long else -1), D("10.5")
    s.hl_.resting = {oid: order(long, oid, *o) for oid, *o in orders}
    s.hl_.oid = 9000
    s.hl_.sent.clear()


def order(long, oid, role, px=None, sz=None, cloid=True):
    return {"c": f"0x{oid:032x}" if cloid else None, "tpsl": "sl" if role == "stop" else "tp", "b": not long,
            "px": px or AT[long, role][0], "pos": sz is None, "sz": sz or "0.0", "parent": None}


def shown(s, oid):
    o = s.hl_.resting[oid]
    return {"oid": oid, "px": o["px"], "sz": o["sz"]}


def book(s):
    """What rests: `(kind, price, size, the position's)` each, an order's id aside."""
    return sorted((v["tpsl"], v["px"], D(v["sz"]), v["pos"]) for v in s.hl_.resting.values())


def modified(s):
    return [(m["oid"], m["order"]["s"]) for p in s.hl_.sent for m in p["action"]["modifies"]]


def ask(long, role, seen, **k):
    return dict({"price": AT[long, role][1], "shown": seen}, **k)


# -- the order shown is the one moved --------------------------------------------------------------------------------

@SIDES
@ROLES
@pytest.mark.parametrize("cloid", (True, False), ids=("its cloid", "no cloid"))
def test_of_two_at_one_price_the_one_shown_moves_at_its_own_size_the_other_stays(s, long, role, cloid):
    at, to = AT[long, role]
    scene(s, long, (201, role, at, "0.5", cloid), (202, role, at, "0.7", cloid))
    assert play(s, "move_" + role, **ask(long, role, shown(s, 202))) == (200, {"done": True, "say": SQ.MOVED[role][0]})
    k = "sl" if role == "stop" else "tp"
    assert modified(s) == [(202, "0.7")]
    assert book(s) == sorted([(k, at, D("0.5"), False), (k, to, D("0.7"), False)])
    w = s.hl_.sent[0]["action"]["modifies"][0]["order"]
    assert w["r"] is True and w["b"] is (not long) and w["t"]["trigger"]["tpsl"] == k


@SIDES
def test_a_stop_of_a_fixed_size_alone_is_moved_reduce_only_in_one_modification(s, long):
    scene(s, long, (201, "stop", None, "1"))
    assert play(s, "move_stop", **ask(long, "stop", shown(s, 201))) == (200, {"done": True, "say": "Stop updated"})
    assert modified(s) == [(201, "1")] and [p["action"]["type"] for p in s.hl_.sent] == ["batchModify"]
    assert book(s) == [("sl", AT[long, "stop"][1], D(1), False)]


@SIDES
@ROLES
def test_beside_the_position_s_own_the_fixed_one_shown_moves_and_the_other_way_round(s, long, role):
    at, to = AT[long, role]
    k = "sl" if role == "stop" else "tp"
    scene(s, long, (201, role, at), (202, role, at, "1"))
    assert play(s, "move_" + role, **ask(long, role, shown(s, 202)))[1]["say"] == SQ.MOVED[role][0]
    assert modified(s) == [(202, "1")] and (k, at, D(0), True) in book(s)
    scene(s, long, (201, role, at), (202, role, at, "1"))
    assert play(s, "move_" + role, **ask(long, role, shown(s, 201)))[1]["say"] == SQ.MOVED[role][0]
    assert modified(s) == [(201, "0")] and (k, at, D(1), False) in book(s) and (k, to, D(0), True) in book(s)


# -- changed since the page was drawn: nothing sent, said --------------------------------------------------------------

def _gone(s, oid):
    del s.hl_.resting[oid]


def _smaller(s, oid):
    s.hl_.resting[oid]["sz"] = "0.3"


def _moved(s, oid):
    """Moved elsewhere: another id, its cloid kept."""
    s.hl_.resting[9100] = dict(s.hl_.resting.pop(oid), px="10.1")


def _repriced(s, oid):
    """Moved elsewhere, its id kept."""
    s.hl_.resting[oid]["px"] = "10.1"


def _turned(s, oid):
    s.hl_.resting[oid]["b"] = not s.hl_.resting[oid]["b"]


def _replaced(s, oid):
    """Replaced elsewhere under another id, its cloid, price and size the same: no longer the order shown."""
    s.hl_.resting[9100] = s.hl_.resting.pop(oid)


CHANGES = pytest.mark.parametrize("change", (_gone, _smaller, _moved, _replaced),
                                  ids=("filled or cancelled", "smaller", "moved", "replaced"))


@SIDES
@ROLES
@pytest.mark.parametrize("change", (_gone, _smaller, _moved, _repriced, _turned))
def test_changed_between_the_page_and_the_press_nothing_is_sent_never_the_other_moved(s, long, role, change):
    scene(s, long, (201, role, None, "0.5"), (202, role, None, "0.7"), (203, role, None))
    seen = shown(s, 201)
    change(s, 201)
    before = book(s)
    assert play(s, "move_" + role, **ask(long, role, seen)) == (409, {"say": SQ.CHANGED[role]})
    assert s.hl_.sent == [] and book(s) == before and own(s).sequence() is None


@SIDES
@ROLES
@CHANGES
@pytest.mark.parametrize("fixed", (True, False), ids=("fixed", "the position's"))
@pytest.mark.parametrize("when", ("before the fetch", "between the fetch and the relay"))
def test_changed_after_the_press_nothing_is_sent_and_it_is_said(s, long, role, change, fixed, when):
    scene(s, long, (201, role, None, "0.5" if fixed else None), (202, role, None, "0.7"))
    body = dict(ask(long, role, shown(s, 201)), coin="AVAX", gesture="move_" + role, gid=GID)
    x = call(s, RL.PREPARE_PATH, body)[1]
    assert x.get("id"), x
    if when == "before the fetch":
        change(s, 201)
        assert fetch(s, x["id"])[0] == 404
    else:
        assert fetch(s, x["id"])[0] == 200
        change(s, 201)
        assert unsettled(call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1])
        s.clock_.t += 27
    #: ENDED AND SAID, OR ITS NEXT ASK REFUSED ON THE ORDER SHOWN: never another picked
    assert call(s, RL.PREPARE_PATH, body)[1]["say"] == SQ.CHANGED[role]
    assert s.hl_.sent == [] and AT[long, role][1] not in {v["px"] for v in s.hl_.resting.values()}


@SIDES
@ROLES
@pytest.mark.parametrize("change", (_gone, _moved, _replaced))
def test_asked_again_before_anything_was_given_to_sign_the_order_gone_is_said_changed(s, long, role, change):
    scene(s, long, (201, role, None, "0.5"), (202, role, None, "0.7"))
    body = dict(ask(long, role, shown(s, 201)), coin="AVAX", gesture="move_" + role, gid=GID)
    assert call(s, RL.PREPARE_PATH, body)[1].get("id")
    change(s, 201)
    assert call(s, RL.PREPARE_PATH, body)[:2] == (200, {"done": True, "say": SQ.CHANGED[role]}) and s.hl_.sent == []


@SIDES
@ROLES
def test_filled_as_it_is_sent_one_already_at_the_price_asked_is_never_said_to_be_it(s, long, role):
    """No cloid to tell them apart: the other, at the same size, listed at the press already."""
    at, to = AT[long, role]
    scene(s, long, (201, role, at, "0.5", False), (202, role, to, "0.5", False))
    real = s.hl_.exchange

    def filled(payload):
        s.hl_.resting.pop(201, None)
        return real(payload)
    s.hl_.exchange, s.hl_.drop, s.hl_.noop_refused = filled, {"batchModify"}, True
    assert play(s, "move_" + role, **ask(long, role, shown(s, 201))) == (200, {"done": True, "say": SQ.MOVED[role][1]})


@SIDES
@ROLES
def test_the_position_reduced_after_the_press_nothing_is_sent(s, long, role):
    scene(s, long, (201, role, None, "1.5"))
    body = dict(ask(long, role, shown(s, 201)), coin="AVAX", gesture="move_" + role, gid=GID)
    x = call(s, RL.PREPARE_PATH, body)[1]
    s.hl_.position /= 2
    assert fetch(s, x["id"])[0] == 404
    assert play(s, "move_" + role, **dict(ask(long, role, shown(s, 201)), gid="a" * 32))[0] == 200     # confirmed again
    assert modified(s) == [(201, "1")]


@SIDES
@ROLES
def test_the_position_already_below_the_order_s_size_it_moves_at_what_is_left(s, long, role):
    scene(s, long, (201, role, None, "1.5"), size="0.4")
    assert play(s, "move_" + role, **ask(long, role, shown(s, 201)))[1]["say"] == SQ.MOVED[role][0]
    assert modified(s) == [(201, "0.4")]


def test_an_attached_target_waiting_for_its_limit_keeps_the_limit_s_size(s):
    """A limit still filling: its Target covers what is to come too — never cut to the part held."""
    from tests.test_orders_limit import placed
    placed(s)
    s.hl_.fill_rest(D("0.5"))
    (oid,) = [k for k, v in s.hl_.resting.items() if v.get("tpsl") == "tp"]
    assert play(s, "move_target", price="13", shown=shown(s, oid))[1]["say"] == "Target updated"
    assert modified(s) == [(oid, "1.5")] and own(s).opened("AVAX")["target"] == "13"


# -- an answer lost, two presses --------------------------------------------------------------------------------------

@SIDES
@ROLES
@pytest.mark.parametrize("cloid", (True, False), ids=("its cloid", "no cloid"))
@pytest.mark.parametrize("applied", (True, False), ids=("applied", "never arrived"))
def test_an_answer_lost_is_read_on_the_order_shown_and_never_sent_twice(s, long, role, cloid, applied):
    at, to = AT[long, role]
    #: THE OTHER ALREADY AT THE PRICE ASKED, OF THE SAME SIZE: never read as the one moved
    scene(s, long, (201, role, at, "0.5", cloid), (202, role, to, "0.5", cloid))
    setattr(s.hl_, "lose" if applied else "drop", {"batchModify"})
    s.hl_.noop_refused = True                               # its expiry waited for
    got = play(s, "move_" + role, **ask(long, role, shown(s, 201)))
    assert got == (200, {"done": True, "say": SQ.MOVED[role][0 if applied else 1]})
    assert len([p for p in s.hl_.sent if p["action"]["type"] == "batchModify"]) == 1
    assert sorted(v["px"] for v in s.hl_.resting.values()) == sorted([to, to] if applied else [at, to])


@SIDES
@ROLES
def test_two_presses_move_it_once_the_second_on_the_page_not_yet_drawn_is_said_changed(s, long, role):
    scene(s, long, (201, role, None, "0.5"), (202, role, None, "0.7"))
    seen = shown(s, 201)
    x = call(s, RL.PREPARE_PATH, dict(ask(long, role, seen), coin="AVAX", gesture="move_" + role, gid=GID))[1]
    assert x.get("id")
    assert play(s, "move_" + role, **ask(long, role, seen)) == (409, {"say": RL.ONE_AT_A_TIME})
    assert play(s, "move_" + role, **ask(long, role, seen, gid=GID))[1]["say"] == SQ.MOVED[role][0]
    assert play(s, "move_" + role, **ask(long, role, seen)) == (409, {"say": SQ.CHANGED[role]})
    assert modified(s) == [(201, "0.5")]


@SIDES
@ROLES
def test_refused_by_hyperliquid_the_order_shown_rests_as_it_was_and_is_said_not_updated(s, long, role):
    scene(s, long, (201, role, None, "0.5"))
    before = book(s)
    s.hl_.refuse_types = {"batchModify"}
    end = play(s, "move_" + role, **ask(long, role, shown(s, 201)))
    assert end[1]["say"] == SQ.MOVED[role][1] and book(s) == before


# -- the trade's record, the pages from before, what is no order ------------------------------------------------------

@pytest.mark.parametrize("which,kept", (("the position's", "13"), ("a fixed one beside it", "12")))
def test_the_trade_s_record_follows_its_own_target_only(s, which, kept):
    held(s)
    (oid,) = [k for k, v in s.hl_.resting.items() if v["tpsl"] == "tp"]
    s.hl_.resting[301] = order(True, 301, "target", "12.8", "1")
    seen = shown(s, oid if which == "the position's" else 301)
    assert play(s, "move_target", price="13", shown=seen)[1]["say"] == "Target updated"
    assert own(s).opened("AVAX")["target"] == kept


@SIDES
@pytest.mark.parametrize("none", ({}, {"shown": None}), ids=("absent", "null"))
def test_a_page_from_before_the_change_keeps_today_s_choice(s, long, none):
    at, to = AT[long, "stop"]
    scene(s, long, (201, "stop", at, "1"))
    assert play(s, "move_stop", price=to, **none) == (409, {"say": "No stop resting"})
    scene(s, long, (201, "stop", at, "1"), (202, "stop", at))
    assert play(s, "move_stop", price=to, **none)[1]["say"] == "Stop updated" and modified(s) == [(202, "0")]
    scene(s, long, (201, "target", None, "1.5"), size="0.4")
    assert play(s, "move_target", price=AT[long, "target"][1], **none)[1]["say"] == "Target updated"
    assert modified(s) == [(201, "1.5")]


@SIDES
@ROLES
def test_the_position_s_own_order_named_or_not_sends_the_same_bytes(s, long, role):
    sent = []
    for named in (True, False):
        scene(s, long, (201, role, None))
        assert play(s, "move_" + role, **ask(long, role, shown(s, 201) if named else None))[1]["say"] == SQ.MOVED[role][0]
        sent.append([p["action"] for p in s.hl_.sent])
    assert sent[0] == sent[1]


@pytest.mark.parametrize("bad", ("10", 201, [], {}, {"oid": 201}, {"oid": "x", "px": "10", "sz": "1"},
                                 {"oid": True, "px": "10", "sz": "1"}, {"oid": 201, "px": "x", "sz": "1"},
                                 {"oid": 201, "px": "NaN", "sz": "1"}, {"oid": 201, "px": "10", "sz": None}))
def test_what_names_no_order_is_refused_nothing_sent(s, bad):
    scene(s, True, (201, "stop", None, "1"))
    assert play(s, "move_stop", price="10.2", shown=bad) == (400, {"say": "Refused."}) and s.hl_.sent == []


def test_a_target_s_id_never_moves_as_a_stop(s):
    scene(s, True, (201, "target", None, "1"), (202, "stop", None))
    assert play(s, "move_stop", price="10.2", shown=shown(s, 201)) == (409, {"say": SQ.CHANGED["stop"]})
    assert s.hl_.sent == []


# -- what the pages name ----------------------------------------------------------------------------------------------

def test_a_position_s_line_names_the_orders_whose_prices_it_shows(s):
    scene(s, True, (201, "stop", "9.9", "1"), (202, "stop", "9.8", "0.5"), (203, "target", "12", "0.5"))
    (p,) = RL.held_positions({"": s.hl_.info({"type": "clearinghouseState"})}, s.hl_.info({"type": "frontendOpenOrders"}))
    assert (p["stop"], p["stop_shown"]) == (D("9.9"), {"oid": 201, "px": "9.9", "sz": "1"})
    assert (p["target"], p["target_shown"]) == (D("12"), {"oid": 203, "px": "12", "sz": "0.5"})
    from openinterests.app import account_bar
    out = account_bar._live(dict(p, may={}), "test")
    assert 'data-stop-shown="{"oid": 201, "px": "9.9", "sz": "1"}"' in out.replace("&quot;", '"').replace("&#34;", '"')
    assert "data-target-shown=" in out and "-shown" not in account_bar._live(dict(p, may={}, stop_shown=None, target_shown=None), "test")
