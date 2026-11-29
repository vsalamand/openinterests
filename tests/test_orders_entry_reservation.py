"""« PLACE ORDER » NEVER REFUSED BY OUR OWN BUDGET AFTER ITS PRESS (Testnet, one user, 2026-11-22: « Place order » on a
market long with its stop and Target — the stop placed, then the entry's relay refused « Busy », the page waited the
signed action's 25 s, then removed the stop: 36 s, nothing placed). The room « kept » at the press was a check, not a
reservation: the hourly pass and the pages spent into it, and the entry's last relay asked 62 reads plus 125 held for
their answers' maxima against the entries' line.

Now the press writes the entry's whole cost in the machine's shared minute (`budget.Budget.reserve`), owned by its
sequence (`rsv`); every later read and send of that gesture's entry steps draws from it and is never refused by us;
what it did not use is given back when the sequence ends — bounded by the minute if the process dies. A press that
cannot be admitted waits a few seconds for room (a burst of accounts), then says « Busy »: before anything is read or
placed, never after."""
from __future__ import annotations

import json
from decimal import Decimal as D

import pytest

from openinterests.market import candles as cd
from openinterests.orders import budget as B, relay as RL
from tests.test_orders_relay import A, B as ACCOUNT_B, call, enable, fetch, sign, t  # noqa: F401 — the fixture
from tests.test_orders_sequences import Desk, own, run, step  # noqa: F401

#: TESTNET'S SHAPE (`perpDexs`, 287 on 2026-11-20): more builders' dexes than the pause reads one by one — the pause
#: finds the account's by its fills and funding (`Trading.pause_reads`)
TESTNET_DEXES = [None] + [{"name": f"dx{i}"} for i in range(40)]
#: MAINNET'S (11 on 2026-11-20): each dex's state read
MAINNET_DEXES = [None] + [{"name": f"mx{i}"} for i in range(11)]


class ReadingDesk(Desk):
    """The desk's checks as the real one reads them (`web_decide.Desk._entry_check`): the account's free margin — its
    mode, spot balance and state, sent together (`Trading.free`) —, then the book, last, through the service's reader
    (`budget.reader`)."""

    def __init__(self, trading, account=A):
        super().__init__()
        self.trading, self.account = trading, account
        self.book = trading.budget.reader(lambda body: trading.hl.info(body))

    def _reads(self, coin):
        self.trading.free(self.account, coin)
        self.book({"type": "l2Book", "coin": coin})

    def entry_press(self, coin, quote):
        self._reads(coin)
        return super().entry_press(coin, quote)

    def entry_still(self, coin, quote):
        self._reads(coin)
        return super().entry_still(coin, quote)


def _dexes(s, listed):
    info = s.hl_.info

    def answer(body):
        s.reads_.append(body["type"])
        if body["type"] == "perpDexs":
            return list(listed)
        if body["type"] == "userFunding":
            return []
        if body.get("dex"):                                 # a builder's dex: flat, no order
            return {"withdrawable": "0", "assetPositions": []} if body["type"] == "clearinghouseState" else []
        return info(body)
    s.hl_.info = answer


@pytest.fixture(params=("testnet", "mainnet"))
def s(t, request):  # noqa: F811
    """A signed account at Hyperliquid's real minute, its desk reading as the real one, on Testnet's pause path (its
    dexes found by its fills and funding) or Mainnet's (every dex's state)."""
    t.desk = ReadingDesk(t)
    enable(t)
    t.universe("AVAX")
    t.hl_.sent.clear()
    (t.root / "reads" / "window.json").unlink()
    t.budget.minute = B.MINUTE
    t.budget.sleep = lambda dt: setattr(t.clock_, "t", t.clock_.t + dt)
    t.reads_, t.path_ = [], request.param
    _dexes(t, TESTNET_DEXES if request.param == "testnet" else MAINNET_DEXES)
    return t


def window(s) -> int:
    path = s.root / "reads" / "window.json"
    return sum(x[1] for x in json.loads(path.read_text()) if x[0] > s.clock_() - 60) if path.exists() else 0


def others(s, *, passed=0, pages=0, orders=0) -> None:
    """The hourly pass, a page and other reads of the service in the same minute, written as they spend."""
    if passed:
        cd.pacer_for(s.root, "markets-facts", clock=s.clock_).take(passed, 1 << 62)
    if pages:
        cd.SharedPacer(s.root / "reads", "pages", clock=s.clock_).take(pages, 1 << 62, shared=False)
    if orders:
        s.budget.count(orders)


def _busy_watch(s) -> list:
    """Every `Busy` our budget raises, kept."""
    raised, spend = [], s.budget.spend

    def watched(w, **k):
        try:
            return spend(w, **k)
        except B.Busy as exc:
            raised.append(str(exc))
            raise
    s.budget.spend = watched
    return raised


def test_the_entry_of_2026_11_22_is_placed_the_minute_filled_by_others_after_its_press(s):
    """THE DEFECT, AS OBSERVED: admitted at its press, the minute then filled by the hourly pass and a page to ≈ 615 while
    the gesture ran — before this fix its entry's relay was refused « Busy », its stop removed after 25 s. The press
    reserves the whole entry: placed, its stop and Target resting, no « Busy » raised after the press."""
    others(s, passed=100, pages=60, orders=60)
    raised = _busy_watch(s)
    assert step(s, "enter")[0] == 200                       # the press, the leverage
    assert step(s, "enter")[0] == 200                       # the protections
    others(s, passed=200, pages=90, orders=105)             # ≈ 615 from others, the gesture's own besides
    assert window(s) >= 615
    status, out = run(s, "enter", gid="c" * 32)
    assert (status, out) == (200, {"done": True, "say": None}), out
    assert s.hl_.position == D("1.5") and len(s.hl_.resting) == 2 and raised == []


def _r0(s) -> int:
    """What a press reserves before it reads anything (rule 1): the constant of its network's path."""
    return RL.R0_EXACT if s.perp_dexes() is not None else RL.R0_DISCOVERY


def _queue(s) -> dict:
    """The live tickets of the entries' queue (`candles.SharedPacer._queue`)."""
    return s.budget.pacer._queue(s.clock_())


def _reservations(s) -> list:
    path = s.root / "reads" / "window.json"
    return [x for x in json.loads(path.read_text()) if len(x) > 3 and x[0] > s.clock_() - 60] if path.exists() else []


@pytest.mark.parametrize("leg", ("prepare", "prepared", "relay"))
@pytest.mark.parametrize("at", ("leverage", "protect", "entry"))
def test_no_busy_after_the_press_whatever_fills_the_minute_at_any_step(s, at, leg):
    """« Nothing after the press may be refused by our own budget »: the minute filled to Hyperliquid's whole 1 200 by
    others before any one of the entry's steps is prepared, given to sign or relayed — placed all the same, its stop and
    Target resting, no `Busy` raised once the press is admitted."""
    raised = _busy_watch(s)
    gid, steps = "c" * 32, ("leverage", "protect", "entry")
    for _ in range(steps.index(at)):
        assert step(s, "enter", gid=gid)[0] == 200
    x = (s.pending_.pop(gid, None) if steps.index(at) else None)
    if leg == "prepare" and at != "leverage":
        others(s, orders=B.MINUTE - window(s))
    if x is None:
        x = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": gid, "price": None})[1]
    assert x.get("step") == at, x
    if leg == "prepared":
        others(s, orders=B.MINUTE - window(s))
    assert fetch(s, x["id"])[0] == 200
    if leg == "relay":
        others(s, orders=B.MINUTE - window(s))
    r = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1]
    if r.get("id"):
        s.pending_ = {gid: r}
    assert run(s, "enter", gid=gid) == (200, {"done": True, "say": None}) if not r.get("done") else r == {
        "done": True, "say": None}
    assert s.hl_.position == D("1.5") and len(s.hl_.resting) == 2 and raised == []


def test_a_press_without_room_waits_a_few_seconds_then_is_admitted(s):
    """A burst of presses: the minute without room for the reservation, room in 2 s — the press waits, then is admitted
    and placed; nothing read before."""
    others(s, passed=300, pages=150)
    s.clock_.t += 58                                        # those leave the minute in 2 s
    others(s, orders=B.MINUTE - B.RESERVE - window(s) - 100)
    t0 = s.clock_.t
    assert run(s, "enter", gid="c" * 32) == (200, {"done": True, "say": None})
    assert 1.9 <= s.clock_.t - t0 <= B.PRESS_WAIT_S + 0.1


def test_a_press_without_room_for_longer_is_told_to_wait_nothing_read_its_claim_kept_then_placed(s):
    """No room within PRESS_WAIT_S (framing 67, « Reprise de conception », 2026-11-24: « Busy » before): its page told to
    wait, the seconds said — nothing of the account read, nothing begun, what it claimed kept under its gesture's id,
    holding the others back —; asked again under the same gesture once the minute clears, placed."""
    s.perp_dexes()                                          # the builders' dexes, kept an hour (`_entry_reserve`)
    s.reads_.clear()
    others(s, orders=B.MINUTE - B.RESERVE - 100)
    status, out = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": "c" * 32,
                                            "price": None})[:2]
    assert status == 200 and 1000 <= out["wait"] <= B.WAIT_ASK_S * 1000
    assert s.reads_ == [] and own(s).sequence() is None
    #: NOTHING WRITTEN BUT ITS TICKET (the queue — Fable's review of #1514): its target, its rank
    assert _reservations(s) == [] and list(_queue(s)) == [A] and _queue(s)[A][0] == _r0(s)
    assert run(s, "enter", gid="c" * 32) == (200, {"done": True, "say": None})


def _ledger(s) -> list:
    return [json.loads(x) for f in sorted((s.root / "reads").glob("reads-*.jsonl")) for x in f.read_text().splitlines()]


def test_the_reservation_is_given_back_when_the_entry_ends_and_written_only_while_it_runs(s):
    """Written at the press, owned by the sequence (`rsv`), drawn by its steps; placed, what it did not use leaves the
    minute at once — the minute then holds what the entry read and sent, no more, as the ledger says it."""
    raised, first = _busy_watch(s), len(_ledger(s))
    assert step(s, "enter")[0] == 200
    seq = own(s).sequence()
    (rsv,) = _reservations(s)
    assert seq["rsv"] == rsv[3] and 0 < rsv[1] < _r0(s)                    # drawn by its press already
    assert run(s, "enter", gid="c" * 32) == (200, {"done": True, "say": None})
    assert _reservations(s) == [] and own(s).sequence() is None and raised == []
    assert window(s) == sum(x["w"] for x in _ledger(s)[first:])          # the ledger and the minute agree
    #: ITS PERPDEXS, READ ONCE AN HOUR, AND TESTNET'S DISCOVERY AT ITS PRESS (`_press_discovery`), BESIDE IT
    assert window(s) <= _r0(s) + 20                                       # perpDexs, read once an hour, beside it


@pytest.mark.parametrize("why", ("position", "paused", "requoted"))
def test_a_press_refused_by_its_checks_gives_its_reservation_back_at_once(s, why):
    """Refused at its press — one trade per market, the account's entries paused, new figures —: nothing begun, its
    reservation given back in the same request."""
    if why == "position":
        s.hl_.position, s.hl_.entry = D("2"), D("10.5")
    elif why == "paused":
        s.hl_.position, s.hl_.entry = D("2"), D("10.5")
        s.hl_.info, info = (lambda body: [] if body["type"] == "frontendOpenOrders" else info(body)), s.hl_.info
    else:
        s.desk.entry_press = lambda coin, quote: (None, "New price - confirm again")
    status, out = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": "c" * 32,
                                            "price": None})[:2]
    assert status == 409 and own(s).sequence() is None and _reservations(s) == []


def test_two_tabs_pressing_together_hold_one_reservation(s):
    """Two tabs of one account press at the same instant — the second while the first reads its checks, before either
    begins: one sequence begins (`state.begin`), the other's reservation given back — never two entries, never two
    reservations held for one gesture."""
    press, answers = s.desk.entry_press, []

    def racing(coin, quote):
        if not answers:
            answers.append(None)
            answers[0] = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": "d" * 32,
                                                   "price": None}, who="A2")[:2]
        return press(coin, quote)
    s.desk.entry_press = racing
    first = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": "c" * 32,
                                      "price": None})[:2]
    #: ONE BEGINS; THE OTHER « One order at a time », « Busy », or — its press waiting for its room since framing 67's
    #: « Reprise de conception » — told to wait, nothing begun
    assert first[0] == 200 and first[1].get("id") or answers[0][0] == 200 and answers[0][1].get("id"), (first, answers)
    other = answers[0] if first[1].get("id") else first
    assert other[0] == 409 and other[1]["say"] in (RL.ONE_AT_A_TIME, "Busy — try again in 60 s") \
        or other[0] == 200 and "wait" in other[1], (first, answers)
    held = [x for x in _reservations(s) if x[3] == own(s).sequence()["rsv"]]
    assert len(held) == 1
    #: THE WAITING TAB ASKING AGAIN: it continues the account's one gesture, what it claimed given back — one
    #: reservation for the gesture
    gid = "d" * 32 if other is answers[0] else "c" * 32
    call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": gid, "price": None},
         **({"who": "A2"} if gid == "d" * 32 else {}))
    assert [x[3] for x in _reservations(s)] == [own(s).sequence()["rsv"]]


def test_another_account_never_draws_from_an_account_s_reservation(s, monkeypatch):
    """Two accounts: each its own reservation, under its own id kept in its own state — the other's reads never take from
    it."""
    from openinterests.orders import state as ST
    monkeypatch.setattr(RL, "STEPS", 0)                       # both within the line at once
    monkeypatch.setattr(RL, "R0_EXACT", 200), monkeypatch.setattr(RL, "R0_DISCOVERY", 250)
    assert step(s, "enter")[0] == 200
    (mine,) = _reservations(s)
    other = ST.State(s.root, ACCOUNT_B, "testnet")
    other.set_agent({"address": "0x" + "e5" * 20, "valid_until": 2 ** 62})
    s.desk.account = ACCOUNT_B
    call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": "d" * 32, "price": None},
         who="B")
    got = {x[3]: x[1] for x in _reservations(s)}
    #: B begun on its own reservation — or, on Testnet's path (two reservations past the minute), refused at its press
    assert got[mine[3]] == mine[1] and (other.sequence() or {}).get("rsv") != mine[3]
    assert other.sequence() is not None or s.path_ == "testnet"


def test_a_reservation_left_by_a_dead_process_leaves_the_minute_with_its_instant(s):
    """The service killed mid-sequence: nothing gives the reservation back — it stays written as it was, the minute and
    the ledger agreeing, and leaves the minute 60 s after the press, as any spend. A step drawn after it is gone is
    counted, never refused, even the minute full."""
    first = len(_ledger(s))
    assert step(s, "enter")[0] == 200
    (rsv,) = _reservations(s)
    assert window(s) == sum(x["w"] for x in _ledger(s)[first:])
    s.clock_.t += 59.9
    assert _reservations(s) == [rsv]
    s.clock_.t += 0.2
    assert _reservations(s) == [] and window(s) == 0
    restarted = B.Budget(s.root, clock=s.clock_)
    others(s, orders=B.MINUTE - B.RESERVE)
    with B.low(draw=rsv[3]), pytest.raises(B.Busy):
        restarted.spend(24)                                 # gone from the minute: admitted at the line, as any entry's
    with B.low(draw=rsv[3]):
        restarted.spend(4, urgent=True)                     # a read-back: an exit's, never refused
    assert restarted.release(rsv[3]) == 0 and window(s) == B.MINUTE - B.RESERVE + 4


def test_a_client_looping_its_step_never_takes_the_minute_past_the_line(s):
    """Security review of e464bf44 (MEDIUM): draws were unbounded — a page asking its live step again and again read for
    free past its reservation, the pages' and the pass's shares eaten, then Hyperliquid's own minute, exits included.
    Draws are bounded by the reservation (T2, Fable's design rule 4): past it, `budget.COMPLETION` (0), then refused at
    once BEFORE THE READ — its sequence untouched. The minute held at the line by others, looping « prepare » never takes
    it past, and from its first refusal on not one read reaches the exchange."""
    assert step(s, "enter")[0] == 200                       # the press, its leverage set: its protections next
    others(s, orders=B.MINUTE - B.RESERVE - window(s))
    line, refused, after = B.MINUTE - B.RESERVE, 0, None
    for _ in range(200):
        status, out = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": "c" * 32,
                                                "price": None})[:2]
        busy = status == 409 and out["say"].startswith("Busy")
        if busy and after is None:
            after = len(s.reads_)
        refused += busy
        assert window(s) <= line + B.COMPLETION
    assert refused and len(s.reads_) == after                 # nothing read once refused
    assert s.hl_.sent[-1]["action"]["type"] == "updateLeverage" and own(s).sequence()["step"] == "protect"


def test_a_legitimate_entry_never_reaches_its_bound(s):
    """The bound sized so that a whole « Place order » — its leverage set, its page asking each step twice (a step not
    given to sign is asked again, `oiWallet.run`) — draws within it: never refused after its press."""
    raised = _busy_watch(s)
    call_ = call

    def twice(t, path, body=None, **k):
        if path == RL.PREPARE_PATH and body.get("gesture"):
            call_(t, path, body, **k)
        return call_(t, path, body, **k)
    import tests.test_orders_sequences as SQT
    SQT.call, was = twice, SQT.call
    try:
        s.perp_dexes()
        others(s, orders=B.MINUTE - B.RESERVE - window(s) - _r0(s))             # the line, its R0 in
        assert run(s, "enter", gid="c" * 32) == (200, {"done": True, "say": None})
    finally:
        SQT.call = was
    assert raised == [] and s.hl_.position == D("1.5")


def test_the_exits_keep_their_reserve_beside_a_reservation(s):
    """A reservation admitted under the entries' line only: the minute at the line with it, a close still finds the
    exits' 400, never waits."""
    assert step(s, "enter")[0] == 200
    others(s, orders=B.MINUTE - B.RESERVE - window(s))
    assert window(s) == B.MINUTE - B.RESERVE
    waited = []
    s.budget.sleep = waited.append
    s.budget.spend(B.RESERVE, urgent=True)
    assert waited == [] and window(s) == B.MINUTE


def _foreign(s, held):
    """A builder's dex `dx3`, unknown to the account until `held` is set: then a position held there without a stop, its
    fills naming it."""
    info = s.hl_.info

    def answer(body):
        if body.get("dex") == "dx3":
            s.reads_.append(body["type"] + "@dx3")
            if body["type"] == "clearinghouseState":
                return {"withdrawable": "0", "assetPositions": [{"type": "oneWay", "position": {
                    "coin": "dx3:FOO", "szi": "1", "entryPx": "5"}}] if held[0] else []}
            return []
        got = info(body)
        return got + [{"coin": "dx3:FOO", "px": "5", "sz": "1"}] if body["type"] == "userFillsByTime" and held[0] \
            else got
    s.hl_.info = answer


@pytest.mark.usefixtures("r7")                 # R7's pause, pinned (tests/conftest.py)
@pytest.mark.parametrize("when", ("before the fetch", "between the fetch and the relay"))
def test_a_dex_opened_unprotected_after_the_press_is_found_at_the_entry_s_checks(s, when):
    """Codex adversarial review of 07901860, [medium]: the press's discovery kept for the gesture (B1, 60 s) — a position
    opened without a stop on a dex its fills had not named yet, between the fetch and the relay, went unseen: the entry
    sent. Each of the entry's checks discovers again: refused, what it placed removed, the pause said."""
    if s.path_ != "testnet":
        pytest.skip("Mainnet reads every dex's state at each check")
    held, gid = [False], "c" * 32
    _foreign(s, held)
    assert step(s, "enter", gid=gid)[0] == 200 and step(s, "enter", gid=gid)[0] == 200    # leverage, protections
    assert s.reads_.count("clearinghouseState@dx3") == 0                                   # unknown at the press
    x = s.pending_.pop(gid)
    if when == "before the fetch":
        held[0] = True
        assert fetch(s, x["id"])[0] == 404                                                 # never given to sign
    else:
        assert fetch(s, x["id"])[0] == 200
        held[0] = True                                                                     # opened elsewhere, no stop
        sent = len(s.hl_.sent)
        r = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1]
        assert r["next"] and len(s.hl_.sent) == sent                                       # not sent
        s.clock_.t += 27
    status, out = run(s, "enter", gid=gid)
    assert (status, out) == (200, {"done": True, "say": RL.PAUSED}) and s.hl_.position == 0 and s.hl_.resting == {}


def test_a_view_reads_the_account_s_fills_and_funding_each_time(s):
    """Outside an entry (a view, its banner), the discovery is never taken from a gesture's."""
    if s.path_ != "testnet":
        pytest.skip("Testnet's path")
    assert step(s, "enter")[0] == 200
    n = s.reads_.count("userFunding")
    with s.reading():
        s.paused(A)
    assert s.reads_.count("userFunding") == n + 1


def test_the_account_s_mode_is_kept_a_minute_never_from_its_browser(s):
    """B3: `userAbstraction` (20), a pre-check of the free margin, kept MODE_MS per account — read again after; a mode
    its browser gave a view (`shown`) is never kept for a gesture."""
    mode = {"type": "userAbstraction", "user": A}
    with s.shown(A, [[mode, "unifiedAccount"], [{"type": "spotClearinghouseState", "user": A},
                                                 {"balances": [], "tokenToAvailableAfterMaintenance": [[0, "7"]]}],
                     [{"type": "clearinghouseState", "user": A}, {"withdrawable": "1", "assetPositions": []}]]):
        assert s.free(A, "AVAX") == D("7")
    assert s.free(A, "AVAX") == D("100.0") and s.reads_.count("userAbstraction") == 1      # read here, standard
    s.clock_.t += RL.MODE_MS / 1000 - 1
    s.free(A, "AVAX")
    assert s.reads_.count("userAbstraction") == 1
    s.clock_.t += 2
    s.free(A, "AVAX")
    assert s.reads_.count("userAbstraction") == 2


def _round(s, n, after=0):
    """The `n` reads made after the next `after` must all be in flight together (else `BrokenBarrierError`); every read's
    start and answer kept in order."""
    import threading
    barrier, info, seen = threading.Barrier(n, timeout=5), s.hl_.info, []
    left, skip = [n], [after]

    def together(body):
        seen.append(("asked", body["type"]))
        if skip[0] > 0:
            skip[0] -= 1
        elif left[0] > 0:
            left[0] -= 1
            barrier.wait()
        got = info(body)
        seen.append(("answered", body["type"]))
        return got
    s.hl_.info = together
    return seen


def test_the_press_reads_in_one_round_the_desk_s_book_after_its_balance(s):
    """B4 (Testnet, 2026-11-22: five read rounds one after the other at the press, 1.6 s): its facts, orders, leverage,
    the pause's first reads and the desk's balance all in flight together; the desk's book read after its balance is
    answered (Codex adversarial re-pass on 69f34794), as ever."""
    s.perp_dexes()
    #: TESTNET: ITS DISCOVERY FIRST, AT THE LINE (`_press_discovery`), THEN ONE ROUND
    #: MAINNET: EVERY DEX'S STATE FIRST, AT THE LINE, THEN ONE ROUND
    n, after = (6, 2) if s.path_ == "testnet" else (5, len(MAINNET_DEXES))
    seen = _round(s, n, after)
    assert step(s, "enter")[0] == 200
    books = [i for i, x in enumerate(seen) if x == ("asked", "l2Book")]
    assert len(books) >= 2 and books[1] > seen.index(("answered", "spotClearinghouseState"))


def test_a_protection_s_read_back_is_one_round(s):
    """B4: the protections read back by their cloids beside the facts — one round, not two."""
    assert step(s, "enter")[0] == 200
    x = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": "c" * 32, "price": None})[1]
    assert x["step"] == "protect" and fetch(s, x["id"])[0] == 200
    _round(s, 4, after=1)                       # after its check: its position, its book, its stop's and Target's status
    r = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1]
    assert r.get("step") == "entry" and len(s.hl_.resting) == 2


def test_a_read_back_drawn_past_its_reservation_is_an_exit_s_never_refused(s):
    """Security review of 3b480f92 (MEDIUM): within an entry's draw, `charge` dropped `urgent` — a read-back
    (`_facts(..., urgent=True)`) past the reservation was admitted at the line as an entry's read, refused « Busy »: an
    exit's read refused by our budget. The reservation spent, the minute past the line: read, never refused."""
    assert step(s, "enter")[0] == 200
    seq = own(s).sequence()
    (rsv,) = _reservations(s)
    with B.low(draw=rsv[3]):
        s.budget.spend(rsv[1])                              # the reservation spent
    others(s, orders=B.MINUTE - window(s))                  # the minute full
    with s.reading(), s._low(seq):
        f = s._facts(A, "AVAX", urgent=True)
    assert f["position"] == 0 and window(s) == B.MINUTE + 4
    #: A READ-BACK'S OTHER READS — its orders by their cloids, its fills (`_stops`, `_attribute`, `_continuous`) — too
    with s.reading(), s._low(seq, back=True):
        s._read([{"type": "orderStatus", "user": A, "oid": 1}])()
    assert window(s) == B.MINUTE + 6


@pytest.mark.parametrize("change", ("the stop cancelled", "a position opened", "the leverage changed"))
def test_a_change_between_the_fetch_and_the_relay_is_read_at_the_relay_however_soon(s, change):
    """Codex adversarial review of 19d36b7e, [high] (B2 dropped): its checks replayed at the relay under a second sent an
    entry whose stop was cancelled meanwhile. The relay reads them afresh, however soon after the fetch: the change seen,
    the entry not sent — what it placed removed after its expiry, never a position without its stop by our doing."""
    gid = "c" * 32
    assert step(s, "enter", gid=gid)[0] == 200 and step(s, "enter", gid=gid)[0] == 200
    x = s.pending_.pop(gid)
    assert x["step"] == "entry" and fetch(s, x["id"])[0] == 200
    if change == "the stop cancelled":
        s.hl_.resting = {k: v for k, v in s.hl_.resting.items() if v.get("tpsl") != "sl"}
    elif change == "a position opened":
        s.hl_.position, s.hl_.entry = D("1"), D("10.5")
    else:
        s.hl_.leverage = {"type": "isolated", "value": 5}
    sent = len(s.hl_.sent)
    r = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1]   # the same instant: no time passed
    assert r.get("next") and r["wait"] > 0 and len(s.hl_.sent) == sent                 # not sent
    assert not any(p["action"]["type"] == "order" and p["action"].get("grouping") == "na" for p in s.hl_.sent)


# -- Fable's design of 2026-11-22, its tests T1–T10 -----------------------------------------------------------------


def _held_on(s, dexes, *, protected=True):
    """Positions held on builders' dexes `dexes` (a list it may grow: Mainnet's path), opened elsewhere — in Hyperliquid's
    own app —, each its own stop resting as the position's (`protected`), absent from the account's state here."""
    info = s.hl_.info

    def answer(body):
        dex = body.get("dex")
        if dex in dexes:
            s.reads_.append(body["type"] + "@held")
            if body["type"] == "clearinghouseState":
                return {"withdrawable": "0", "assetPositions": [{"type": "oneWay", "position": {
                    "coin": f"{dex}:FOO", "szi": "1", "entryPx": "5"}}]}
            return [{"coin": f"{dex}:FOO", "oid": 9, "cloid": None, "side": "A", "limitPx": "4", "sz": "0.0",
                     "isTrigger": True, "isPositionTpsl": True, "reduceOnly": True, "orderType": "Stop Market",
                     "triggerPx": "4", "timestamp": 0}] if protected else []
        return info(body)
    s.hl_.info = answer


def _named(s, dexes, fills=0, funding=0):
    """Testnet's discovery: the account's fills name builders' dexes `dexes` (a list it may grow), each flat; `fills` and
    `funding` rows more on other markets."""
    info = s.hl_.info

    def answer(body):
        got = info(body)
        if body["type"] == "userFillsByTime" and body["startTime"] % RL.HOUR_MS == 0:      # the pause's, not the entry's
            return got + [{"coin": f"{d}:FOO", "px": "5", "sz": "1"} for d in dexes] + \
                [{"coin": "BTC", "px": "1", "sz": "1"}] * fills
        if body["type"] == "userFunding":
            return [{"delta": {"coin": "BTC"}}] * funding
        return got
    s.hl_.info = answer


def _no_entry_sent(s) -> bool:
    return not any(p["action"]["type"] == "order" and p["action"].get("grouping") == "na" for p in s.hl_.sent)


def _over(s) -> int:
    """What the minute holds past every reservation, against the pool (`candles.OVER`)."""
    path = s.root / "reads" / "window.json"
    return sum(x[1] for x in json.loads(path.read_text()) if len(x) > 3 and x[3] == cd.OVER and x[0] > s.clock_() - 60)


def test_t1_exits_are_never_refused_and_entries_never_pass_the_line(s):
    """T1: the minute held at the line by the line's writers, an entry whose account changed after its press (seven dexes
    found: its checks past its reservation) — its entry's spends never pass 800 + COMPLETION; refused, its unprotect (an
    exit) read and sent past the line; then, the same minute, a position held is closed and a stop set: read and sent."""
    if s.path_ != "testnet":
        pytest.skip("the discovery is Testnet's path")
    dexes, line, peak = [], B.MINUTE - B.RESERVE, [0]
    _named(s, dexes)
    draw = cd.SharedPacer.draw

    def watched(self, rid, w, **k):
        got = draw(self, rid, w, **k)
        if k.get("pool") is not None:
            peak[0] = max(peak[0], window(s))
        return got
    cd.SharedPacer.draw = watched
    #: THE MINUTE HELD AT THE LINE AS THE REMOVAL IS SENT (its stop and Target in one cancel since framing 66 rev. 3:
    #: what the refused entry did not use given back, its removal alone would no longer reach the line)
    exchange, at_cancel = s.hl_.exchange, []

    def held_at_the_line(p):
        if p["action"]["type"] == "cancel":
            others(s, orders=max(0, line - window(s)))
            at_cancel.append(window(s))
        return exchange(p)
    s.hl_.exchange = held_at_the_line
    try:
        assert step(s, "enter")[0] == 200 and step(s, "enter")[0] == 200                     # protections rest
        dexes += [f"dx{i}" for i in range(7)]
        others(s, orders=line - window(s))
        status, out = run(s, "enter", gid="c" * 32)
    finally:
        cd.SharedPacer.draw = draw
    assert _no_entry_sent(s) and peak[0] <= line + B.COMPLETION and s.hl_.resting == {}
    assert out["done"] and out["say"].startswith("Busy") and at_cancel and window(s) > line   # the removal passed it
    s.hl_.position, s.hl_.entry = D("2"), D("10.5")                                         # a position, same minute
    assert run(s, "stop", price="10")[1] == {"done": True, "say": "Stop set"}
    assert run(s, "close")[1] == {"done": True, "say": "Closed"} and s.hl_.position == 0


@pytest.mark.parametrize("k", range(40))
def test_t3_a_refusal_at_any_charge_never_leaves_a_position_without_its_stop(s, k):
    """T3: our budget refusing the k-th read or send an entry's steps draw — at its press, a prepare, a fetch, a relay —,
    the page asking again as it does: never an entry sent without its stop resting, and the gesture ends placed with its
    protections, or with nothing placed or left."""
    spend, n, sent_unprotected = s.budget.spend, [0], []

    def forced(w, urgent=False):
        if B.drawing() is not None and not urgent and not B._BACKS.get():
            n[0] += 1
            if n[0] == k + 1:
                raise B.Busy(1)
        return spend(w, urgent=urgent)
    s.budget.spend, exchange = forced, s.hl_.exchange

    def guarded(payload):
        a = payload["action"]
        if a["type"] == "order" and a.get("grouping") == "na" and not any(
                v.get("tpsl") == "sl" for v in s.hl_.resting.values()):
            sent_unprotected.append(a)
        return exchange(payload)
    s.hl_.exchange = guarded
    for _ in range(4):                                       # the page asks again after a refusal at a prepare
        status, out = run(s, "enter", gid="c" * 32)
        if status == 200 and out.get("done"):
            break
        s.clock_.t += 27
    if n[0] <= k:
        pytest.skip(f"a gesture draws {n[0]} times")
    assert sent_unprotected == []
    assert (s.hl_.position == D("1.5") and len(s.hl_.resting) == 2) or (s.hl_.position == 0 and s.hl_.resting == {})


@pytest.mark.parametrize("changed", (False, True))
def test_t4_no_wait_after_a_read(s, changed):
    """T4: no budget wait between a gesture's reads — its press's wait the only one, before any read. `Budget.sleep`
    replaced by a function that raises: a whole gesture past its press, the minute filled to the full 1 200 before each
    step, never calls it — placed; its account changed (seven dexes found after its protections, the minute at the line):
    refused at once, never a wait."""
    if changed and s.path_ != "testnet":
        pytest.skip("the discovery is Testnet's path")
    dexes = []
    _named(s, dexes) if s.path_ == "testnet" else None
    assert step(s, "enter")[0] == 200                                                     # the press

    def never(dt):
        raise AssertionError(f"a wait of {dt} s after the press")
    s.budget.sleep = never
    if changed:
        assert step(s, "enter")[0] == 200
        dexes += [f"dx{i}" for i in range(7)]
        #: THE MINUTE AT THE LINE, WHAT HOLDS IT LEAVING IN 3 S: a wait would find room — none is made
        cd.pacer_for(s.root, "markets-facts", clock=s.clock_).take(B.MINUTE - B.RESERVE - window(s), 1 << 62,
                                                                   at=s.clock_() - 57)
        status, out = run(s, "enter", gid="c" * 32)
        assert out["done"] and out["say"].startswith("Busy") and _no_entry_sent(s)
        return
    for _ in range(2):
        others(s, orders=B.MINUTE - window(s))
        assert step(s, "enter")[0] == 200
    assert run(s, "enter", gid="c" * 32) == (200, {"done": True, "say": None}) and s.hl_.position == D("1.5")


@pytest.mark.parametrize("change", ("the stop cancelled", "a position opened", "the leverage changed",
                                    "a dex left unprotected", "the GO ended"))
@pytest.mark.usefixtures("r7")                 # R7's pause, pinned (tests/conftest.py)
@pytest.mark.parametrize("when", ("after the fetch's desk", "between the fetch and the relay", "after the relay's desk"))
def test_t5_a_change_between_the_check_reads_is_never_given_nor_posted(s, change, when):
    """T5 (Codex adversarial reviews of bf7fd6fa, 07901860, f071a103): a change at Hyperliquid — or the GO ending — after
    the desk's reads of the entry's fetch, between its fetch and its relay, after the desk's reads of its relay: the
    fetch and the relay read everything again, the GO asked last, locally — the entry never given nor posted, what it
    placed removed."""
    from openinterests.orders import mainnet_go
    ended, dexes, gid = [False], [], "c" * 32

    def go():
        if ended[0]:
            raise mainnet_go.NotAuthorized("ended")
        return {"accounts": None, "max_order_usd": None}
    s._go = go if change == "the GO ended" else None
    if change == "a dex left unprotected":
        _held_on(s, dexes, protected=False)
        if s.path_ == "testnet":
            _named(s, dexes)

    def act():
        if change == "the stop cancelled":
            s.hl_.resting = {k: v for k, v in s.hl_.resting.items() if v.get("tpsl") != "sl"}
        elif change == "a position opened":
            s.hl_.position, s.hl_.entry = D("1"), D("10.5")
        elif change == "the leverage changed":
            s.hl_.leverage = {"type": "isolated", "value": 5}
        elif change == "a dex left unprotected":
            dexes.append("mx0" if s.path_ == "mainnet" else "dx0")
        else:
            ended[0] = True
    assert step(s, "enter", gid=gid)[0] == 200 and step(s, "enter", gid=gid)[0] == 200    # protections rest
    x = s.pending_.pop(gid)
    still, calls = s.desk.entry_still, [0]

    def desk(coin, quote):
        got = still(coin, quote)
        calls[0] += 1
        if (when == "after the fetch's desk" and calls[0] == 1) or (when == "after the relay's desk" and calls[0] == 2):
            act()
        return got
    s.desk.entry_still = desk
    given = fetch(s, x["id"])[0] == 200
    if given:
        if when == "between the fetch and the relay":
            act()
        call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})
    assert _no_entry_sent(s)
    s.clock_.t += 27
    s._go = None                                            # its removal, an exit, whatever the GO
    run(s, "enter", gid=gid)
    assert _no_entry_sent(s) and not any(v.get("tpsl") == "tp" for v in s.hl_.resting.values())


def _shapes(path):
    import random
    rng = random.Random(20261122)
    if path == "mainnet":
        return [(rng.randint(0, 10), 0, 0, rng.random() < .5, rng.randint(0, 700)) for _ in range(12)] + [
            (10, 0, 0, True, 0), (0, 0, 0, False, 470)]
    return [(rng.randint(0, 16), rng.choice((0, 30, 400, 1999)), rng.choice((0, 10, 499)), rng.random() < .5,
             rng.randint(0, 700)) for _ in range(12)] + [(16, 1999, 499, True, 0), (0, 0, 0, False, 416)]


@pytest.mark.parametrize("i", range(14))
def test_t6_an_unchanged_account_is_priced_exactly_admitted_or_refused_with_nothing_placed(s, i):
    """T6 (the four Codex reproductions as one test: discovered dexes, near-cap rows, dexes held elsewhere): over shapes
    — Mainnet 0–10 builders' dexes held elsewhere, Testnet 0–16 dexes its fills name and 0–1 999 fills / 0–499 funding
    rows, its leverage set or not, the minute anywhere under the line —, its press admitted or refused with nothing
    placed; admitted, not one `Busy` after it and not one unit from the pool."""
    dexes, fills, funding, lev, before = _shapes(s.path_)[i]
    names = [f"{'mx' if s.path_ == 'mainnet' else 'dx'}{d}" for d in range(dexes)]
    if s.path_ == "mainnet":
        _held_on(s, names)
    else:
        _named(s, names, fills, funding)
    if lev:
        s.hl_.leverage = {"type": "isolated", "value": 3}
    s.perp_dexes()
    others(s, orders=max(0, before - window(s)))
    raised = _busy_watch(s)
    status, out = run(s, "enter", gid="c" * 32)
    if status == 409:
        assert out["say"].startswith("Busy") and s.hl_.sent == [] and own(s).sequence() is None
        assert _reservations(s) == []
        return
    if status == 502:                                        # its checks past what the line can ever hold: not begun
        assert s.hl_.sent == [] and own(s).sequence() is None
        return
    assert (status, out) == (200, {"done": True, "say": None}) and s.hl_.position == D("1.5")
    assert raised == [] and _over(s) == 0


def test_t7_the_checks_read_what_the_press_priced(s):
    """T7: the bodies the entry's fetch and relay send to the exchange are among the press's, and every one of
    `_check_bodies` (its mode kept a minute) is read at each."""
    seen, info = [], s.hl_.info
    s.hl_.info = lambda body: (seen.append(json.dumps(body, sort_keys=True)), info(body))[1]
    gid = "c" * 32
    s.perp_dexes()
    seen.clear()
    assert step(s, "enter", gid=gid)[0] == 200
    press = set(seen)
    checks = {json.dumps(b, sort_keys=True) for b in s._check_bodies(A, "AVAX")}
    assert checks <= press
    assert step(s, "enter", gid=gid)[0] == 200
    x = s.pending_.pop(gid)
    seen.clear()
    assert fetch(s, x["id"])[0] == 200
    fetched = set(seen)
    seen.clear()
    assert call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1]["done"]
    relayed = set(seen[:len(fetched)])                      # its checks, before its read-back
    assert fetched <= press and checks <= fetched and checks <= set(seen)
    assert relayed <= press


@pytest.mark.parametrize("pool", (0, 100))
def test_t8_an_account_changed_after_its_protections(s, pool, monkeypatch, caplog):
    """T8 (Mainnet's path): protected positions appear on two other dexes after the entry's protections are placed —
    their orders read at both checks, past what the reservation holds. COMPLETION 0: not sent, its protections removed,
    the refusal logged with its weight; COMPLETION 100: placed, the pool debited; the pool spent by others in the minute:
    the next such gesture refused, nothing left."""
    if s.path_ != "mainnet":
        pytest.skip("Mainnet's path")
    import logging
    monkeypatch.setattr(B, "COMPLETION", pool)
    dexes = []
    _held_on(s, dexes)
    assert step(s, "enter")[0] == 200 and step(s, "enter")[0] == 200                       # protections rest
    dexes += ["mx0", "mx1"]
    with caplog.at_level(logging.WARNING, logger="openinterests.orders.budget"):
        status, out = run(s, "enter", gid="c" * 32)
    if pool == 0:
        assert out["done"] and out["say"].startswith("Busy") and _no_entry_sent(s) and s.hl_.resting == {}
        assert any("past its reservation" in r.getMessage() for r in caplog.records)
        return
    assert (status, out) == (200, {"done": True, "say": None}) and 0 < _over(s) <= pool
    s.hl_.position, s.hl_.resting, dexes[:] = D(0), {}, []                                  # the next gesture, same minute
    path = s.root / "reads" / "window.json"
    w = json.loads(path.read_text())
    path.write_text(json.dumps(w + [[s.clock_(), pool - _over(s), "orders", cd.OVER]]))   # the pool spent by others
    monkeypatch.setattr(RL, "R0_EXACT", 300), monkeypatch.setattr(RL, "STEPS", 20)          # its press fits the minute
    assert step(s, "enter", gid="d" * 32)[0] == 200          # its leverage already set: its protections rest
    sent = len(s.hl_.sent)
    dexes += ["mx2", "mx3"]
    status, out = run(s, "enter", gid="d" * 32)
    assert out["done"] and out["say"].startswith("Busy") and s.hl_.position == 0 and s.hl_.resting == {}
    assert not any(p["action"]["type"] == "order" and p["action"].get("grouping") == "na" for p in s.hl_.sent[sent:])


@pytest.mark.parametrize("leverage", (False, True))
def test_t9_a_lone_user_s_fit(s, leverage):
    """T9: the pass and the pages at their whole shares (the ticket's reads are the pages', `web_decide.PAGE_ROUTES`) and
    R0: within the line, or the wait it implies — the pass's and the pages' spread reads freeing 7.5 a second — within
    PRESS_WAIT_S: Mainnet 300 + 150 + 330 fits; with its first leverage set in the same minute (81) and `perpDexs` (20),
    81 over, 11 s, placed. MEASURED LIMIT, TESTNET'S DISCOVERY PATH: its R0 509 holds the 125 its fills' and funding's
    answers may add (Codex adversarial review of 84288d76) — 159 over, 21 s, past PRESS_WAIT_S: « Busy » at its press,
    nothing read, while the hourly pass and the pages hold their whole shares (the pass: :20–:50)."""
    over = B.PASS + B.PAGES + _r0(s) - (B.MINUTE - B.RESERVE)
    assert over == (-20 if s.path_ == "mainnet" else 159)
    s.perp_dexes()
    now, pass_ = s.clock_(), cd.pacer_for(s.root, "markets-facts", clock=s.clock_)
    for i in range(15):                                     # a spend every 4 s, the oldest leaving in 2 s
        pass_.take(20, 1 << 62, at=now - 58 + 4 * i)
        cd.SharedPacer(s.root / "reads", "pages", clock=s.clock_).take(10, 1 << 62, at=now - 57 + 4 * i, shared=False)
    if leverage:
        x = call(s, RL.PREPARE_PATH, {"coin": "AVAX"})[1]
        assert fetch(s, x["id"])[0] == 200
        assert call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1] == {"ok": True}
    passing, admitted, sleep = cd.pacer_for(s.root, "markets-facts", clock=s.clock_, budget_per_min=600,
                                            share=B.PASS), [], s.budget.sleep

    page = B.Budget(s.root, clock=s.clock_)

    def meanwhile(dt):                                      # the pass and a page ask while the press waits: held back
        sleep(dt)
        admitted.append(passing._try(20) is None)
        with B.background():
            try:
                page.spend(10)
            except B.Yielded:
                pass
    s.budget.sleep, t0 = meanwhile, s.clock_.t
    status, out = run(s, "enter", gid="c" * 32)
    if s.path_ == "testnet":
        #: PAST PRESS_WAIT_S (21 s): ITS PAGE TOLD TO WAIT, WHAT IT CLAIMED KEPT, THEN PLACED — never « Busy » (framing
        #: 67, « Reprise de conception », 2026-11-24)
        assert (status, out) == (200, {"done": True, "say": None}) and s.clock_.t - t0 <= 60
        assert not any(admitted)
        return
    assert (status, out) == (200, {"done": True, "say": None}) and s.clock_.t - t0 <= B.PRESS_WAIT_S
    assert not any(admitted)


#: THE MINUTE OF THE TESTNET SESSION OF 2026-11-23 (D2, framing 66): the pages 112, the capture 80 besides the entry;
#: the account's fills of the last hours, its funding — the entry then weighed 330 to 341
MEASURED = {"pages": 112, "capture": 80, "fills": 60, "funding": 10}


def _first_entry(s, minute: bool = True) -> tuple:
    """One « Place order », the first of a minute — in the measured minute (`minute`), else an empty one —, every draw of
    its reservation watched: `(status, answer, what it spent, what its reservation held in all — R0 at its press, and
    what its top-up added —, its draws past its reservation)`, no `Busy` raised after its press."""
    s.perp_dexes()
    if minute:
        others(s, pages=MEASURED["pages"], orders=MEASURED["capture"])
    raised, draw, reserve, past, held = _busy_watch(s), cd.SharedPacer.draw, cd.SharedPacer.reserve, [], []

    def drawn(self, rid, w, **k):
        left = sum(x[1] for x in _reservations(s) if x[3] == rid)
        if w > left:
            past.append((w, left))
        return draw(self, rid, w, **k)

    def reserved(self, rid, w, *a, **k):
        #: R0 AT ITS PRESS, THEN WHAT ITS TOP-UP ADDS to what is left of it (`Budget.top_up`: brought to hold `w`)
        held.append(max(0, w - sum(x[1] for x in _reservations(s) if x[3] == rid)))
        return reserve(self, rid, w, *a, **k)
    ticket = cd.SharedPacer.ticket

    def queued(self, account, rid, w, ceiling):
        #: A PRESS THROUGH THE QUEUE: its whole reservation once admitted
        got = ticket(self, account, rid, w, ceiling)
        if got is None:
            held.append(w)
        return got
    cd.SharedPacer.draw, cd.SharedPacer.reserve, cd.SharedPacer.ticket = drawn, reserved, queued
    first = len(_ledger(s))
    try:
        status, out = run(s, "enter", gid="c" * 32)
    finally:
        cd.SharedPacer.draw, cd.SharedPacer.reserve, cd.SharedPacer.ticket = draw, reserve, ticket
    #: WHAT THE ENTRY SPENT, AS THE LEDGER WRITES IT: its reads and sends, never its reservation's own lines
    used = sum(x["w"] for x in _ledger(s)[first:] if "rsv" not in x)
    assert raised == [] and held and held[0] == _r0(s), (raised, held)
    return status, out, used, sum(held), past


@pytest.mark.parametrize("leverage", ("held", "set"))
def test_t11_the_first_entry_of_a_minute_never_exhausts_its_own_reservation(s, leverage):
    """The normal entry (Vincent, 2026-11-23: « l'entrée normale […] peut épuiser son propre budget »; framing 66 rev. 3:
    « Première entrée d'une minute (hors passe horaire) : jamais « Busy » »): in the measured minute, with the measured
    weights — its press, its leverage when it sets one, its protections, its entry, every check and read-back —, not
    one read or send of it drawn past what its press reserved and topped up (R0_EXACT on Mainnet's path, every one of
    its 11 builders' dexes' state read, flat; R0_DISCOVERY on Testnet's, its fills naming no builder's dex): placed,
    never `Busy`, never a unit taken past its reservation, an exit's read-back included. MEASURED HERE (2026-11-23):
    Testnet 339 of its 509 — 368 with its leverage set —, its top-up priced at 409; Mainnet 273 of its 330 — 302 with
    its leverage set —, its top-up 240 (the press's own 90 drawn before it)."""
    if s.path_ == "testnet":
        _named(s, [], MEASURED["fills"], MEASURED["funding"])
    if leverage == "held":
        s.hl_.leverage = {"type": "isolated", "value": 3}
    status, out, used, held, past = _first_entry(s)
    assert (status, out) == (200, {"done": True, "say": None}) and s.hl_.position == D("1.5")
    #: NOTHING PAST ITS RESERVATION — its whole consumption within what its press reserved, with its top-up
    assert past == [] and _over(s) == 0 and used <= held and _reservations(s) == [], (past, used, held)


#: THE FIRST ENTRY'S OWN LIMIT, MEASURED (Codex adversarial review of 53f47239, [medium]: T11 assumed no builder's dex) —
#: from this many builders' dexes its checks read it is « Busy » AT ITS PRESS, nothing read past it, nothing placed: on
#: Mainnet's exact path, positions held on that many of its 11 dexes (each one's orders read, 20, at the press and at
#: both checks — a dex merely listed, or traded before and flat, costs its state alone, 2: T11); on Testnet's discovery
#: path, that many dexes its fills or funding of the last hours name (each one's state and orders, 22, three times).
#: Its minute empty, or the measured one (pages 112, capture 80). A STATED LIMIT, NOT A GUARANTEE: R0, the shares and
#: the checks are unchanged (Vincent's to decide)
#: SINCE 2026-11-24 (framing 67, « Décision consolidée »; Vincent: « sans exclusion implicite », « ni une première
#: entrée qui se bloque elle-même »): a press waits for its room, said, the minute's others held back; one the line can
#: never hold whole (Mainnet 8 dexes and more, Testnet 5 and more) spreads over two minutes — its press's reads in the
#: first, its two checks in the second. MAINNET: NO LIMIT (its 11 dexes all held: the checks 640). TESTNET: from 9
#: builders' dexes its fills name within the hour, the two checks alone pass the line (measured here): « Busy » at its press, nothing placed — the stated limit
SELF_BLOCK = {"mainnet": 12, "testnet": 9}


@pytest.mark.parametrize("minute", ("empty", "measured"))
@pytest.mark.parametrize("n", (0, 1, 3, 4, 5, 7, 8, 9, 10, 11))
def test_t12_the_first_entry_s_builders_dexes_admitted_within_its_reservation_or_busy_at_its_press(s, minute, n):
    """Codex adversarial review of 53f47239 [medium]: Mainnet's exact path, `n` of its 11 builders' dexes holding a
    position (protected); Testnet's discovery, `n` dexes its fills name (5 traded within the hour: +110 at the press,
    +220 at the checks). Below SELF_BLOCK: placed, never `Busy`, nothing drawn past its reservation, its reservation
    given back at its end. From it (Testnet only): « Busy » at its press — nothing placed, its reservation given back."""
    names = [f"{'mx' if s.path_ == 'mainnet' else 'dx'}{d}" for d in range(n)]
    if s.path_ == "mainnet":
        _held_on(s, names)
    else:
        _named(s, names, MEASURED["fills"], MEASURED["funding"])
    s.hl_.leverage = {"type": "isolated", "value": 3}
    status, out, used, held, past = _first_entry(s, minute == "measured")
    assert past == [] and _over(s) == 0 and _reservations(s) == [], (past, used, held)
    if n < SELF_BLOCK[s.path_]:
        assert (status, out) == (200, {"done": True, "say": None}) and used <= held, (status, out, used, held)
    else:
        assert status == 409 and out["say"].startswith("Busy"), (status, out, used, held)
        assert s.hl_.sent == [] and own(s).sequence() is None


@pytest.mark.parametrize("at", ("the press", "the fetch", "the relay"))
def test_t10_a_pause_read_unanswered_is_never_not_paused(s, at):
    """T10 (UNKNOWN is never FLAT, kept from `main`): a dex's state answered `null` at the press, the entry's fetch or its
    relay — refused there, never « not paused »: the entry never sent."""
    gid, broken = "c" * 32, [at == "the press"]
    info = s.hl_.info

    def answer(body):
        if broken[0] and body["type"] in ("clearinghouseState", "userFunding") and (
                body.get("dex") or body["type"] == "userFunding"):
            return None
        return info(body)
    s.hl_.info = answer
    if s.path_ == "mainnet" and not s.perp_dexes():
        pytest.skip("no builder's dex")
    if at == "the press":
        assert call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": gid,
                                         "price": None})[0] != 200 and own(s).sequence() is None
        assert s.hl_.sent == []
        return
    assert step(s, "enter", gid=gid)[0] == 200 and step(s, "enter", gid=gid)[0] == 200
    x = s.pending_.pop(gid)
    if at == "the fetch":
        broken[0] = True
        assert fetch(s, x["id"])[0] == 404
    else:
        assert fetch(s, x["id"])[0] == 200
        broken[0] = True
        call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})
    assert _no_entry_sent(s)


def test_an_entry_read_holds_its_answer_s_most_within_its_reservation(tmp_path):
    """Codex adversarial review of 84288d76, [high] (its reproduction): 780 in the minute by others, 20 reserved — an
    entry's fills admitted on their base weight, their 2 000-row answer drawn unrestricted: the minute at 900, the exits'
    reserve eaten. The most an answer may add is held within the reservation BEFORE the read: no room, refused — nothing
    read, the minute untouched; with room, what it did not add given back to the reservation."""
    t = [1_800_000_000.0]
    b = B.Budget(tmp_path, clock=lambda: t[0])
    cd.SharedPacer(b.folder, "facts", clock=lambda: t[0]).count(780)
    rid = b.reservation(20)
    fills = {"type": "userFillsByTime", "user": A, "startTime": 0}
    with B.low(draw=rid), pytest.raises(B.Busy):
        b.charge([fills])
    total = lambda: sum(x[1] for x in json.loads((b.folder / "window.json").read_text()))     # noqa: E731
    assert total() == 800
    t[0] += 61                                              # the next minute
    cd.SharedPacer(b.folder, "facts", clock=lambda: t[0]).count(680)
    rid = b.reservation(20 + 100)                           # its most held: admitted
    with B.low(draw=rid):
        (hold,) = b.charge([fills])
    b.answered(fills, [{}] * 41, hold)                      # 3 of the 100 held added, 97 back in the reservation
    assert total() == 680 + 120
    held = [x for x in json.loads((b.folder / "window.json").read_text()) if len(x) > 3 and x[3] == rid]
    assert held[0][1] == 120 - 20 - 3


def test_an_entry_s_rows_growing_at_the_line_never_take_the_minute_past_it(s, monkeypatch):
    """Codex adversarial review of 84288d76, [high]: after the protections, the account's fills grow to the cap — each
    check's discovery holds its most within the reservation before it reads; past it, refused before the read. The
    minute at the line by others: the entry's spends never take it past 800 + COMPLETION; refused, its protections
    removed, or placed — never an entry without its stop."""
    if s.path_ != "testnet":
        pytest.skip("the discovery is Testnet's path")
    grown, line, peak = [0], B.MINUTE - B.RESERVE, [0]
    monkeypatch.setattr(RL, "STEPS", 0)                     # a reservation priced to the unit: no margin to hide in
    info = s.hl_.info

    def answer(body):
        got = info(body)
        if body["type"] == "userFillsByTime" and body["startTime"] % RL.HOUR_MS == 0:
            return got + [{"coin": "BTC", "px": "1", "sz": "1"}] * grown[0]
        return got
    s.hl_.info = answer
    draw = cd.SharedPacer.draw

    sent = [None]

    def watched(self, *a, **k):
        got = draw(self, *a, **k)
        if sent[0] is not None and len(s.hl_.sent) == sent[0]:      # the entry's checks, before any send of it
            peak[0] = max(peak[0], window(s))
        return got
    cd.SharedPacer.draw = watched
    try:
        assert step(s, "enter")[0] == 200 and step(s, "enter")[0] == 200                     # protections rest
        grown[0], sent[0] = 1999, len(s.hl_.sent)
        others(s, orders=line - window(s))
        status, out = run(s, "enter", gid="c" * 32)
    finally:
        cd.SharedPacer.draw = draw
    assert peak[0] <= line + B.COMPLETION and window(s) <= B.MINUTE
    assert (s.hl_.position == D("1.5") and len(s.hl_.resting) == 2) or (
        s.hl_.position == 0 and s.hl_.resting == {} and _no_entry_sent(s))


def test_an_entry_whose_accounting_cannot_be_written_is_refused_an_exit_still_sent(s, caplog):
    """Codex adversarial review of 84288d76, [high]: the disk full after the press, an entry's draw unwritten was taken
    for admitted — its checks and its send unaccounted, past its reservation and its expiry. An entry's read or send
    whose accounting fails is refused (logged): not sent, its protections removed — the removal and any exit, whose
    accounting fails open, still read and sent."""
    import errno
    import logging
    assert step(s, "enter")[0] == 200 and step(s, "enter")[0] == 200                         # protections rest
    locked = cd.SharedPacer._locked

    def full(self, change):
        raise OSError(errno.ENOSPC, "No space left on device")
    cd.SharedPacer._locked = full
    try:
        with caplog.at_level(logging.WARNING, logger="openinterests.orders.budget"):
            status, out = run(s, "enter", gid="c" * 32)
        assert out["done"] and out["say"].startswith("Busy") and _no_entry_sent(s) and s.hl_.resting == {}
        assert any("not accounted" in r.getMessage() for r in caplog.records)
        s.hl_.position, s.hl_.entry = D("2"), D("10.5")                                     # an exit, the disk still full
        assert run(s, "close")[1] == {"done": True, "say": "Closed"} and s.hl_.position == 0
    finally:
        cd.SharedPacer._locked = locked


#: A WINDOW THERE BUT NOT A MINUTE OF SPENDS (Codex adversarial reviews of c63cc94f and ca138579): bytes that are no
#: UTF-8, NaN and infinite weights or instants, a row cut short, a weight of another type, not a list
CORRUPT = {"not UTF-8": b"\xff\xfe[[1", "NaN": b'[[1800000000.0, NaN, "orders"]]',
           "infinite": b'[[1800000000.0, Infinity, "orders"]]', "a row cut short": b"[[1800000000.0]]",
           "a weight of another type": b'[[1800000000.0, "770", "orders"]]', "not a list": b'{"w": 770}',
           "truncated": b'[[1800000000.0, 770, "orders"', "a tag of another type": b'[[1800000000.0, 770, "orders", 5]]'}


def _unread(s, how, monkeypatch):
    """The shared minute there but unread: a read refused by the system (writes still possible), or bytes of `CORRUPT`."""
    import pathlib
    path = s.root / "reads" / "window.json"
    if how == "unreadable":
        read = pathlib.Path.read_bytes

        def denied(self, *a, **k):
            if self.name == "window.json":
                raise PermissionError(13, "Permission denied", str(self))
            return read(self, *a, **k)
        monkeypatch.setattr(pathlib.Path, "read_bytes", denied)
        return lambda: path.stat().st_mtime_ns
    path.write_bytes(CORRUPT[how])
    return path.read_bytes


@pytest.mark.parametrize("how", ("unreadable", *CORRUPT))
def test_a_shared_minute_unread_refuses_entries_never_written_over_an_exit_still_sent(s, how, monkeypatch):
    """Codex adversarial reviews of c63cc94f and ca138579, [high]: the shared minute's file unreadable or corrupt was read
    as an empty minute — a reservation admitted, the window overwritten (330 shown for 1 100 spent) —, or its bytes or rows
    raised past the exits' fallback (an exit not sent). There but unread: an entry refused at its press, nothing sent,
    the window as it was; a close still read and sent, counted in the day's ledger alone."""
    others(s, orders=770)
    state = _unread(s, how, monkeypatch)
    before, sent = state(), len(s.hl_.sent)
    status, out = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": "c" * 32,
                                            "price": None})[:2]
    assert status != 200 and own(s).sequence() is None and len(s.hl_.sent) == sent
    assert state() == before                                            # never written over
    s.hl_.position, s.hl_.entry = D("2"), D("10.5")                     # an exit, the minute still unread
    assert run(s, "close")[1] == {"done": True, "say": "Closed"} and s.hl_.position == 0
    assert state() == before


def test_a_shared_minute_never_written_is_an_empty_one(s):
    """The window's file never written: an empty minute, the entry placed as ever."""
    others(s, orders=770)
    (s.root / "reads" / "window.json").unlink()
    assert run(s, "enter", gid="c" * 32) == (200, {"done": True, "say": None}) and s.hl_.position == D("1.5")


@pytest.mark.parametrize("how", ("unreadable", *CORRUPT))
def test_an_entry_s_step_drawn_on_a_minute_unread_is_refused_its_protections_removed(s, how, monkeypatch):
    """After its press, the minute unread: the entry's next draw refused (fail closed) — not sent, its protections
    removed by its exits, which go on; the window as it was."""
    assert step(s, "enter")[0] == 200 and step(s, "enter")[0] == 200                       # protections rest
    state = _unread(s, how, monkeypatch)
    before = state()
    status, out = run(s, "enter", gid="c" * 32)
    assert out["done"] and out["say"].startswith("Busy") and _no_entry_sent(s) and s.hl_.resting == {}
    assert state() == before


@pytest.mark.parametrize("how", ("unreadable", *CORRUPT))
def test_a_minute_unread_holds_the_pass_and_the_pages_back_and_counts_never_write_over_it(tmp_path, how, monkeypatch):
    """The same family on `main`'s own readers: the pass under its ceiling and a page under the line refused while the
    minute is unread; an exit's read and a count written to the ledger only — the window never rewritten."""
    import types
    t = [1_800_000_000.0]
    b = B.Budget(tmp_path, clock=lambda: t[0])
    b.count(10)
    state = _unread(types.SimpleNamespace(root=tmp_path), how, monkeypatch)
    before = state()
    passing = cd.pacer_for(tmp_path, "markets-facts", clock=lambda: t[0], budget_per_min=600, share=B.PASS)
    assert passing._try(20) is not None
    with B.background(), pytest.raises(B.Yielded):
        b.spend(2)
    b.spend(4, urgent=True)                                 # an exit's: counted, never refused
    b.count(3)
    assert state() == before
    ledger = [json.loads(x) for f in b.folder.glob("reads-*.jsonl") for x in f.read_text().splitlines()]
    assert [x["w"] for x in ledger][-2:] == [4, 3]


@pytest.mark.parametrize("writer", ("take", "reserve"))
def test_finite_rows_summing_past_any_number_are_an_unread_minute(s, writer):
    """Codex adversarial review of acd6b511, [medium] (its reproduction): finite rows whose sum overflows — two weights
    of −1e308, two claims' targets of 1e308 — gave NaN totals, `take(330, 800)` and `reserve` admitted, the window
    rewritten. Every spend bounded (SPEND_CAP, SPEND_SPAN_S) and the total checked: an unread minute — the capped writer
    refused, the window as it was; an exit still read and sent."""
    path = s.root / "reads" / "window.json"
    now = s.clock_()
    path.write_text(json.dumps([[now, -1e308, "orders"], [now, -1e308, "orders"], [now, 0, "orders", "a" * 16, 1e308],
                                [now, 0, "orders", "b" * 16, 1e308]]))
    before = path.read_bytes()
    pacer = cd.SharedPacer(s.root / "reads", "orders", clock=s.clock_)
    if writer == "take":
        assert pacer.take(330, 800) is not None
    else:
        with pytest.raises(cd.Unreadable):
            pacer.reserve("c" * 16, 330, 800)
    assert path.read_bytes() == before
    s.hl_.position, s.hl_.entry = D("2"), D("10.5")
    assert run(s, "close")[1] == {"done": True, "say": "Closed"} and s.hl_.position == 0
    assert path.read_bytes() == before


def test_a_window_left_by_a_long_stop_is_an_old_minute_never_an_unread_one(s):
    """Automated security review of fd76a6f6, [medium]: rows older than SPEND_SPAN_S read as corrupt — after a stop of
    three days every capped writer refused and the window, never rewritten, kept them forever. Past rows have only left
    the minute: an entry's reservation admitted, the window pruned; a row far in the future stays unread."""
    path = s.root / "reads" / "window.json"
    now = s.clock_()
    path.write_text(json.dumps([[now - 3 * 86_400, 700, "orders"], [now - 3 * 86_400, 0, "orders", "a" * 16, 300]]))
    pacer = cd.SharedPacer(s.root / "reads", "orders", clock=s.clock_)
    assert pacer.take(330, 800) is None
    assert [r[1] for r in json.loads(path.read_text())] == [330]
    path.write_text(json.dumps([[now + 3 * 86_400, 20, "orders"]]))
    before = path.read_bytes()
    assert pacer.take(330, 800) is not None
    assert path.read_bytes() == before


# -- « MODIFY ORDER » ON A RESTING LIMIT AND THE READ BUDGET (Testnet session of 2026-11-23, 08:05:22–08:06:35: an entry
# -- placed, then « Modify order » 25 s later — its first step, the limit, relayed; its second, the attached Target, read
# -- at the entries' line and refused « Busy » six times, its sequence kept live by each ask, « Cancel » refused
# -- « One order at a time » for 50 s; the Target left at 2.5 for a limit of 3) -------------------------------------

class ReadingLimitDesk(ReadingDesk):
    """The desk reading as the real one, its ticket a resting limit (`tests/test_orders_limit.LIMIT`)."""

    def entry_plan(self, coin, quote):
        from tests.test_orders_limit import LIMIT
        return (dict(LIMIT), "") if quote == "q1" else (None, "New figures — confirm again.")


def _resting_limit(s, risk=None):
    """A limit placed — 1.5 at 10.2, its stop 10, its Target 12 attached — its reads gone from the minute; `risk` the risk
    its record keeps, when another than the ticket's."""
    s.desk = ReadingLimitDesk(s)
    assert run(s, "enter", gid="c" * 32) == (200, {"done": True, "say": None})
    if risk is not None:
        own(s).set_opened("AVAX", dict(own(s).opened("AVAX"), risk=risk))
    s.clock_.t += 61
    s.hl_.sent.clear()


def _cancelled_phase(s, gid, key="stop", price="10.1"):
    """« Modify order » pressed, its cancel's two steps — the limit's rest, then its stop — relayed: the placement next."""
    from tests.test_orders_manage import go
    for _ in range(2):
        status, r = go(s, "modify", key=key, price=price, gid=gid)
        assert status == 200 and r.get("id"), r
    seq = own(s).sequence()
    assert seq["kind"] == "entry" and seq.get("replaces") and seq.get("rsv"), seq
    assert not [v for v in s.hl_.resting.values() if "orig" in v]


def _sizes(s):
    """The limit resting and its attached Target, their sizes."""
    lim = next(v for v in s.hl_.resting.values() if "orig" in v)
    (tp,) = [v for v in s.hl_.resting.values() if v.get("tpsl") == "tp"]
    return D(lim["sz"]), D(tp["sz"])


def test_a_limits_change_target_step_is_never_refused_at_the_line(s):
    """THE SESSION'S CHANGE, REPLAYED (lines 88–89 of its log: its second step read at the entries' line, refused): the
    limit moved to 10.1 — cancelled, then placed again at 3 with its Target attached; the minute at the entries' line
    once its cancel landed — its placement drawn from the reservation of its press, never refused: « Order updated »,
    the Target at the limit's size."""
    from tests.test_orders_manage import play
    _resting_limit(s)
    raised, gid = _busy_watch(s), "d" * 32
    _cancelled_phase(s, gid, key="entry", price="10.1")
    others(s, orders=B.MINUTE - B.RESERVE - 5 - window(s))
    assert play(s, "modify", key="entry", price="10.1", gid=gid) == (200, {"done": True, "say": "Order updated"})
    assert _sizes(s) == (D(3), D(3)) and raised == []


def test_a_move_stop_press_is_never_refused_at_the_line(s):
    """« Move stop » on a position, the minute at the entries' line: its press is an exit's, never refused « Busy » — a
    guard (Fable's design of 2026-11-23, §1.3, feared its press read as an entry's: its gesture is `move_stop`, never
    `modify`, and passes today)."""
    assert run(s, "enter", gid="c" * 32) == (200, {"done": True, "say": None})
    s.clock_.t += 61
    others(s, orders=B.MINUTE - B.RESERVE - window(s))
    status, x = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "move_stop", "gid": "e" * 32, "price": "10.2"})[:2]
    assert status == 200 and x.get("id"), x


@pytest.mark.parametrize("at", ("fetch", "prepare"))
def test_a_change_refused_past_its_reservation_ends_and_is_said(s, at):
    """A PLACEMENT THE BUDGET REFUSES AFTER ITS CANCEL LANDED: no order of the change left, said (the session's « not given
    → asked again »; Codex adversarial reviews of 8c38d1d7 and 8204fb1b: a change stopped half-way, its Target sized for
    another order). Its cancel relayed, what it reserved gone and the minute at the line: its placement's step refused at
    its signer's fetch or at its preparation — nothing in flight —, undone: « Cancelled — not placed again » and the
    wait; the next ask told so."""
    from tests.test_orders_manage import play
    _resting_limit(s, risk="0.45")
    gid = "d" * 32
    _cancelled_phase(s, gid)
    s.budget.release(own(s).sequence().get("rsv"))
    others(s, orders=B.MINUTE - B.RESERVE - 5 - window(s))
    x = s.pending_.pop(gid)
    if at == "fetch":
        assert fetch(s, x["id"])[0] == 404
        status, out = play(s, "modify", key="stop", price="10.1", gid=gid)
    else:
        status, out = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "modify", "key": "stop", "price": "10.1",
                                                "gid": gid})[:2]
        assert fetch(s, x["id"])[0] == 404
    assert status == 200 and out.get("done") and out["say"].startswith("Cancelled — not placed again · Busy — try again"), out
    assert own(s).sequence() is None and s.hl_.resting == {} and own(s).opened("AVAX") is None
    assert call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "modify", "key": "stop", "price": "10.1",
                                     "gid": gid})[:2] == (200, out)


def _steps_a_minute_apart(s, gesture, gid, **body):
    """THE GESTURE'S STEPS PLAYED SLOWLY, EACH WITHIN ITS OWN LIFE (25 s), THE WHOLE PAST A MINUTE (Codex adversarial
    review of 8c38d1d7): its press, then each step fetched and relayed about 20 s after it was prepared — the
    reservation's claim older than 60 s by the last one. Every `Busy` raised kept."""
    raised = _busy_watch(s)
    status, x = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": gesture, "gid": gid, **body})[:2]
    assert status == 200 and x.get("id") and own(s).sequence().get("rsv"), x
    t0 = s.clock_.t
    for _ in range(6):
        s.clock_.t += 21
        assert fetch(s, x["id"])[0] == 200, (s.clock_.t - t0, raised)
        status, r = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[:2]
        if r.get("done"):
            return r, s.clock_.t - t0, raised
        assert status == 200 and r.get("id"), r
        x = r
    raise AssertionError("no end")


def test_a_limits_change_keeps_its_reservation_across_its_steps_past_a_minute(s):
    """THE CHANGE'S RESERVATION RENEWED AT EACH OF ITS STEPS, WHILE IT LIVES (Codex adversarial review of 8c38d1d7: drawn
    from, never renewed, it left the minute 60 s after the press — a later step's draw refused « Busy » on an empty
    minute): its cancel's and its placement's steps a minute and more apart, nothing else reading — « Order updated »,
    the limit and its Target the same size."""
    _resting_limit(s, risk="0.45")
    r, took, raised = _steps_a_minute_apart(s, "modify", "d" * 32, key="stop", price="10.1")
    assert took > 60 and r == {"done": True, "say": "Order updated"} and raised == []
    assert _sizes(s) == (D("4.5"), D("4.5"))


def test_an_entry_keeps_its_reservation_across_its_steps_past_a_minute(s):
    """THE SAME HOLE IN « PLACE ORDER » (#1492's reservation): its leverage, protections and entry each relayed about
    20 s after they were prepared — its entry's checks drawn past 60 s after its press, placed, never « Busy »."""
    r, took, raised = _steps_a_minute_apart(s, "enter", "c" * 32, quote="q1", price=None)
    assert took > 60 and r == {"done": True, "say": None} and raised == []
    assert s.hl_.position == D("1.5") and len(s.hl_.resting) == 2


def test_a_lease_is_bounded_by_its_sequence_s_own_life(s):
    """A RESERVATION RENEWED ONLY WITHIN ITS SEQUENCE'S BOUNDED LIFE (`relay.LEASE_MS`): a client asking its step again
    and again never holds the entries' room for ever — past it, renewed no more, it leaves the minute."""
    _resting_limit(s)
    gid = "d" * 32
    status, x = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "modify", "key": "entry", "price": "10.1",
                                          "gid": gid})[:2]
    rid = own(s).sequence()["rsv"]
    t0 = s.clock_.t
    while s.clock_.t - t0 < RL.LEASE_MS / 1000 + 61:
        s.clock_.t += 20
        call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "modify", "key": "entry", "price": "10.1", "gid": gid})
    assert not [r for r in _reservations(s) if r[3] == rid]


CHANGES = {"the limit moved": ("entry", "10.1", None), "the stop moved, the risk kept larger": ("stop", "10.1", "0.45")}


@pytest.mark.parametrize("change", CHANGES)
def test_a_limits_change_reserves_at_its_press(s, change):
    """« MODIFY ORDER » RESERVES ITS PLACEMENT AT ITS PRESS, AS « PLACE ORDER » DOES (Fable's design of 2026-11-23, A2;
    the session's change admitted read by read against a minute its own entry had just filled): admitted at its press,
    the minute then filled to the entries' line by others — its cancel and its placement never « Busy », « Order
    updated »; its reservation given back at its end."""
    from tests.test_orders_manage import play
    key, price, risk = CHANGES[change]
    _resting_limit(s, risk=risk)
    raised, gid = _busy_watch(s), "d" * 32
    others(s, orders=100)
    status, x = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "modify", "key": key, "price": price,
                                          "gid": gid})[:2]
    assert status == 200 and x.get("id"), x
    assert own(s).sequence().get("rsv") and _reservations(s)
    s.pending_ = {gid: x}
    others(s, orders=B.MINUTE - B.RESERVE - window(s))
    assert play(s, "modify", key=key, price=price, gid=gid) == (200, {"done": True, "say": "Order updated"})
    assert raised == [] and _reservations(s) == [] and own(s).sequence() is None


def test_a_limits_change_without_room_waits_in_the_queue_nothing_read(s):
    """No room for its reservation within PRESS_WAIT_S: TOLD TO WAIT IN THE ENTRIES' QUEUE (Vincent's Testnet journey of
    2026-11-24 12:47:30: « Busy — try again in 48 s » before), nothing of the account read, nothing begun, nothing
    written in the minute but its ticket — never refused between two of its reads."""
    _resting_limit(s)
    s.perp_dexes()                                          # the builders' dexes, kept an hour
    s.reads_.clear()
    others(s, orders=B.MINUTE - B.RESERVE - 10 - window(s))
    before = window(s)
    status, out = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "modify", "key": "entry", "price": "10.1",
                                            "gid": "d" * 32})[:2]
    assert status == 200 and 1000 <= out["wait"] <= B.WAIT_ASK_S * 1000, out
    assert s.reads_ == [] and own(s).sequence() is None and _reservations(s) == [] and window(s) == before
    assert list(_queue(s)) == [A]


def test_no_wait_under_a_changes_draw(s):
    """A PLACEMENT DRAWS, IT NEVER WAITS (rule 3 of the entry's design, reused): its cancel landed, its reservation gone and
    the minute full at its next step's fetch — refused at once, undone, said; the budget's wait never called."""
    _resting_limit(s)
    gid = "d" * 32
    _cancelled_phase(s, gid, key="entry", price="10.1")
    s.budget.release(own(s).sequence()["rsv"])
    others(s, orders=B.MINUTE - window(s))

    def never(dt):
        raise AssertionError(f"a wait of {dt} s under a change's draw")
    s.budget.sleep = never
    x = s.pending_.pop(gid)
    assert fetch(s, x["id"])[0] == 404
    done, say = own(s).ended(gid)
    assert done and say.startswith("Cancelled — not placed again · Busy") and s.hl_.resting == {}


def test_a_target_only_change_of_a_limit_is_a_protection_at_its_press(s):
    """« Modify order » on the Target alone changes nothing that can fill: its press an exit's, nothing reserved — never
    « Busy » at the entries' line."""
    from tests.test_orders_manage import play
    _resting_limit(s)
    others(s, orders=B.MINUTE - B.RESERVE - window(s))
    assert play(s, "modify", key="target", price="12.5", gid="d" * 32) == (200, {"done": True, "say": "Order updated"})




def test_a_lease_is_bounded_by_its_press_across_the_cancel_to_placement_handoff(s):
    """CODEX ADVERSARIAL REVIEW OF 498e828a (medium): the placement begun after a slow cancel took the current time as its
    own, and the lease bound restarted — renewed past the original press's bound. The bound is the press's, carried
    across the handoff: the cancel asked again for 150 s, then the placement asked again and again — its reservation
    never renewed past LEASE_MS after the press; gone from the minute 60 s after."""
    from tests.test_orders_manage import go
    _resting_limit(s)
    gid = "d" * 32
    body = {"coin": "AVAX", "gesture": "modify", "key": "entry", "price": "10.1", "gid": gid}
    status, x = call(s, RL.PREPARE_PATH, body)[:2]
    rid, t0 = own(s).sequence()["rsv"], s.clock_.t
    while s.clock_.t - t0 < 150:                                # its cancel's first step asked again, never given
        s.clock_.t += 20
        x = call(s, RL.PREPARE_PATH, body)[1]
    s.pending_ = {gid: x}
    for _ in range(2):
        assert go(s, "modify", key="entry", price="10.1", gid=gid)[1].get("id")
    assert own(s).sequence().get("replaces")
    s.pending_ = {}
    while s.clock_.t - t0 < RL.LEASE_MS / 1000 + 61:
        s.clock_.t += 20
        call(s, RL.PREPARE_PATH, body)
    assert not [r for r in _reservations(s) if r[3] == rid]


@pytest.mark.parametrize("gesture", ("enter", "modify"))
def test_a_reservation_is_gone_at_its_press_s_deadline_renewed_or_not(s, gesture):
    """CODEX ADVERSARIAL REVIEW OF 556c77f6 (medium; the framing's guarantee: « une réservation n'existe plus 168 s après
    l'appui, renouvelée ou non »): the lease only bounded renewals — one at press + 167 s held the room until + 227 s.
    An absolute expiry, the press's deadline (LEASE_MS): renewed every 20 s until just before it, the reservation is
    gone from the shared minute at the deadline itself, read without any request."""
    body = {"coin": "AVAX", "gesture": gesture, "gid": "d" * 32}
    if gesture == "modify":
        _resting_limit(s)
        body.update(key="entry", price="10.1")
    else:
        body.update(quote="q1", price=None)
    t0 = s.clock_.t
    status, x = call(s, RL.PREPARE_PATH, body)[:2]
    assert status == 200 and x.get("id"), x
    rid = own(s).sequence()["rsv"]
    while s.clock_.t < t0 + RL.LEASE_MS / 1000 - 3:
        s.clock_.t = min(s.clock_.t + 20, t0 + RL.LEASE_MS / 1000 - 1)     # its step asked again, never given
        call(s, RL.PREPARE_PATH, body)
    assert [r for r in _reservations(s) if r[3] == rid]                    # renewed: still held just before
    s.clock_.t = t0 + RL.LEASE_MS / 1000 + 0.01
    assert not [r for r in _reservations(s) if r[3] == rid]


def test_one_waiting_claim_an_account_a_second_press_replaces_it(s):
    """Automated security review of the patient press (MEDIUM): an account's tabs kept several claims queued, each holding
    the others back. One ticket an account: a second press of it, another gesture, replaces its target, keeps its rank."""
    s.perp_dexes()
    others(s, orders=B.MINUTE - B.RESERVE - 100)
    ranks = []
    for gid in ("c" * 32, "d" * 32):
        status, out = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": gid,
                                                "price": None})[:2]
        assert status == 200 and out["wait"] <= B.WAIT_ASK_S * 1000, out
        ranks.append(_queue(s)[A][1])
        s.clock_.t += 1
    #: ONE TICKET AN ACCOUNT, NOTHING WRITTEN: the second gesture replaced the first's, its rank kept
    assert list(_queue(s)) == [A] and ranks[0] == ranks[1] and _reservations(s) == []


def test_an_abandoned_waiting_claim_stops_holding_others_back_within_its_lapse(s):
    """The same review: a ticket its page no longer asks for disappears — TICKET_LIFE_S after its last ask, far within
    the minute —, nothing to give back: another account's entry finds its room."""
    s.perp_dexes()
    others(s, orders=B.MINUTE - B.RESERVE - 100)
    before = B.MINUTE - B.RESERVE - sum(x[1] for x in s.budget.pacer._minute(s.clock_()))
    status, out = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": "c" * 32,
                                            "price": None})[:2]
    assert status == 200 and out["wait"] and _reservations(s) == [] and list(_queue(s)) == [A]
    s.clock_.t += cd.TICKET_LIFE_S + 1
    assert [x for x in s.budget.pacer._minute(s.clock_()) if len(x) > 3] == [] and _queue(s) == {}
    room = B.MINUTE - B.RESERVE - sum(x[1] for x in s.budget.pacer._minute(s.clock_()))
    assert room == before > 0 and s.budget.pacer.reserve("other", room, B.MINUTE - B.RESERVE, 0.0) is None
