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
    others(s, passed=200, pages=100, orders=60)
    raised = _busy_watch(s)
    assert step(s, "enter")[0] == 200                       # the press, the leverage
    assert step(s, "enter")[0] == 200                       # the protections
    others(s, passed=100, pages=50, orders=105)             # ≈ 615 from others, the gesture's own besides
    assert window(s) >= 615
    status, out = run(s, "enter", gid="c" * 32)
    assert (status, out) == (200, {"done": True, "say": None}), out
    assert s.hl_.position == D("1.5") and len(s.hl_.resting) == 2 and raised == []


def _discovery(s) -> int:
    """What the pause's first reads at the press cost, before its reservation (`_press_discovery`): Testnet's fills and
    funding, no rows, 40; Mainnet every dex's state, 2 each."""
    names = s.perp_dexes()
    return 40 if names is None else 2 * (1 + len(names))


def _reserved(s, n=0, fills=0, funding=0) -> int:
    """What a press on AVAX reserves: its `n` builders' dexes, the rows its discovery read (Testnet's path)."""
    import math
    names, base = s.perp_dexes(), RL.ENTRY_RESERVE + RL.ASKED_AGAIN
    if names is not None:
        return base + RL.PAUSE_PER_DEX * len(names) + RL.PAUSE_HELD * n
    return base + RL.PAUSE_BOOKS * n + RL.CHECKS_AFTER * (
        40 + math.ceil((fills + RL.ROWS_MORE) / 20) + math.ceil((funding + RL.ROWS_MORE) / 20))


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


def test_a_press_without_room_for_longer_is_said_busy_at_once_nothing_read_nothing_kept(s):
    """No room within PRESS_WAIT_S: « Busy », said at once with its wait — nothing of the account read, nothing begun,
    nothing kept in the minute."""
    s.perp_dexes()                                          # the builders' dexes, kept an hour (`_entry_reserve`)
    s.reads_.clear()
    others(s, orders=B.MINUTE - B.RESERVE - 100)
    before, t0 = window(s), s.clock_.t
    status, out = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": "c" * 32,
                                            "price": None})[:2]
    assert status == 409 and out["say"] == "Busy — try again in 60 s" and s.clock_.t == t0
    #: ONLY THE PAUSE'S FIRST READS, AT THE LINE (`_press_discovery`: Mainnet every dex's state; Testnet's refused there)
    assert set(s.reads_) <= {"clearinghouseState"} and own(s).sequence() is None and _reservations(s) == []
    assert window(s) == before + 2 * len(s.reads_)


def _ledger(s) -> list:
    return [json.loads(x) for f in sorted((s.root / "reads").glob("reads-*.jsonl")) for x in f.read_text().splitlines()]


def test_the_reservation_is_given_back_when_the_entry_ends_and_written_only_while_it_runs(s):
    """Written at the press, owned by the sequence (`rsv`), drawn by its steps; placed, what it did not use leaves the
    minute at once — the minute then holds what the entry read and sent, no more, as the ledger says it."""
    raised, first = _busy_watch(s), len(_ledger(s))
    assert step(s, "enter")[0] == 200
    seq = own(s).sequence()
    (rsv,) = _reservations(s)
    assert seq["rsv"] == rsv[3] and 0 < rsv[1] < _reserved(s)      # drawn by its press already
    assert run(s, "enter", gid="c" * 32) == (200, {"done": True, "say": None})
    assert _reservations(s) == [] and own(s).sequence() is None and raised == []
    assert window(s) == sum(x["w"] for x in _ledger(s)[first:])          # the ledger and the minute agree
    #: ITS PERPDEXS, READ ONCE AN HOUR, AND TESTNET'S DISCOVERY AT ITS PRESS (`_press_discovery`), BESIDE IT
    assert window(s) <= _reserved(s) + 20 + _discovery(s)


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
    assert sorted([first[0], answers[0][0]]) == [200, 409], (first, answers)
    assert {RL.ONE_AT_A_TIME} == {x[1]["say"] for x in (first, answers[0]) if x[0] == 409}
    (rsv,) = _reservations(s)
    assert rsv[3] == own(s).sequence()["rsv"]


def test_another_account_never_draws_from_an_account_s_reservation(s, monkeypatch):
    """Two accounts: each its own reservation, under its own id kept in its own state — the other's reads never take from
    it."""
    from openinterests.orders import state as ST
    monkeypatch.setattr(RL, "ASKED_AGAIN", 0)                # both within the line at once
    assert step(s, "enter")[0] == 200
    (mine,) = _reservations(s)
    other = ST.State(s.root, ACCOUNT_B, "testnet")
    other.set_agent({"address": "0x" + "e5" * 20, "valid_until": 2 ** 62})
    s.desk.account = ACCOUNT_B
    call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": "d" * 32, "price": None},
         who="B")
    got = {x[3]: x[1] for x in _reservations(s)}
    assert got[mine[3]] == mine[1] and other.sequence()["rsv"] != mine[3]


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
    Draws are bounded by the reservation: past it, an entry's read is admitted at the entries' line as any other —
    refused there, its sequence untouched. The minute held at the line by others, looping « prepare » never takes it past."""
    assert step(s, "enter")[0] == 200                       # the press, its leverage set: its protections next
    others(s, orders=B.MINUTE - B.RESERVE - window(s))
    line, refused = B.MINUTE - B.RESERVE, 0
    for _ in range(200):
        status, out = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": "c" * 32,
                                                "price": None})[:2]
        refused += status == 409 and out["say"].startswith("Busy")
        assert window(s) <= line
    assert refused and s.hl_.sent[-1]["action"]["type"] == "updateLeverage" and own(s).sequence()["step"] == "protect"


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
        others(s, orders=B.MINUTE - B.RESERVE - window(s) - _reserved(s) - _discovery(s))  # the line, all of it in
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


def _lone_leverage(s) -> int:
    """« Place order »'s first leverage set outside any sequence (`Trading._prepare` without a gesture), its weight."""
    before = window(s)
    x = call(s, RL.PREPARE_PATH, {"coin": "AVAX"})[1]
    assert fetch(s, x["id"])[0] == 200
    assert call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1] == {"ok": True}
    return window(s) - before


def test_the_reservation_covers_a_whole_entry_and_fits_beside_the_shares(s):
    """SIZED BY MEASUREMENT: a whole « Place order » — its leverage set, on this path's pause — draws nothing beyond its
    reservation; and the reservation fits under the entries' line beside the hourly pass's and the pages' whole shares
    (a lone user's ticket reads are a page's, `web_decide.PAGE_ROUTES`), with the room left said."""
    s.perp_dexes()
    reserved, before = _reserved(s), window(s)
    beyond = []
    draw = cd.SharedPacer.draw

    def watched(self, rid, w, ceiling=None):
        mine = [x for x in json.loads(self.window.read_text()) if len(x) > 3 and x[3] == rid]
        beyond.append(max(0, w - (mine[0][1] if mine else 0)))
        return draw(self, rid, w, ceiling)
    cd.SharedPacer.draw = watched
    try:
        assert run(s, "enter", gid="c" * 32) == (200, {"done": True, "say": None})
    finally:
        cd.SharedPacer.draw = draw
    spent = window(s) - before - _discovery(s)
    assert sum(beyond) == 0 and spent <= reserved, (spent, reserved)
    #: BESIDE THE PASS'S AND THE PAGES' WHOLE SHARES: Mainnet (11 dexes) 336 fits; Testnet's discovery at the press and
    #: its 354 pass the line by 44 — what its press waits for (`test_a_lone_user_s_worst_minute_waits_at_its_press`)
    over = B.PASS + B.PAGES + _discovery(s) + reserved - (B.MINUTE - B.RESERVE)
    assert over == (44 if s.path_ == "testnet" else -12) and over <= 7.5 * B.PRESS_WAIT_S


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


def _builders(s, n):
    """The account's fills name `n` builders' dexes (`dx0`…), each its state flat and no order there."""
    info, names = s.hl_.info, {f"dx{i}" for i in range(n)}

    def answer(body):
        if body.get("dex") in names:
            s.reads_.append(body["type"] + "@builder")
            return {"withdrawable": "0", "assetPositions": []} if body["type"] == "clearinghouseState" else []
        got = info(body)
        return got + [{"coin": f"{d}:FOO", "px": "5", "sz": "1"} for d in sorted(names)] \
            if body["type"] == "userFillsByTime" else got
    s.hl_.info = answer


@pytest.mark.parametrize("near", (False, True))
@pytest.mark.parametrize("n", (1, 7, 8, 16))
def test_the_reservation_is_sized_on_the_dexes_its_fills_found_never_busy_after_the_press(s, n, near):
    """Codex adversarial review of 19d36b7e, [medium]: on Testnet's path a flat reservation, the account's dexes read
    at the press and at the entry's checks (2 + 20 each, sixteen supported: 704) — its reservation spent, « Busy » after
    its protections were placed. The discovery read first, the reservation grown by its dexes' own cost; past what the
    entries' line can ever admit, refused at the press — nothing placed. The minute empty, or at the line with it: never
    « Busy » after the press."""
    if s.path_ != "testnet":
        pytest.skip("the discovery is Testnet's path")
    _builders(s, n)
    import math
    raised, cost = _busy_watch(s), _reserved(s, n, fills=n)                  # its fills name its n dexes
    if near and cost <= B.MINUTE - B.RESERVE:
        others(s, orders=B.MINUTE - B.RESERVE - window(s) - cost - _discovery(s) - math.ceil(n / 20))  # at the line
    status, out = run(s, "enter", gid="c" * 32)
    if cost <= B.MINUTE - B.RESERVE:
        assert (status, out) == (200, {"done": True, "say": None}) and s.hl_.position == D("1.5")
        assert s.reads_.count("frontendOpenOrders@builder") == 3 * n
    else:
        assert (status, out) == (502, {"say": "Unavailable.", "unknown": False}) and s.hl_.sent == []
        assert own(s).sequence() is None and _reservations(s) == []
    assert raised == []


@pytest.mark.parametrize("leverage", (True, False))
def test_a_lone_user_s_worst_minute_waits_at_its_press(s, leverage):
    """Codex adversarial reviews of 19d36b7e and 07901860 (the fit, no share touched): the hourly pass and the pages at
    their whole shares, their reads spread over the minute as they are made, perhaps the user's own first leverage set
    just before (81) — its reservation then passes the line. Its press claims what fits, holds the pass (its ceiling of
    600) and the pages (the line, beyond what it still needs) back while it waits, takes what leaves (7.5 a second):
    admitted within PRESS_WAIT_S and placed, never « Busy » after its press. MEASURED LIMIT: Testnet's path with its
    leverage set in the same minute passes the line by 145 — 19 s at that rate, past PRESS_WAIT_S: « Busy » at its press,
    nothing placed (only while the hourly pass reads, :20–:50)."""
    s.perp_dexes()
    now, cd_ = s.clock_(), cd.pacer_for(s.root, "markets-facts", clock=s.clock_)
    for i in range(15):                                     # a spend every 4 s, the oldest leaving in 2 s
        cd_.take(20, 1 << 62, at=now - 58 + 4 * i)
        cd.SharedPacer(s.root / "reads", "pages", clock=s.clock_).take(10, 1 << 62, at=now - 57 + 4 * i, shared=False)
    if leverage:
        assert _lone_leverage(s) == 81
    over = window(s) + _discovery(s) + _reserved(s) - (B.MINUTE - B.RESERVE)
    assert over > 0
    passing = cd.pacer_for(s.root, "markets-facts", clock=s.clock_, budget_per_min=600, share=B.PASS)
    page, admitted, sleep = B.Budget(s.root, clock=s.clock_), [], s.budget.sleep

    def meanwhile(dt):                                      # the pass and a page ask while the press waits
        sleep(dt)
        admitted.append(("pass", passing._try(20) is None))
        with B.background():
            try:
                page.spend(2)
                admitted.append(("page", True))
            except B.Yielded:
                pass
    s.budget.sleep, raised, t0 = meanwhile, _busy_watch(s), s.clock_.t
    if s.path_ == "testnet" and leverage:
        assert over == 145
        status, out = call(s, RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": "c" * 32,
                                                "price": None})[:2]
        assert status == 409 and out["say"].startswith("Busy") and own(s).sequence() is None
        assert _reservations(s) == [] and [p["action"]["type"] for p in s.hl_.sent] == ["updateLeverage"]
        return
    assert run(s, "enter", gid="c" * 32) == (200, {"done": True, "say": None})
    #: THE PASS NEVER READS WHILE THE PRESS WAITS; A PAGE ONLY WITH WHAT THE PRESS NO LONGER NEEDS
    assert 0 < s.clock_.t - t0 <= B.PRESS_WAIT_S and raised == [] and ("pass", True) not in admitted, admitted
    assert s.hl_.position == D("1.5")


@pytest.mark.parametrize("before", (0, 485))
def test_near_cap_discovery_answers_are_reserved_never_busy_after_the_press(s, before):
    """Codex adversarial review of 07901860, [medium]: the discovery reserved 45 but cost 40 and up to 125 for valid
    answers below the caps — 1 999 fills, 499 funding rows, 485 in the minute: admitted, protections placed, then « Busy »
    at the entry, its protections removed. The press's discovery is read at the line, its answers' most held until
    answered; the reservation sized on the rows it read, for the entry's two checks that read it again: placed when the
    minute holds it all, else « Busy » at the press — nothing placed, never after."""
    if s.path_ != "testnet":
        pytest.skip("the discovery is Testnet's path")
    info = s.hl_.info

    def heavy(body):
        got = info(body)
        if body["type"] == "userFillsByTime" and body["startTime"] % RL.HOUR_MS == 0:      # the pause's, not the entry's
            return got + [{"coin": "BTC", "px": "1", "sz": "1"}] * 1998
        return [{"delta": {"coin": "BTC"}}] * 499 if body["type"] == "userFunding" else got
    s.hl_.info = heavy
    s.perp_dexes()
    others(s, orders=max(0, before - window(s)))            # the minute at `before`, its perpDexs in
    raised = _busy_watch(s)
    status, out = run(s, "enter", gid="c" * 32)
    if before == 0:
        assert (status, out) == (200, {"done": True, "say": None}) and s.hl_.position == D("1.5") and raised == []
    else:
        assert status == 409 and out["say"].startswith("Busy") and s.hl_.sent == [] and own(s).sequence() is None
        assert _reservations(s) == []


def _held_elsewhere(s, n):
    """Positions held on `n` builders' dexes (`mx0`…), opened elsewhere — in Hyperliquid's own app —, each its own stop
    resting as the position's: never in the account's state here."""
    info, names = s.hl_.info, {f"mx{i}" for i in range(n)}

    def answer(body):
        dex = body.get("dex")
        if dex in names:
            s.reads_.append(body["type"] + "@held")
            if body["type"] == "clearinghouseState":
                return {"withdrawable": "0", "assetPositions": [{"type": "oneWay", "position": {
                    "coin": f"{dex}:FOO", "szi": "1", "entryPx": "5"}}]}
            return [{"coin": f"{dex}:FOO", "oid": 9, "cloid": None, "side": "A", "limitPx": "4", "sz": "0.0",
                     "isTrigger": True, "isPositionTpsl": True, "reduceOnly": True, "orderType": "Stop Market",
                     "triggerPx": "4", "timestamp": 0}]
        return info(body)
    s.hl_.info = answer


@pytest.mark.parametrize("near", (False, True))
def test_positions_held_elsewhere_on_several_dexes_are_reserved_never_busy_after_the_press(s, near):
    """Codex adversarial review of 674b3bd4, [medium] (Mainnet): the reservation counted the orders of the dexes the
    account trades HERE only — positions opened in Hyperliquid's own app, a common case, had their orders read at each of
    the entry's three checks unreserved: « Busy » at the fetch, the minute at 800. Every dex's state read at the press
    before its reservation, each dex holding a position reserved its orders: placed, never « Busy » after the press."""
    if s.path_ != "mainnet":
        pytest.skip("Mainnet's path reads every dex's state")
    _held_elsewhere(s, 3)
    s.perp_dexes()
    raised = _busy_watch(s)
    assert step(s, "enter", gid="c" * 32)[0] == 200         # the press, its reservation written
    if near:
        others(s, orders=B.MINUTE - B.RESERVE - window(s))  # then the minute at the line: the rest its reservation's
    assert run(s, "enter", gid="c" * 32) == (200, {"done": True, "say": None})
    assert s.hl_.position == D("1.5") and raised == [] and s.reads_.count("frontendOpenOrders@held") == 3 * 3


@pytest.mark.parametrize("room", ("none", "spread", "stuck"))
def test_an_account_changed_elsewhere_mid_gesture_waits_then_places_or_refuses_safely(s, room):
    """Codex adversarial review of 674b3bd4, [medium]: dexes found after the press — seven flat ones named by fills made
    elsewhere once the protections rest — read past any reservation sized at the press. Past it, the step WAITS for room
    under the entries' line (the pass and the pages held back), at most DRAW_WAIT_S, then reads ALL its checks again
    (`relay.Trading._checks`): the minute freeing, placed; never,
    refused — the entry not sent, its protections removed, said. The entry's reads never take the minute past the line:
    the exits keep their 400."""
    if s.path_ != "testnet":
        pytest.skip("the discovery is Testnet's path")
    named = [False]
    info = s.hl_.info

    def answer(body):
        got = info(body)
        if body["type"] == "userFillsByTime" and named[0]:
            return got + [{"coin": f"dx{i}:FOO", "px": "5", "sz": "1"} for i in range(7)]
        return got
    s.hl_.info = answer
    gid, line, seen = "c" * 32, B.MINUTE - B.RESERVE, []
    draw = cd.SharedPacer.draw

    def watched(self, rid, w, ceiling=None):
        got = draw(self, rid, w, ceiling)
        if ceiling is not None:
            seen.append(window(s))
        return got
    cd.SharedPacer.draw = watched
    try:
        assert step(s, "enter", gid=gid)[0] == 200 and step(s, "enter", gid=gid)[0] == 200      # protections rest
        assert len(s.hl_.resting) == 2
        named[0] = True                                     # seven dexes traded elsewhere since
        if room == "spread":                                # the minute at the line, what holds it leaving in 3 s
            cd.pacer_for(s.root, "markets-facts", clock=s.clock_).take(line - window(s), 1 << 62, at=s.clock_() - 57)
        elif room == "stuck":                               # the minute at the line for the whole minute
            others(s, orders=line - window(s))
        t0 = s.clock_.t
        status, out = run(s, "enter", gid=gid)
    finally:
        cd.SharedPacer.draw = draw
    assert max(seen) <= line                                # never past the entries' line by the entry's own
    if room == "stuck":
        assert status == 200 and out["say"].startswith("Busy") and s.hl_.position == 0 and s.hl_.resting == {}
    else:
        assert (status, out) == (200, {"done": True, "say": None}) and s.hl_.position == D("1.5")
        assert s.clock_.t - t0 <= B.DRAW_WAIT_S * 2 + 1


@pytest.mark.parametrize("meanwhile", ("the stop cancelled", "the GO ended"))
def test_a_change_during_a_step_s_wait_for_room_is_read_by_its_checks_started_again(s, meanwhile):
    """Codex adversarial review of f071a103, [high]: the wait for room resumed mid-check, on facts read before it — the
    entry's protections and leverage checked, then the pause's read waited; the stop cancelled (or the GO ended) during
    that wait, the relay sent on the earlier facts. A check read that waits is never made: every check of the step starts
    again from scratch after it (`Trading._checks`) — the change seen, the entry never sent, what it placed removed."""
    if s.path_ != "testnet":
        pytest.skip("the discovery is Testnet's path")
    from openinterests.orders import mainnet_go
    ended = [False]

    def go():
        if ended[0]:
            raise mainnet_go.NotAuthorized("the GO ended")
        return {"accounts": None, "max_order_usd": None}
    if meanwhile == "the GO ended":
        s._go = go
    named, info, line, gid = [False], s.hl_.info, B.MINUTE - B.RESERVE, "c" * 32

    def answer(body):
        got = info(body)
        if body["type"] == "userFillsByTime" and named[0]:
            return got + [{"coin": f"dx{i}:FOO", "px": "5", "sz": "1"} for i in range(7)]
        return got
    s.hl_.info = answer
    assert step(s, "enter", gid=gid)[0] == 200 and step(s, "enter", gid=gid)[0] == 200      # protections rest
    named[0] = True                                         # seven dexes traded elsewhere: its checks past its reservation
    cd.pacer_for(s.root, "markets-facts", clock=s.clock_).take(line - window(s), 1 << 62, at=s.clock_() - 57)
    sleep, waits = s.budget.sleep, []

    def during(dt):                                         # while its check waits for room
        waits.append(dt)
        if meanwhile == "the stop cancelled":
            s.hl_.resting = {k: v for k, v in s.hl_.resting.items() if v.get("tpsl") != "sl"}
        else:
            ended[0] = True
        sleep(dt)
    s.budget.sleep = during
    status, out = run(s, "enter", gid=gid)
    assert waits                                            # it did wait
    assert not any(p["action"]["type"] == "order" and p["action"].get("grouping") == "na" for p in s.hl_.sent)
    if meanwhile == "the GO ended":
        #: REFUSED BY THE GO, ITS REMOVAL DUE: « enter » itself no longer prepared once the GO ended (`_not_open`,
        #: unchanged here) — its protections removed by the next gesture, no position held
        assert (status, out) == (403, {"say": "Trading is not open."}) and s.hl_.position == 0
        assert own(s).sequence()["step"] == "unprotect"
        return
    assert status == 200 and out["done"] and out["say"] is not None and s.hl_.position == 0 and s.hl_.resting == {}
