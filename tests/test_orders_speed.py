"""A SIGNED GESTURE AS FAST AS ITS SAFETY ALLOWS (L3 + L4 scene, 2026-11-18, Vincent: « tous les changements d'états sont
trop longs. On a l'impression que ça bug »). Measured on the scene stack at Testnet's latency (≈ 260 ms a read): each step
read Hyperliquid one request after another — up to 15 reads in a row for an entry's relay, the next step's facts read
again a few milliseconds after the relay had read them back. What stays: each step reported done only once read back,
one gesture at a time, every check at the relay read at that relay, every step prepared on what Hyperliquid holds at its
preparation. What goes: the waits between reads — the facts of a step read at once (`Trading._facts`); a read already
made in the same request reused (the pause beside the facts, a step begun), never across a send."""
from __future__ import annotations

import json

import re
import threading
from decimal import Decimal as D

import pytest

from openinterests.orders import relay as RL
from tests.test_orders_limit import LimitDesk, placed
from tests.test_orders_relay import A, call, enable, fetch, sign, t  # noqa: F401 — the fixture
from tests.test_orders_sequences import Desk

FACTS = {"clearinghouseState", "frontendOpenOrders", "activeAssetData", "l2Book"}
#: WHAT A STEP READS AT ONCE (the read budget, `test_orders_read_budget`): its position and book; its orders and its
#: leverage when a decision asks them — an entry's checks all four together
FIRST = ["clearinghouseState", "l2Book"]
#: THE PAUSE'S OWN BEYOND THE FACTS (the architecture review of 2026-11-20, G-f): the account's state on every dex — here
#: Hyperliquid's own alone, read with the facts —, its orders only where a position is held
PAUSE = []


@pytest.fixture
def s(t):  # noqa: F811
    t.desk = LimitDesk()
    enable(t)
    t.perp_dexes()                                              # the dexes listed, kept an hour
    t.hl_.sent.clear()
    reads, info = [], t.hl_.info

    def counted(body):
        reads.append(body["type"])
        return info(body)
    t.hl_.info, t.reads_, t.info_ = counted, reads, info
    return t


def _prepare(s, gesture, **body):
    return call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": gesture, "gid": "e" * 32, **body})[:2]


def _relay(s, x):
    """The signer's fetch, then the relay — the fetch refused (security review 2026-11-18, I1: its checks refused it, or
    another step is due), its refusal: nothing signed, nothing relayed."""
    status, got, _h = fetch(s, x["id"])
    if status != 200:
        return status, got
    return call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[:2]


@pytest.mark.parametrize("full", (True, False))
def test_the_facts_of_a_step_are_read_at_once_never_one_after_another(s, full):
    """Four reads that wait for each other cost four round trips: the position, the orders, the leverage and the mid
    read together — a read alone would never pass the barrier; a step that needs neither its orders nor its leverage
    first (the read budget), its position and its mid together."""
    barrier, info = threading.Barrier(4 if full else 2, timeout=5), s.hl_.info

    def together(body):
        if body["type"] in (FACTS if full else FIRST):
            barrier.wait()
        return info(body)
    s.hl_.info = together
    f = s._facts(A, "AVAX", full=full)
    assert f["asset"] == 1 and f["position"] == 0 and f["mark"] == D("10.5")


def test_a_failed_read_among_them_is_never_a_fact():
    """Unread is never a check passed: one read refused among the four, the facts raise."""
    from tests.test_orders_relay import Hyperliquid
    hl = Hyperliquid()
    info = hl.info
    hl.info = lambda body: (_ for _ in ()).throw(OSError("down")) if body["type"] == "l2Book" else info(body)
    tr = RL.Trading("/nonexistent", net="testnet", signer="x", hl=hl)
    with pytest.raises(OSError):
        tr._facts(A, "AVAX")


def test_a_change_is_one_preparation_then_its_relays_each_answering_the_next_step(s):
    """« Modify order », the stop moved away — « Cancel » then the limit placed again (the decision of 2026-11-23): the
    press reads the facts and the pause once; each step reads them when its signer fetches it and again at its relay,
    and after its send (its read-back), and its relay answers the next step prepared on that read-back — no preparation
    asked between two relays, none after the last: its relay says the end."""
    placed(s)
    s.reads_.clear()
    status, x = _prepare(s, "modify", key="stop", price="9.9")
    #: ITS FACTS, THE PAUSE AND THE FREE MARGIN ITS NEW SIZE NEEDS (the account's mode and spot balance beside its state,
    #: read once: `Trading.free`), judged before anything is cancelled
    assert status == 200 and x["id"] and sorted(s.reads_) == sorted([*FACTS, *PAUSE, "userAbstraction",
                                                                       "spotClearinghouseState"])
    relays = []
    while not x.get("done"):
        s.reads_.clear()
        status, x = _relay(s, x)
        assert status == 200
        relays.append([b for b in s.reads_ if b == "clearinghouseState"])
    assert x == {"done": True, "say": "Order updated"} and len(relays) == 4             # rest, stop, stop, limit
    assert all(relays)


def test_a_read_made_before_a_send_is_never_its_read_back(s):
    """The reads a request keeps are forgotten at its send: the relay's read-back is read after the action."""
    placed(s)
    x = _prepare(s, "modify", key="stop", price="9.9")[1]
    order = []
    info, exchange = s.hl_.info, s.hl_.exchange
    s.hl_.info = lambda body: (order.append(body["type"]), info(body))[1]
    s.hl_.exchange = lambda p: (order.append("exchange"), exchange(p))[1]
    status, r = _relay(s, x)
    assert status == 200 and r["next"] and r["id"] != x["id"]
    after = order[order.index("exchange") + 1:]
    assert sorted(after) == sorted(FACTS - {"activeAssetData"})


def test_an_entry_s_checks_at_its_relay_read_beside_the_desk_s_and_after_its_send(s):
    """« Place order », its entry's relay: the facts and the pause read together after the desk's checks, the position and
    orders once for both; after the send, the read-back — never fewer: the entry is reported placed only once read back."""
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
    #: at the fetch (the facts and the pause after the desk's checks), again at the relay, then the read-back — its
    #: position decides (the read budget)
    #: AND ITS FILL'S CONTINUITY ONCE FILLED (Vincent, 2026-11-21, objection to #1466): the account's fills, one read
    assert sorted(s.reads_) == sorted(list(FACTS) * 2 + FIRST + PAUSE * 2 + ["userFillsByTime"])


@pytest.mark.usefixtures("r7")                 # R7's pause, pinned (tests/conftest.py)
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
    assert _relay(s, x)[1]["next"]
    #: ANOTHER PRESS'S CHANGE (« Cancel » now takes over a change whose step is not given to sign — Fable's design of
    #: 2026-11-23, A4, `test_orders_manage.test_cancel_takes_over_a_change_with_nothing_in_flight`)
    assert call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "modify", "key": "entry", "price": "10.1",
                                     "gid": "1" * 32})[:2] == (409, {"say": RL.ONE_AT_A_TIME})


def test_the_positions_without_a_stop_are_named(s):
    """« AVAX position has no stop » (UX-B1 10c): the markets whose position no stop protects, read now — by the page
    (lot L5): the route names the reads, the page makes them at Hyperliquid and asks again with them; none made here."""
    s.desk = Desk()

    def banner():
        status, got, _h = call(s, RL.NOSTOP_PATH, method="GET")
        reads = []
        while "reads" in got:                               # its state on every dex, then its orders where it holds one
            assert status == 200 and got["info"] == "https://api.hyperliquid-testnet.xyz/info" and s.reads_ == []
            reads += [[b, s.info_(b)] for b in got["reads"]]
            status, got, _h = call(s, RL.NOSTOP_PATH, {"reads": reads})
        key = lambda b: json.dumps(b, sort_keys=True)                                    # noqa: E731
        assert s.reads_ == [] and sorted(map(key, got["used"])) == sorted(key(b) for b, _ in reads)
        #: AND THE ACCOUNT FOR ITS TOP BAR (framing 74, lot 1), from the same reads and its mode and spot state
        assert "Available" in got["account"]["bar"]
        return status, {"coins": got["coins"]}
    s.reads_.clear()
    assert banner() == (200, {"coins": []})
    #: AGAIN WITHIN GIVEN_MS: FROM WHAT ITS PAGE GAVE (the browser's reads of 2026-11-20), nothing read by it again
    again = call(s, RL.NOSTOP_PATH, method="GET")[:2]
    assert again[0] == 200 and (again[1]["coins"], again[1]["used"]) == ([], []) and s.reads_ == []
    s.hl_.position, s.hl_.entry = D("2"), D("10.5")
    s.clock_.t += RL.GIVEN_MS / 1000 + 1
    assert banner() == (200, {"coins": ["AVAX"]})
    #: no trading: nothing read, and no top bar (framing 74, lot 1)
    assert call(s, RL.NOSTOP_PATH, method="GET", who="B")[:2] == (200, {"coins": [], "account": None})
    assert call(s, RL.NOSTOP_PATH, method="GET", who="nobody")[0] == 401
    from tests.test_orders_relay import B
    assert call(s, RL.NOSTOP_PATH, {"reads": [[{"type": "clearinghouseState", "user": B}, {}]]})[0] == 400


#: ONE LINE A STEP, ITS PHASES TIMED (the Testnet rehearsal of 2026-11-18: 10.7 s a limit placed, the scene's double
#: 5 s — where the real path spends the rest is read in the service's journal, never guessed)
TIMING = re.compile(r"^orders timing 0x[0-9a-f]{8} (prepare|prepared|relay) \S+ step=\S+ \d{3} \S+ \d+ms"
                    r"(?: \| \S+@\d+\+\d+(?:\[[^\]]*\])?)+$")


def _timings(caplog) -> list:
    return [r.getMessage() for r in caplog.records if r.getMessage().startswith("orders timing")]


def test_each_prepare_and_each_relay_says_its_phases_in_one_line(s, caplog):
    """Each read batch (its bodies, sent together or not, each one's time), the exchange, the state's writes, the
    signature's recovery — one INFO line a request, never a key, a signature or an action. The step's checks read when
    its signer fetches it (security review 2026-11-18, I1), the send and the read-back at its relay."""
    import logging
    placed(s)
    caplog.set_level(logging.INFO, logger=RL.__name__)
    caplog.clear()
    x = _prepare(s, "modify", key="stop", price="9.9")[1]
    _relay(s, x)
    prep, served, relay = _timings(caplog)
    assert TIMING.match(prep) and TIMING.match(served) and TIMING.match(relay), (prep, served, relay)
    assert " prepare modify step=rest 200 id " in prep and "read:facts@" in prep and "state.put@" in prep
    assert "∥2" in prep and all(k in prep for k in FACTS)
    assert " prepared modify step=rest 200 given " in served and "read:checks@" in served and "state.put@" in served
    assert " relay modify step=rest 200 next " in relay
    for phase in ("recover@", "read:checks@", "exchange@", "read:readback@", "state.put@"):
        assert phase in relay, (phase, relay)
    assert relay.index("read:checks@") < relay.index("exchange@") < relay.index("read:readback@")
    assert x["id"] not in prep + served + relay and "0x9" not in relay.replace(A[:10], "")


def test_a_press_s_wait_for_its_room_is_named_in_its_line_never_lent_to_the_next_phase(s, caplog):
    """VINCENT'S TESTNET JOURNEY OF 2026-11-24 (38d64a11): « prepare entry step=protect id 8178ms | … |
    state.dexes@7647+0 » — the 7.6 s the press waited for its room in the queue (`budget.reservation`, the head's wait
    within the request) read as if `state.dexes` had waited. Named: `budget.reservation@…+<its wait>`, then the
    state's read at once."""
    import logging
    s.desk = Desk()
    slept = []

    def sleep(dt):                                          # the scene's clock moved, 50 ms of the request's own
        import time
        slept.append(dt)
        s.clock_.t += dt
        time.sleep(0.05)
    s.budget.sleep = sleep
    s.budget.minute, s.budget.reserve = RL.B.MINUTE, RL.B.RESERVE  # Hyperliquid's real minute (the scene's unbounded)
    s.budget.count(RL.B.MINUTE - RL.B.RESERVE - 250)        # room for its press within a few seconds only
    s.clock_.t += 55
    caplog.set_level(logging.INFO, logger=RL.__name__)
    caplog.clear()
    status, x = _prepare(s, "enter", quote="q1")
    (line,) = [m for m in _timings(caplog) if " prepare " in m]
    assert status == 200 and slept and TIMING.match(line), (x, line)
    took = re.search(r" \| budget\.reservation@\d+\+(\d+)", line)
    assert took and int(took.group(1)) >= 45 * len(slept), line          # its wait inside its own phase
    assert line.index("budget.reservation@") < line.index(" | read"), line   # before anything is read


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
    served, line = _timings(caplog)
    assert TIMING.match(served) and " prepared entry step=entry 200 given " in served
    for phase in ("desk.entry_still@", "read:checks@", "read:pause@"):          # before it is given to sign (I1)
        assert phase in served, (phase, served)
    assert TIMING.match(line) and " relay entry step=entry 200 done " in line
    for phase in ("exchange@", "read:readback@"):
        assert phase in line, (phase, line)


# -- the cuts of the Testnet rehearsal (2026-11-18: allMids 650–870 ms, a send ≈ 1 s, a limit placed in 10.7 s) ---------


def test_the_mid_is_read_from_the_market_s_own_book_never_every_market_s_mids(s):
    """`allMids` (every market's mid) cost 650–870 ms where each other read costs ≈ 255: the mid of the market alone,
    its book's — `allMids`' own definition (`Service.display_mids`) —, the best bid and the best ask halved."""
    s.hl_.book = ([D("10.40")], [D("10.70")])
    s._facts(A, "AVAX")                                          # the markets read once, then kept
    s.reads_.clear()
    f = s._facts(A, "AVAX")
    assert sorted(s.reads_) == FIRST and "allMids" not in s.reads_ and f["mark"] == D("10.55")


@pytest.mark.parametrize("side", (0, 1))
def test_a_book_with_one_side_empty_has_no_mid_and_a_close_is_never_priced_without_one(s, side):
    from tests.test_orders_sequences import run
    s.hl_.position, s.hl_.entry = D("2"), D("10.5")
    s.hl_.book = tuple([] if i == side else [D("10.5")] for i in (0, 1))
    assert s._facts(A, "AVAX")["mark"] is None
    assert run(s, "close")[0] == 400 and s.hl_.sent == []


def test_the_markets_are_read_once_a_process_again_for_a_market_they_do_not_name_and_after_an_hour(s):
    """`meta` (466 ms on Testnet) read once, then kept; a market it does not name — listed since — read again at once;
    kept an hour at most (a market's size decimals or its maximum leverage changed)."""
    s.reads_.clear()
    s._facts(A, "AVAX")
    s._facts(A, "AVAX")
    assert s.reads_.count("meta") == 1
    info = s.hl_.info

    def listed(body):
        got = info(body)
        return dict(got, universe=got["universe"] + [{"name": "SOL", "szDecimals": 2}]) if body["type"] == "meta" else got
    s.hl_.info = listed
    assert s._facts(A, "SOL")["asset"] == 2 and s.reads_.count("meta") == 2
    s._facts(A, "AVAX")
    assert s.reads_.count("meta") == 2
    s.clock_.t += 3601
    s._facts(A, "AVAX")
    assert s.reads_.count("meta") == 3


def test_the_markets_read_again_are_read_beside_the_facts(s):
    barrier, info = threading.Barrier(3, timeout=5), s.hl_.info

    def together(body):
        if body["type"] in {*FIRST, "meta"}:
            barrier.wait()
        return info(body)
    s.hl_.info = together
    assert s._facts(A, "AVAX")["asset"] == 1


def test_the_leverage_already_held_isolated_is_never_sent_again(s):
    """« Place order » on a market whose leverage is the one wanted, isolated: nothing to change — its stop, then its
    limit; read at the press and again at the entry's relay, as before."""
    from tests.test_orders_sequences import kinds, run
    s.hl_.leverage = {"type": "isolated", "value": 3}
    assert run(s, "enter") == (200, {"done": True, "say": None})
    assert kinds(s) == ["order/positionTpsl", "order/normalTpsl"]


def test_a_step_prepared_on_a_read_back_is_read_again_at_its_relay_and_never_sent_once_stale(s):
    """THE NEXT STEP PREPARED ON THE RELAY'S READ-BACK, CHECKED WHEN ITS SIGNER FETCHES IT (security review 2026-11-18,
    I1: at its relay, the signature was already the page's) on what Hyperliquid holds then: a close of 2 AVAX, 1 filled,
    its next step prepared for the 1 left; sold elsewhere before it is signed — never given, nothing sent, the gesture
    ended « Position changed - confirm again » (O2): never a close of a position its press did not confirm."""
    from tests.test_orders_sequences import kinds
    s.desk = Desk()
    s.hl_.position, s.hl_.entry = D("2"), D("10.5")
    s.hl_.fill = D("1")                                           # each close fills 1 AVAX
    x = _prepare(s, "close")[1]
    status, r = _relay(s, x)
    assert status == 200 and r["next"] and r["id"] and s.hl_.position == D("1")
    s.hl_.position = D("0.4")                                     # sold elsewhere meanwhile
    s.hl_.sent.clear()
    assert _relay(s, r)[0] == 404 and s.hl_.sent == []          # never given to sign: the page asks again
    assert _prepare(s, "close") == (200, {"done": True, "say": "Position changed - confirm again"})
    assert kinds(s) == [] and s.hl_.position == D("0.4")


def test_a_relay_whose_read_back_ends_the_gesture_says_it_and_prepares_nothing(s):
    placed(s)
    x = _prepare(s, "cancel")[1]
    r = _relay(s, x)[1]
    assert r["next"] and r["id"]
    assert _relay(s, r) == (200, {"done": True, "say": "Cancelled"})
    assert RL.state.State(s.root, A, "testnet").sequence() is None and s._preps.get(r["id"]) is None


def test_the_free_margin_s_reads_are_sent_together(s):
    """`userAbstraction` then the balance it names, one after the other (≈ 510 ms in each entry's relay): the three read
    at once, the mode deciding which counts."""
    barrier, info = threading.Barrier(3, timeout=5), s.hl_.info

    def together(body):
        if body["type"] in ("userAbstraction", "spotClearinghouseState", "clearinghouseState"):
            barrier.wait()
        return info(body)
    s.hl_.info, s.hl_.mode, s.hl_.spot = together, "unifiedAccount", "42.5"
    assert s.free(A) == D("42.5")
    s.clock_.t += RL.MODE_MS / 1000 + 1                    # its mode kept a minute (`MODE_MS`), then read again
    s.hl_.mode = "default"
    assert s.free(A) == D("100.0")


def test_a_read_made_in_a_request_is_shared_while_it_is_still_in_flight(s):
    """The relay's checks sent before the desk replays its own: the desk's balance read joins the one in flight."""
    with s.reading():
        later = s._read([{"type": "clearinghouseState", "user": A}, {"type": "frontendOpenOrders", "user": A}])
        s.free(A)
        later()
    assert s.reads_.count("clearinghouseState") == 1


def test_the_view_after_a_gesture_is_drawn_from_its_last_read_back_a_moment_only(s):
    """THE GESTURE'S END READ ONCE (the Testnet rehearsal: 0.8–1.5 s a view after each gesture): its last relay read the
    position and the orders after its send — the view asked right after draws them, every round of it, a few seconds at
    most, never across another send; any other view reads Hyperliquid (a reload: what changed elsewhere since)."""
    from tests.test_orders_sequences import run
    body = [{"type": "clearinghouseState", "user": A}, {"type": "frontendOpenOrders", "user": A}]

    def view(who=A):
        s.reads_.clear()
        with s.reading(who):
            s._read([dict(b, user=who) for b in body])()
        return sorted(s.reads_)
    placed(s)
    assert run(s, "cancel", gid="e" * 32)[1]["say"] == "Cancelled"
    assert view() == []
    #: EVERY ROUND OF ITS VIEW WITHIN KEPT_MS, NEVER ITS FIRST ONLY (Testnet session of 2026-11-23, B5:
    #: `test_orders_relay.test_a_read_back_serves_every_round_of_its_view`)
    assert view() == []
    placed(s)
    assert run(s, "cancel", gid="f" * 32)[1]["say"] == "Cancelled"
    assert view("0x" + "c" * 40) == sorted(["clearinghouseState", "frontendOpenOrders"])  # never another account's
    s.clock_.t += RL.KEPT_MS / 1000 + 0.1
    assert view() == sorted(["clearinghouseState", "frontendOpenOrders"])                # a moment only
    placed(s)
    x = _prepare(s, "cancel", gid="1" * 32)[1]
    assert _relay(s, x)[1]["next"]                               # its read-back kept…
    s.hl_.exchange = lambda payload: {"status": "ok"}
    s._exchange({"action": {"type": "noop"}}, A)                 # …then another send of the account
    assert view() == sorted(["clearinghouseState", "frontendOpenOrders"])


def test_a_leverage_set_alone_reads_ok_in_its_line_and_a_refusal_says_why(s, caplog):
    """MAINNET'S FIRST TRADE, 2026-11-25 14:28:40: « relay leverage step=- 200 refused 1720ms » over an answer of 12
    bytes, `{"ok": true}` — the leverage set, read as a refusal because its answer names no next step. Its line says
    « ok »; a step refused says it, and why, on a line of its own (never a key, a signature or an action)."""
    import logging
    caplog.set_level(logging.INFO, logger=RL.__name__)
    caplog.clear()
    x = call(s, RL.PREPARE_PATH, {"coin": "AVAX"})[1]
    status, got = _relay(s, x)
    assert (status, got) == (200, {"ok": True})
    relay = [m for m in _timings(caplog) if " relay " in m][-1]
    assert TIMING.match(relay) and " 200 ok " in relay and "refused" not in relay, relay
    caplog.clear()
    y = call(s, RL.PREPARE_PATH, {"coin": "AVAX"})[1]
    fetch(s, y["id"])
    bad = dict(sign(s, y["id"]), r="0x" + "1" * 64)                 # another signer's: refused, said
    status, got = call(s, RL.RELAY_PATH, {"id": y["id"], "signature": bad})[:2]
    assert status != 200 and got.get("say")
    lines = [r.getMessage() for r in caplog.records]
    said = [m for m in lines if m.startswith("orders ") and " relay refused: " in m]
    assert said and got["say"] in said[-1], lines
