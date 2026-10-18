"""CLOSE POSITION FROM THE WEB (Vincent, 2026-10-05, frozen UX D3, PROPOSAL §8.6).

Two presses on the market page; the request is durable, idempotent and read
once by the trader, which sells what Testnet holds — reduce-only, sized by a
fresh reading. The stop and the Target sale are cancelled only once the
position reads flat; a partial close keeps the rest under a stop resized to
it; an unknown state closes on a fresh reading, its protection kept. The exit
is recorded « closed by you », and the page says « Closed » only after the
flat reading. Nothing here reaches a network: the Testnet book is doubled.
"""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research.machine.execution import UNDETERMINED
from openinterests.research.machine.l4 import registry
from openinterests.research.momentum_breakout import trader as T
from openinterests.research.momentum_breakout import web_decide as W
from tests.momentum_v3_example import PID
import pytest

from tests.test_momentum_testnet_trader import Crash, opened
from tests.test_momentum_web_decide import _call, desk
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

IOC = {"limit": {"tif": "Ioc"}}


def closes(tn):
    """The reduce-only IOC sales sent: the closes, never the stop or the Target."""
    return [c for c in tn.orders(buy=False, reduce_only=True) if c["type"] == IOC]


def requests(tn):
    got = registry.read(tn.sc.approval / T.CLOSES)
    return [] if got["verdict"] == registry.ABSENT else got["lines"]


def ask_close(tn):
    d = desk(tn)
    first = d.press(PID, "close")
    assert first["ok"] and first["state"]["close"] == "confirming"
    return d.press(PID, "close_confirm")


def until_closed(tn, n=4):
    for _ in range(n):
        tn.cycle()


def test_two_presses_send_one_reduce_only_sale_and_the_exit_is_closed_by_you(tmp_path,
                                                                            sdk_types):
    tn = opened(tmp_path)
    d = desk(tn)
    assert d.state(PID)["close"] == "open"
    first = d.press(PID, "close")
    assert first["state"]["close"] == "confirming" and requests(tn) == []
    tn.cycle()
    assert closes(tn) == [] and tn.held() == 361      # one press sends nothing
    out = d.press(PID, "close_confirm")
    assert out["ok"] and out["state"]["close"] == "closing"
    assert out["state"]["say"] == "Closing…"
    tn.cycle()
    [sale] = closes(tn)
    assert D(str(sale["sz"])) == 361 and tn.held() == 0
    #: sold, not yet announced: the page says « Closed » only after the flat reading
    assert d.state(PID)["close"] == "closing"
    until_closed(tn)
    assert tn.book.resting == {}
    assert [l["outcome"] for l in tn.log("closed")] == ["closed by you"]
    assert any("Closed by you</b>" in t for t in tn.sent)
    st = d.state(PID)
    assert (st["close"], st["say"]) == ("closed", "Closed · by you")


def test_a_second_confirm_sends_nothing_more(tmp_path, sdk_types):
    tn = opened(tmp_path)
    assert ask_close(tn)["ok"]
    d = desk(tn)
    again = d.press(PID, "close_confirm")
    assert not again["ok"] and len(requests(tn)) == 1
    twice = d.press(PID, "close")
    assert not twice["ok"] and "already asked" in twice["say"]
    until_closed(tn)
    assert len(closes(tn)) == 1


def test_confirm_needs_the_first_press_within_a_minute(tmp_path, sdk_types):
    tn = opened(tmp_path)
    d = desk(tn)
    alone = d.press(PID, "close_confirm")
    assert not alone["ok"] and requests(tn) == []
    now = [1_000_000.0]
    d.clock = lambda: now[0]
    d.press(PID, "close")
    now[0] += W.CLOSE_CONFIRM_S + 1
    late = d.press(PID, "close_confirm")
    assert not late["ok"] and requests(tn) == []
    d.press(PID, "close")
    assert d.press(PID, "close_keep")["state"]["close"] == "open"
    assert not d.press(PID, "close_confirm")["ok"] and requests(tn) == []


def test_a_partial_close_keeps_the_rest_under_a_resized_stop(tmp_path, sdk_types):
    tn = opened(tmp_path)
    [target] = [o for o in tn.book.resting.values() if o["trigger"] is None]
    tn.book.ioc_fraction = D("0.5")
    ask_close(tn)
    tn.cycle()
    assert tn.held() == 181
    tn.book.ioc_fraction = D(0)                        # the next attempt finds no buyer
    tn.cycle()
    [stop] = tn.stops().values()
    assert (stop["sz"], stop["trigger"]) == (181, D("3.18"))
    assert target in tn.book.resting.values()         # the Target sale stays until flat
    st = desk(tn).state(PID)
    #: THE STOP KEPT IS A PRICE (swing trader experience mandate, lot 1b), never the quantity again
    assert (st["close"], st["say"]) == ("partly", "Partly closed · 181 left · stop kept at 3.18")
    assert not tn.log("closed")
    tn.book.ioc_fraction = D(1)
    until_closed(tn)
    assert tn.held() == 0 and tn.book.resting == {}
    assert [l["outcome"] for l in tn.log("closed")] == ["closed by you"]


def test_after_five_attempts_the_close_stops_and_can_be_asked_again(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.book.ioc_fraction = D(0)
    ask_close(tn)
    for _ in range(T.MAX_CLOSE_ATTEMPTS + 3):
        tn.cycle()
    assert len(closes(tn)) == T.MAX_CLOSE_ATTEMPTS and tn.held() == 361
    [alert] = [t for t in tn.sent if "the close is not complete" in t]
    assert alert.startswith("⚠️") and len(tn.stops()) == 1
    st = desk(tn).state(PID)
    assert st["close"] == "stalled" and "press Close position again" in st["say"]
    tn.book.ioc_fraction = D(1)
    assert ask_close(tn)["ok"]
    until_closed(tn)
    assert tn.held() == 0 and len(closes(tn)) == T.MAX_CLOSE_ATTEMPTS + 1


def test_an_unknown_state_closes_on_a_fresh_reading_and_keeps_the_protection(tmp_path,
                                                                             sdk_types):
    tn = opened(tmp_path)
    #: AN ORDER NO INTENTION OWNS rests on the contract (placed by hand): the
    #: exposure the journal derives is not measurable any more
    tn.book.resting[9999] = {"coin": "COINA", "side": "A", "sz": D(1), "limit": D(9),
                             "trigger": None, "reduce_only": True, "cloid": "0x" + "ee" * 16}
    tn.cycle()
    assert tn.trader.ex.exposure()["COINA"] is UNDETERMINED
    ask_close(tn)
    tn.cycle()
    [sale] = closes(tn)
    assert D(str(sale["sz"])) == 361 and tn.held() == 0
    assert len(tn.stops()) == 1                        # nothing cancelled while unknown
    st = desk(tn).state(PID)
    assert (st["close"], st["say"]) == (
        "unknown", "Outcome unknown — protection kept; nothing new until Testnet confirms")
    tn.cycle()
    assert len(closes(tn)) == 1


def test_a_stop_that_went_first_leaves_nothing_to_send(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.tick("3.17")                                    # the stop fills on Testnet
    ask_close(tn)
    until_closed(tn)
    assert closes(tn) == [] and tn.held() == 0
    assert [l["outcome"] for l in tn.log("closed")] == ["stop"]
    st = desk(tn).state(PID)
    assert (st["close"], st["say"]) == ("closed", "Already closed · Stop")


def test_the_request_survives_a_restart_and_is_read_once(tmp_path, sdk_types):
    tn = opened(tmp_path)
    ask_close(tn)
    tn.restart()
    tn.cycle()
    tn.restart()
    until_closed(tn)
    assert len(closes(tn)) == 1
    assert [l["request_id"] for l in tn.log("close_requested")] == [requests(tn)[0]["request_id"]]


def test_a_plan_without_an_open_position_has_nothing_to_close(tmp_path, sdk_types):
    from tests.test_momentum_testnet_trader import TN
    tn = TN(tmp_path)
    tn.notify()
    out = desk(tn).press(PID, "close")
    assert not out["ok"] and requests(tn) == []


def test_the_close_needs_the_header_like_every_press(tmp_path, sdk_types):
    tn = opened(tmp_path)
    server = W.serve(desk(tn), 0)
    port = server.server_address[1]
    try:
        assert _call(port, "/api/close", body={"plan": PID}, header=False)[0] == 403
        status, got, _ = _call(port, "/api/close", body={"plan": PID})
        assert status == 200 and got["state"]["close"] == "confirming"
        status, got, _ = _call(port, "/api/close_confirm", body={"plan": PID})
        assert status == 200 and got["ok"] and len(requests(tn)) == 1
    finally:
        server.shutdown()


def test_once_filled_the_page_is_told_the_fill_at_once(tmp_path, sdk_types):
    """NO DEAD TIME AFTER CONFIRM (Vincent, 2026-10-06): the plan's page, still rendered as
    the plan, says the fill as soon as it is declared — then opens the position's page."""
    from openinterests.research.momentum_breakout import web
    tn = opened(tmp_path)
    st = desk(tn).state(PID)
    assert st["panel"] == "filled" and st["fill"] == {"price": "3.45", "size": "361"}
    #: THEN EACH PROTECTION AS TESTNET HOLDS IT, AND THE POSITION'S BLOCK IN PLACE (2026-10-12) — no reload
    assert st["steps"]["order"] == ("ok", "✓ 361 at $3.45")
    assert st["steps"]["protected"] and (st["steps"]["stop"][0], st["steps"]["target"][0]) == ("ok", "ok")
    assert 'data-kind="held"' in st["position"] and "Close position" not in st["position"].split('class="bact"')[0]
    assert [l["title"] for l in st["lines"]] == ["Entry", "Stop", "Target"]
    js = web.DECIDE_JS
    #: ONE RELOAD ONLY, once a position has closed (to its closed page) — never a periodic one
    assert js.count("location.reload") == 1 and "location.reload" in js[js.index("function once"):js.index("function rows")]
    assert "Opening the position" not in js


def test_a_stop_between_the_new_stop_and_the_old_ones_cancel_keeps_one_stop(tmp_path, sdk_types):
    """A partial close resizes the stop: the new one placed, then the old one cancelled.
    A crash between the two leaves two stops; the restart keeps one, sized to the rest."""
    tn = opened(tmp_path)
    tn.book.ioc_fraction = D("0.5")
    ask_close(tn)
    tn.cycle()                                         # half sold: 181 left
    tn.book.ioc_fraction = D(0)
    real = tn.trader._cancel

    def crash(cloid):
        raise Crash()
    tn.trader._cancel = crash
    with pytest.raises(Crash):
        tn.cycle()
    assert len(tn.stops()) == 2                        # new one accepted, old one still there
    tn.trader._cancel = real
    tn.restart()
    tn.cycle()
    tn.cycle()
    [stop] = tn.stops().values()
    assert stop["sz"] == 181 == tn.held()


def test_protected_needs_both_protections_resting_on_testnet(tmp_path, sdk_types):
    """Vincent, 2026-10-12: « Protected » comes from the two protections actually placed — a stop acknowledged
    in the journal but no longer resting on Testnet is not one; no position's block then."""
    tn = opened(tmp_path)
    for oid in [oid for oid, o in tn.book.resting.items() if o["trigger"] is not None]:
        del tn.book.resting[oid]                                         # the stop gone from the book
    st = desk(tn).state(PID)
    assert st["steps"]["stop"][0] != "ok" and st["steps"]["target"][0] == "ok"
    assert not st["steps"]["protected"] and "position" not in st
