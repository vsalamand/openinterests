"""THE SECURITY LOT OF SIGNED TRADING (independent security review, Fable, 2026-11-18: I1–I4 IMPORTANT, M1–M4 MINOR) —
each finding a test that fails without its fix, over Hyperliquid's double (`tests/test_orders_relay.Hyperliquid`).

I1 — an action is in flight once the signer has fetched it: its prepared id is served ONCE, the step's checks — an
entry's: the idea alive, sendable, one trade per market, the pause, its protections resting, its leverage — run BEFORE
it is served, the step marked sent before the action leaves; a step prepared again waits for the former one's expiry and
its read-back. A page script that signs what it is given and posts it to Hyperliquid itself gets ONE entry, checked."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.orders import relay as RL
from openinterests.orders import sequences as SQ
from tests.test_orders_relay import A, call, fetch, sign, t  # noqa: F401 — the fixture
from tests.test_orders_sequences import own, run, s, step  # noqa: F401 — the fixture

GID = "c" * 32
ENTER = {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": GID, "price": None}


def _direct(s, ident, got):
    """A PAGE SCRIPT'S WAY AROUND THE RELAY: the action its signer fetched, signed, posted to Hyperliquid by the page
    itself (as the review's probe: the double does not check signatures)."""
    s.hl_.exchange({"action": got["action"], "nonce": got["nonce"], "signature": sign(s, ident),
                    "vaultAddress": None, "expiresAfter": got["expiresAfter"]})


def test_i1_entries_prepared_again_and_again_give_one_entry_to_sign_its_checks_asked_first(s):
    step(s, "enter"), step(s, "enter")                         # the leverage, the protections: relayed as the page does
    ids = []
    for _ in range(4):                                         # the entry prepared four times, none fetched yet
        s.clock_.t += 1
        status, x, _h = call(s, RL.PREPARE_PATH, ENTER)
        if status == 200 and x.get("id"):
            ids.append(x["id"])
    served = [(i, fetch(s, i)) for i in ids]
    for i, (status, got, _h) in served:
        if status == 200:
            _direct(s, i, got)
    assert [st for _i, (st, _g, _h) in served].count(200) == 1
    assert s.hl_.position == D("1.5") and s.desk.asked == [("AVAX", "q1")]


def test_i1_an_entry_fetched_is_in_flight_a_page_looping_prepare_sign_post_gets_one(s):
    step(s, "enter"), step(s, "enter")
    for _ in range(4):                                         # the probe's loop: prepare, fetch, sign, post directly
        s.clock_.t += 1
        status, x, _h = call(s, RL.PREPARE_PATH, ENTER)
        if status == 200 and x.get("id"):
            got = fetch(s, x["id"])
            if got[0] == 200:
                _direct(s, x["id"], got[1])
    assert s.hl_.position == D("1.5") and s.desk.asked == [("AVAX", "q1")]
    status, x, _h = call(s, RL.PREPARE_PATH, ENTER)
    assert status == 200 and 0 < x["wait"] <= 26_000          # in flight: waited for, never prepared again
    s.clock_.t += 27                                           # past its expiry: read back — the position placed
    assert call(s, RL.PREPARE_PATH, ENTER)[:2] == (200, {"done": True, "say": None})
    assert own(s).sequence() is None and own(s).opened("AVAX")["stop"] == "10"
    again = dict(ENTER, gid="d" * 32)                          # a new gesture: one trade per market
    assert call(s, RL.PREPARE_PATH, again)[0] == 409 and s.hl_.position == D("1.5")


def test_i1_a_prepared_id_is_served_once_and_only_while_it_is_its_sequence_s_current_step(s):
    step(s, "enter")
    first = call(s, RL.PREPARE_PATH, ENTER)[1]                 # the protections
    second = call(s, RL.PREPARE_PATH, ENTER)[1]                # prepared again before being fetched: the first dead
    assert fetch(s, first["id"])[0] == 404
    status, got, _h = fetch(s, second["id"])
    assert status == 200 and got["action"]["grouping"] == "positionTpsl"
    assert fetch(s, second["id"])[0] == 404                    # once
    assert own(s).sequence()["sent"] is True                   # in flight from the fetch on, before any relay


def test_i1_an_entry_whose_checks_fail_is_never_given_to_sign_what_was_placed_removed(s):
    step(s, "enter"), step(s, "enter")
    s.desk.why = "Not placed — the idea ended"
    status, x, _h = call(s, RL.PREPARE_PATH, ENTER)
    status, got, _h = fetch(s, x["id"])
    assert status == 404 and "action" not in got and s.desk.asked == [("AVAX", "q1")]
    assert run(s, "enter", gid=GID) == (200, {"done": True, "say": "Not placed — the idea ended"})
    assert "order/na" not in [p["action"]["type"] + "/" + p["action"].get("grouping", "") for p in s.hl_.sent]
    assert s.hl_.position == 0 and s.hl_.resting == {}


def test_i1_the_page_s_loop_still_places_an_entry_each_step_next_prepared_by_the_relay(s):
    """The speed-ups kept (L4 speed): each relay's answer carries the next step prepared; it is fetched, checked and
    relayed as any other — four sends, the desk asked once."""
    assert run(s, "enter") == (200, {"done": True, "say": None})
    assert [p["action"]["type"] for p in s.hl_.sent] == ["updateLeverage", "order", "order"]
    assert s.hl_.position == D("1.5") and s.desk.asked == [("AVAX", "q1")]
    assert SQ.ENTRY == "entry"
