"""THE EXITS' TIME, PRESS TO ANSWER, UNDER HYPERLIQUID'S REAL LATENCIES (Testnet journey of 2026-11-24 12:46–12:47,
38d64a11: Move Target 5.19 s, Close 6.09 s, Cancel order 8.36 s against the blocking 5 s; the relay's journal: each
read ≈ 0.26 s, each exchange ≈ 0.95 s, reads independent of one another made one after another). Every read a gesture
makes is still made — the same bodies, as many times (`test_every_read_is_still_made`) —; THE INDEPENDENT ONES SENT
TOGETHER, ONE ROUND A PHASE: the preparation's, the signer's fetch's checks, the relay's checks, its read-back.

The double's latencies are a tenth of Testnet's (READ_S, EXCHANGE_S): the rounds are counted, the times scaled back."""
from __future__ import annotations

import collections
import json
import threading
import time
from decimal import Decimal as D

import pytest

from openinterests.orders import relay as RL
from tests.test_orders_manage import go, held, play, s  # noqa: F401 — the fixture
from tests.test_orders_relay import t  # noqa: F401 — the fixture

#: TESTNET'S, MEASURED ON THE VPS (2026-11-24): a read 0.26 s, an exchange 0.95 s — a tenth of each here
SCALE = 10
READ_S, EXCHANGE_S = 0.26 / SCALE, 0.95 / SCALE


class _Slow:
    """Hyperliquid's double, each read READ_S and each exchange EXCHANGE_S late — in its caller's thread, as a network
    answer is; every body read recorded with the round it went in (reads begun while another is in flight share it)."""

    def __init__(self, hl):
        self.hl, self.reads, self.lock, self.inflight, self.round = hl, [], threading.Lock(), 0, 0
        self.info_, self.exchange_ = hl.info, hl.exchange
        hl.info, hl.exchange = self.info, self.exchange

    def info(self, body):
        with self.lock:
            if self.inflight == 0:
                self.round += 1
            self.inflight += 1
            self.reads.append((self.round, json.dumps(body, sort_keys=True)))
        try:
            time.sleep(READ_S)
            return self.info_(body)
        finally:
            with self.lock:
                self.inflight -= 1

    def exchange(self, payload):
        time.sleep(EXCHANGE_S)
        return self.exchange_(payload)

    def mark(self):
        self.reads.clear()
        self.round = 0


def _timed(s, gesture, **body) -> tuple:
    """`(its end, seconds at Testnet's latencies, rounds of reads, the bodies read)` of one gesture played to its end."""
    slow = _Slow(s.hl_)
    t0 = time.perf_counter()
    end = play(s, gesture, **body)
    took = (time.perf_counter() - t0) * SCALE
    s.hl_.info, s.hl_.exchange = slow.info_, slow.exchange_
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
    "cancel": {"clearinghouseState": 7, "frontendOpenOrders": 7, "l2Book": 7},
}
#: ITS ROUNDS OF READS: on 38d64a11 7, 10, 6, 5 and 14 — now one a phase: the preparation, the signer's fetch, the
#: relay's checks, its read-back (a cancel: two steps, its second prepared on the first's read-back)
ROUNDS = {"move stop": 4, "move target": 4, "reduce": 4, "close": 4, "cancel": 7}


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
