"""A SIGNED GESTURE AS FAST AS ITS SAFETY ALLOWS (L3 + L4 scene, 2026-11-18, Vincent: « tous les changements d'états sont
trop longs. On a l'impression que ça bug »). Measured on the scene stack at Testnet's latency (≈ 260 ms a read): each step
read Hyperliquid one request after another — up to 15 reads in a row for an entry's relay, the next step's facts read
again a few milliseconds after the relay had read them back. What stays: each step reported done only once read back,
one gesture at a time, every check at the relay read at that relay, every step prepared on what Hyperliquid holds at its
preparation. What goes: the waits between reads — the facts of a step read at once (`Trading._facts`); a read already
made in the same request reused (the pause beside the facts, a step begun), never across a send."""
from __future__ import annotations

import re
import threading
from decimal import Decimal as D

import pytest

from openinterests.orders import relay as RL
from tests.test_orders_limit import LimitDesk, placed
from tests.test_orders_relay import A, call, enable, sign, t  # noqa: F401 — the fixture
from tests.test_orders_sequences import Desk

FACTS = {"clearinghouseState", "frontendOpenOrders", "activeAssetData", "allMids"}


@pytest.fixture
def s(t):  # noqa: F811
    t.desk = LimitDesk()
    enable(t)
    t.hl_.sent.clear()
    reads, info = [], t.hl_.info

    def counted(body):
        reads.append(body["type"])
        return info(body)
    t.hl_.info, t.reads_ = counted, reads
    return t


def _prepare(s, gesture, **body):
    return call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": gesture, "gid": "e" * 32, **body})[:2]


def _relay(s, x):
    return call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[:2]


def test_the_facts_of_a_step_are_read_at_once_never_one_after_another(s):
    """Four reads that wait for each other cost four round trips: the position, the orders, the leverage and the mid
    read together — a read alone would never pass the barrier."""
    barrier, info = threading.Barrier(4, timeout=5), s.hl_.info

    def together(body):
        if body["type"] in FACTS:
            barrier.wait()
        return info(body)
    s.hl_.info = together
    f = s._facts(A, "AVAX")
    assert f["asset"] == 1 and f["position"] == 0 and f["mark"] == D("10.5")


def test_a_failed_read_among_them_is_never_a_fact():
    """Unread is never a check passed: one read refused among the four, the facts raise."""
    from tests.test_orders_relay import Hyperliquid
    hl = Hyperliquid()
    info = hl.info
    hl.info = lambda body: (_ for _ in ()).throw(OSError("down")) if body["type"] == "allMids" else info(body)
    tr = RL.Trading("/nonexistent", net="testnet", signer="x", hl=hl)
    with pytest.raises(OSError):
        tr._facts(A, "AVAX")


def test_a_change_of_three_steps_reads_each_fact_once_at_each_preparation_and_twice_at_each_relay(s):
    """« Modify order », the stop moved away (three signed steps): the press reads the facts once — the pause and the step
    begun from the same reads (before: 12 reads in a row) —; each relay reads them before (its checks) and after its send
    (its read-back); each next step reads them again at its preparation."""
    placed(s)
    s.reads_.clear()
    per = []
    status, x = _prepare(s, "modify", key="stop", price="9.9")
    per.append(("prepare", list(s.reads_)))
    for _ in range(6):
        s.reads_.clear()
        status, r = _relay(s, x)
        per.append(("relay", list(s.reads_)))
        s.reads_.clear()
        status, x = _prepare(s, "modify", key="stop", price="9.9")
        per.append(("prepare", list(s.reads_)))
        if x.get("done"):
            break
    assert x == {"done": True, "say": "Order updated"}
    assert [sorted(r) for k, r in per if k == "prepare"] == [sorted(FACTS)] * 4
    assert len(per) == 7 and all(sorted(r) == sorted(list(FACTS) * 2) for k, r in per if k == "relay")


def test_a_read_made_before_a_send_is_never_its_read_back(s):
    """The reads a request keeps are forgotten at its send: the relay's read-back is read after the action."""
    placed(s)
    x = _prepare(s, "modify", key="stop", price="9.9")[1]
    order = []
    info, exchange = s.hl_.info, s.hl_.exchange
    s.hl_.info = lambda body: (order.append(body["type"]), info(body))[1]
    s.hl_.exchange = lambda p: (order.append("exchange"), exchange(p))[1]
    assert _relay(s, x) == (200, {"next": True})
    after = order[order.index("exchange") + 1:]
    assert sorted(after) == sorted(FACTS)


def test_an_entry_s_checks_at_its_relay_read_beside_the_desk_s_and_after_its_send(s):
    """« Place order », its entry's relay: the facts read while the desk replays its checks, the pause read after them;
    after the send, the read-back — never fewer: the entry is reported placed only once read back."""
    s.desk = Desk()
    seen, still = [], s.desk.entry_still

    def desk_check(coin, quote):
        seen.append(len(s.reads_))
        return still(coin, quote)
    s.desk.entry_still = desk_check
    status, x = _prepare(s, "enter", quote="q1")
    for _ in range(3):
        if x.get("step") == "entry":
            break
        _relay(s, x)
        x = _prepare(s, "enter", quote="q1")[1]
    s.reads_.clear()
    status, r = _relay(s, x)
    assert (status, r) == (200, {"done": True, "say": None}) and s.hl_.position > 0
    assert sorted(s.reads_) == sorted(list(FACTS) * 2 + ["clearinghouseState", "frontendOpenOrders"])


def test_an_entry_is_never_sent_once_another_market_lost_its_stop_during_the_desk_s_checks(s):
    """Codex adversarial review of 757451ef: the facts read beside the desk's checks — the pause is read after them,
    never from those reads: BTC's stop removed while the desk replays its checks, the entry is not sent."""
    s.desk = Desk()
    btc = {"stop": True}
    info, still = s.hl_.info, s.desk.entry_still

    def with_btc(body):
        got = info(body)
        if body["type"] == "clearinghouseState":
            got = dict(got, assetPositions=list(got["assetPositions"]) + [{"type": "oneWay", "position": {
                "coin": "BTC", "szi": "0.01", "entryPx": "100000"}}])
        elif body["type"] == "frontendOpenOrders" and btc["stop"]:
            got = list(got) + [{"coin": "BTC", "oid": 1, "cloid": None, "isTrigger": True, "isPositionTpsl": True,
                                "reduceOnly": True, "orderType": "Stop Market", "sz": "0.0", "triggerPx": "90000"}]
        return got
    s.hl_.info = with_btc

    def desk_check(coin, quote):
        btc["stop"] = False                                  # removed in Hyperliquid's app meanwhile
        return still(coin, quote)
    x = _prepare(s, "enter", quote="q1")[1]
    for _ in range(3):
        if x.get("step") == "entry":
            break
        _relay(s, x)
        x = _prepare(s, "enter", quote="q1")[1]
    s.desk.entry_still = desk_check
    s.hl_.sent.clear()
    _relay(s, x)
    assert all(p["action"].get("grouping") != "na" for p in s.hl_.sent) and s.hl_.position == 0


def test_one_gesture_at_a_time_holds_with_the_reads_sent_together(s):
    placed(s)
    x = _prepare(s, "modify", key="stop", price="9.9")[1]
    assert _relay(s, x) == (200, {"next": True})
    assert call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "cancel", "gid": "1" * 32})[:2] == (
        409, {"say": RL.ONE_AT_A_TIME})


def test_the_positions_without_a_stop_are_named(s):
    """« AVAX position has no stop » (UX-B1 10c): the markets whose position no stop protects, read now."""
    s.desk = Desk()
    assert call(s, RL.NOSTOP_PATH, method="GET")[:2] == (200, {"coins": []})
    s.hl_.position, s.hl_.entry = D("2"), D("10.5")
    assert call(s, RL.NOSTOP_PATH, method="GET")[:2] == (200, {"coins": ["AVAX"]})
    assert call(s, RL.NOSTOP_PATH, method="GET", who="B")[:2] == (200, {"coins": []})   # no trading: nothing read
    assert call(s, RL.NOSTOP_PATH, method="GET", who="nobody")[0] == 401


#: ONE LINE A STEP, ITS PHASES TIMED (the Testnet rehearsal of 2026-11-18: 10.7 s a limit placed, the scene's double
#: 5 s — where the real path spends the rest is read in the service's journal, never guessed)
TIMING = re.compile(r"^orders timing 0x[0-9a-f]{8} (prepare|relay) \S+ step=\S+ \d{3} \S+ \d+ms"
                    r"(?: \| \S+@\d+\+\d+(?:\[[^\]]*\])?)+$")


def _timings(caplog) -> list:
    return [r.getMessage() for r in caplog.records if r.getMessage().startswith("orders timing")]


def test_each_prepare_and_each_relay_says_its_phases_in_one_line(s, caplog):
    """Each read batch (its bodies, sent together or not, each one's time), the exchange, the state's writes, the
    signature's recovery — one INFO line a request, never a key, a signature or an action."""
    import logging
    placed(s)
    caplog.set_level(logging.INFO, logger=RL.__name__)
    caplog.clear()
    x = _prepare(s, "modify", key="stop", price="9.9")[1]
    _relay(s, x)
    prep, relay = _timings(caplog)
    assert TIMING.match(prep) and TIMING.match(relay), (prep, relay)
    assert " prepare modify step=modify 200 id " in prep and "read:facts@" in prep and "state.put@" in prep
    assert "∥4" in prep and all(k in prep for k in FACTS)
    assert " relay modify step=modify 200 next " in relay
    for phase in ("recover@", "read:checks@", "exchange@", "read:readback@", "state.put@"):
        assert phase in relay, (phase, relay)
    assert relay.index("read:checks@") < relay.index("exchange@") < relay.index("read:readback@")
    assert x["id"] not in prep + relay and "0x9" not in relay.replace(A[:10], "")


def test_an_entry_s_relay_times_the_desk_s_checks_beside_its_reads(s, caplog):
    import logging
    s.desk = Desk()
    x = _prepare(s, "enter", quote="q1")[1]
    for _ in range(3):
        if x.get("step") == "entry":
            break
        _relay(s, x)
        x = _prepare(s, "enter", quote="q1")[1]
    caplog.set_level(logging.INFO, logger=RL.__name__)
    caplog.clear()
    _relay(s, x)
    (line,) = _timings(caplog)
    assert TIMING.match(line) and " relay entry step=entry 200 done " in line
    for phase in ("desk.entry_still@", "read:checks@", "read:pause@", "exchange@", "read:readback@"):
        assert phase in line, (phase, line)
