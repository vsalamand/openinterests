"""MODIFY AN ORDER ON THE BOOK — the executor's verb (manual trade mandate §0decies; Testnet trial of 2026-11-08:
Hyperliquid's modify keeps the client id and gives a NEW oid, the attached stop modified in the same call).

The journal keeps its rule — an identity is never guessed: a modify is journaled BEFORE the network call, its answer
after it; an accepted one names the new oid under the same cloid, and the order then holds every oid it had, its fills
counted on all of them; a refused one changes nothing; one without an answer makes the coin undetermined until the
exchange, consulted, says which oid lives — the new one (accepted) or the old one (unchanged)."""
from __future__ import annotations

import pytest

from openinterests.research.machine import execution as X
from tests.test_execution_core import BOUNDARY, CAND, FakeExchange, _in_service

PARENT, CHILD, OLD_P, OLD_C = "0x" + "a1" * 16, "0x" + "c1" * 16, 1000, 1001


class ModifyingExchange(FakeExchange):
    """The fake exchange, with Hyperliquid's modify as the trial measured it: per request, a new oid under the same
    cloid; or a refusal; or no answer."""

    def __init__(self):
        super().__init__()
        self.oids = {PARENT: OLD_P, CHILD: OLD_C}
        self.next_oid, self.modified, self.modify_outcome = 2000, [], "accepted"

    def modify(self, requests):
        self._guard()
        self.modified.append([dict(r) for r in requests])
        if self.modify_outcome == "unknown":
            return [{"outcome": X.UNKNOWN, "why": "no answer"} for _ in requests]
        if self.modify_outcome == "rejected":
            return [{"outcome": X.REJECTED, "why": "Cannot modify canceled or filled order"} for _ in requests]
        out = []
        for r in requests:
            self.oids[r["cloid"]] = self.next_oid
            out.append({"outcome": X.ACCEPTED, "oid": self.next_oid})
            self.next_oid += 1
        return out


def _resting(tmp_path):
    """A limit buy of 2 BTC resting, oid 1000, with its attached stop, oid 1001 — as the runner journals them."""
    x = ModifyingExchange()
    j = X.Journal(tmp_path / "orders.jsonl")
    e = _in_service(j, x)
    for line in ({"event": "target", "cloid": PARENT, "coin": "BTC", "side": 1, "qty": 2.0, "boundary": BOUNDARY,
                  "intent": "open"},
                 {"event": "target", "cloid": CHILD, "coin": "BTC", "side": -1, "qty": 2.0, "boundary": BOUNDARY,
                  "intent": "attached_stop", "kind": "stop", "reduce_only": True},
                 {"event": "ack", "cloid": PARENT, "coin": "BTC", "oid": OLD_P},
                 {"event": "ack", "cloid": CHILD, "coin": "BTC", "oid": OLD_C}):
        j.append(dict(line, candidate=CAND))
    x.open_rows = [{"oid": OLD_P, "coin": "BTC"}, {"oid": OLD_C, "coin": "BTC"}]
    return e, x, j


CHANGE = [{"cloid": PARENT, "qty": 3.0, "limit_px": 95.0},
          {"cloid": CHILD, "qty": 3.0, "limit_px": 90.0, "trigger_px": 90.0}]


def test_an_accepted_modify_keeps_the_identity_under_a_new_oid_and_the_coin_stays_determined(tmp_path):
    e, x, j = _resting(tmp_path)
    got = e.modify_orders(CHANGE)
    assert [g["outcome"] for g in got] == [X.ACCEPTED, X.ACCEPTED]
    orders = e.orders()
    assert orders[PARENT]["oid"] == 2000 and orders[PARENT]["qty"] == 3.0 and orders[CHILD]["oid"] == 2001
    x.open_rows = [{"oid": 2000, "coin": "BTC"}, {"oid": 2001, "coin": "BTC"}]
    e.reconcile()
    e.reconcile()
    assert e.exposure()["BTC"] == 0.0 and not e.orders()[PARENT]["undetermined"]


def test_the_fills_of_every_oid_of_an_order_are_counted(tmp_path):
    e, x, j = _resting(tmp_path)
    x.fills, x.positions = [{"oid": OLD_P, "coin": "BTC", "qty": 0.5}], [{"coin": "BTC", "net": 0.5}]
    e.reconcile()
    e.modify_orders(CHANGE)
    x.fills.append({"oid": 2000, "coin": "BTC", "qty": 1.0})
    x.positions = [{"coin": "BTC", "net": 1.5}]
    x.open_rows = [{"oid": 2000, "coin": "BTC"}, {"oid": 2001, "coin": "BTC"}]
    e.reconcile()
    assert e.orders()[PARENT]["filled"] == pytest.approx(1.5) and e.exposure()["BTC"] == pytest.approx(1.5)


def test_a_refused_modify_changes_nothing(tmp_path):
    e, x, j = _resting(tmp_path)
    x.modify_outcome = "rejected"
    got = e.modify_orders(CHANGE)
    assert [g["outcome"] for g in got] == [X.REJECTED, X.REJECTED]
    o = e.orders()[PARENT]
    assert o["oid"] == OLD_P and o["qty"] == 2.0 and not o["undetermined"]
    e.reconcile()
    assert e.exposure()["BTC"] == 0.0


@pytest.mark.parametrize("lived", ["new", "old"])
def test_a_modify_without_an_answer_is_undetermined_until_the_exchange_says_which_oid_lives(tmp_path, lived):
    e, x, j = _resting(tmp_path)
    x.modify_outcome = "unknown"
    with pytest.raises(X.ExecutionRefusal):
        e.modify_orders(CHANGE)
    assert e.exposure()["BTC"] is X.UNDETERMINED
    if lived == "new":                                   # it went through: the new oids live
        x.oids.update({PARENT: 2000, CHILD: 2001})
        x.open_rows = [{"oid": 2000, "coin": "BTC"}, {"oid": 2001, "coin": "BTC"}]
    for c in (PARENT, CHILD):
        x.says(c, "open")
    e.reconcile()
    o = e.orders()[PARENT]
    assert e.exposure()["BTC"] == 0.0 and not o["undetermined"]
    assert (o["oid"], o["qty"]) == ((2000, 3.0) if lived == "new" else (OLD_P, 2.0))


def test_the_modify_is_durable_before_the_transport_is_called(tmp_path):
    e, x, j = _resting(tmp_path)
    seen = []
    real = x.modify

    def modify(requests):
        seen.append([l for l in j.read() if l["event"] == "modify"])
        return real(requests)
    x.modify = modify
    e.modify_orders(CHANGE)
    assert [l["cloid"] for l in seen[0]] == [PARENT, CHILD]


def test_no_modify_on_an_undetermined_coin_nor_on_an_unknown_order(tmp_path):
    e, x, j = _resting(tmp_path)
    with pytest.raises(X.ExecutionRefusal):
        e.modify_orders([{"cloid": "0x" + "ff" * 16, "qty": 1.0, "limit_px": 90.0}])
    j.append({"event": "undetermined", "coin": "BTC", "candidate": CAND, "why": "test"})
    with pytest.raises(X.ExecutionRefusal):
        e.modify_orders(CHANGE)
    assert x.modified == []


def test_an_ack_naming_another_oid_is_still_refused(tmp_path):
    """The protection unchanged: only a journaled modify moves an order to a new oid."""
    e, x, j = _resting(tmp_path)
    j.append({"event": "ack", "cloid": PARENT, "coin": "BTC", "oid": 5555, "candidate": CAND})
    with pytest.raises(X.ExecutionRefusal):
        e.orders()


def test_a_second_modify_while_one_awaits_its_answer_is_refused(tmp_path):
    """One modify at a time per order: a second one before the first is answered is refused, nothing sent."""
    e, x, j = _resting(tmp_path)
    j.append({"event": "modify", "cloid": PARENT, "coin": "BTC", "qty": 3.0, "limit_px": 95.0, "candidate": CAND})
    with pytest.raises(X.ExecutionRefusal):
        e.modify_orders(CHANGE)
    assert x.modified == []


def test_an_accepted_answer_without_a_readable_oid_is_never_an_identity(tmp_path):
    e, x, j = _resting(tmp_path)
    x.modify = lambda requests: [{"outcome": X.ACCEPTED, "oid": None} for _ in requests]
    with pytest.raises(X.ExecutionRefusal):
        e.modify_orders(CHANGE)
    assert e.orders()[PARENT]["oid"] == OLD_P and e.exposure()["BTC"] is X.UNDETERMINED


def test_an_exchange_naming_another_oid_for_an_order_not_being_modified_is_never_taken(tmp_path):
    """Honest mutation replay: « a new oid is taken without a modify asked » survived. An order NOT being modified,
    the exchange's orderStatus naming another oid: the identity is not taken, the coin stays undetermined."""
    e, x, j = _resting(tmp_path)
    j.append({"event": "undetermined", "coin": "BTC", "candidate": CAND, "why": "test"})
    x.oids[PARENT] = 7777
    x.open_rows = [{"oid": 7777, "coin": "BTC"}, {"oid": OLD_C, "coin": "BTC"}]
    for c in (PARENT, CHILD):
        x.says(c, "open")
    e.reconcile()
    assert e.orders()[PARENT]["oid"] == OLD_P and e.exposure()["BTC"] is X.UNDETERMINED
