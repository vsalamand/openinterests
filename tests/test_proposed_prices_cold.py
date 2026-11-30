"""A TICKET'S PROPOSED PRICES ON A COLD ROOT, THE MARKETS PASS RUNNING — Mainnet, 2026-11-25 14:33–14:35Z: every
`POST /api/strategies/assisted` from the trader's browser answered 200 with the deferral `{"unit":"4h","entry":[],
"stop":[],"target":[],"wait":NN}` — the page waited, asked again, was deferred again, and the Stop / Target / Entry
sheet stayed an empty placeholder for the first hour. A cold opening reads 102 (its market 20, three series 26 + 34 +
22) from the pages' share, which leaves the proposed prices 86 at most (PAGES_SHARE - TICKET_ROOM) and 44 after a signed
page's first view (42, measured on the real view); the six requests of one opening each read the market and the same
series again, and each retry read the market again. Testnet's warm caches hid it.

Now: one read in flight per series and for the market, each series once per coin and interval whatever the unit; the
candles the machine already keeps on Mainnet (the pass's 1h and 4h, the engine's Daily) served without a read; and what
the pages' share cannot hold LENT BY THE BACKGROUND (`candles.PROPOSED`) within its one ceiling, the other background
readers standing aside while the prices wait. Unchanged: the exits' reserve (400, never lent), the entries' line (800),
the pages' share and its TICKET_ROOM, the background's ceiling — checked at every instant here."""
from __future__ import annotations

import json
import threading
import time as _time

import pytest

from openinterests.ideas.strategies import manual_assist
from openinterests.market import candles as cd
from openinterests.orders import budget as B

T0 = 1_800_000_000.0
#: A SIGNED ASSET PAGE'S FIRST VIEW IN THE PAGES' SHARE, MEASURED ON THE REAL VIEW (Mainnet, Hyperliquid's own market)
FIRST_VIEW = 42
#: THE MARKETS PASS'S READS (a 1h or 4h series of its markets, about 20 + its candles / 60)
FACTS_READ = 26
#: A WHOLLY COLD OPENING ANSWERED WITHIN, THE PASS AT ITS CEILING: what the pages' share cannot hold waits for the
#: background's earlier reads to leave its minute — Mainnet's 190 a minute; Testnet's 61 while a signed asset page is
#: open (`candles.BACKGROUND_SHARE`), about a minute
WITHIN = {"mainnet": 30, "testnet": 75}


class Scene:
    """A cold root on `net`, the Markets pass reading at its ceiling as it does for most of an hour, a fake clock moved
    only by the waits; every write in the shared minute checked against the compartments."""

    def __init__(self, root, net):
        self.root, self.net, self.now, self.lock = root, net, [T0], threading.RLock()
        self.read = threading.local()
        self.facts = cd.pacer_for(root, "markets-facts", clock=self.clock, budget_per_min=600, share=cd.PASS_SHARE)
        self.sent, self.seen = [], []
        self.run_pass(70.0)                                 # the pass's minute already read, a signed page open

    def open_page(self) -> None:
        """A signed asset page open (`Budget.present`, at each of its requests): Testnet's background at its lower
        level."""
        cd._TOUCHED.clear()
        cd.touch_present(self.root / "reads", self.now[0])

    def clock(self):
        self.read.at = self.now[0]                          # what this thread last read: its wait counts from it
        return self.now[0]

    def run_pass(self, seconds: float) -> None:
        """The Markets pass, as greedy as its pacer lets it, `seconds` long."""
        with self.lock:
            end = self.now[0] + seconds
            while self.now[0] < end:
                self.open_page()
                self.now[0] = min(end, self.now[0] + 0.25)
                while self.facts.admit(FACTS_READ):
                    self.check()

    def sleep(self, dt: float) -> None:
        """A WAIT, AS TIME PASSES FOR EVERY THREAD AT ONCE: until `dt` after what this thread last read — two reads
        waiting together wait the longer of their waits, never their sum. A MOMENT OF REAL TIME FIRST: the requests of
        one opening reach the server before the scene moves on (a request's own instant is the server's, `_page`)."""
        _time.sleep(0.05)
        with self.lock:
            target = getattr(self.read, "at", self.now[0]) + dt
            if self.now[0] < target:
                self.run_pass(target - self.now[0])

    def spends(self) -> list:
        path = self.root / "reads" / "window.json"
        return [x for x in json.loads(path.read_text()) if x[0] > self.now[0] - 60] if path.exists() else []

    def check(self) -> None:
        s = self.spends()
        pages = sum(x[1] for x in s if x[2] == "pages")
        back = sum(x[1] for x in s if x[2] in cd.BACKGROUND)
        lent = sum(x[1] for x in s if x[2] == "proposed")             # `candles.PROPOSED`
        ceiling = cd.background_share(self.root / "reads", self.now[0], self.net)
        assert pages <= B.PAGES and back <= ceiling, (pages, back, ceiling)
        assert lent <= getattr(cd, "PROPOSED_LEND", 0) and sum(x[1] for x in s) <= B.MINUTE - B.RESERVE
        self.seen.append((self.now[0], pages, back, lent))

    def post(self, body):
        self.check()
        self.sent.append(body["type"])
        _time.sleep(0.02)                                   # Hyperliquid's answer takes a moment: the requests overlap
        if body["type"] == "metaAndAssetCtxs":
            return [{"universe": [{"name": "AVAX", "szDecimals": 2}]}, [{"midPx": "10.5", "markPx": "10.5"}]]
        req = body["req"]
        return bars(req["interval"], req["startTime"], req["endTime"])


def bars(interval, start, end):
    step = cd.INTERVAL_MS[interval]
    first = start // step * step                            # the candle holding `startTime`, as Hyperliquid answers
    return [{"t": t, "T": t + step - 1, "o": "10", "h": "10.6", "l": "9.4", "c": str(10 + (t // step % 7) / 10),
             "v": "1", "n": 1, "s": "AVAX", "i": interval} for t in range(first, end - step + 1, step)]


def _page(s, run, bodies, ahead=None, paused=False):
    """THE PAGE, AS IT ASKS (`price_window`'s `assisted`): its requests sent together; EACH ONE DEFERRED ASKED AGAIN BY
    ITSELF, after the wait it was told counted from its own answer (`setTimeout`, 1 to 60 s) — never after the others'
    answers. The instant each was answered with its options. `ahead`: that request reaches the server first, the others
    a moment later in real time, at the same instant of the scene — the order a scheduler sometimes gives (full proof
    46290725961: a request asked again only once the five others were answered, 31.5 s instead of 23.25). `paused`: the
    first request deferred pauses half a second of real time before it notes its answer's instant, as a scheduler under
    load sometimes does (full proof 46365762446: 190 instead of 130).

    THE PAGE'S WAITS MOVE THE SCENE ONLY ONCE EVERY REQUEST STILL ASKING WAITS TOO: a request answered and not yet
    noted — paused by the scheduler — holds the scene where it was answered, so its wait counts from its own answer.
    Each answer dated by the scene's clock read once it is back: never earlier than it came (fresh-context review of
    d09d9e79: the instant the server last read dated an answer served by another request's read before that read)."""
    answered, failed, pauses = {}, [], []
    cond, parked, live = threading.Condition(), {}, set(range(len(bodies)))

    def wait_page(i, until):
        with cond:
            parked[i] = until
            cond.notify_all()
            try:
                while parked[i] > s.now[0]:
                    #: EVERY REQUEST STILL ASKING WAITS, NONE DUE YET: the scene moves on to the nearest — one due lets go
                    #: of the condition to leave first (fresh-context review of 8fb9e6ac: the last to wait, not the
                    #: nearest, held it while the nearest could not leave)
                    if set(parked) >= live and min(parked.values()) > s.now[0]:
                        with s.lock:
                            s.run_pass(min(parked.values()) - s.now[0])
                        cond.notify_all()
                    else:
                        cond.wait(1)
            finally:
                parked.pop(i, None)
                cond.notify_all()

    def ask(i):
        try:
            if ahead is not None and i != ahead:
                _time.sleep(0.2)
            while s.now[0] < T0 + 70 + 240:
                got = run(dict(bodies[i]))
                if paused and "wait" in got and not pauses and not pauses.append(i):
                    _time.sleep(0.5)
                at = s.clock()                              # its answer, back: its wait counts from it
                if "wait" not in got:
                    assert {"entry", "stop", "target"} <= set(got) and not got.get("unknown", {}).get("*"), got
                    answered[i] = at
                    return
                wait_page(i, at + min(60, max(1, got["wait"])))
        except BaseException as exc:                        # noqa: BLE001 — said by the test, never lost in its thread
            failed.append(exc)
        finally:
            with cond:
                live.discard(i)
                cond.notify_all()
    threads = [threading.Thread(target=ask, args=(i,)) for i in range(len(bodies))]
    for t in threads:
        t.start()
    for t in threads:
        t.join(120)
    if failed:
        raise failed[0]
    return answered, [i for i in range(len(bodies)) if i not in answered]


@pytest.mark.parametrize("net,ahead,paused", (("mainnet", None, False), ("testnet", None, False), ("mainnet", 0, False),
                                              ("mainnet", 5, False), ("testnet", 0, False), ("testnet", 5, False),
                                              ("mainnet", 0, True), ("testnet", 0, True)),
                         ids=("mainnet-together", "testnet-together", "mainnet-first-ahead", "mainnet-last-ahead",
                              "testnet-first-ahead", "testnet-last-ahead", "mainnet-paused", "testnet-paused"))
def test_a_cold_opening_under_the_markets_pass_is_answered_after_a_signed_page_s_first_view(tmp_path, monkeypatch,
                                                                                          net, ahead, paused):
    """THE INCIDENT: a cold root, the pass at its ceiling, a signed page's first view in the pages' share, the six
    requests of one opening sent together. Each answered with its options within half a minute — the pages' share,
    the background's ceiling, the entries' line never passed, nothing lent past PROPOSED_LEND — and the series read
    once each (before: deferred, asked again, deferred, never answered within four minutes)."""
    monkeypatch.setenv("OI_NETWORK", net)
    s = Scene(tmp_path, net)
    cd.SharedPacer(tmp_path / "reads", "pages", clock=s.clock).take(FIRST_VIEW, 1 << 62, shared=False)
    run = manual_assist.assisted(tmp_path, post=s.post, clock=s.clock,
                                 pacer=cd.pages_pacer(tmp_path, clock=s.clock, sleep=s.sleep))
    opened = s.now[0]
    answered, pending = _page(s, run, [{"coin": "AVAX", "unit": "1h"}] * 6, ahead=ahead, paused=paused)
    assert not pending, f"never answered: {len(pending)} of 6"
    assert max(answered.values()) - opened <= WITHIN[net], answered
    assert s.sent.count("candleSnapshot") == 3              # each series once, whatever the six requests
    s.check()


def test_a_coin_s_three_units_read_each_series_once(tmp_path, monkeypatch):
    """EACH SERIES ONCE PER COIN: 1H, then 4H, then 1D on the same coin — the Daily's 800 read once and serving the 1D
    unit's 320, the 4h read again only for the 4H unit's longer 320, which then serves the key levels' 60 (before: three
    series a unit, nine)."""
    monkeypatch.setenv("OI_NETWORK", "testnet")
    s = Scene(tmp_path, "testnet")
    reqs = []
    real = s.post

    def post(body):
        if body["type"] == "candleSnapshot":
            reqs.append((body["req"]["interval"], (body["req"]["endTime"] - body["req"]["startTime"])
                         // cd.INTERVAL_MS[body["req"]["interval"]]))
        return real(body)
    run = manual_assist.assisted(tmp_path, post=post, clock=s.clock)
    for unit in ("1h", "4h", "1d"):
        got = run({"coin": "AVAX", "unit": unit})
        assert "wait" not in got and got["entry"] is not None
    assert sorted(reqs) == [("1d", 800), ("1h", 320), ("4h", 60), ("4h", 320)], reqs


def test_the_candles_the_machine_keeps_are_served_without_a_read_on_mainnet(tmp_path, monkeypatch):
    """The pass's 1h and 4h series and the engine's Daily, when they hold the last close: nothing read but the market —
    20, within the 44 a signed page's first view leaves: answered at once. Older than the last close, or on Testnet
    (they are Mainnet's candles), read as before."""
    from openinterests.market import daily_cache, markets_facts
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    s = Scene(tmp_path, "mainnet")
    now_ms = int(s.now[0] * 1000)
    for interval, n in (("1h", 721), ("4h", 340)):
        step = cd.INTERVAL_MS[interval]
        rows = cd.read("AVAX", interval, now_ms - n * step, now_ms, post=lambda b: bars(
            b["req"]["interval"], b["req"]["startTime"], b["req"]["endTime"]))
        markets_facts._save(tmp_path, "AVAX", interval, rows, now_ms)
    day = cd.INTERVAL_MS["1d"]
    daily = cd.read("AVAX", "1d", now_ms - 1500 * day, now_ms, post=lambda b: bars(
        b["req"]["interval"], b["req"]["startTime"], b["req"]["endTime"]))
    daily_cache._save(tmp_path, "AVAX", from_day=(now_ms - 1500 * day) // day, to_day=now_ms // day,
                      full_day=now_ms // day, rows=daily)
    cd.SharedPacer(tmp_path / "reads", "pages", clock=s.clock).take(FIRST_VIEW, 1 << 62, shared=False)
    run = manual_assist.assisted(tmp_path, post=s.post, clock=s.clock,
                                 pacer=cd.pages_pacer(tmp_path, clock=s.clock, sleep=s.sleep))
    t0 = s.now[0]
    got = run({"coin": "AVAX", "unit": "1h"})
    assert "wait" not in got and got["entry"] is not None and s.now[0] == t0
    assert s.sent == ["metaAndAssetCtxs"], s.sent
    #: THE SAME OPTIONS AS FROM HYPERLIQUID'S OWN READ
    monkeypatch.setenv("OI_NETWORK", "testnet")
    fresh = manual_assist.assisted(tmp_path, post=s.post, clock=s.clock)({"coin": "AVAX", "unit": "1h"})
    assert s.sent.count("candleSnapshot") == 3
    assert {k: got[k] for k in ("entry", "stop", "target")} == {k: fresh[k] for k in ("entry", "stop", "target")}


def test_the_pass_stands_aside_while_the_proposed_prices_wait_within_one_bounded_hold(tmp_path, monkeypatch):
    """THE HOLD'S BOUNDS: while the proposed prices wait for the background's room, the pass stands aside (the capture
    never); a hold ends PROPOSING_S after their last ask, a deferred request's when its page asks again — ONE HOLD
    PROPOSING_HOLD_S + PROPOSING_S AT MOST FROM ITS START, whatever extends it, then PROPOSING_REST_S without any; past
    what can be lent nothing is lent AND NOTHING HELD; a hold unreadable or past its bound holds nothing."""
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    now, folder = [T0], tmp_path / "reads"
    clock = lambda: now[0]                                  # noqa: E731
    facts = cd.pacer_for(tmp_path, "markets-facts", clock=clock, budget_per_min=600, share=cd.PASS_SHARE)
    capture = cd.pacer_for(tmp_path, "capture", clock=clock)
    lender = cd.SharedPacer(folder, cd.PROPOSED, cd.ENTRIES_LINE, clock=clock)
    bound = cd.PROPOSING_HOLD_S + cd.PROPOSING_S
    facts.take(cd.BACKGROUND_SHARE["mainnet"][0], 1 << 62, shared=False, at=now[0] - 30)
    assert lender._try(26) is not None and cd.proposing(folder, now[0])       # the ceiling full: it waits, held
    assert facts._try(26) == cd.PROPOSING_ASK_S                              # the pass stands aside
    now[0] += 2
    assert lender._try(26) is not None and cd.proposing(folder, now[0] + cd.PROPOSING_S - 0.1)   # asked: extended
    #: A DEFERRED REQUEST: held until its page asks again — within the hold's bound from its start
    lender.held_for(600)
    assert cd.proposing(folder, T0 + bound - 0.1) and not cd.proposing(folder, T0 + bound)
    now[0] = T0 + bound - 1
    lender._try(26)
    assert not cd.proposing(folder, T0 + bound)                              # no ask extends it past its bound
    #: THEN THE OTHERS' TURN: no new hold for PROPOSING_REST_S, whatever is asked
    now[0] = T0 + bound + 1
    assert lender._try(26) is None and not cd.proposing(folder, now[0])     # lent (the pass's reads left), not held
    assert facts._try(26) != cd.PROPOSING_ASK_S or not cd.proposing(folder, now[0])
    #: A NEW HOLD AFTER IT: the pass aside, the capture never
    now[0] = T0 + bound + cd.PROPOSING_REST_S + 1
    lender.held_for(5)
    assert cd.proposing(folder, now[0]) and facts._try(26) == cd.PROPOSING_ASK_S
    assert capture._try(20) is None
    capture.end_capture()
    #: PAST WHAT CAN BE LENT: refused, and nothing held
    now[0] += bound + cd.PROPOSING_REST_S + 1
    for w in (34, 34):
        assert lender._try(w) is None
    (folder / cd.PROPOSING).unlink()
    assert lender._try(60) is not None and not (folder / cd.PROPOSING).exists()
    #: A HOLD UNREADABLE OR PAST ITS BOUND: none
    for raw in (f"{now[0]} {now[0] + bound + 1}", f"{now[0] + 1} {now[0]}", "nan nan", f"{now[0]}", "soon", ""):
        (folder / cd.PROPOSING).write_text(raw)
        assert not cd.proposing(folder, now[0]), raw


@pytest.mark.parametrize("net", ("testnet", "mainnet"))
def test_proposed_prices_asked_without_end_never_keep_the_pass_from_reading(tmp_path, monkeypatch, net):
    """CODEX ADVERSARIAL REVIEW OF dcfd650a: on Testnet's 61 with a signed page open, 34 lent, every next 34 refused yet
    each ask renewed the hold — over 600 s, ten proposed reads and no read of the pass. Now, the proposed prices asking
    every second for ten minutes: the pass reads at least a third of what it reads alone, every ceiling kept."""
    monkeypatch.setenv("OI_NETWORK", net)

    def run(asking: bool) -> int:
        root = tmp_path / ("asked" if asking else "alone")
        now = [T0]
        clock = lambda: now[0]                              # noqa: E731
        facts = cd.pacer_for(root, "markets-facts", clock=clock, budget_per_min=600, share=cd.PASS_SHARE)
        lender = cd.SharedPacer(root / "reads", cd.PROPOSED, cd.ENTRIES_LINE, clock=clock)
        read = 0
        while now[0] < T0 + 600:
            cd._TOUCHED.clear()
            cd.touch_present(root / "reads", now[0])
            if asking:
                lender._try(34)
            read += facts.admit(FACTS_READ)
            window = json.loads((root / "reads" / "window.json").read_text()) \
                if (root / "reads" / "window.json").exists() else []
            back = sum(x[1] for x in window if x[0] > now[0] - 60 and x[2] in cd.BACKGROUND)
            assert back <= cd.background_share(root / "reads", now[0], net)
            now[0] += 0.5
        return read
    alone, asked = run(False), run(True)
    assert asked >= alone / 3, (asked, alone)


def test_a_market_read_across_a_close_reads_the_candles_of_the_new_close(tmp_path, monkeypatch):
    """Codex adversarial review of 73e4d9bf: the instant taken before the market's read and its wait, a request begun
    one second before the hour computed its options on the previous close. Taken after it: the new close's candles."""
    monkeypatch.setenv("OI_NETWORK", "testnet")
    hour = 3_600_000
    now = [(1_800_000_000_000 // hour + 1) * hour / 1000 - 1]          # one second before a close
    ends = []

    def post(body):
        if body["type"] == "metaAndAssetCtxs":
            now[0] += 2                                                  # its answer, after the close
            return [{"universe": [{"name": "AVAX", "szDecimals": 2}]}, [{"midPx": "10.5", "markPx": "10.5"}]]
        ends.append(body["req"]["endTime"])
        return bars(body["req"]["interval"], body["req"]["startTime"], body["req"]["endTime"])
    got = manual_assist.assisted(tmp_path, post=post, clock=lambda: now[0])({"coin": "AVAX", "unit": "1h"})
    assert "wait" not in got and ends and all(e % hour == 1000 for e in ends), ends


