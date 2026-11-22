"""AN EXIT WHOSE OUTCOME IS UNKNOWN, SETTLED BY A NOOP ON ITS OWN NONCE (mandate §11.4, the five seconds of the exits —
Vincent, 2026-11-21: « Le seuil de cinq secondes reste inchangé »; option H of the « Place order » diagnosis, lot 3).

Measured on a773ca86 (simulated load at 30 accounts, 2026-11-22): close/protect p95 16.7 s — the slow exits all waited
for their signed action's expiry (25 s + 1 s) after an uncertain answer: a stop moved whose answer was lost (27.3 s),
a close after a restart (27.3 s). Hyperliquid's exchange endpoint, « Invalidate Pending Nonce »: `{"type": "noop"}`
signed with a nonce « causes the nonce to be marked as used » — « a more effective way to cancel in-flight orders than
the cancel action ». So the page signs a noop with THE SAME nonce as the uncertain action, by the same agent, and our
relay sends it: answered `ok`, the action can never apply — decided at once, as past its expiry. ANY other answer
(refused, the nonce already used, unread): today's wait for the expiry, then what Hyperliquid holds. Never « applied »
concluded from a noop's error, never « flat » on an unknown.

Over Hyperliquid's double (`tests/test_orders_relay.Hyperliquid`, its nonces as documented), the page's loop played step
by step (`tests/test_orders_manage.go`)."""
from __future__ import annotations

import secrets
from decimal import Decimal as D

from openinterests.orders import relay as RL
from tests.test_mainnet_go_relay import _none
from tests.test_orders_manage import go, held, resting, s  # noqa: F401 — the fixture
from tests.test_orders_relay import call, enable, fetch, sign, t  # noqa: F401 — the fixture


def _played(t, gesture, **body) -> tuple:
    """The gesture played to its end: its last answer, and the time it waited for an expiry (ms)."""
    body.setdefault("gid", secrets.token_hex(16))
    waited = 0
    for _ in range(24):
        status, r = go(t, gesture, **body)
        if status != 200 or r.get("done"):
            return (status, r), waited
        waited += r.get("wait", 0)
        t.clock_.t += r.get("wait", 0) / 1000 + 0.001
    raise AssertionError("no end")


def _kinds(s) -> list:
    return [p["action"]["type"] for p in s.hl_.sent]


def _of(s, kind) -> dict:
    (p,) = [p for p in s.hl_.sent if p["action"]["type"] == kind]
    return p


def _restarted(t) -> None:
    """WHAT A RESTART OF THE SERVICE LOSES: the actions prepared, held in its memory — and the process's own mark; the
    account's sequence, on disk, stays."""
    t._preps.clear()
    t._boot = secrets.token_hex(8)


# -- a stop moved whose answer is lost ----------------------------------------------------------------------------------

def test_a_stop_moved_lost_on_its_way_is_settled_at_once_by_a_noop_on_its_nonce(s):
    """Before (19d36b7e): its 25 s expiry waited for (`waited > 20 000`). Now: the noop, signed by the same agent on the
    same nonce, answered `ok` — the change can never apply; read now, as past its expiry: the stop where it was."""
    held(s)
    s.hl_.drop = {"batchModify"}
    end, waited = _played(s, "move_stop", price="10.2")
    assert waited == 0, (end, waited)
    assert end == (200, {"done": True, "say": "Stop not updated"})
    assert [v["px"] for v in resting(s, "sl")] == ["10"]
    moved, noop = _of(s, "batchModify"), _of(s, "noop")
    assert noop["action"] == {"type": "noop"} and (noop["nonce"], noop["expiresAfter"]) == (
        moved["nonce"], moved["expiresAfter"])
    #: THE LOST CHANGE ARRIVING AFTER IT: refused — its nonce used —, nothing applied
    s.hl_.drop = set()
    assert s.hl_.exchange(moved)["status"] == "err"
    assert [v["px"] for v in resting(s, "sl")] == ["10"]


def test_a_noop_refused_keeps_today_s_wait_for_the_expiry(s):
    """An agent not allowed to send one (undocumented): the expiry waited for, then what Hyperliquid holds."""
    held(s)
    s.hl_.drop, s.hl_.noop_refused = {"batchModify"}, True
    end, waited = _played(s, "move_stop", price="10.2")
    assert waited > 20_000 and end == (200, {"done": True, "say": "Stop not updated"})
    assert "noop" in _kinds(s)


def test_a_noop_on_a_nonce_already_used_never_concludes_applied_the_expiry_waited_for(s):
    """The change applied, its answer lost: the noop refused (« already used ») — read as nothing, the expiry waited
    for (a modification is never proved by a read, Codex adversarial reviews of fbd81596 and 60af4ed2), then read: moved."""
    held(s)
    s.hl_.lose = {"batchModify"}
    end, waited = _played(s, "move_stop", price="10.2")
    assert waited > 20_000 and end == (200, {"done": True, "say": "Stop updated"})
    assert "noop" in _kinds(s) and [v["px"] for v in resting(s, "sl")] == ["10.2"]


def test_a_noop_whose_own_answer_is_lost_decides_nothing_the_expiry_waited_for(s):
    held(s)
    s.hl_.drop, s.hl_.lose = {"batchModify"}, {"noop"}
    end, waited = _played(s, "move_stop", price="10.2")
    assert waited > 20_000 and end == (200, {"done": True, "say": "Stop not updated"})


def test_a_noop_is_never_offered_to_an_agent_other_than_the_action_s(s):
    """Nonces are the signer's: a noop signed by another agent spends another key's nonce and proves nothing."""
    held(s)
    s.hl_.drop = {"batchModify"}
    x = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "move_stop", "price": "10.2", "gid": "d" * 32})[1]
    assert fetch(s, x["id"])[0] == 200
    _restarted(s)
    enable(s, agent="0x" + "d4" * 20, n=8)                   # another browser enabled trading meanwhile
    status, r = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "move_stop", "price": "10.2", "gid": "d" * 32})[:2]
    assert status == 200 and r.get("wait") and "id" not in r, r


def test_a_second_ask_while_the_step_s_relay_may_still_send_it_is_never_offered_a_noop(s):
    """Given to sign in this process and not relayed yet (a second tab, the page between its signature and its relay):
    a noop would cancel the user's own exit — the wait, as before."""
    held(s)
    body = {"coin": "AVAX", "gesture": "move_stop", "price": "10.2", "gid": "d" * 32}
    x = call(s, RL.PREPARE_PATH, body)[1]
    assert fetch(s, x["id"])[0] == 200
    status, r = call(s, RL.PREPARE_PATH, body)[:2]
    assert status == 200 and r.get("wait") and "id" not in r, r


def test_at_most_two_noops_a_step_then_the_wait(s):
    held(s)
    s.hl_.drop = {"batchModify"}
    body = {"coin": "AVAX", "gesture": "move_stop", "price": "10.2", "gid": "d" * 32}
    x = call(s, RL.PREPARE_PATH, body)[1]
    fetch(s, x["id"])
    first = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1]
    assert first.get("id") and first["step"] == RL.SETTLE, first           # the noop, prepared by the relay
    second = call(s, RL.PREPARE_PATH, body)[1]                              # its signer never fetched it: asked again
    assert second.get("id") and second["step"] == RL.SETTLE
    assert call(s, RL.PREPARE_PATH, body)[1].get("wait")
    assert "noop" not in _kinds(s)


def test_a_noop_needs_no_go_on_mainnet(s):
    """It adds no exposure: like every exit, never asked to the GO (capital contract R7, point 2)."""
    held(s)
    s._go = _none()
    s.hl_.drop = {"batchModify"}
    end, waited = _played(s, "move_stop", price="10.2")
    assert waited == 0 and end == (200, {"done": True, "say": "Stop not updated"})


def test_an_entry_s_step_is_never_settled_by_a_noop(s):
    """Out of this lot: an entry's steps keep their expiry (its GO, its reservation)."""
    from tests.test_orders_manage import Desk
    s.desk = Desk()
    s.hl_.drop = {"order"}
    _played(s, "enter", quote="q1")
    assert "noop" not in _kinds(s)


# -- a close after a restart ------------------------------------------------------------------------------------------

def _close_signed(s) -> tuple:
    """« Close » prepared, fetched by the signer, signed: its payload as the relay would send it."""
    x = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "close", "gid": "c" * 32})[1]
    assert x.get("id"), x
    p = fetch(s, x["id"])[1]
    return x, {"action": p["action"], "nonce": p["nonce"], "signature": sign(s, x["id"]), "vaultAddress": None,
               "expiresAfter": p["expiresAfter"]}


def test_a_close_applied_then_the_service_restarted_is_decided_at_once_by_its_cloid(s):
    """Before (19d36b7e): the page's next ask waited for its expiry (≈ 25 s). Its order known by its cloid — landed, its
    nonce spent —: decided now, as the relay itself decides (P2)."""
    held(s)
    x, payload = _close_signed(s)
    s.hl_.exchange(payload)                                  # sent by the relay, the service killed before its answer
    _restarted(s)
    assert call(s, RL.RELAY_PATH, {"id": x["id"], "signature": payload["signature"]})[0] == 409
    end, waited = _played(s, "close", gid="c" * 32)
    assert waited == 0 and end == (200, {"done": True, "say": "Closed"}), end
    assert s.hl_.position == 0 and "noop" not in _kinds(s)


def test_a_close_never_sent_before_the_restart_is_settled_by_a_noop_then_sent_again(s):
    """Killed between its signer's fetch and its send: unknown by its cloid — the noop on its nonce, `ok`: it can never
    land; the position read held, the close prepared again and sent."""
    held(s)
    x, payload = _close_signed(s)
    _restarted(s)
    end, waited = _played(s, "close", gid="c" * 32)
    assert waited == 0 and end == (200, {"done": True, "say": "Closed"}), end
    assert _kinds(s) == ["noop", "order"] and s.hl_.position == 0
    assert s.hl_.sent[0]["nonce"] == payload["nonce"]
    #: THE FIRST CLOSE'S SIGNATURE, POSTED LATE BY THE PAGE: refused, nothing applied
    assert s.hl_.exchange(payload)["status"] == "err"


def test_a_close_after_a_restart_with_a_noop_refused_waits_for_its_expiry_as_before(s):
    held(s)
    _close_signed(s)
    _restarted(s)
    s.hl_.noop_refused = True
    end, waited = _played(s, "close", gid="c" * 32)
    assert waited > 20_000 and end == (200, {"done": True, "say": "Closed"}), end
    assert s.hl_.position == 0


def test_a_noop_is_given_only_for_the_sequence_s_current_step(s):
    held(s)
    s.hl_.drop = {"batchModify"}
    body = {"coin": "AVAX", "gesture": "move_stop", "price": "10.2", "gid": "d" * 32}
    x = call(s, RL.PREPARE_PATH, body)[1]
    fetch(s, x["id"])
    noop = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1]
    s.clock_.t += 27                                         # past its expiry: decided on what Hyperliquid holds
    assert call(s, RL.PREPARE_PATH, body)[1] == {"done": True, "say": "Stop not updated"}
    assert fetch(s, noop["id"])[0] == 404
    assert D(resting(s, "sl")[0]["px"]) == D("10")


# -- a step refused at its relay, its signature the page's -------------------------------------------------------------

def test_a_close_refused_at_its_relay_is_settled_by_a_noop_and_ends_at_once(s):
    """Sold elsewhere between the fetch and the relay: not posted by us (O2) — the page holds its signature, so today its
    expiry is waited for. The noop on its nonce, `ok`: it can never be posted — « Position changed », now."""
    held(s)
    x, _payload = _close_signed(s)
    s.hl_.position = D("0.4")
    r = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1]
    assert r["step"] == RL.SETTLE and s.hl_.sent == []
    fetch(s, r["id"])
    assert call(s, RL.RELAY_PATH, {"id": r["id"], "signature": sign(s, r["id"])})[1] == {
        "done": True, "say": "Position changed - confirm again"}
    assert _kinds(s) == ["noop"] and s.hl_.position == D("0.4")


def test_a_step_refused_at_its_relay_but_posted_by_the_page_is_never_settled_early(s):
    """« Set stop » refused at its relay (closed elsewhere), its signature posted by the page itself: the noop finds its
    nonce used — nothing concluded, its expiry waited for, then what Hyperliquid holds decides (`_decide`)."""
    held(s)
    s.hl_.resting = {k: v for k, v in s.hl_.resting.items() if v.get("tpsl") != "sl"}
    x = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "stop", "price": "10.1", "gid": "b" * 32})[1]
    got = fetch(s, x["id"])[1]
    s.hl_.position = D("0")
    r = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1]
    s.hl_.exchange({"action": got["action"], "nonce": got["nonce"], "signature": sign(s, x["id"]),
                    "vaultAddress": None, "expiresAfter": got["expiresAfter"]})
    fetch(s, r["id"])
    after = call(s, RL.RELAY_PATH, {"id": r["id"], "signature": sign(s, r["id"])})[1]
    assert after["wait"] > 20_000 and "done" not in after
    assert call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "stop", "price": "10.1", "gid": "b" * 32})[1].get(
        "wait")                                             # no second noop: the wait
