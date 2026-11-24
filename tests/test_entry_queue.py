"""THE ENTRIES' QUEUE (framing 67, Fable's design review of #1514 at 8040eeef, the retained model): a press without room
writes no weight, holds a ticket — one an account, its rank its first ask —; the head, the oldest ticket asked again
within TICKET_LIFE_S, is admitted WHOLE as soon as the minute holds it, every reader but an exit held back meanwhile.

Fable's two interleavings on the real code (`fable-1514/sim3.py`) — the first waiter evicted by a later one (≈ 115 s),
two waiters each holding a chunk blocking each other and the whole machine for ever — as regressions; a model of K
accounts asking at random instants beside the background and exits; and the exits never queued, never held."""
from __future__ import annotations

import random

import pytest

from openinterests.market import candles as cd
from openinterests.orders import budget as B

LINE = B.MINUTE - B.RESERVE


@pytest.fixture(autouse=True)
def _mainnet(monkeypatch):
    monkeypatch.setenv("OI_NETWORK", "mainnet")


def _setup(tmp_path, rows):
    """A budget at t = 1000 s, `rows` (`at`, weight) written as another entry's reads `at` - 60 s before."""
    t = [1000.0]
    bud = B.Budget(tmp_path, clock=lambda: t[0], sleep=lambda s: None)   # a request never sleeps: asks are instants
    for at, x in rows:
        bud.pacer.take(x, 1 << 62, at=1000.0 + at - 60)
    return bud, t


def _ask(bud, t, at, account, w=509):
    """`account`'s press asked at `at`: its reservation's id once admitted, else None (told to wait)."""
    t[0] = 1000.0 + at
    try:
        return bud.reservation(w, patient=True, account=account)
    except B.Waiting:
        return None


def _rows(bud, t):
    return [s for s in bud.pacer._minute(t[0]) if len(s) > 3]


def _background(tmp_path, t):
    return cd.pacer_for(tmp_path, "markets-facts", clock=lambda: t[0], budget_per_min=600, share=cd.PASS_SHARE)


def test_fable_i_the_first_waiter_is_served_first_never_evicted_by_a_later_one(tmp_path):
    """Fable's interleaving I: C's entry of a minute ago leaving in three rounds (233, 138, 138); A waits from 5 s, B
    from 55 s; B's request wakes first after the first round left. Before: B took A's room, A served ≈ 115 s after its
    press. Now: B told to wait, holding nothing; A admitted at its next ask; B within the minute A's reservation holds;
    the background admitted once nobody waits."""
    bud, t = _setup(tmp_path, [(60.0, 233), (61.0, 138), (62.0, 138)])
    assert _ask(bud, t, 5, "A") is None and _ask(bud, t, 50, "A") is None and _ask(bud, t, 55, "B") is None
    assert _ask(bud, t, 61.05, "B") is None and _rows(bud, t) == []            # not the head: nothing written
    a = _ask(bud, t, 61.10, "A")
    assert a and [r[3] for r in _rows(bud, t)] == [a]                          # A first, whole
    assert not _background(tmp_path, t).admit(21)                              # B the head now: held back
    at, b = 61.10, None
    while b is None and at < 61.10 + 70:
        at += 3
        b = _ask(bud, t, at, "B")
    assert b and at - 61.10 <= 60 + 3, at                                      # within the minute A's holds
    t[0] = 1000.0 + at + 1
    assert bud.pacer._queue(t[0]) == {} and _background(tmp_path, t).admit(21)


def test_fable_ii_two_waiters_never_block_each_other_nor_the_machine(tmp_path):
    """Fable's interleaving II: C's 509 leaving at once; A waits from 5 s, B from 55 s, both asking every 6 s. Before:
    each held a chunk (291), each gave its own back for the other, for ever — the background and the pages refused for
    the whole machine. Now: A admitted at its first ask after C's reads left, B within the minute A's holds, then the
    background admitted."""
    bud, t = _setup(tmp_path, [(60.0, 509)])
    assert _ask(bud, t, 5, "A") is None and _ask(bud, t, 50, "A") is None and _ask(bud, t, 55, "B") is None
    assert _ask(bud, t, 60.05, "B") is None
    a = _ask(bud, t, 60.3, "A")
    assert a
    at, b = 60.3, None
    while b is None and at < 60.3 + 70:
        at += 3
        b = _ask(bud, t, at, "B")
    assert b and at - 60.3 <= 60 + 3, at
    t[0] = 1000.0 + at + 1
    assert _background(tmp_path, t).admit(21)


def test_a_new_gesture_of_the_account_keeps_its_rank_and_a_ticket_left_disappears(tmp_path):
    """One ticket an account: a new gesture replaces its target, keeps its rank — never behind a later account; a
    ticket not asked again for TICKET_LIFE_S disappears, nothing to give back, the next one the head."""
    bud, t = _setup(tmp_path, [(60.0, 509)])
    assert _ask(bud, t, 5, "A") is None and _ask(bud, t, 6, "B") is None
    assert _ask(bud, t, 7, "A", w=330) is None
    q = bud.pacer._queue(t[0])
    assert bud.pacer._head(q) == "A" and q["A"][0] == 330 and q["A"][1] == 1005.0
    t[0] = 1007.0 + cd.TICKET_LIFE_S + 0.5
    assert _ask(bud, t, 7 + cd.TICKET_LIFE_S + 0.5, "B") is None               # A left: B the head
    assert bud.pacer._head(bud.pacer._queue(t[0])) == "B"


def test_an_exit_is_never_queued_nor_held_by_a_living_head_the_line_full(tmp_path):
    """Exits keep passing (Vincent, 2026-11-24): the line full (800) and a head living (target 509), an exit's read is
    admitted at once within the whole minute (1 200: the line and the exits' 400) — no ticket written, never behind
    one; the pages and the background, held back."""
    bud, t = _setup(tmp_path, [(60.0, 800)])
    assert _ask(bud, t, 50, "A") is None and bud.pacer._head(bud.pacer._queue(t[0])) == "A"
    t[0] = 1000.0 + 55
    before = bud.pacer._queue(t[0])
    bud.spend(20, urgent=True)                                                 # an exit's read
    assert sum(s[1] for s in bud.pacer._minute(t[0])) == 820 and bud.pacer._queue(t[0]) == before
    assert not _background(tmp_path, t).admit(21)
    with pytest.raises(B.Yielded):
        with B.background():
            bud.spend(2)                                                       # a page's read: held


def test_an_exit_past_the_whole_minute_waits_ten_seconds_at_most_then_is_read(tmp_path):
    """The 400 itself exhausted (the minute at 1 200): an exit waits for room EXIT_WAIT_S at most, then is read anyway —
    counted, never refused by us; a living head changes nothing to it."""
    bud, t = _setup(tmp_path, [(59.0, 800), (60.0, 400)])
    assert _ask(bud, t, 50, "A") is None
    slept = []
    bud.sleep = lambda s: slept.append(s)
    t[0] = 1000.0 + 55
    bud.spend(20, urgent=True)
    assert sum(slept) <= B.EXIT_WAIT_S and sum(s[1] for s in bud.pacer._minute(t[0])) == 1220


@pytest.mark.parametrize("exits", (False, True))
@pytest.mark.parametrize("seed", range(8))
def test_model_k_accounts_served_in_first_ask_order_each_head_within_a_minute(tmp_path, seed, exits):
    """K accounts press at random instants, ask again every 2 to 9 s; the background reads at random; exits read now
    and then (a few a minute). Every admission: the minute within the line (800) once written; in FIRST-ASK ORDER; a
    head admitted within 60 s (and its next ask) of becoming the head — or of the last exit's read while it waited, an
    exit never held —; FROM ITS PRESS, without exits, (rank in the queue + 1) × that at most. An admitted request draws its whole reservation at once: no line left undrawn outside a request."""
    rng = random.Random(seed)
    bud, t = _setup(tmp_path, [(rng.uniform(0, 60), rng.choice((21, 26))) for _ in range(8)])
    background, k, step = _background(tmp_path, t), 6, 9.0
    first = {f"acct{i}": rng.uniform(0, 90) for i in range(k)}
    target = {a: rng.choice((330, 450, 509, 578, 750)) for a in first}
    asks = sorted((at, a) for a in first for at in [first[a]])
    admitted, head_since, order, exited = {}, {}, [], []
    now = 0.0
    while len(admitted) < k and now < 3600:
        now += 0.5
        t[0] = 1000.0 + now
        if rng.random() < 0.3:
            background.admit(rng.choice((21, 26)))
        if exits and rng.random() < 0.01:
            bud.spend(rng.choice((20, 40)), urgent=True)
            exited.append(now)
        for at, a in list(asks):
            if at > now or a in admitted:
                continue
            queue = bud.pacer._queue(t[0])
            if bud.pacer._head(queue) == a and a not in head_since:
                head_since[a] = now
            rid = _ask(bud, t, now, a, target[a])
            asks.remove((at, a))
            if rid is None:
                asks.append((now + rng.uniform(2, step), a))
                continue
            #: IN FIRST-ASK ORDER — said at once (a mutated queue never loops the model for an hour)
            assert a == min((x for x in first if x not in admitted), key=first.get), (a, order)
            admitted[a], _ = now, head_since.setdefault(a, now)
            order.append(a)
            assert sum(s[1] for s in bud.pacer._minute(t[0])) <= LINE + 40 * 2     # the line, exits aside
            assert bud.pacer.draw(rid, target[a]) is None and bud.release(rid) == 0  # drawn whole: nothing left
            assert _rows(bud, t) == []
    assert order == sorted(first, key=first.get)                               # first-ask order
    for rank, a in enumerate(order):
        #: EXITS ARE NEVER HELD: an exit's read while the head waits may delay it, 60 s from that read at most
        since = max([head_since[a]] + [x for x in exited if head_since[a] <= x <= admitted[a]])
        assert admitted[a] - since <= 60 + step + 0.5, (a, admitted[a], head_since[a], exited)
        if not exits:
            assert admitted[a] - first[a] <= (rank + 1) * (60 + step + 0.5), (a, rank, admitted[a], first[a])


def test_two_presses_at_the_same_instant_keep_their_arrival_order(tmp_path):
    """Two accounts' first asks at the same instant: the head is the one that arrived first, never the one whose name
    sorts first — the head never turns while both ask (the queue measured on the real code, K = 3: a head lost its turn
    to a later arrival at the same half-second, 94 s instead of 60)."""
    bud, t = _setup(tmp_path, [(60.0, 509)])
    assert _ask(bud, t, 5, "zz") is None and _ask(bud, t, 5, "aa") is None
    for at in (10, 15, 20):
        _ask(bud, t, at, "aa")
        _ask(bud, t, at, "zz")
        assert bud.pacer._head(bud.pacer._queue(t[0])) == "zz"


@pytest.mark.parametrize("bad", ({"ghost": [801, 0, 1e300]}, {"ghost": [509, 0, 1e300]}, {"ghost": ["1e309", 0, 990]},
                                 {"ghost": [509, float("nan"), 990]}, {"ghost": [509, 995, 990]}, {"ghost": [509.5, 0, 999]},
                                 {"ghost": [509, 0]}, ["ghost"], {"ghost": [True, 0, 999]}))
def test_a_malformed_ticket_is_never_a_head(tmp_path, bad):
    """Codex adversarial review of 0fa93b22 [medium]: a ticket past the line, asked « in the future », a target too
    large for a number, a NaN, its last ask before its first, a fraction, the wrong shape — never a head (a permanent one
    held the background and the pages for ever), never an exception: the press after it admitted, the background read."""
    import json
    bud, t = _setup(tmp_path, [])
    (bud.pacer.folder / "queue.json").write_text(json.dumps(bad))
    assert bud.pacer._head(bud.pacer._queue(t[0])) is None
    assert _background(tmp_path, t).admit(21)
    assert _ask(bud, t, 0, "A")


def test_an_admitted_entry_renewing_its_reservation_delays_the_head_to_its_lease_at_most(tmp_path):
    """Codex adversarial review of 0fa93b22 [high]: an admitted gesture renews its reservation while its steps are
    prepared (`Trading._renew`, never past its lease): the head behind it waits for it — beyond 60 s, never past the
    admitted reservation's lease end (LEASE_MS, renewed at most to `until` - 60 s) and its own next ask."""
    from openinterests.orders import relay as RL
    bud, t = _setup(tmp_path, [])
    a = _ask(bud, t, 0, "A")
    lease = 1000.0 + RL.LEASE_MS / 1000
    assert _ask(bud, t, 1, "B", 400) is None
    at, b = 1.0, None
    while b is None and at < 400:
        at += 3
        if at < RL.LEASE_MS / 1000:
            t[0] = 1000.0 + at
            bud.pacer.renew(a, until=lease)                   # its steps prepared again and again
        b = _ask(bud, t, at, "B", 400)
    assert b and 60 < at <= RL.LEASE_MS / 1000 + 3, at


def test_a_reader_whose_clock_never_moves_says_so_at_once_never_sleeps_for_ever(tmp_path):
    """CI hang of #1514 (2026-11-24, 35 min at 41 %): the capture under a frozen test clock and the real sleep, told to
    wait for the background's rate (smoothed), slept the same 13.77 s for ever. Three sleeps without its clock moving:
    `FrozenClock`, at once. Its clock moving with its sleeps: the same reads made, in time."""
    t, slept = [1000.0], []

    def counted(dt):                                        # without the guard: this test's own bound, never a hang
        slept.append(dt)
        assert len(slept) <= 10, "slept on for ever"
    frozen = cd.pacer_for(tmp_path / "a", "capture", clock=lambda: t[0], sleep=counted)
    with pytest.raises(cd.FrozenClock):
        for _ in range(5):
            frozen.spend(21)
    assert len(slept) == 3

    def sleep(dt):
        t[0] += dt
    moving = cd.pacer_for(tmp_path / "b", "capture", clock=lambda: t[0], sleep=sleep)
    start = t[0]
    for _ in range(5):
        moving.spend(21)
    assert 0 < t[0] - start < 60
