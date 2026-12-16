"""THE MACHINE'S ONE READ BUDGET (beta Mainnet mandate §4.3: « les sorties et les protections passent avant les entrées ; à
saturation une entrée est refusée et dite, jamais une fermeture »). The simulated load of 2026-11-20 (L1, L3): the
relay's reads were counted nowhere — a close cost 177 units of Hyperliquid's 1 200 a minute, an entry 503 — and once the
minute was full every gesture failed, closes included; an answer lost cost a close the action's whole 25 s.

Every request a gesture sends is written in the machine's shared minute (`<root>/reads/`, the hourly pass's); an exit is
never refused by it, an entry is refused before the exits' reserve and said; a close reads its position and book once a
step, its orders only when flat; an answer lost is read back by the order's cloid."""
from __future__ import annotations

import json
from decimal import Decimal as D

import pytest

from openinterests.orders import budget as B, relay as RL
from openinterests.market import candles as cd
from tests.test_orders_relay import A, call, fetch, sign, t, unsettled  # noqa: F401 — the fixture
from tests.test_orders_sequences import Desk, own, run, step  # noqa: F401

#: HYPERLIQUID'S DOCUMENTED WEIGHTS (« Rate limits and user limits », read 2026-11-20), written here by hand
DOC = {"clearinghouseState": 2, "l2Book": 2, "orderStatus": 2, "spotClearinghouseState": 2, "frontendOpenOrders": 20,
       "activeAssetData": 20, "meta": 20, "userFillsByTime": 20, "userFunding": 20, "userAbstraction": 20}
CLOSE = {"coin": "AVAX", "gesture": "close", "gid": "e" * 32}
ENTER = {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": "c" * 32, "price": None}


@pytest.fixture
def s(t):  # noqa: F811
    """A signed account at Hyperliquid's real minute, every read it sends kept (its type)."""
    t.desk = Desk()
    from tests.test_orders_relay import enable
    enable(t)
    t.universe("AVAX")                                      # its markets read once a process, an hour
    t.hl_.sent.clear()
    (t.root / "reads" / "window.json").unlink()             # what enabling it read and sent, gone from the minute
    t.budget.minute = B.MINUTE
    t.budget.sleep = lambda dt: setattr(t.clock_, "t", t.clock_.t + dt)     # a wait for room is the clock's
    reads, info = [], t.hl_.info

    def kept(body):
        reads.append(body["type"])
        return info(body)
    t.hl_.info, t.reads_ = kept, reads
    return t


def window(s) -> int:
    path = s.root / "reads" / "window.json"
    return sum(x[1] for x in json.loads(path.read_text()) if x[0] > s.clock_() - 60) if path.exists() else 0


def spend(s, w) -> None:
    """The hourly pass's reads, in the same minute (`scripts/machine/markets_facts.py`)."""
    cd.pacer_for(s.root, "markets-facts", clock=s.clock_).take(w, 1 << 62)


def holding(s, size="2") -> None:
    s.hl_.position, s.hl_.entry = D(size), D("10.5")


def test_every_request_of_a_gesture_is_written_in_the_machine_s_one_minute(s):
    """L1: the relay's reads counted nowhere — the pass never saw the gestures. Each read at its documented weight, each
    action 1, in the minute the pass spends from."""
    holding(s)
    spend(s, 100)
    assert run(s, "close") == (200, {"done": True, "say": "Closed"})
    assert window(s) == 100 + sum(DOC[k] for k in s.reads_) + len(s.hl_.sent)


def test_a_close_reads_its_position_at_each_checkpoint_its_book_where_priced_its_orders_only_flat(s):
    """L1, the measure of 2026-11-20: a close read its four facts at its press, its signer's fetch, its relay and its
    read-back — 177 units. Each checkpoint reads what its decision uses (O2: no read skipped between them): its press the
    position and the book its limit is priced on, its fetch and its relay the position alone (the one confirmed), its
    read-back the position and book, its orders once flat (what the close removes), its leverage never: 33."""
    holding(s)
    assert run(s, "close") == (200, {"done": True, "say": "Closed"})
    assert sorted(s.reads_) == sorted(["clearinghouseState"] * 4 + ["l2Book"] * 2 + ["frontendOpenOrders"])
    assert window(s) == 33 and s.hl_.sent[0]["action"]["orders"][0]["r"] is True


def test_an_entry_past_the_exits_reserve_is_never_read_past_it_its_wait_said_nothing_sent(s):
    """§4.3, and framing 67's « Reprise de conception » (2026-11-24: « ni une première entrée qui se bloque elle-même »):
    the minute with no room for the entry's reservation under its line (MINUTE - RESERVE, `R0_EXACT`, written before any
    read): « Place order » told to wait, its wait said — nothing read, nothing begun, nothing sent, never a unit of the
    exits' reserve: what it claimed stays under the line."""
    s.perp_dexes()                                          # the builders' dexes, kept an hour: the network's path
    s.reads_.clear(), (s.root / "reads" / "window.json").unlink()
    spend(s, B.MINUTE - B.RESERVE - RL.R0_EXACT + 1)
    status, out = call(s, RL.PREPARE_PATH, ENTER)[:2]
    assert status == 200 and 1000 <= out["wait"] <= 60_000, out
    assert s.reads_ == [] and s.hl_.sent == [] and own(s).sequence() is None
    assert window(s) <= B.MINUTE - B.RESERVE


def test_a_close_at_the_full_minute_is_never_refused_by_the_budget(s):
    """« jamais une fermeture »: the minute full to Hyperliquid's 1 200 — the close waits for room (the clock's), at most
    EXIT_WAIT_S, and goes; never refused by us."""
    holding(s)
    spend(s, B.MINUTE)
    t0 = s.clock_.t
    assert run(s, "close") == (200, {"done": True, "say": "Closed"}) and s.hl_.position == 0
    assert s.clock_.t - t0 <= B.EXIT_WAIT_S * 4 + 1


def test_a_close_prepared_is_never_held_back_past_its_expiry_by_its_checks(s):
    """Codex adversarial review of d2d8275c: fetched with the minute full, its checks waited for room
    at its fetch and again at its relay — past its 25 s, « Expired. », nothing sent. Prepared, an exit's checks are
    counted, never waited for: it reaches Hyperliquid."""
    holding(s)
    spend(s, B.MINUTE)
    x = call(s, RL.PREPARE_PATH, CLOSE)[1]
    s.hl_.sent.clear()
    assert fetch(s, x["id"])[0] == 200
    r = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1]
    assert r == {"done": True, "say": "Closed"} and len(s.hl_.sent) == 1


def test_a_close_whose_minute_never_frees_is_sent_anyway(s):
    """Its wait bounded: the minute still full after EXIT_WAIT_S (a clock that does not move), read and sent anyway —
    only Hyperliquid may refuse it."""
    holding(s)
    spend(s, B.MINUTE)
    waits = []
    s.budget.sleep = waits.append
    assert run(s, "close") == (200, {"done": True, "say": "Closed"})
    assert 0 < sum(waits) <= B.EXIT_WAIT_S * 3 + 1e-9


def test_an_entry_begun_is_never_refused_by_the_minute_its_checks_and_sends_drawn_from_its_reservation(s):
    """Testnet, 2026-11-22 (was: « refused at its checks, what it placed removed, the minute said »): begun, its
    protections resting, the minute then filled to Hyperliquid's whole 1 200 by others — its checks and its entry drawn
    from the reservation its press wrote: placed, nothing refused by us."""
    step(s, "enter"), step(s, "enter")                       # the leverage, the protections
    assert len(s.hl_.resting) == 2
    spend(s, B.MINUTE - window(s))
    assert run(s, "enter", gid="c" * 32) == (200, {"done": True, "say": None})
    assert s.hl_.position == D("1.5") and len(s.hl_.resting) == 2


@pytest.mark.parametrize("at", ("leverage", "protect", "entry"))
def test_an_entry_s_send_is_drawn_from_its_reservation_never_past_the_line_by_its_own(s, at):
    """Codex adversarial review of f38f1cc0: the entry's checks admitted, its send counted after them — the minute filled
    between the two, the entry left past the line. Each step's send is drawn from the reservation its press wrote under
    the line: the minute filled to the line by others after its checks, it is sent — and the entry's own reads and sends,
    its reservation's, never take the minute past the line."""
    for _ in range(("leverage", "protect", "entry").index(at)):
        step(s, "enter")
    x = call(s, RL.PREPARE_PATH, ENTER)[1]
    assert x["step"] == at and fetch(s, x["id"])[0] == 200
    spend(s, B.MINUTE - B.RESERVE - window(s))              # the minute at the line after its checks
    before = len(s.hl_.sent)
    call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})
    assert len(s.hl_.sent) == before + 1 and window(s) <= B.MINUTE - B.RESERVE
    assert run(s, "enter", gid="c" * 32) == (200, {"done": True, "say": None})
    assert s.hl_.position == D("1.5") and window(s) <= B.MINUTE - B.RESERVE


def _lost_but_known(s) -> None:
    """The close's answer lost (`lose`), the order known to Hyperliquid by its cloid (`orderStatus`)."""
    s.hl_.lose, s.hl_.status = {"order"}, {}
    real = s.hl_.exchange

    def known(payload):
        for w in payload["action"].get("orders") or ():
            s.hl_.status[w.get("c")] = {"status": "order", "order": {"order": {"cloid": w.get("c")}, "status": "filled"}}
        return real(payload)
    s.hl_.exchange = known


def test_a_close_whose_answer_is_lost_is_decided_at_once_by_its_cloid(s):
    """L3: an answer lost made a close wait its action's 25 s. Its order known by its cloid (2 units): it landed, nothing
    of it can land later — decided now on the position read back."""
    holding(s)
    _lost_but_known(s)
    x = call(s, RL.PREPARE_PATH, CLOSE)[1]
    assert fetch(s, x["id"])[0] == 200
    r = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1]
    assert r == {"done": True, "say": "Closed"} and s.reads_.count("orderStatus") == 1


def test_a_close_lost_and_filled_in_part_is_never_said_closed_and_closes_the_rest(s):
    """Known by its cloid, filled in part: never « Closed » on a guess — the next close prepared for what is held."""
    holding(s)
    _lost_but_known(s)
    s.hl_.fill = D("1")
    x = call(s, RL.PREPARE_PATH, CLOSE)[1]
    assert fetch(s, x["id"])[0] == 200
    r = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1]
    assert r.get("next") and r.get("id") and s.hl_.position == 1 and not r.get("done")
    assert own(s).sequence()["step"] == "close"


def test_a_close_lost_and_unknown_by_its_cloid_waits_for_its_expiry(s):
    """« unknownOid »: not landed yet, or never — nothing decided, its expiry waited for, then read (never said done)."""
    holding(s)
    s.hl_.lose = {"order"}
    x = call(s, RL.PREPARE_PATH, CLOSE)[1]
    assert fetch(s, x["id"])[0] == 200
    r = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1]
    assert r["next"] and unsettled(r) and r.get("wait", 0) <= 26_000 and "done" not in r
    s.clock_.t += 27
    assert run(s, "close", gid="e" * 32) == (200, {"done": True, "say": "Closed"})


def test_a_ticket_is_read_as_an_entry_and_a_view_counted_never_refused(s):
    """The desk's reads (`budget.reader`): a ticket's (`low`) refused at the reserve, nothing read; any other counted."""
    seen = []
    read = s.budget.reader(lambda body: seen.append(body) or {})
    spend(s, B.MINUTE - B.RESERVE)
    with B.low(), pytest.raises(B.Busy):
        read({"type": "l2Book", "coin": "AVAX"})
    assert seen == []
    read({"type": "metaAndAssetCtxs"})
    assert len(seen) == 1 and window(s) == B.MINUTE - B.RESERVE + 20


def test_an_entry_s_read_is_admitted_with_room_for_the_most_its_answer_adds(s):
    """Codex adversarial review of d23f1241: an entry's fills admitted at 800 on their base weight, 2 000 returned — the
    minute at 900, the exits' reserve spent. Admitted only with room for Hyperliquid's cap of rows: never past the line."""
    fills = {"type": "userFillsByTime", "user": A, "startTime": 0}
    spend(s, B.MINUTE - B.RESERVE - 2 * 120 - 50)
    with B.low():
        held = [s.budget.charge([fills])[0] for _ in range(2)]            # two at once, admitted with their most
        with pytest.raises(B.Busy):
            s.budget.charge([fills])                                      # a third: no room for its most
    for h in held:
        s.budget.answered(fills, [{}] * 2000, h)                          # both answered full
    assert window(s) == B.MINUTE - B.RESERVE - 50
    with B.low():
        s.budget.charge([{"type": "clearinghouseState", "user": A}])      # a light read still fits
    assert window(s) == B.MINUTE - B.RESERVE - 48


def test_a_read_failed_keeps_its_hold(s):
    """Codex adversarial review of 748fe5c2: an answer lost after Hyperliquid weighed it — its hold given back, the minute
    read 100 less than spent. Failed, a read keeps what it held until it leaves the minute."""
    s.hl_.info = lambda body: (_ for _ in ()).throw(OSError("answer lost"))
    with B.low(), pytest.raises(OSError):
        s._read([{"type": "userFillsByTime", "user": A, "startTime": 0}])()
    assert window(s) == 120


def test_a_hold_given_back_leaves_the_minute_with_its_hold(s):
    """Codex adversarial review of 95ac611b: a hold given back a second after it was written, as a credit of its own,
    outlived it by that second — the minute read 800 where 900 had been admitted. Given back under its own instant."""
    fills = {"type": "userFillsByTime", "user": A, "startTime": 0}
    with B.low():
        hold = s.budget.charge([fills])[0]
    s.clock_.t += 1
    s.budget.answered(fills, [], hold)
    s.clock_.t += 59.5                                       # the hold gone from the minute: its credit with it
    assert window(s) == 0


def test_the_weights_are_hyperliquid_s_documented_ones():
    assert {k: B.weight({"type": k}) for k in DOC} == DOC and B.weight({"type": "userRole"}) == 60
    assert B.extra({"type": "userFillsByTime"}, [{}] * 41) == 3 and B.extra({"type": "clearinghouseState"}, {}) == 0


def test_hyperliquid_s_429_is_its_minute_full_never_an_outcome_unknown(monkeypatch):
    """The architecture review of 2026-11-20, G8: a 429 is Hyperliquid's minute full for this address — nothing done."""
    import io
    import urllib.error
    import urllib.request

    def full(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {}, io.BytesIO(b"null"))
    monkeypatch.setattr(urllib.request, "urlopen", full)
    with pytest.raises(B.RateLimited):
        RL.Hyperliquid("testnet").info({"type": "l2Book", "coin": "AVAX"})


def _full_once(s, kind):
    """Hyperliquid's minute full at the first send of `kind`: 429, nothing applied."""
    real, seen = s.hl_.exchange, []

    def once(payload):
        if payload["action"]["type"] == kind and not seen:
            seen.append(payload)
            raise B.RateLimited(1)
        return real(payload)
    s.hl_.exchange = once
    s.sleep = lambda dt: setattr(s.clock_, "t", s.clock_.t + dt)


def test_a_close_refused_by_hyperliquid_s_minute_is_sent_again_within_its_life_and_closes(s):
    holding(s)
    _full_once(s, "order")
    assert run(s, "close") == (200, {"done": True, "say": "Closed"}) and s.hl_.position == 0
    assert [p["action"]["type"] for p in s.hl_.sent] == ["order"]              # once applied: the 429 did nothing


def test_an_entry_refused_by_hyperliquid_s_minute_is_said_busy_and_the_entries_held_back(s):
    step(s, "enter"), step(s, "enter")                       # its leverage and protections placed
    _full_once(s, "order")
    status, r = step(s, "enter")
    assert status == 200 and r["wait"] > 0 and s.hl_.position == 0
    with B.low(), pytest.raises(B.Busy):                     # the entries held back, the minute Hyperliquid's
        s.budget.spend(2)
    s.budget.spend(2, urgent=True)                           # never an exit
    s.clock_.t += 27
    status, out = run(s, "enter", gid="c" * 32)
    assert out["say"].startswith("Busy — try again in ") and s.hl_.position == 0 and s.hl_.resting == {}


def test_a_close_sent_again_after_a_429_is_checked_again_never_sent_on_a_position_changed_meanwhile(s):
    """Codex adversarial review of b4b69db3: its checks ran before the first send only — a 429, the position opened
    again elsewhere during the wait, the same close sent again. Checked again before each send: changed, nothing more
    sent, « Position changed - confirm again »."""
    holding(s)
    real, seen = s.hl_.exchange, []

    def full(payload):
        seen.append(payload)
        raise B.RateLimited(1)
    s.hl_.exchange = full

    def wait(dt):
        s.clock_.t += dt
        s.hl_.position = D("3")                             # opened again elsewhere, meanwhile
    s.sleep = wait
    x = call(s, RL.PREPARE_PATH, CLOSE)[1]
    assert fetch(s, x["id"])[0] == 200
    r = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1]
    assert unsettled(r, strict=False) and len(seen) == 1                 # never sent again
    s.hl_.exchange, s.clock_.t = real, s.clock_.t + 27
    assert call(s, RL.PREPARE_PATH, CLOSE)[:2] == (200, {"done": True, "say": "Position changed - confirm again"})
    assert s.hl_.position == D("3") and s.hl_.sent == []


def test_a_page_s_read_holds_what_its_answer_may_add_in_the_pages_share_never_outside_it(tmp_path):
    """Codex adversarial review of b4b69db3: a page's fills read at its base weight, the 100 its 2 000 rows added counted
    outside the pages' share — past it, and past the entries' line. Held in the pages' share before it is sent; what
    the answer adds counted there; the hold given back there."""
    import json as _json
    clock_t = [1_800_000_000.0]
    b = B.Budget(tmp_path, clock=lambda: clock_t[0], sleep=lambda dt: pytest.fail("waited"))
    body = {"type": "userFillsByTime", "user": A, "startTime": 0}
    with B.background():
        b.pages.take(B.PAGES - 30, 1 << 62)
        with pytest.raises(B.Yielded):
            b.charge([body])                                 # 20, and up to 100 its rows may add: past the share
    b.pages.take(-(B.PAGES - 30), 1 << 62)
    with B.background():
        (hold,) = b.charge([body])
    b.answered(body, [{}] * 2000, hold)                      # 100 added, the hold given back
    rows = _json.loads((tmp_path / "reads" / "window.json").read_text())
    assert sum(r[1] for r in rows if r[2] == "pages") == 20 + 100 and sum(r[1] for r in rows if r[2] != "pages") == 0


@pytest.mark.parametrize("path", ("a 429 waited out", "its signer's fetch"))
def test_a_close_that_found_the_position_flat_never_closes_another_opened_after(s, path):
    """Codex adversarial review of 00fa9b00: found flat (« Changed. », decided on what is held next), a position opened
    again before that was a new close's to size — never confirmed. The position its press confirmed is kept with the
    gesture: another one — larger, the other side, at another entry price — is never closed by it."""
    holding(s)
    x = call(s, RL.PREPARE_PATH, CLOSE)[1]
    if path == "a 429 waited out":
        assert fetch(s, x["id"])[0] == 200
        real = s.hl_.exchange

        def full(payload):
            raise B.RateLimited(1)
        s.hl_.exchange = full

        def wait(dt):
            s.clock_.t += dt
            s.hl_.position = D(0)                           # closed elsewhere during the wait
        s.sleep = wait
        assert unsettled(call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1], strict=False)
        s.hl_.exchange = real
        s.hl_.position, s.hl_.entry = D("3"), D("10.8")      # then opened again elsewhere
        s.clock_.t += 27
    else:
        s.hl_.position = D(0)                               # closed elsewhere
        assert fetch(s, x["id"])[0] == 404
        s.hl_.position, s.hl_.entry = D("3"), D("10.8")      # then opened again elsewhere
    assert call(s, RL.PREPARE_PATH, CLOSE)[:2] == (200, {"done": True, "say": "Position changed - confirm again"})
    assert s.hl_.position == D("3") and s.hl_.sent == []


@pytest.mark.parametrize("body", ({"coin": "AVAX", "gesture": "reduce", "gid": "e" * 32, "part": "0.5", "shown": "2"},
                                  {"coin": "AVAX", "gesture": "stop", "gid": "e" * 32, "price": "10"}),
                         ids=("reduce", "set_stop"))
def test_every_gesture_on_a_position_sent_again_after_a_429_is_never_sent_on_a_position_changed_meanwhile(s, body):
    """Codex adversarial review of 8e90c1ee: the check after a 429 was `still` alone for « Reduce », « Set stop » and
    « Move target » — the position confirmed now judged before each send, as a close's."""
    holding(s)
    real, seen = s.hl_.exchange, []

    def full(payload):
        seen.append(payload)
        raise B.RateLimited(1)
    s.hl_.exchange = full

    def wait(dt):
        s.clock_.t += dt
        s.hl_.position = D("3")                             # opened again elsewhere, meanwhile
    s.sleep = wait
    x = call(s, RL.PREPARE_PATH, body)[1]
    assert fetch(s, x["id"])[0] == 200
    r = call(s, RL.RELAY_PATH, {"id": x["id"], "signature": sign(s, x["id"])})[1]
    assert unsettled(r, strict=False) and len(seen) == 1                 # never sent again
    s.hl_.exchange, s.clock_.t = real, s.clock_.t + 27
    assert call(s, RL.PREPARE_PATH, body)[:2] == (200, {"done": True, "say": "Position changed - confirm again"})
    assert s.hl_.position == D("3") and s.hl_.sent == []


def test_an_entry_s_room_is_asked_once_and_spent_by_its_own_reads(tmp_path):
    """Codex review of 2026-11-20 (#1445 on Testnet's fallback path): the pages and the hourly pass at their own shares
    (150 + 300), an entry's facts (24) then its fills and funding (165) were refused « Busy » — each read asked the whole
    room again (450 + 24 + 165 + 250 > 800) though 639 fit under the entries' line. The room is asked at the first read
    and spent by the entry's own reads: never refused while the minute holds what it reads."""
    t = [1_800_000_000.0]
    clock = lambda: t[0]                                     # noqa: E731
    b = B.Budget(tmp_path, clock=clock)
    cd.SharedPacer(b.folder, "pages", clock=clock).count(150)
    cd.SharedPacer(b.folder, "facts", clock=clock).count(300)
    with B.low(room=250):
        b.spend(24)
        b.spend(165)
    with B.low(room=250), pytest.raises(B.Busy):           # beyond the line, refused as ever
        b.spend(200)


def test_an_entry_s_parallel_reads_share_its_room_and_never_pass_the_line(tmp_path):
    """Codex adversarial review of 2026-11-20: a context copied inside an entry's scope (its checks read together in a
    pool) takes from the same room — they are its reads —; however they interleave, never past the entries' line."""
    import contextvars
    from concurrent.futures import ThreadPoolExecutor
    t = [1_800_000_000.0]
    clock = lambda: t[0]                                     # noqa: E731
    b = B.Budget(tmp_path, clock=clock)
    cd.SharedPacer(b.folder, "pages", clock=clock).count(450)
    refused = []

    def read(w):
        try:
            b.spend(w)
        except B.Busy:
            refused.append(w)
    with B.low(room=250):
        b.spend(24)
        with ThreadPoolExecutor(4) as pool:
            for w in (60,) * 7:
                pool.submit(contextvars.copy_context().run, read, w)
    spent = sum(s[1] for s in json.loads((b.folder / "window.json").read_text()))
    assert spent <= B.MINUTE - B.RESERVE and len(refused) == 2    # 450 + 24 + 5 × 60 = 774; a sixth would pass 800


def test_a_read_s_most_is_bounded_by_its_own_span_never_above_its_kind_s():
    """THE MOST AN ANSWER MAY ADD, BOUNDED BY THE REQUEST'S SPAN (history insights S2, the plan's Design Notes): one
    candle per bar and one funding row per hour inside [startTime, endTime] — a 1 000-bar 4h chunk holds 17, a 24 h
    `fundingHistory` window 2; a body without a usable span keeps its kind's (84, 100); never above it."""
    step, hour = cd.INTERVAL_MS["4h"], 3_600_000

    def candles(n, **req):
        return {"type": "candleSnapshot", "req": dict({"coin": "BTC", "interval": "4h", "startTime": 0,
                                                       "endTime": n * step}, **req)}
    assert B.most(candles(1000)) == 17 and B.most(candles(58)) == 1 and B.most(candles(59)) == 1
    assert B.most(candles(60)) == 2
    #: THE BAR HOLDING AN UNALIGNED START SERVED TOO: 1h from H + 54 min over 59 h 12 min, 61 bars
    assert B.most(candles(0, interval="1h", startTime=hour + 54 * 60_000, endTime=61 * hour + 6 * 60_000)) == 2
    assert B.most({"type": "fundingHistory", "coin": "BTC", "startTime": 0, "endTime": 24 * hour}) == 2
    assert B.most({"type": "fundingHistory", "coin": "BTC", "startTime": 0, "endTime": 19 * hour}) == 1
    #: NO USABLE SPAN: the kind's most
    assert B.most(candles(1000, endTime=None)) == B.most({"type": "candleSnapshot"}) == 84
    assert B.most(candles(1000, interval="2w")) == B.most(candles(1000, startTime=10 ** 15)) == 84
    assert B.most({"type": "fundingHistory", "coin": "BTC", "startTime": 0}) == 100
    #: NEVER ABOVE IT, ANY OTHER KIND UNCHANGED
    assert B.most(candles(10 ** 6)) == 84 and B.most(candles(1000, interval="1m")) == 84   # 240 000 one-minute bars
    assert B.most({"type": "fundingHistory", "coin": "BTC", "startTime": 0, "endTime": 10 ** 4 * hour}) == 100
    assert B.most({"type": "userFunding", "user": "0x", "startTime": 0, "endTime": hour}) == 25
    assert B.most({"type": "userFillsByTime", "user": "0x", "startTime": 0, "endTime": hour}) == 100
    assert B.most({"type": "l2Book", "coin": "BTC"}) == 0
