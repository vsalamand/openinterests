"""« SET TARGET » ON A POSITION WITHOUT ONE (framing 74, the trading screen, §4.3: « Poser une Target · Set Target · à
construire »; criterion 7: « "Set Target", nouveau, a ses propres tests (l'action attendue écrite) »).

THE CONTRACT (R7 §1.2): « une position, d'où qu'elle vienne, peut être fermée, protégée, réduite ou voir sa Target
déplacée » — a Target is one of a position's protections (R7 §3.2, « le stop et la Target de la position »): a position
opened elsewhere is protected by it too.

THE ACTION, WRITTEN: the position's Target alone, `positionTpsl` — one trigger order on the closing side, size 0 (the
whole position, whatever it becomes), reduce-only, at market when triggered (`isMarket`), `tpsl: "tp"`, its price
rounded never below the price typed for a long's sale (never above it for a short's buy-back), its own cloid.

REFUSED, NOTHING SENT: no position; a Target already resting (« Move Target » then); the limit it came from still
filling (its Target attached to it); a price on the wrong side of the mid (it would close at once); a price that is not
one. Placed, then the position gone or turned meanwhile: removed, never left resting on another position.

Over Hyperliquid's double (`tests/test_orders_relay.Hyperliquid`), the page's loop played (`tests/test_orders_manage.play`)."""
from __future__ import annotations

import re
from decimal import Decimal as D

import pytest

from openinterests.app import account_bar
from openinterests.execution.execution import ACCEPTED
from openinterests.orders import relay as RL
from openinterests.orders import sequences as SQ
from tests.test_orders_limit import placed
from tests.test_orders_manage import play
from tests.test_orders_manage import s  # noqa: F401 — the fixture: the relay over Hyperliquid's double, a limit's desk
from tests.test_orders_relay import A, t  # noqa: F401 — the fixture
from tests.test_orders_sequences import kinds, own, run
from tests.test_terminal_account import BOOK, STATES, _fig
from tests.test_ticket_optional_levels import _desk
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

CLOID = re.compile(r"0x[0-9a-f]{32}")


def _held_without_target(t, long=True):  # noqa: F811
    """A market placed here with its stop alone (lot 4A): the position held, no Target."""
    stop, limit = ("10", "10.6") if long else ("11", "10.4")
    _desk(t, target=None, long=long, stop=stop, limit=limit)
    assert run(t, "enter") == (200, {"done": True, "say": None})
    assert [v["tpsl"] for v in t.hl_.resting.values()] == ["sl"]
    t.hl_.sent.clear()


def _the_target(t):
    (sent,) = [p["action"] for p in t.hl_.sent]
    assert sent["type"] == "order" and sent["grouping"] == "positionTpsl"
    (o,) = sent["orders"]
    assert CLOID.fullmatch(o["c"])
    return {k: o[k] for k in "abpsrt"}


def test_set_target_on_a_long_is_the_position_s_target_alone_sold_at_market_its_size_zero(t):  # noqa: F811
    _held_without_target(t)
    assert play(t, "target", price="12") == (200, {"done": True, "say": "Target set"})
    assert _the_target(t) == {"a": 1, "b": False, "p": "12", "s": "0", "r": True,
                              "t": {"trigger": {"isMarket": True, "triggerPx": "12", "tpsl": "tp"}}}
    assert sorted(v["tpsl"] for v in t.hl_.resting.values()) == ["sl", "tp"]
    #: ITS RECORD NAMES IT (what its line and its block show as read): its stop and its risk unchanged
    rec = own(t).opened("AVAX")
    assert rec["target"] == "12" and rec["stop"] == "10"


def test_set_target_on_a_short_buys_back_at_market_its_price_never_above_the_one_typed(t):  # noqa: F811
    _held_without_target(t, long=False)
    assert play(t, "target", price="8.99999") == (200, {"done": True, "say": "Target set"})
    assert _the_target(t) == {"a": 1, "b": True, "p": "8.9999", "s": "0", "r": True,
                              "t": {"trigger": {"isMarket": True, "triggerPx": "8.9999", "tpsl": "tp"}}}


def test_a_long_s_target_is_rounded_never_below_the_price_typed(t):  # noqa: F811
    _held_without_target(t)
    assert play(t, "target", price="12.00049") == (200, {"done": True, "say": "Target set"})
    assert _the_target(t)["p"] == "12.001"


def test_a_position_opened_elsewhere_gets_its_target_r7_1_2_no_record_written(t):  # noqa: F811
    """R7 §1.2: protected, whatever its origin. Its stop placed elsewhere kept; nothing of it recorded here."""
    from tests.test_orders_relay import enable
    enable(t)
    t.hl_.sent.clear()
    t.hl_.position, t.hl_.entry = D("2"), D("10.5")
    t.hl_.resting = {7: {"c": "0x" + "1" * 32, "tpsl": "sl", "px": "10", "b": False, "pos": True, "sz": "0.0"}}
    assert play(t, "target", price="12") == (200, {"done": True, "say": "Target set"})
    assert _the_target(t)["t"] == {"trigger": {"isMarket": True, "triggerPx": "12", "tpsl": "tp"}}
    assert own(t).opened("AVAX") is None


def test_no_position_nothing_to_protect_nothing_sent(t):  # noqa: F811
    from tests.test_orders_relay import enable
    enable(t)
    t.hl_.sent.clear()
    assert play(t, "target", price="12") == (409, {"say": SQ.NOTHING})
    assert t.hl_.sent == []


def test_a_target_already_resting_is_moved_never_set_twice(t):  # noqa: F811
    _held_without_target(t)
    assert play(t, "target", price="12")[0] == 200
    t.hl_.sent.clear()
    assert play(t, "target", price="13") == (409, {"say": "A Target is resting"})
    assert t.hl_.sent == []


@pytest.mark.parametrize("long, price", ((True, "10.4"), (False, "10.6")), ids=("long", "short"))
def test_a_target_on_the_wrong_side_of_the_price_is_refused_it_would_close_at_once(t, long, price):  # noqa: F811
    _held_without_target(t, long=long)
    status, r = play(t, "target", price=price)
    assert status == 409 and r["say"].startswith("Wrong side of the price")
    assert t.hl_.sent == []


def test_a_price_that_is_not_one_is_refused(t):  # noqa: F811
    _held_without_target(t)
    assert play(t, "target", price="twelve") == (409, {"say": "The Target is not a price"})
    assert t.hl_.sent == []


def test_while_its_limit_fills_set_target_is_refused_its_target_attached_to_the_limit(s):  # noqa: F811
    placed(s)
    s.hl_.fill_rest(D("0.5"))
    assert play(s, "target", price="13") == (409, {"say": "After the entry · cancel the rest first"})
    assert s.hl_.sent == []


# -- its read-back: what Hyperliquid holds decides -------------------------------------------------------------------

def _f(position, tp_cloid, *, short_tp=False):
    listed = {} if tp_cloid is None else {
        9: {"cloid": tp_cloid, "tp": True, "sl": False, "pos": True, "b": short_tp, "px": "12", "sz": "0"}}
    return {"position": D(position), "listed": listed}


def test_placed_and_read_back_on_the_position_it_protects_target_set():
    seq = SQ.target("AVAX", True, "12", 1)
    c = seq["cloids"]["target"]
    assert seq["step"] == SQ.PROTECT and SQ.guard(seq) == ["target"]
    assert SQ.after(seq, [{"outcome": ACCEPTED}], _f("1.5", c)) == (None, "Target set")


def test_placed_the_position_gone_meanwhile_it_is_removed_never_left_resting_flat():
    seq = SQ.target("AVAX", True, "12", 1)
    c = seq["cloids"]["target"]
    new, say = SQ.after(seq, [{"outcome": ACCEPTED}], _f("0", c))
    assert say is None and new["step"] == SQ.UNPROTECT and new["placed"] == [c] and new["say"] == SQ.NOTHING


def test_placed_the_position_turned_short_meanwhile_it_is_removed_never_said_set():
    seq = SQ.target("AVAX", True, "12", 1)
    c = seq["cloids"]["target"]
    new, say = SQ.after(seq, [{"outcome": ACCEPTED}], _f("-1", c))
    assert say is None and new["step"] == SQ.UNPROTECT and new["placed"] == [c]


def test_refused_by_hyperliquid_target_not_placed():
    from openinterests.execution.execution import REJECTED
    seq = SQ.target("AVAX", True, "12", 1)
    assert SQ.after(seq, [{"outcome": REJECTED}], _f("1.5", None)) == (None, SQ.NO_TARGET)


def test_its_removal_decided_flat_is_never_made_once_it_protects_a_position_held_again():
    seq = SQ.target("AVAX", True, "12", 1)
    c = seq["cloids"]["target"]
    removing = dict(seq, step=SQ.UNPROTECT, placed=[c], say=SQ.NOTHING)
    assert SQ.ready(removing, _f("1.5", c)) == (None, "Target set")


def test_its_step_is_judged_on_the_position_its_press_confirmed():
    seq = dict(SQ.target("AVAX", True, "12", 1), confirmed=["1.5", "10.5"])
    assert SQ.on_position(seq)


# -- the line: « Set Target » where the relay takes it ----------------------------------------------------------------

def test_the_relay_s_rules_offer_set_target_unless_the_limit_still_fills():
    assert RL.line_gestures(None, [])["set_target"] is True
    rec = {"gtc": True, "cloids": {"entry": "0x" + "a" * 32}}
    assert RL.line_gestures(rec, [{"cloid": "0x" + "a" * 32}])["set_target"] is False
    assert RL.line_gestures(rec, [])["set_target"] is True


def _line(html: str, coin: str) -> str:
    m = re.search(rf'<div class="ap[rc]" data-coin="{coin}".*?(?=<div class="ap[rc]" data-coin=|$)', html, re.S)
    return m.group(0) if m else ""


def test_a_line_without_a_target_offers_set_target_amber_as_set_stop_in_the_tab_and_the_list():
    fig = _fig(STATES, BOOK)
    for p in fig["positions"]:
        p["target"] = None
        p["may"] = {"move_stop": True, "reduce": True, "set_target": True}
    for html in (account_bar.tab(fig),):                  # the button's list has no gesture (framing 88, C21)
        line = _line(html, fig["positions"][0]["coin"])
        assert 'class="setstp lgk" data-lg="target" title="Set Target">' in line and '<span class="lgs">Set Target</span>' in line
    #: ITS LIMIT STILL FILLING: none offered, « — »
    for p in fig["positions"]:
        p["may"] = {"move_stop": False, "reduce": False, "set_target": False}
    assert 'data-lg="target"' not in account_bar.tab(fig)


def test_a_mid_unread_is_never_a_side_checked_nothing_prepared():
    """Unread is never a check passed (the relay's rule, `_manage`'s): no mid, no Target judged on its side — the gesture
    raises as unread, nothing prepared."""
    f = {"position": D("1.5"), "szd": 2, "listed": {}, "mark": None}
    with pytest.raises(OSError):
        RL.Trading._set_target(f, None, "AVAX", "12", 1)
    assert RL.Trading._set_target(dict(f, mark=D("10.5")), None, "AVAX", "12", 1)[1] == ""


# -- the adversarial review of « Set Target » (head 18b8925f), each finding a test ------------------------------------

def test_a_second_press_of_set_target_at_another_price_never_continues_the_first(s):  # noqa: F811
    """Finding 1: tab A's Set Target 12 under way, a second press (another tab, a reload: another press id) at 13 —
    refused « One order at a time », never told « Target set » for the first press's 12."""
    from tests.test_orders_manage import held, resting
    from tests.test_orders_relay import call
    held(s)
    s.hl_.resting = {k: v for k, v in s.hl_.resting.items() if v.get("tpsl") != "tp"}
    first = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "target", "gid": "a" * 32, "price": "12"})
    assert first[0] == 200 and first[1].get("id")
    second = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "target", "gid": "b" * 32, "price": "13"})
    assert second[:2] == (409, {"say": RL.ONE_AT_A_TIME})
    assert resting(s, "tp") == []


def test_a_set_target_refused_at_its_relay_but_posted_by_the_page_leaves_no_target_on_a_flat_account(s):  # noqa: F811
    """Finding 2 (as Set stop's, Codex adversarial review of 08039892): fetched by its signer, the position closed
    elsewhere before its relay — refused there —, its signature posted by the page itself: its end decided on what
    Hyperliquid holds, the Target it placed on a flat account removed."""
    from tests.test_orders_manage import held, resting
    from tests.test_orders_relay import call, fetch, sign, unsettled
    held(s)
    s.hl_.resting = {k: v for k, v in s.hl_.resting.items() if v.get("tpsl") != "tp"}
    body = {"coin": "AVAX", "gesture": "target", "gid": "f" * 32, "price": "13"}
    x = call(s, RL.PREPARE_PATH, body)[1]
    status, got, _h = fetch(s, x["id"])
    assert status == 200
    s.hl_.position = D("0")                                 # closed elsewhere
    assert unsettled(call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1])
    s.hl_.exchange({"action": got["action"], "nonce": got["nonce"], "signature": sign(s, x["id"]),
                    "vaultAddress": None, "expiresAfter": got["expiresAfter"]})
    assert resting(s, "tp")                                 # placed by the page, beside the relay
    s.clock_.t += 27
    end = play(s, "target", price="13", gid="f" * 32)
    assert end[1]["say"] == SQ.POSITION_CHANGED, end
    assert resting(s, "tp") == []


def test_a_line_never_offers_set_target_over_a_take_profit_the_relay_finds(s):  # noqa: F811
    """Finding 3: a take-profit resting that the line does not show as its Target (attached to a limit, or not active)
    — the relay refuses « A Target is resting »: the line offers no « Set Target » either (`line_gestures`, the same
    predicate as the relay's `listed`)."""
    tp = {"coin": "AVAX", "isTrigger": True, "reduceOnly": True, "orderType": "Take Profit Limit", "triggerPx": "12"}
    assert RL.line_gestures(None, [tp], coin="AVAX")["set_target"] is False
    assert RL.line_gestures(None, [dict(tp, coin="BTC")], coin="AVAX")["set_target"] is True
    assert RL.line_gestures(None, [], coin="AVAX")["set_target"] is True


def test_a_position_opened_elsewhere_says_not_managed_on_its_line_as_portfolio_did():
    """The UI review of the parts, finding 2 (parity, Vincent 2026-11-10: « quitte à mettre un petit label »): a position
    no trade of which is recorded here says « Not managed » on its line — Portfolio's rows said it."""
    fig = _fig(STATES, BOOK)
    for p in fig["positions"]:
        p["may"] = {"move_stop": p["coin"] == "ETH", "reduce": True, "set_target": True, "managed": p["coin"] == "ETH"}
    for html in (account_bar.tab(fig),):                  # the button's list: asset, side, P&L (framing 88, C21)
        assert "Not managed" not in _line(html, "ETH") and "Not managed" in _line(html, "SOL")
