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
#: R0_EXACT + HELD_DEX × N, its top-up besides — measured here: 7 other dexes fit (764), 8 do not (824)
FITS = 7


@pytest.mark.parametrize("n", range(len(MAINNET) + 1))
def test_mainnet_first_entry_with_n_protected_dexes_the_compartments_burst_full(t, monkeypatch, n):  # noqa: F811
    """N dexes holding a position its stop protects, the pages and the background at their ceilings in a burst just
    before the press: N ≤ 1 admitted at once; up to FITS told to wait — what its press claimed kept, the background and
    the pages held back meanwhile — then placed, never refused; past FITS (8 to 10: the line cannot hold its three
    rounds of reads in one minute) said « Busy », nothing placed — the open limit (framing 67, « Mainnet : positions
    protégées sur plusieurs marchés HIP-3 »)."""
    s = _scene(t, n)
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    waits = _waits(monkeypatch)
    _full(s)
    status, out = run(s, "enter", gid="c" * 32)
    if n <= FITS:
        assert (status, out) == (200, {"done": True, "say": None}) and s.hl_.position > 0, (n, out)
        assert (waits == []) is (n <= 1) and sum(waits) <= 2 * 60_000, (n, waits)
        assert _held_orders(s) >= 3 * n                    # three reads a dex: its press and the entry's two checks
    else:
        assert status == 409 and out["say"].startswith("Busy — try again in") and not s.hl_.position, (n, out)
        assert not [p for p in s.hl_.sent if p["action"].get("type") == "order"]


@pytest.mark.parametrize("n", (0, 3, 7))
def test_mainnet_the_press_reserves_for_the_dexes_its_page_shows_before_it_reads(t, monkeypatch, n):  # noqa: F811
    """The account's page gave its state on each dex (its view, `Trading.given`): its press reserves R0_EXACT + HELD_DEX
    × N at once, before it reads anything — no top-up short, no wait for it on an empty minute."""
    s = _scene(t, n)
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    bodies = [{"type": "clearinghouseState", "user": A, **({"dex": d} if d else {})} for d in ["", *MAINNET]]
    s._keep_given(A, {json.dumps(b, sort_keys=True): s.hl_.info(b) for b in bodies})
    asked, reservation = [], B.Budget.reservation
    monkeypatch.setattr(B.Budget, "reservation", lambda self, w, rid=None, **k: (asked.append(w),
                                                                                 reservation(self, w, rid, **k))[1])
    waits = _waits(monkeypatch)
    assert run(s, "enter", gid="d" * 32) == (200, {"done": True, "say": None})
    #: 60 A DEX, MEASURED: its orders (20) read at the press and at both checks (`_held_orders`: three a dex)
    assert asked[0] == RL.R0_EXACT + 3 * 20 * n and waits == []


def test_testnet_unchanged_its_press_reserves_r0_discovery(t, monkeypatch):  # noqa: F811
    """Testnet's discovery path: its press reserves R0_DISCOVERY as before — patient as every entry's (framing 67,
    « Reprise de conception »), never sized on Mainnet's HELD_DEX."""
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
