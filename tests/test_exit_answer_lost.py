"""AN EXIT'S ANSWER LOST IS DECIDED IN SECONDS, NEVER ON A GUESS (mandate §11.4, the five seconds of the exits — Vincent,
2026-11-21: « Le seuil de cinq secondes reste inchangé »).

Measured on 025d6e10 (simulated load at 30 accounts, dev box, 2026-11-22): a close whose answer Hyperliquid kept back
took 12.7 s — the relay waited its 10 s for the answer, then read the order by its cloid. Track P2 of the five seconds'
analysis (reviews `57-beta-mainnet-cadrage/SEUIL-5S-ANALYSE.md`): an exit waits for its answer a short while, then
decides at once on what Hyperliquid already holds — the close's or the protection's order known by its cloid, the stop
moved found at its new trigger, the order cancelled no longer open. Anything else is not decided: its expiry is waited
for, as before. An entry keeps its wait.

Over Hyperliquid's double (`tests/test_orders_relay.Hyperliquid`), the page's loop played step by step."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.orders import relay as RL
from tests.test_orders_limit import placed
from tests.test_orders_manage import go, held, resting, s  # noqa: F401 — the fixture
from tests.test_orders_relay import t  # noqa: F401 — the fixture


def _played(t, gesture, **body) -> tuple:
    """The gesture played to its end: its last answer, and the time it waited for an expiry (ms)."""
    import secrets
    body.setdefault("gid", secrets.token_hex(16))
    waited = 0
    for _ in range(24):
        status, r = go(t, gesture, **body)
        if status != 200 or r.get("done"):
            return (status, r), waited
        waited += r.get("wait", 0)
        t.clock_.t += r.get("wait", 0) / 1000 + 0.001        # the page asks again once the wait is over
    raise AssertionError("no end")


def _waits(s) -> list:
    """Each `/exchange` send and how long it waits for its answer (`relay.answer_wait`, read as it is sent)."""
    seen, real = [], s.hl_.exchange

    def kept(payload):
        seen.append((payload["action"]["type"], RL.answer_wait()))
        return real(payload)
    s.hl_.exchange = kept
    return seen


def test_an_exit_waits_for_its_answer_a_short_while_an_entry_its_full_wait(s):
    seen = _waits(s)
    held(s)                                                 # « Place order »: an immediate entry, then 2 held
    assert seen and all(w == RL.ANSWER_S for _t, w in seen), seen
    seen.clear()
    assert _played(s, "move_stop", price="10.2")[0] == (200, {"done": True, "say": "Stop updated"})
    assert _played(s, "close")[0][1]["done"]
    assert seen and all(w == RL.EXIT_ANSWER_S for _t, w in seen), seen
    assert RL.EXIT_ANSWER_S <= 3


def test_a_stop_moved_whose_answer_is_lost_is_decided_at_once_at_its_new_trigger(s):
    held(s)
    s.hl_.lose = {"batchModify"}
    end, waited = _played(s, "move_stop", price="10.2")
    assert end == (200, {"done": True, "say": "Stop updated"}) and waited == 0
    assert [v["px"] for v in resting(s, "sl")] == ["10.2"]


def test_a_stop_moved_lost_and_not_yet_at_its_new_trigger_waits_for_its_expiry(s):
    """Not applied yet, or never: its old trigger read — nothing decided before its expiry, then read."""
    held(s)
    s.hl_.lose = {"batchModify"}
    real = s.hl_._apply

    def not_applied(a):
        if a["type"] == "batchModify":
            return {"status": "ok"}
        return real(a)
    s.hl_._apply = not_applied
    end, waited = _played(s, "move_stop", price="10.2")
    assert waited > 20_000 and end[1]["done"] and end[1]["say"] != "Stop updated"
    assert [v["px"] for v in resting(s, "sl")] == ["10"]


def test_a_protection_placed_whose_answer_is_lost_is_decided_at_once_by_its_cloid(s):
    """« Set stop » on a position held without one: its order known by its cloid — landed, decided now."""
    held(s)
    s.hl_.resting = {k: v for k, v in s.hl_.resting.items() if v.get("tpsl") != "sl"}
    s.hl_.lose = {"order"}
    real = s.hl_.exchange

    def known(payload):
        s.hl_.status = getattr(s.hl_, "status", {})
        for w in payload["action"].get("orders") or ():
            s.hl_.status[w.get("c")] = {"status": "order", "order": {"order": {"cloid": w.get("c")}, "status": "open"}}
        return real(payload)
    s.hl_.exchange = known
    end, waited = _played(s, "stop", price="10.1")
    assert end[0] == 200 and end[1]["done"] and waited == 0, end


def test_a_cancel_whose_answer_is_lost_is_decided_at_once_once_its_order_is_no_longer_open(s):
    """« Cancel » of a limit's rest: its order no longer open at Hyperliquid — the cancel landed, decided now."""
    placed(s)
    s.hl_.lose = {"cancel"}
    end, waited = _played(s, "cancel")
    assert end == (200, {"done": True, "say": "Cancelled"}) and waited == 0, end
    assert not [v for v in s.hl_.resting.values() if "orig" in v]


CLOID = "0x" + "ab" * 16


def _modify(size="3", trigger="12"):
    return {"type": "batchModify", "modifies": [{"oid": 5, "order": {
        "a": 0, "b": False, "p": "10.8", "s": size, "r": True, "c": CLOID,
        "t": {"trigger": {"isMarket": True, "triggerPx": trigger, "tpsl": "tp"}}}}]}


def _found(t, size="1.5", trigger="12"):
    """`orderStatus` by the cloid: the order as Hyperliquid holds it now."""
    answer = [{"status": "order", "order": {"status": "open", "order": {
        "cloid": CLOID, "triggerPx": trigger, "sz": size, "origSz": size, "limitPx": "10.8"}}}]
    t._read = lambda bodies, urgent=False: (lambda: answer)


def test_a_target_resized_at_the_same_trigger_is_not_taken_for_landed_on_its_old_size(t):
    """Codex adversarial review of fbd81596: `modify_plan` resizes an attached Target keeping its cloid and its trigger;
    its answer lost before Hyperliquid ran it, the old order (1.5) read at the same trigger was taken for the new (3) —
    the account released while the signed change could still run. Its size, too, must be the one asked."""
    _found(t, size="1.5")
    assert t._landed("0xa", "modify", _modify(size="3")) is False
    _found(t, size="3")
    assert t._landed("0xa", "modify", _modify(size="3")) is True


def test_a_modification_is_landed_only_at_its_new_trigger_and_size(t):
    _found(t, trigger="11.5", size="3")
    assert t._landed("0xa", "modify", _modify(size="3", trigger="12")) is False
    _found(t, trigger="12", size="3")
    assert t._landed("0xa", "modify", _modify(size="3", trigger="12")) is True
    _found(t, trigger="12", size="0.0")                     # a position's protection: its size the position's
    assert t._landed("0xa", "modify", _modify(size="0", trigger="12")) is True
