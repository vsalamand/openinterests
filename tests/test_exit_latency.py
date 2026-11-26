"""THE EXITS' TIME, PRESS TO ANSWER, UNDER HYPERLIQUID'S REAL LATENCIES (Testnet journey of 2026-11-24 12:46–12:47,
38d64a11: Move Target 5.19 s, Close 6.09 s, Cancel order 8.36 s against the blocking 5 s; the relay's journal: each
read ≈ 0.26 s, each exchange ≈ 0.95 s, reads independent of one another made one after another). Every read a gesture
makes is still made — the same bodies, as many times (`test_every_read_is_still_made`) —; THE INDEPENDENT ONES SENT
TOGETHER, ONE ROUND A PHASE: the preparation's, the signer's fetch's checks, the relay's checks, its read-back.

The double's latencies are a tenth of Testnet's (READ_S, EXCHANGE_S): the rounds are counted, the times scaled back."""
from __future__ import annotations

import collections
import contextlib
import json
import threading
import time
from concurrent.futures import Future
from decimal import Decimal as D

import pytest

from openinterests.orders import relay as RL
from tests.test_orders_manage import go, held, play, s  # noqa: F401 — the fixture
from tests.test_orders_relay import A, t  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

#: TESTNET'S, MEASURED ON THE VPS (2026-11-24): a read 0.26 s, an exchange 0.95 s — a tenth of each here
SCALE = 10
READ_S, EXCHANGE_S = 0.26 / SCALE, 0.95 / SCALE


class _Slow:
    """Hyperliquid's double, each read READ_S and each exchange EXCHANGE_S late — in its caller's thread, as a network
    answer is; every body read recorded with the round it was sent in.

    A ROUND IS WHAT THE RELAY DOES, NEVER THE DOUBLE'S TIMING (CI, 2026-11-25: `close` counted 5 rounds against 4, once,
    on a busy runner): the reads sent between two waits for an answer. A read sent together (`_READS`, see `sending`)
    takes its round when it is sent, in its sender's thread; a read made in its caller's thread is sent, then waited
    for; any wait for an answer closes the round. Counting reads that overlap in time instead split a round whenever a
    pause between two sends of one phase outlasted the double's 26 ms."""

    def __init__(self, hl):
        self.hl, self.reads, self.lock, self.round, self.waited = hl, [], threading.Lock(), 0, True
        self.info_, self.exchange_ = hl.info, hl.exchange
        hl.info, hl.exchange = self.info, self.exchange

    def _send(self) -> int:
        """The round of a read sent now — a new one after a wait (under `lock`)."""
        if self.waited:
            self.round, self.waited = self.round + 1, False
        return self.round

    def _wait(self) -> None:
        with self.lock:
            self.waited = True

    def info(self, body):
        sent = getattr(_SENT, "round", None)
        with self.lock:
            self.reads.append((self._send() if sent is None else sent, json.dumps(body, sort_keys=True)))
        try:
            time.sleep(READ_S)
            return self.info_(body)
        finally:
            if sent is None:
                self._wait()                                # made in its caller's thread: sent, then waited for

    def exchange(self, payload):
        time.sleep(EXCHANGE_S)
        return self.exchange_(payload)

    def mark(self):
        self.reads.clear()
        self.round, self.waited = 0, True

    @contextlib.contextmanager
    def sending(self):
        """The relay's reads sent together (`relay._READS`), each given its round as it is sent; its answer awaited
        (`Future.result`) closes the round."""
        pool, slow = RL._READS, self

        class Awaited(Future):
            def result(self, timeout=None):
                try:
                    return super().result(timeout)
                finally:
                    slow._wait()

        class Sending:
            def submit(self, fn, *a, **k):
                with slow.lock:
                    at = slow._send()

                def run():
                    _SENT.round = at
                    try:
                        return fn(*a, **k)
                    finally:
                        _SENT.round = None
                out = Awaited()
                pool.submit(run).add_done_callback(
                    lambda f: out.set_exception(f.exception()) if f.exception() else out.set_result(f.result()))
                return out
        RL._READS = Sending()
        try:
            yield self
        finally:
            RL._READS = pool


#: THE ROUND A READ SENT TOGETHER WAS SENT IN, in the thread that makes it
_SENT = threading.local()


def _timed(s, gesture, **body) -> tuple:
    """`(its end, seconds at Testnet's latencies, rounds of reads, the bodies read)` of one gesture played to its end."""
    slow = _Slow(s.hl_)
    t0 = time.perf_counter()
    try:
        with slow.sending():
            end = play(s, gesture, **body)
    finally:
        s.hl_.info, s.hl_.exchange = slow.info_, slow.exchange_
    took = (time.perf_counter() - t0) * SCALE
    return end, took, slow.round, collections.Counter(b for _r, b in slow.reads)


def _limit(s):
    """A limit resting, its stop and its attached Target (« Place order » of a limit)."""
    assert play(s, "enter", quote="q1") == (200, {"done": True, "say": None})
    s.hl_.sent.clear()


#: EACH GESTURE: its setting, its body, its end
GESTURES = {
    "move stop": (held, "move_stop", {"price": "10.2"}, "Stop updated"),
    "move target": (held, "move_target", {"price": "11.5"}, "Target updated"),
    "reduce": (lambda s: held(s, size="4"), "reduce", {"part": "0.25", "shown": "4"}, "Reduced"),
    "close": (held, "close", {}, "Closed"),
    "cancel": (_limit, "cancel", {}, "Cancelled"),
}

#: WHAT EACH GESTURE READS, BODY BY BODY, AS MANY TIMES — measured on 38d64a11 before any read was grouped: grouping
#: them sends none fewer, none more (every check still read; the read budget's weights unchanged)
READS = {
    "move stop": {"clearinghouseState": 4, "frontendOpenOrders": 1, "l2Book": 2, "orderStatus": 3},
    "move target": {"clearinghouseState": 4, "frontendOpenOrders": 4, "l2Book": 4},
    "reduce": {"clearinghouseState": 4, "l2Book": 4},
    "close": {"clearinghouseState": 4, "frontendOpenOrders": 1, "l2Book": 2},
    #: A CANCEL'S SECOND STEP CHECKED AT ITS SIGNER'S FETCH ON ITS FIRST STEP'S READ-BACK, made after that send — one
    #: round fewer (journey of 2026-11-24 18:32, a0abf558: Cancel 5.06 s)
    "cancel": {"clearinghouseState": 6, "frontendOpenOrders": 6, "l2Book": 6},
}
#: ITS ROUNDS OF READS: on 38d64a11 7, 10, 6, 5 and 14 — now one a phase: the preparation, the signer's fetch, the
#: relay's checks, its read-back (a cancel: two steps, its second prepared on the first's read-back)
ROUNDS = {"move stop": 4, "move target": 4, "reduce": 4, "close": 4, "cancel": 6}


def _kinds(bodies) -> dict:
    out = collections.Counter()
    for b, n in bodies.items():
        out[json.loads(b)["type"]] += n
    return dict(out)


@pytest.mark.parametrize("name", list(GESTURES))
def test_every_read_is_still_made_the_independent_ones_in_one_round_a_phase(s, name):
    setup, gesture, body, said = GESTURES[name]
    setup(s)
    end, took, rounds, bodies = _timed(s, gesture, **body)
    assert end == (200, {"done": True, "say": said}), end
    assert _kinds(bodies) == READS[name]
    assert rounds == ROUNDS[name], (rounds, took)



@pytest.mark.parametrize("name", list(GESTURES))
def test_a_pause_between_two_sends_of_one_phase_never_counts_a_round(s, name):
    """CI, 2026-11-25 (`close`: 5 rounds against 4, 2.517 s): a read-back sends its orders (`_soon`) then its facts
    (`_facts`), two batches, nothing awaited between them — one round. The double answers in a tenth of Testnet's time
    (26 ms): a pause of the busy runner longer than that between the two sends, and the first read had ended before the
    second began. A round is counted from what the relay does — reads sent between two waits for an answer —, never
    from the double's timing: each batch sent here a pause of three reads late, the rounds unchanged."""
    setup, gesture, body, said = GESTURES[name]
    setup(s)
    charge = s.budget.charge

    def late(bodies, **k):
        time.sleep(3 * READ_S)
        return charge(bodies, **k)
    s.budget.charge = late
    end, took, rounds, bodies = _timed(s, gesture, **body)
    s.budget.charge = charge
    assert end == (200, {"done": True, "say": said}), end
    assert _kinds(bodies) == READS[name]
    assert rounds == ROUNDS[name], (rounds, took)

# -- the view after a gesture: its page's reads in one round ------------------------------------------------------------

def test_the_first_ask_of_a_view_names_every_read_its_last_view_took_but_the_read_back_s():
    """THE VIEW AFTER A GESTURE, ITS BROWSER'S READS IN ONE ROUND (Testnet journey of 2026-11-24: 2 to 4 rounds of the
    page's own reads, 0.45–0.69 s each, before « Closed » or « Cancelled » — each answer naming only the first read it
    lacked). A view asked with no read given names at once every read of the account its last view made; its page makes
    them together, then the view is drawn from them: one round, every figure read now, never one kept from before the
    gesture."""
    from tests.test_orders_relay import A, Hyperliquid, Clock
    import tempfile
    from pathlib import Path
    tr = RL.Trading(Path(tempfile.mkdtemp()), net="testnet", signer="http://s", hl=Hyperliquid(), clock=Clock())
    position = {"type": "clearinghouseState", "user": A}
    orders = {"type": "frontendOpenOrders", "user": A}
    funding = {"type": "userFunding", "user": A, "startTime": 0}
    fills = {"type": "userFillsByTime", "user": A, "startTime": 0}
    given = [[position, {"assetPositions": []}], [orders, []], [funding, []], [fills, []]]
    #: ITS LAST VIEW, DRAWN FROM WHAT ITS PAGE GAVE
    with tr.reading(A), tr.shown(A, given, once=("userFillsByTime",)) as got:
        for b, _a in given:
            tr._info(b)
    assert tr.said(got, {"x": 1})["x"] == 1
    #: A GESTURE'S SEND, ITS READ-BACK KEPT (position and orders)
    tr._exchange({"action": {"type": "noop"}, "nonce": 1, "signature": {}, "vaultAddress": None}, A)
    tr._kept[A] = (tr._ms(), {json.dumps(position, sort_keys=True): _done({"assetPositions": []}),
                              json.dumps(orders, sort_keys=True): _done([])})
    #: THE FIRST ASK AFTER IT, NOTHING GIVEN: every read named at once, the read-back's aside
    with tr.reading(A), tr.shown(A, None, once=("userFillsByTime",)) as got:
        try:
            tr._info(position)
            tr._info(funding)
        except RL.Wanted:
            pass
    asked = tr.said(got, {})["reads"]
    assert sorted(b["type"] for b in asked) == ["clearinghouseState", "frontendOpenOrders", "userFillsByTime",
                                                "userFunding"]
    #: GIVEN IN THAT ONE ROUND, THE VIEW IS DRAWN
    with tr.reading(A), tr.shown(A, [[b, a] for b, a in given], once=("userFillsByTime",)) as got:
        tr._info(position), tr._info(funding), tr._info(fills)
    assert "reads" not in tr.said(got, {"x": 1})


def _done(value):
    from concurrent.futures import Future
    f = Future()
    f.set_result((value, 0.0))
    return f


def test_a_cancel_keeps_its_two_steps_its_second_removes_the_stop_no_child_of_the_limit(s):
    """« CANCEL » IN ONE STEP ONLY IF ITS SECOND STEP REMOVED NOTHING BUT THE LIMIT'S ATTACHED CHILDREN (H1: Hyperliquid
    cancels those with their parent) — it does not: a limit's stop is the position's own order, placed apart before the
    limit (`sequences.entry`'s protect step), never a child of it; only its Target is attached. Cancelling the limit
    leaves that stop resting: its removal is a second cancel, AFTER the limit is confirmed gone (the framing's rule 3:
    never a stop removed while an entry of the sequence still rests). Two steps kept."""
    _limit(s)
    limit = next(o for o, v in s.hl_.resting.items() if "orig" in v)
    stop = next(o for o, v in s.hl_.resting.items() if v.get("tpsl") == "sl")
    assert s.hl_.resting[stop].get("parent") is None                       # the position's own stop, no child
    assert play(s, "cancel") == (200, {"done": True, "say": "Cancelled"})
    cancels = [[c["o"] for c in p["action"]["cancels"]] for p in s.hl_.sent if p["action"]["type"] == "cancel"]
    assert cancels == [[limit], [stop]] and not s.hl_.resting


@pytest.mark.parametrize("fill", ("1", "0"), ids=("in part", "not at all"))
def test_a_close_not_flat_after_its_ioc_reads_no_orders_it_does_not_decide_on(s, fill):
    """Codex adversarial review of b976be22: a close's read-back read the orders listed even when its `Ioc` filled in
    part or not at all — `after` then retries on the position alone, never on the orders. The orders read with the facts
    only when the answer says the close filled whole (flat: `leftover` decides on them); otherwise as before, never."""
    held(s)
    s.hl_.fill = D(fill)
    slow = _Slow(s.hl_)
    first = go(s, "close", gid="e" * 32)
    assert not first[1].get("done") and s.hl_.position, (first, s.hl_.position)
    s.hl_.fill = None
    end = play(s, "close", gid="e" * 32)
    s.hl_.info, s.hl_.exchange = slow.info_, slow.exchange_
    assert end == (200, {"done": True, "say": "Closed"}), end
    #: EVERY READ OF BOTH CLOSES: the orders read once, at the flat read-back
    assert _kinds(collections.Counter(b for _r, b in slow.reads)).get("frontendOpenOrders") == 1


def test_the_reads_named_at_a_first_ask_leave_room_for_the_rounds_after_it():
    """Codex adversarial review of b976be22: the bodies named at once, MAX_SHOWN of them, then one more needed — the
    page's next ask, all of them given, refused (`NotShown`). At most ASKED_NAMED are named from memory: the rounds after
    it fit in MAX_SHOWN."""
    from tests.test_orders_relay import A, Hyperliquid, Clock
    import tempfile
    from pathlib import Path
    tr = RL.Trading(Path(tempfile.mkdtemp()), net="testnet", signer="http://s", hl=Hyperliquid(), clock=Clock())
    many = [{"type": "userFunding", "user": A, "startTime": i} for i in range(RL.MAX_SHOWN)]
    with tr.reading(A), tr.shown(A, [[b, []] for b in many]) as got:
        for b in many:
            tr._info(b)
    with tr.reading(A), tr.shown(A, None) as got:
        with pytest.raises(RL.Wanted):
            tr._info({"type": "clearinghouseState", "user": A})
    named = tr.said(got, {})["reads"]
    assert len(named) <= RL.ASKED_NAMED + 1 and RL.ASKED_NAMED + 8 <= RL.MAX_SHOWN


# -- the view after a gesture: no server work of its own ------------------------------------------------------------------

def test_the_view_after_a_gesture_reads_no_market_and_draws_no_ideas(tmp_path, monkeypatch, sdk_types):  # noqa: F811
    """Fable's decision of 2026-11-24 (journey of 38d64a11: before « Closed », the view's own priming of the market read
    655 ms, its ideas 728 ms of the busy CPU): the view a page asks at a gesture's end (`after`) primes nothing and reads
    no market at Hyperliquid — the display's last read served at any age, dated —, and draws no ideas (its page keeps
    them; the next ordinary view draws them). The account's own figures stay its page's reads, made after the gesture
    (`Trading.shown`). An ordinary view still primes."""
    from openinterests.app import web_decide as W
    from openinterests.execution.l4 import service as SV
    from tests.test_account_routes import _call
    from tests.test_asset_page_common import served as fixture
    s = next(fixture.__wrapped__(tmp_path, monkeypatch, sdk_types))
    primed, read = [], []
    monkeypatch.setattr(type(s.desk), "prime_display", lambda self, coin: primed.append(coin))
    real = s.desk.service._reader
    s.desk.service._reader = lambda body: read.append(body) or real(body)
    #: THE DISPLAY'S READS AGED PAST DISPLAY_STALE_MS: an ordinary view would read them again
    s.desk.service._testnet_seen = {k: (at - SV.DISPLAY_STALE_MS - 1_000, v)
                                    for k, (at, v) in s.desk.service._testnet_seen.items()}
    status, text = _call(s.port, "GET", f"{W.ASSET_VIEW_PATH}?coin=AVAX&after=1", cookie=s.cookies["A"])
    v = json.loads(text)
    assert status == 200 and "panel" in v and "ideas" not in v
    assert primed == [] and not [b for b in read if "user" not in b], read
    #: AN ACCOUNT'S OWN STATE NEVER FROM THAT KEPT READ: read now (the trader's view, made by the server)
    assert [b for b in read if b.get("type") == "clearinghouseState"], read
    status, _text = _call(s.port, "GET", f"{W.ASSET_VIEW_PATH}?coin=AVAX&ideas=1", cookie=s.cookies["A"])
    assert status == 200 and primed == ["AVAX"]


def _weight(bodies, actions: int) -> int:
    from openinterests.orders import budget as B
    return sum(B.weight(json.loads(b)) * n for b, n in bodies.items()) + actions


@pytest.mark.parametrize("name,most", (("move stop", 10), ("close", 12)))
def test_the_reserve_still_holds_ten_stops_moved_or_twelve_closes_a_minute(s, name, most):
    """`orders.budget`'s written floor (« RESERVE = 400 leaves the exits at least ten stops moved or twelve closes in any
    minute »), on the path that passes, after the reads were grouped: a stop moved 39, a close 33 — as measured on
    2026-11-20. A check refused on its first read spends at most 22 more (its round's book and orders), only then."""
    from openinterests.orders import budget as B
    setup, gesture, body, said = GESTURES[name]
    setup(s)
    end, _took, _rounds, bodies = _timed(s, gesture, **body)
    assert end == (200, {"done": True, "say": said})
    cost = _weight(bodies, actions=1)
    assert cost == {"move stop": 39, "close": 33}[name]
    assert most * cost <= B.RESERVE == 400



# -- a cancel's second step checked at its fetch on its first step's read-back --------------------------------------------

def _first_step(s):
    """« Cancel » of the limit resting: its first step (the rest's cancel) relayed; the second prepared in that answer."""
    from tests.test_orders_relay import call, fetch, sign
    _limit(s)
    x = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "cancel", "gid": "f" * 32})[1]
    assert fetch(s, x["id"])[0] == 200
    r = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1]
    assert r.get("id") and r["step"] == "unprotect", r
    return r


def test_a_cancel_s_second_step_is_checked_at_its_fetch_on_the_first_step_s_read_back(s):
    """Fable's lever (D), journey of 2026-11-24 18:32 (Cancel 5.06 s): the second step prepared by the relay that
    answered the first, on its read-back — made after that send —, is checked at its signer's fetch on that very read:
    no read of its own. Its relay checks it again, reading Hyperliquid, before sending — unchanged."""
    from tests.test_orders_relay import call, fetch, sign
    r = _first_step(s)
    slow = _Slow(s.hl_)
    assert fetch(s, r["id"])[0] == 200
    assert slow.reads == [], slow.reads                                  # the fetch: the read-back's, no read
    out = call(s, RL.RELAY_PATH, {"id": r["id"], "signature": sign(s, r["id"])})[1]
    s.hl_.info, s.hl_.exchange = slow.info_, slow.exchange_
    assert out == {"done": True, "say": "Cancelled"} and slow.reads              # the relay: its own reads
    assert not s.hl_.resting


@pytest.mark.parametrize("how", ("another send since", "older than KEPT_MS"))
def test_the_read_back_never_serves_past_a_later_send_nor_its_age(s, how):
    from tests.test_orders_relay import fetch
    r = _first_step(s)
    if how == "another send since":
        s._exchange({"action": {"type": "noop"}, "nonce": 7, "signature": {}, "vaultAddress": None}, A)
    else:
        s.clock_.t += RL.KEPT_MS / 1000 + 0.1
    slow = _Slow(s.hl_)
    fetch(s, r["id"])
    s.hl_.info, s.hl_.exchange = slow.info_, slow.exchange_
    assert slow.reads, how                                               # read afresh


def test_a_first_step_whose_read_back_does_not_prove_the_limit_gone_never_yields_the_second(s):
    """The rest's cancel answered but the limit read still resting: no removal of its stop prepared — rule 3."""
    from tests.test_orders_relay import call, fetch, sign
    _limit(s)
    limit = next(o for o, v in s.hl_.resting.items() if "orig" in v)
    s.hl_.keep_cancel = {limit}
    x = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "cancel", "gid": "f" * 32})[1]
    fetch(s, x["id"])
    r = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1]
    assert r.get("step") != "unprotect", r
    assert any(v.get("tpsl") == "sl" for v in s.hl_.resting.values())


def test_the_read_back_s_age_is_its_reads_start_never_its_preparation_s_end(s):
    """Codex adversarial review of 4f4cf734: the read-back stamped when the next step was prepared — its reads possibly
    older than KEPT_MS by then (a book answered late). Stamped when its reads are sent: older than KEPT_MS at the fetch,
    read afresh."""
    from tests.test_orders_relay import call, fetch, sign
    _limit(s)
    x = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "cancel", "gid": "f" * 32})[1]
    assert fetch(s, x["id"])[0] == 200
    plain, sent = s.hl_.info, len(s.hl_.sent)

    def late(body):
        if body["type"] == "l2Book" and len(s.hl_.sent) > sent:          # the read-back's book, after the send
            s.clock_.t += RL.KEPT_MS / 1000 + 0.2
        return plain(body)
    s.hl_.info = late
    r = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1]
    s.hl_.info = plain
    assert r.get("step") == "unprotect", r
    slow = _Slow(s.hl_)
    fetch(s, r["id"])
    s.hl_.info, s.hl_.exchange = slow.info_, slow.exchange_
    assert slow.reads                                                    # its reads too old: read afresh
