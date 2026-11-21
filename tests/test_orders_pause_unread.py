"""THE ACCOUNT'S PAUSE NEVER PASSES ON AN ANSWER IT CANNOT READ (mandate §6.6; capital contract R7 §3.1: « un état du
compte illisible n'est jamais tenu pour non arrêté »). Codex adversarial review of bc763510: on an account trading on two
dexes, `{}` answered for one dex's state was read as no position there — its orders never read, the pause passed, an
entry admitted. Now any dex's state without its list of positions, orders that are not a list, fills or funding that
are not lists of rows naming their market — `Unseen`: new entries refused, the view still drawn with its exits."""
from __future__ import annotations

import pytest

from openinterests.orders import relay as RL
from tests.test_orders_relay import A, t  # noqa: F401 — the fixture

FLAT = {"assetPositions": [], "withdrawable": "100"}
HELD = {"assetPositions": [{"type": "oneWay", "position": {"coin": "xyz:GOLD", "szi": "2"}}]}


def _answers(t, monkeypatch, states, orders=None):
    bodies = [{"type": "clearinghouseState", "user": A}, {"type": "clearinghouseState", "user": A, "dex": "xyz"}]
    monkeypatch.setattr(t, "pause_reads", lambda account: bodies)
    answers = iter([states, [orders if orders is not None else []]])
    monkeypatch.setattr(t, "_read", lambda bodies_: (lambda got=next(answers): got))


@pytest.mark.parametrize("unread", [{}, {"assetPositions": None}, None, {"assetPositions": {}}])
def test_a_dex_s_state_without_its_positions_is_unread_never_flat(t, monkeypatch, unread):
    _answers(t, monkeypatch, [FLAT, unread])
    with pytest.raises(RL.Unseen):
        t.unprotected(A)


def test_orders_that_are_not_a_list_are_unread_never_no_stop(t, monkeypatch):
    _answers(t, monkeypatch, [FLAT, HELD], orders={})
    with pytest.raises(RL.Unseen):
        t.unprotected(A)


def test_well_formed_answers_still_say_the_unprotected_market(t, monkeypatch):
    _answers(t, monkeypatch, [FLAT, HELD], orders=[])
    assert t.unprotected(A) == ["xyz:GOLD"]


def test_on_the_path_of_the_fills_and_funding_a_state_without_its_positions_is_unread(t, monkeypatch):
    """Where the dexes are many (`perpDexs` past DEXES_READ), the pause reads the fills and the funding, then each dex's
    state and orders: there too, a state without its positions is unread."""
    bodies = [{"type": "userFillsByTime", "user": A}, {"type": "userFunding", "user": A},
              {"type": "clearinghouseState", "user": A}, {"type": "frontendOpenOrders", "user": A}]
    monkeypatch.setattr(t, "pause_reads", lambda account: bodies)
    monkeypatch.setattr(t, "_read", lambda bodies_: (lambda: [[], [], {}, []]))
    with pytest.raises(RL.Unseen):
        t.unprotected(A)


@pytest.mark.parametrize("fills,funding", [({}, []), ([], {}), ([{"px": "1"}], []), ([], [{"delta": {}}]),
                                           ([], [{"time": 1}])])
def test_the_discovery_s_malformed_fills_or_funding_are_unseen_never_no_dex(t, monkeypatch, fills, funding):
    """Codex adversarial review of 606cfe0e: `{}` for the fills and the funding found no dex — a position on a dex known
    only by them never read."""
    bodies = [{"type": "userFillsByTime", "user": A}, {"type": "userFunding", "user": A},
              {"type": "clearinghouseState", "user": A}, {"type": "frontendOpenOrders", "user": A}]
    monkeypatch.setattr(t, "pause_reads", lambda account: bodies)
    monkeypatch.setattr(t, "_read", lambda bodies_: (lambda: [fills, funding, FLAT, []]))
    with pytest.raises(RL.Unseen):
        t.unprotected(A)


def test_legitimate_empty_fills_and_funding_still_read(t, monkeypatch):
    bodies = [{"type": "userFillsByTime", "user": A}, {"type": "userFunding", "user": A},
              {"type": "clearinghouseState", "user": A}, {"type": "frontendOpenOrders", "user": A}]
    monkeypatch.setattr(t, "pause_reads", lambda account: bodies)
    monkeypatch.setattr(t, "_read", lambda bodies_: (lambda: [[], [], FLAT, []]))
    assert t.unprotected(A) == []


@pytest.mark.parametrize("row", [{}, {"position": {}}, {"position": {"coin": "xyz:GOLD"}},
                                 {"position": {"coin": "xyz:GOLD", "szi": "NaN"}},
                                 {"position": {"coin": "xyz:GOLD", "szi": "two"}}])
def test_a_malformed_position_row_is_unseen_never_a_crash_nor_flat(t, monkeypatch, row):
    """Codex adversarial review of 2c6c3fec: `[{}]` on another dex escaped as a KeyError — the view and its exits lost."""
    _answers(t, monkeypatch, [FLAT, {"assetPositions": [row]}])
    with pytest.raises(RL.Unseen):
        t.unprotected(A)


@pytest.mark.parametrize("flags", [{"isTrigger": "false"}, {"reduceOnly": "false"}, {"isPositionTpsl": "false"},
                                   {"isTrigger": 1}])
def test_an_order_s_flag_that_is_not_a_boolean_is_unseen_never_a_stop(t, monkeypatch, flags):
    """Codex adversarial review of 2c6c3fec: « "false" » flags read as an active position stop — the pause passed."""
    stop = {"coin": "xyz:GOLD", "orderType": "Stop Market", "isTrigger": True, "reduceOnly": True,
            "isPositionTpsl": True, **flags}
    _answers(t, monkeypatch, [FLAT, HELD], orders=[stop])
    with pytest.raises(RL.Unseen):
        t.unprotected(A)


def test_a_well_formed_stop_of_the_position_still_protects_it(t, monkeypatch):
    stop = {"coin": "xyz:GOLD", "orderType": "Stop Market", "isTrigger": True, "reduceOnly": True,
            "isPositionTpsl": True, "triggerPx": "1", "sz": "0", "side": "A", "oid": 1}
    _answers(t, monkeypatch, [FLAT, HELD], orders=[stop])
    assert t.unprotected(A) == []
