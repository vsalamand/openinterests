"""MAINNET: AN ACCOUNT HOLDING PROTECTED POSITIONS ON SEVERAL BUILDERS' MARKETS (HIP-3) — Vincent, 2026-11-24: « Intègre
aussi les positions protégées sur plusieurs marchés HIP-3 au dimensionnement Mainnet : c'est un usage normal à prendre en
compte, sans exclusion implicite. » Codex adversarial review of 89221824: the entry's reservation (R0_EXACT 330) ignored
them — the pause reads each held dex's orders at the press and at each of its two checks: 510 with three, 570 with four,
the first entry refused at its top-up beside the pages' 150 and the background's 190.

Measured on the real press over Mainnet's exact path (every dex's state read; 10 builders' dexes listed on 2026-11-24:
xyz, flx, vntl, hyna, km, abcd, cash, para, mkts, io), N dexes each holding a position its stop protects."""
from __future__ import annotations

import json
from decimal import Decimal as D

import pytest

from openinterests.market import candles as cd
from openinterests.orders import budget as B, relay as RL
from tests.test_orders_relay import A, enable, t  # noqa: F401 — the fixture
from tests.test_orders_sequences import run
from tests.test_orders_entry_reservation import ReadingDesk, window
from tests.test_wiring_frontier import sdk_types  # noqa: F401

#: MAINNET'S BUILDERS' DEXES (perpDexs, 2026-11-24): ten, Hyperliquid's own first and unnamed
MAINNET = ["xyz", "flx", "vntl", "hyna", "km", "abcd", "cash", "para", "mkts", "io"]


def _scene(t, n: int):  # noqa: F811
    """A signed account on Mainnet's exact path, holding on the first `n` builders' dexes a position its stop protects;
    its own entry on AVAX (Hyperliquid's own dex)."""
    t.desk = ReadingDesk(t)
    enable(t)
    t.universe("AVAX")
    t.hl_.sent.clear()
    (t.root / "reads" / "window.json").unlink()
    t.budget.minute = B.MINUTE
    t.budget.sleep = lambda dt: setattr(t.clock_, "t", t.clock_.t + dt)
    held, info, t.reads_ = set(MAINNET[:n]), t.hl_.info, []

    def answer(body):
        t.reads_.append(body)
        kind, dex = body["type"], body.get("dex", "")
        if kind == "perpDexs":
            return [None] + [{"name": d} for d in MAINNET]
        if kind == "userFunding":
            return []
        if dex:
            coin = f"{dex}:X"
            if kind == "clearinghouseState":
                return {"withdrawable": "0", "marginSummary": {"accountValue": "0"}, "assetPositions": [
                    {"type": "oneWay", "position": {"coin": coin, "szi": "1"}}] if dex in held else []}
            if kind == "frontendOpenOrders":
                return [{"coin": coin, "oid": 7, "side": "A", "limitPx": "1", "sz": "1", "isTrigger": True,
                         "reduceOnly": True, "orderType": "Stop Market", "isPositionTpsl": False,
                         "triggerPx": "0.5"}] if dex in held else []
            return []
        return info(body)
    t.hl_.info = answer
    return t


def _held_orders(t) -> int:
    return sum(1 for b in t.reads_ if b["type"] == "frontendOpenOrders" and b.get("dex"))


def _reserved(t, monkeypatch) -> list:
    """The entry's compartment (`orders`, its reservation and what it drew) after its reservation and its top-up."""
    got, reservation, top_up = [], B.Budget.reservation, B.Budget.top_up

    def spent():
        path = t.root / "reads" / "window.json"
        return sum(x[1] for x in json.loads(path.read_text()) if x[0] > t.clock_() - 60 and x[2] == "orders")

    def reserved(self, w, rid=None):
        out = reservation(self, w, rid)
        got.append(spent())
        return out

    def topped(self, rid, w):
        top_up(self, rid, w)
        got.append(spent())
    monkeypatch.setattr(B.Budget, "reservation", reserved)
    monkeypatch.setattr(B.Budget, "top_up", topped)
    return got


def _full(t) -> None:
    """The pages' share and the background's ceiling read in a burst, just before the press."""
    cd.SharedPacer(t.root / "reads", "pages", clock=t.clock_).take(B.PAGES, 1 << 62, shared=False)
    cd.pacer_for(t.root, "markets-facts", clock=t.clock_).take(cd.BACKGROUND_SHARE["mainnet"][1], 1 << 62)


def _waits(monkeypatch) -> list:
    """Each step answer's wait, kept (the page's loop sleeps it, `run`)."""
    from tests import test_orders_sequences as TS
    got, step = [], TS.step

    def watched(*a, **k):
        status, r = step(*a, **k)
        if status == 200 and "wait" in r:
            got.append(r["wait"])
        return status, r
    monkeypatch.setattr(TS, "step", watched)
    return got


#: WHAT THE LINE HOLDS OF AN ENTRY IN ONE MINUTE, every other compartment held back by its press (`candles._pending`):
#: R0_EXACT + 60 × N, its top-up besides — measured here: 7 other dexes fit (764), 8 do not (824): from 8 the entry
#: spreads over two minutes (framing 67, « Décision consolidée », 2026-11-24: « aucun N exclu »)
FITS = 7


@pytest.mark.parametrize("n", range(len(MAINNET) + 1))
def test_mainnet_first_entry_with_n_protected_dexes_the_compartments_burst_full(t, monkeypatch, n):  # noqa: F811
    """N dexes holding a position its stop protects, the pages and the background at their ceilings in a burst just
    before the press: N ≤ 1 admitted at once; up to FITS told to wait — what its press claimed kept, the background and
    the pages held back meanwhile — then placed; past FITS (8 to 10: the line cannot hold its three rounds of reads in
    one minute) SPREAD OVER TWO — its press's reads in the first, its checks' room claimed once they have left it, the
    wait said —, then placed: never refused, whatever N (framing 67, « Décision consolidée », 2026-11-24)."""
    s = _scene(t, n)
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    waits = _waits(monkeypatch)
    _full(s)
    status, out = run(s, "enter", gid="c" * 32)
    assert (status, out) == (200, {"done": True, "say": None}) and s.hl_.position > 0, (n, out)
    print(f"Mainnet N={n}: press -> placed after {sum(waits) / 1000:.0f} s said in {len(waits)} waits")
    assert (waits == []) is (n <= 1) and sum(waits) <= 3 * 60_000, (n, waits)
    assert max(waits, default=0) <= B.WAIT_ASK_S * 1000      # its page asks again within its claim's life
    assert _held_orders(s) >= 3 * n                        # three reads a dex: its press and the entry's two checks


def _forged_given(s, held: set) -> None:
    """The account's page « giving » its state on each dex — positions on `held`, whatever it truly holds."""
    def state(d):
        return {"withdrawable": "0", "marginSummary": {"accountValue": "0"}, "assetPositions": [
            {"type": "oneWay", "position": {"coin": f"{d}:X", "szi": "1"}}] if d in held else []}
    bodies = [{"type": "clearinghouseState", "user": A, **({"dex": d} if d else {})} for d in ["", *MAINNET]]
    s._keep_given(A, {json.dumps(b, sort_keys=True): state(b.get("dex", "")) for b in bodies})


def _asked(monkeypatch) -> list:
    asked, reservation = [], B.Budget.reservation
    monkeypatch.setattr(B.Budget, "reservation", lambda self, w, rid=None, **k: (asked.append(w),
                                                                                 reservation(self, w, rid, **k))[1])
    return asked


def test_a_page_s_forged_reads_never_size_a_reservation(t, monkeypatch):  # noqa: F811
    """Automated security review of the patient press (MEDIUM): the reservation sized on the page's own reads (`given`)
    — a client inflating its dexes hogged the entries' line. Never: a page « giving » positions on ten dexes while the
    account holds none, its press reserves R0_EXACT, its entry placed without a wait."""
    s = _scene(t, 0)
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    _forged_given(s, set(MAINNET))
    asked, waits = _asked(monkeypatch), _waits(monkeypatch)
    assert run(s, "enter", gid="d" * 32) == (200, {"done": True, "say": None})
    assert asked == [RL.R0_EXACT] and waits == []


@pytest.mark.parametrize("n", (3, 7))
def test_a_page_hiding_its_dexes_still_leads_to_a_whole_entry_waited_never_refused(t, monkeypatch, n):  # noqa: F811
    """The same review: a page « giving » no position while the account holds `n` elsewhere — its press reserves
    R0_EXACT, its own reads price the rest (server-read, `_entry_need`): short, nothing begun, the whole need learnt,
    its page told to wait; its next press reserves it — sized on what the server read, 60 a dex —, then placed, every
    held dex's orders read at the press and at both checks (never under-checked)."""
    s = _scene(t, n)
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    _forged_given(s, set())
    _full(s)
    asked, waits = _asked(monkeypatch), _waits(monkeypatch)
    assert run(s, "enter", gid="d" * 32) == (200, {"done": True, "say": None}) and s.hl_.position > 0
    assert asked[0] == RL.R0_EXACT and asked[-1] > RL.R0_EXACT and waits
    assert _held_orders(s) >= 3 * n


def test_testnet_unchanged_its_press_reserves_r0_discovery(t, monkeypatch):  # noqa: F811
    """Testnet's discovery path: its press reserves R0_DISCOVERY as before — patient as every entry's (framing 67,
    « Reprise de conception »)."""
    from tests.test_orders_entry_reservation import TESTNET_DEXES, _dexes
    t.desk = ReadingDesk(t)
    enable(t)
    t.universe("AVAX")
    (t.root / "reads" / "window.json").unlink()
    t.budget.minute = B.MINUTE
    t.reads_ = []
    _dexes(t, TESTNET_DEXES)
    monkeypatch.setenv("OI_NETWORK", "testnet")
    asked, reservation = [], B.Budget.reservation
    monkeypatch.setattr(B.Budget, "reservation", lambda self, w, rid=None, **k: (asked.append((w, k)),
                                                                                 reservation(self, w, rid, **k))[1])
    assert run(t, "enter", gid="e" * 32) == (200, {"done": True, "say": None})
    assert asked == [(RL.R0_DISCOVERY, {"patient": True})]


def test_a_press_s_reservation_is_its_account_s_two_accounts_one_gid_never_share_it(t):  # noqa: F811
    """Codex adversarial review of 443011e1 [high]: the reservation's id was the client's gid alone — two accounts
    sending the same one shared a reservation, either could draw from it or give it back. Its account's and its gid's."""
    from tests.test_orders_relay import B as OTHER
    assert t._press_rid(A, "c" * 32) != t._press_rid(OTHER, "c" * 32) != "press-" + "c" * 32
    assert t._press_rid(A, "c" * 32) == t._press_rid(A.upper(), "c" * 32)


def test_a_second_request_of_the_same_press_waits_never_gives_back_the_first_s_reservation(t, monkeypatch):  # noqa: F811
    """The same review [high]: two requests of one gesture — a retry, a second tab — entered `_begin` together, the loser
    of `own.begin` giving back the winner's reservation; its checks then refused after admission. One press of an
    account at a time: the second told to wait a second, nothing claimed; the first placed within its reservation."""
    from tests.test_orders_sequences import step
    s = _scene(t, 3)
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    press, during = s.desk.entry_press, []

    def racing(coin, quote):
        if not during:
            during.append(None)
            during[0] = step(s, "enter", gid="c" * 32)
        return press(coin, quote)
    s.desk.entry_press = racing
    assert run(s, "enter", gid="c" * 32) == (200, {"done": True, "say": None}) and s.hl_.position > 0
    assert during == [(200, {"wait": 1000})]


def test_a_spread_entry_stays_alive_while_its_first_step_is_prepared(t, monkeypatch):  # noqa: F811
    """The same review [high]: its checks' room claimed, the sequence written without `until` — `live` false while its
    first step's reads were made, a concurrent prepare took it for interrupted and undid it. Alive from the claim on."""
    s = _scene(t, 9)
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    _full(s)
    spread, seen = RL.Trading._spread, []

    def watched(self, own, seq, now):
        got = spread(self, own, seq, now)
        if got[0] is not None:
            seen.append(self.live(own.sequence()))
        return got
    monkeypatch.setattr(RL.Trading, "_spread", watched)
    assert run(s, "enter", gid="c" * 32) == (200, {"done": True, "say": None}) and s.hl_.position > 0
    assert seen == [True]


def test_two_requests_of_a_spread_entry_together_the_winner_keeps_its_reservation(t, monkeypatch):  # noqa: F811
    """Codex adversarial review of 58a10478 [high]: two prepares of one spread sequence both claimed its checks' room
    under its one id; the loser of `own.put` gave it back, the winner's next read refused (COMPLETION 0). One request of
    an account at a time there too, the sequence read again once it holds it: the second told to wait a second, the
    entry placed, nothing drawn past its reservation."""
    from tests.test_orders_sequences import own, step
    s = _scene(t, 9)
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    _full(s)
    reservation, during = B.Budget.reservation, []

    def racing(self, w, rid=None, **k):
        got = reservation(self, w, rid, **k)
        seq = own(s).sequence()
        if not during and (seq or {}).get("spread") and rid == seq.get("rsv"):
            during.append(None)
            during[0] = step(s, "enter", gid="c" * 32)
        return got
    monkeypatch.setattr(B.Budget, "reservation", racing)
    over, draw = [], cd.SharedPacer.draw

    def drawn(self, rid, w, **k):
        got = draw(self, rid, w, **k)
        if got is not None:
            over.append((rid, w))
        return got
    monkeypatch.setattr(cd.SharedPacer, "draw", drawn)
    assert run(s, "enter", gid="c" * 32) == (200, {"done": True, "say": None}) and s.hl_.position > 0
    assert during == [(200, {"wait": 1000})] and over == []


def test_a_retry_paused_before_the_press_s_guard_never_takes_the_live_entry_s_reservation(t, monkeypatch):  # noqa: F811
    """Codex adversarial review of a60381d7 [high]: a retry of the same gesture read « no sequence » before it held the
    account; meanwhile the other request began the entry. It then reused the live entry's reservation, read from it,
    lost `own.begin` and gave it back. The sequence read again once the account is held: begun meanwhile, the retry
    told to wait a second — nothing claimed, nothing read —, the live entry's reservation whole, then placed."""
    from tests.test_orders_sequences import own, step
    s = _scene(t, 0)
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    room, inner = RL.Trading._press_room, []

    def paused(self, account, exact):
        if not inner:
            inner.append(None)
            inner[0] = step(s, "enter", gid="c" * 32)     # the other request begins the gesture meanwhile
        return room(self, account, exact)
    monkeypatch.setattr(RL.Trading, "_press_room", paused)
    outer = step(s, "enter", gid="c" * 32)
    assert inner[0][0] == 200 and own(s).sequence() is not None, inner
    assert outer == (200, {"wait": 1000}), outer
    held = s.budget.held(own(s).sequence()["rsv"])
    assert held > 0
    assert run(s, "enter", gid="c" * 32) == (200, {"done": True, "say": None}) and s.hl_.position > 0


def test_a_stale_request_never_gives_back_the_reservation_of_the_entry_begun_since(t, monkeypatch):  # noqa: F811
    """Codex adversarial review of 18c4d1fd [high]: a request of gesture B read the account's older sequence A, paused;
    A ended and B began meanwhile — the request, its snapshot naming A, gave back B's reservation as a waiting press's.
    Only a claim still waiting, one the account's sequence does not name, is given back there: B's reservation whole,
    B placed."""
    from tests.test_orders_sequences import own, step
    s = _scene(t, 0)
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    assert step(s, "enter", gid="a" * 32)[0] == 200 and own(s).sequence()["gid"] == "a" * 32
    live, armed, inner = RL.Trading.live, [], []

    def paused(self, seq):
        if armed and not inner:
            inner.append(None)
            older = own(s).sequence()
            assert own(s).put(None, was=older)               # A ended meanwhile
            s.budget.release(older["rsv"])
            inner[0] = step(s, "enter", gid="b" * 32)       # B begun meanwhile
        return live(self, seq)
    monkeypatch.setattr(RL.Trading, "live", paused)
    armed.append(True)
    step(s, "enter", gid="b" * 32)                          # its snapshot: A
    seq = own(s).sequence()
    assert inner[0][0] == 200 and seq["gid"] == "b" * 32, inner
    assert s.budget.held(seq["rsv"]) > 0
    monkeypatch.setattr(RL.Trading, "live", live)
    assert run(s, "enter", gid="b" * 32) == (200, {"done": True, "say": None}) and s.hl_.position > 0


def test_a_close_during_a_spread_entry_s_claim_leaves_no_claim_behind(t, monkeypatch):  # noqa: F811
    """The same review [medium]: « Close » replaced a spread entry while its checks' room was being claimed — the claim,
    made again after Close gave it back, was left waiting (holding the pages and the background back until its lapse).
    Its sequence no longer naming it, given back at once."""
    from tests.test_orders_sequences import own, step
    s = _scene(t, 9)
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    _full(s)
    reservation, closed = B.Budget.reservation, []

    def racing(self, w, rid=None, **k):
        seq = own(s).sequence()
        if not closed and (seq or {}).get("spread") and rid == seq.get("rsv"):
            closed.append(rid)
            step(s, "close")                                # « Close » replaces it meanwhile
        return reservation(self, w, rid, **k)
    monkeypatch.setattr(B.Budget, "reservation", racing)
    status, out = step(s, "enter", gid="c" * 32)
    assert closed, (status, out)
    assert [x for x in s.budget.pacer._minute(s.clock_()) if len(x) > 3 and x[3] == closed[0]] == []


def test_another_account_s_waiting_claim_makes_an_admitted_entry_wait_never_busy(t, monkeypatch):  # noqa: F811
    """Codex adversarial review of 84db27a7 [high]: between an entry's top-up short and its checks' claim, another
    account's press claimed what was free, its pending beside it — the entry's claim, counting that pending, answered
    « Busy » though each fits the line alone, its sequence ended. A claim the line can hold alone waits for the others'
    (it gives back what it holds meanwhile, so that they complete): the entry told to wait, then placed."""
    from tests.test_orders_sequences import own
    s = _scene(t, 9)
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    _full(s)
    reservation, other = B.Budget.reservation, []

    def racing(self, w, rid=None, **k):
        seq = own(s).sequence()
        if not other and (seq or {}).get("spread") and rid == seq.get("rsv"):
            other.append(s.budget.pacer.reserve("press-another-account", 764, B.MINUTE - B.RESERVE, 60.0))
        return reservation(self, w, rid, **k)
    monkeypatch.setattr(B.Budget, "reservation", racing)
    assert run(s, "enter", gid="c" * 32) == (200, {"done": True, "say": None}) and s.hl_.position > 0
    assert other
