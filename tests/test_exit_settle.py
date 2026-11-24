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

import json
import secrets
from decimal import Decimal as D

import pytest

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


# -- the noop's `ok`, kept (Codex adversarial review of 5c43f22e) -------------------------------------------------------

def _lost_move(s):
    """A stop moved whose answer is lost on its way: its relay offers the noop — returned, not signed yet."""
    held(s)
    s.hl_.drop = {"batchModify"}
    body = {"coin": "AVAX", "gesture": "move_stop", "price": "10.2", "gid": "d" * 32}
    x = call(s, RL.PREPARE_PATH, body)[1]
    assert fetch(s, x["id"])[0] == 200
    noop = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1]
    assert noop.get("id") and noop["step"] == RL.SETTLE, noop
    assert fetch(s, noop["id"])[0] == 200
    return body, noop


def test_another_tab_s_ask_while_the_noop_is_in_flight_never_loses_its_ok(s):
    """While the first noop's relay waited for Hyperliquid, another tab's ask offered a second noop (`settling`
    replaced): the first's `ok` then failed its decision's compare-and-swap, the second was refused (its nonce used) —
    the exit waited for its expiry (26 s). The `ok` is written on the step's own record before anything else: decided at
    once, the second noop never sent."""
    body, noop = _lost_move(s)
    exchange, other = s.hl_.exchange, []

    def in_flight(payload):
        if payload["action"]["type"] == "noop" and not other:
            other.append(call(s, RL.PREPARE_PATH, body)[1])                 # the other tab asks meanwhile
        return exchange(payload)
    s.hl_.exchange = in_flight
    status, r = call(s, RL.RELAY_PATH, {"id": noop["id"], "signature": sign(s, noop["id"])})[:2]
    s.hl_.exchange = exchange
    assert other and other[0].get("step") == RL.SETTLE                    # a second noop was offered meanwhile
    assert (status, r) == (200, {"done": True, "say": "Stop not updated"}), r
    assert _kinds(s).count("noop") == 1
    assert fetch(s, other[0]["id"])[0] == 404                               # never given: the step is decided


def test_a_read_back_failing_after_the_noop_s_ok_is_decided_from_it_at_the_next_ask(s):
    """The `ok` answered, then the facts unreadable: the relay says « Unavailable » — the next ask decides at once from
    the evidence kept on disk: no second noop, no wait for the expiry."""
    body, noop = _lost_move(s)
    info, failed = s.hl_.info, []

    def once(b):
        if any(p["action"]["type"] == "noop" for p in s.hl_.sent) and not failed:
            failed.append(b)
            raise OSError("down")
        return info(b)
    s.hl_.info = once
    status, r = call(s, RL.RELAY_PATH, {"id": noop["id"], "signature": sign(s, noop["id"])})[:2]
    assert failed and status == 502, (status, r)
    s.hl_.info = info
    assert call(s, RL.PREPARE_PATH, body)[:2] == (200, {"done": True, "say": "Stop not updated"})
    assert _kinds(s).count("noop") == 1


def test_a_restart_after_the_noop_s_ok_decides_from_it_at_once(s):
    """The service restarted after the `ok` (its decision never read): the evidence on disk decides the next ask at once
    — no noop offered again, no wait."""
    body, noop = _lost_move(s)
    info = s.hl_.info

    def down(b):
        if any(p["action"]["type"] == "noop" for p in s.hl_.sent):
            raise OSError("down")
        return info(b)
    s.hl_.info = down
    assert call(s, RL.RELAY_PATH, {"id": noop["id"], "signature": sign(s, noop["id"])})[0] == 502
    s.hl_.info = info
    _restarted(s)
    assert call(s, RL.PREPARE_PATH, body)[:2] == (200, {"done": True, "say": "Stop not updated"})
    assert _kinds(s).count("noop") == 1


def test_a_noop_s_ok_arriving_after_its_step_was_retried_decides_nothing(s):
    """Codex adversarial review of 7d501563, [high]: the noop's `ok` came back after another request had recovered the
    step at its expiry and prepared its retry — the old step's record, carried over, still matched: the unsent retry
    decided (a close's third try said « Not closed », the position held). The `ok` is kept only for the very step sent:
    late, it is dropped and decides nothing; the retry goes on — closed."""
    held(s)
    s.hl_.drop = {"order"}                                   # the close lost on its way
    body = {"coin": "AVAX", "gesture": "close", "gid": "c" * 32}
    x = call(s, RL.PREPARE_PATH, body)[1]
    assert fetch(s, x["id"])[0] == 200
    noop = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1]
    assert noop.get("step") == RL.SETTLE and fetch(s, noop["id"])[0] == 200
    exchange, retry = s.hl_.exchange, []

    def late(payload):
        if payload["action"]["type"] == "noop" and not retry:
            s.hl_.drop = set()
            s.clock_.t += 27                                 # past its expiry: another request recovers the step
            retry.append(call(s, RL.PREPARE_PATH, body)[1])
        return exchange(payload)
    s.hl_.exchange = late
    status, r = call(s, RL.RELAY_PATH, {"id": noop["id"], "signature": sign(s, noop["id"])})[:2]
    s.hl_.exchange = exchange
    assert retry and retry[0].get("id") and retry[0].get("step") == "close", retry
    assert status == 409 and s.hl_.position == D("2"), (status, r, retry)       # the late ok: nothing decided
    assert fetch(s, retry[0]["id"])[0] == 200
    assert call(s, RL.RELAY_PATH, {"id": retry[0]["id"], "signature": sign(s, retry[0]["id"])})[1] == {
        "done": True, "say": "Closed"}
    assert s.hl_.position == 0


# -- a noop refused because its nonce can never serve again (H4, as observed on Testnet) -------------------------------

#: HYPERLIQUID'S OWN ANSWERS, VERBATIM — the journey's « H4 noop probe » on Testnet, 2026-11-24 12:45 UTC
#: (`h4-noop-20261124T124522Z.jsonl`, D2's agent): the same nonce again, an action past its `expiresAfter`
OBSERVED_USED = '{"status":"err","response":"Invalid nonce: duplicate nonce 1795524332631"}'
OBSERVED_EXPIRED = '{"status":"err","response":"Action already expired"}'


def _as_observed(text: str, nonce: int) -> dict:
    """An observed answer, its nonce the one this noop carries (Hyperliquid names it in its words)."""
    return json.loads(text.replace("1795524332631", str(nonce)))


def _answering(s, answer):
    """Hyperliquid's double, its noop on a nonce already used answered `answer(payload)` instead."""
    plain = s.hl_.exchange

    def exchange(payload):
        got = plain(payload)
        if payload["action"]["type"] == "noop" and got == {"status": "err", "response": "Invalid nonce: already used"}:
            return answer(payload)
        return got
    s.hl_.exchange = exchange


def test_a_stop_moved_applied_its_answer_lost_is_decided_at_once_when_its_nonce_is_said_used(s):
    """The change applied, its answer lost: the noop refused, ITS NONCE SAID DUPLICATE in Hyperliquid's own words — the
    change can never apply again, or later: decided now on what Hyperliquid holds (before: its expiry, ≈ 26 s)."""
    held(s)
    s.hl_.lose = {"batchModify"}
    _answering(s, lambda p: _as_observed(OBSERVED_USED, p["nonce"]))
    end, waited = _played(s, "move_stop", price="10.2")
    assert waited == 0 and end == (200, {"done": True, "say": "Stop updated"}), (end, waited)
    assert [v["px"] for v in resting(s, "sl")] == ["10.2"] and _kinds(s).count("noop") == 1


def _reads_after_noop(s) -> list:
    """Hyperliquid's double, its reads recorded — what the relay reads after the noop's answer (the effect)."""
    plain, got = s.hl_.info, []

    def info(body):
        got.append((len(s.hl_.sent), body["type"]))
        return plain(body)
    s.hl_.info = info
    return got


def test_a_nonce_said_used_proves_only_that_the_change_cannot_land_late_the_effect_read(s):
    """Vincent, 2026-11-24: « this action can no longer land late » is all the refusal proves — « the move succeeded »
    is read at Hyperliquid. Its nonce said used (by a change Hyperliquid refused, nothing applied): the stop read where
    it was, « Stop not updated » — never « Stop updated » from the refusal."""
    held(s)
    s.hl_.drop = {"batchModify"}                                  # nothing applied
    plain = s.hl_.exchange
    s.hl_.exchange = lambda payload: (s.hl_.sent.append(payload), _as_observed(OBSERVED_USED, payload["nonce"]))[1] \
        if payload["action"]["type"] == "noop" else plain(payload)
    reads = _reads_after_noop(s)
    end, waited = _played(s, "move_stop", price="10.2")
    assert waited == 0 and end == (200, {"done": True, "say": "Stop not updated"}), (end, waited)
    assert [v["px"] for v in resting(s, "sl")] == ["10"]
    noop_at = 1 + _kinds(s).index("noop")
    assert any(n >= noop_at for n, _t in reads), reads            # Hyperliquid read after the noop's answer


def test_a_noop_said_already_expired_decides_at_once_too(s):
    held(s)
    s.hl_.lose = {"batchModify"}
    _answering(s, lambda p: json.loads(OBSERVED_EXPIRED))
    end, waited = _played(s, "move_stop", price="10.2")
    assert waited == 0 and end == (200, {"done": True, "say": "Stop updated"}), (end, waited)


def test_a_noop_said_already_expired_on_a_change_never_arrived_says_the_stop_where_it_is(s):
    """Expired before it arrived: nothing applied — the effect read, « Stop not updated », the stop where it was."""
    held(s)
    s.hl_.drop = {"batchModify"}
    plain = s.hl_.exchange
    s.hl_.exchange = lambda payload: json.loads(OBSERVED_EXPIRED) if payload["action"]["type"] == "noop" \
        else plain(payload)
    end, waited = _played(s, "move_stop", price="10.2")
    assert waited == 0 and end == (200, {"done": True, "say": "Stop not updated"}), (end, waited)
    assert [v["px"] for v in resting(s, "sl")] == ["10"]


@pytest.mark.parametrize("other", (
    lambda p: _as_observed(OBSERVED_USED, p["nonce"] + 1),                      # ANOTHER nonce named: not this one's
    lambda p: {"status": "err", "response": f"Invalid nonce: duplicate nonce {p['nonce']} (and more)"},
    lambda p: {"status": "err", "response": f"invalid nonce: duplicate nonce {p['nonce']}"},
    lambda p: {"status": "err", "response": "Action already expired."},
    lambda p: {"status": "err", "response": "Invalid nonce: duplicate nonce"},
    lambda p: {"status": "err", "response": "noop not allowed"},
    lambda p: {"status": "ok", "response": "Action already expired"},
), ids=("another nonce", "more words", "other case", "a dot more", "no number", "other refusal", "not a refusal"))
def test_any_other_answer_to_a_noop_still_decides_nothing(s, other):
    """Not exactly the observed words for THIS nonce: the expiry waited for, as before."""
    held(s)
    s.hl_.lose = {"batchModify"}
    _answering(s, other)
    end, waited = _played(s, "move_stop", price="10.2")
    assert waited > 20_000, (end, waited)


def test_the_observed_words_are_the_relay_s_keys():
    assert RL.noop_spent(json.loads(OBSERVED_USED), 1795524332631)
    assert RL.noop_spent(json.loads(OBSERVED_EXPIRED), 1795524332631)
    assert RL.noop_spent({"status": "ok", "response": {"type": "default"}}, 1)
    assert not RL.noop_spent(json.loads(OBSERVED_USED), 1795524332632)
    assert not RL.noop_spent(None, 1) and not RL.noop_spent({"status": "err"}, 1)
