"""AN ENTRY NEVER POSTED IS NEVER SAID « NOT FILLED » (the simulated load, `scripts/load/charge.py`, run of 2026-11-20,
Hyperliquid's minute full): its relay's checks could not read Hyperliquid (429) — nothing posted by us, the relay
answered « Unavailable » and kept no reason; read back after its expiry, the entry was said « Not filled », as if it had
been sent and found no seller. Refused at its relay for a read refused, it is « Not placed », as when one of its checks
refuses it (`test_orders_security`, I1) — what was placed removed."""
from __future__ import annotations

from openinterests.orders import relay as RL
from tests.test_orders_relay import call, fetch, sign, t  # noqa: F401 — the fixture
from tests.test_orders_sequences import own, run, s, step  # noqa: F401 — the fixture

ENTER = {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": "c" * 32, "price": None}


def test_an_entry_whose_relay_cannot_read_hyperliquid_is_not_placed_never_not_filled(s):
    step(s, "enter"), step(s, "enter")                       # the leverage, the protections
    x = call(s, RL.PREPARE_PATH, ENTER)[1]
    assert fetch(s, x["id"])[0] == 200                       # given to sign
    s.clock_.t += RL.REUSE_MS / 1000                         #: past REUSE_MS: its checks read again at its relay (B2 reuses them under a second)
    s.hl_.down = True                                        # Hyperliquid's minute full: every read refused
    s.hl_.sent.clear()
    status, r, _h = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})
    assert status == 200 and 0 < r["wait"] <= 26_000 and s.hl_.sent == []
    s.hl_.down = False
    s.clock_.t += 27
    assert run(s, "enter", gid="c" * 32) == (200, {"done": True, "say": "Not placed"})
    assert s.hl_.position == 0 and s.hl_.resting == {} and own(s).sequence() is None


def test_an_entry_whose_checks_end_past_its_expiry_is_never_posted(s):
    """The same run: the desk's checks queued behind other accounts' (its one press lock) for seconds — the entry posted
    after its own `expiresAfter`, refused by Hyperliquid (« Action expired »), then said « Not filled ». Past its expiry
    when its checks end, it is not posted: « Not placed »."""
    step(s, "enter"), step(s, "enter")
    x = call(s, RL.PREPARE_PATH, ENTER)[1]
    assert fetch(s, x["id"])[0] == 200
    slow = s.desk.entry_still

    def queued(coin, quote):
        s.clock_.t += 26                                     # the lock waited for: past the action's 25 s
        return slow(coin, quote)
    s.desk.entry_still = queued
    s.hl_.sent.clear()
    status, r, _h = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})
    assert status == 200 and r.get("wait") is not None and s.hl_.sent == []
    s.desk.entry_still = slow
    s.clock_.t += 2
    assert run(s, "enter", gid="c" * 32) == (200, {"done": True, "say": "Not placed"})
    assert s.hl_.position == 0 and s.hl_.resting == {}


def test_the_reads_of_many_accounts_gestures_never_queue_behind_one_another(tmp_path):
    """THE SAME RUN, HYPERLIQUID SLOW (four seconds an answer): every gesture's reads went through one pool of eight
    threads for the whole service — ten closes' forty reads waited their turn, each step past its 25 s, all ten « Not
    closed »; in the burst, the closes queued behind the entries' and the views' reads (p50 20 s). Ten requests' four
    reads each are read together."""
    import threading
    import time

    class Slow:
        def info(self, body):
            time.sleep(0.4)
            return {}
    t = RL.Trading(tmp_path, net="testnet", signer="http://localhost:8785", hl=Slow())

    def gesture(i):
        with t.reading():
            t._read([{"type": "clearinghouseState", "user": f"0x{i:040x}", "n": k} for k in range(4)])()
    threads = [threading.Thread(target=gesture, args=(i,)) for i in range(10)]
    t0 = time.perf_counter()
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    assert time.perf_counter() - t0 < 1.2                   # eight threads: 40 reads × 0.4 s / 8 = 2 s


def test_a_close_whose_relay_cannot_read_hyperliquid_stays_unknown(s):
    """Only an entry's reason is kept: a close's relay unread stays « Unavailable », unknown — never said done."""
    from decimal import Decimal as D
    s.hl_.position, s.hl_.entry = D("2"), D("10.5")
    x = call(s, RL.PREPARE_PATH, dict(ENTER, gesture="close", gid="e" * 32))[1]
    assert fetch(s, x["id"])[0] == 200
    s.hl_.down = True
    status, r, _h = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})
    assert (status, r.get("unknown")) == (502, True)
