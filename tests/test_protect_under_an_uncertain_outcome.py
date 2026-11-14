"""AN UNCERTAIN ORDER OUTCOME NEVER STOPS THE PROTECTION (framing 61 §5.1, S1; fix authorised by Vincent, 2026-11-14).

A cancel without an answer makes the coin's journal exposure UNDETERMINED. `Trader._manage_one` then said « an order
outcome is not confirmed … nothing new on this contract until it is » and RETURNED before `_protect` and before the
remainder's end — and `Executor.protect` itself refused an undetermined coin. An entry partly filled whose remainder's
cancel got no answer kept filling with NO stop for what filled, and the cancel was never sent again.

Two states are told apart now. AN UNCERTAIN OUTCOME, THE POSITION READABLE: the position read FRESH at the exchange keeps
a reduce-only stop sized to that reading (reduce-only can never open nor enlarge), and the remainder's cancel is sent
again, once a minute at most (a cancel opens nothing); nothing that opens is ever sent. THE POSITION UNREADABLE: nothing
automatic — the alert and an explicit intervention, as before. The alert is said in both. Shorts mirror."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.research.machine.execution import UNDETERMINED, UNKNOWN
from tests import test_recommendations_trader as rtt
from tests.profile_scene import set_profile
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

UNCERTAIN = "an order outcome is not confirmed"


def _stops(tn) -> list:
    """The trader's own stops resting — never the stop attached to the entry (`parent`), which protects nothing before
    the parent's complete fill."""
    return [o for o in tn.book.resting.values()
            if o["trigger"] is not None and o["reduce_only"] and o.get("parent") is None]


def _covered(tn, short) -> bool:
    """Nothing held, or a stop of ours resting on the closing side for at least the quantity held."""
    held = abs(tn.held())
    return held == 0 or any(o["side"] == ("B" if short else "A") and o["sz"] >= held for o in _stops(tn))


def _rests(tn, cloid) -> bool:
    return any(o["cloid"] == cloid for o in tn.book.resting.values())


def _unanswered(tn, cloid) -> list:
    """The entry's cancel reaches nobody: no answer (a network cut), the order still resting. Each try is listed with
    its instant; `answered` set to True lets the next cancel through."""
    tries, original = [], tn.book.cancel

    def cancel(name, c):
        if c == cloid and not tn.answered:
            tn.book.calls.append({"verb": "cancel", "coin": name, "cloid": c})
            tries.append(tn.sc.t)
            raise ConnectionError("no answer")
        return original(name, c)
    tn.answered = False
    tn.book.cancel = cancel
    return tries


def _opening(tn, since) -> list:
    """Every call after `since` that could open or enlarge a position: an order or a bulk not reduce-only, a modify."""
    return [c for c in tn.book.calls[since:]
            if (c["verb"] in ("order", "bulk") and not c["reduce_only"]) or c["verb"] == "modify"]


def _prepared(tmp_path, monkeypatch, *, short):
    """A PREPARED GTC ENTRY (Mainnet readiness plan, M3) — a buy limit at 3.30 or a sell limit at 3.50 — 100 of it
    filled and under the trader's own stop, the remainder resting."""
    if short:
        base = rtt.a_short
        monkeypatch.setattr(rtt, "a_short", lambda t: {**base(t), "order": {"kind": "limit", "price": "3.50"}})
        s = rtt.ShortTN(tmp_path)
    else:
        base = rtt.a_rec
        monkeypatch.setattr(rtt, "a_rec", lambda t, **over: base(t, order={"kind": "limit", "price": "3.30"}, **over))
        s = rtt.RecTN(tmp_path)
    entry = s.proposal()["cloid"]
    assert s.proposal().get("tif") == "Gtc"
    s.confirm()
    s.tn.cycle(dt=2)
    px = "3.50" if short else "3.30"
    s.tn.book.fill_part(entry, 100, px=px)
    s.tn.cycle()
    s.tn.cycle()
    assert abs(s.tn.held()) == 100 and _rests(s.tn, entry) and [o["sz"] for o in _stops(s.tn)] == [100]
    return s, entry, px


def _uncertain(s, entry) -> list:
    """The remainder's cancel decided (the Profile no longer gives the sealed size) and sent without an answer: the
    coin's journal exposure is UNDETERMINED, the alert said."""
    tries = _unanswered(s.tn, entry)
    set_profile(s.tn.sc.root, "20000")
    s.tn.cycle()
    assert s.tn.log("entry_cancel") and tries
    assert s.tn.trader.ex.exposure()["COINA"] is UNDETERMINED
    assert _rests(s.tn, entry)
    s.tn.cycle()                                            # the next cycle reads the uncertainty: said
    assert [m for m in s.tn.sent if UNCERTAIN in m]
    return tries


@pytest.mark.parametrize("short", [False, True], ids=["long", "short"])
def test_an_uncertain_cancel_keeps_every_new_fill_under_a_stop_and_sends_the_cancel_again(
        tmp_path, monkeypatch, sdk_types, short):
    s, entry, px = _prepared(tmp_path, monkeypatch, short=short)
    since = len(s.tn.book.calls)
    tries = _uncertain(s, entry)
    held = 100
    for qty in (30, 20, 25):                                # the remainder keeps filling, cycle after cycle
        s.tn.book.fill_part(entry, qty, px=px)
        held += qty
        for _ in range(2):
            s.tn.cycle(dt=25)
            assert s.tn.trader.ex.exposure()["COINA"] is UNDETERMINED     # still uncertain: the cancel unanswered
            assert abs(s.tn.held()) == held
            assert _covered(s.tn, short), f"{held} held, the stops resting cover {[o['sz'] for o in _stops(s.tn)]}"
    assert [o["sz"] for o in _stops(s.tn)] == [held]        # one stop of ours, for the whole position read
    assert all(o["side"] == ("B" if short else "A") for o in _stops(s.tn))
    #: THE CANCEL GOES AGAIN, never twice within a minute
    assert len(tries) >= 3
    assert all(b - a >= 60 for a, b in zip(tries, tries[1:])), tries
    assert _opening(s.tn, since) == [], "an order that opens left under an uncertain outcome"
    assert [m for m in s.tn.sent if UNCERTAIN in m]         # the alert stays said
    #: THE CANCEL ANSWERED AT LAST: the remainder read terminal, the uncertainty resolved, the position still covered
    s.tn.answered = True
    for _ in range(4):
        s.tn.cycle(dt=61)
        assert _covered(s.tn, short)
    assert not _rests(s.tn, entry) and abs(s.tn.held()) == held
    assert s.tn.trader.ex.exposure()["COINA"] is not UNDETERMINED
    assert _opening(s.tn, since) == []


@pytest.mark.parametrize("short", [False, True], ids=["long", "short"])
def test_an_uncertain_outcome_on_an_unreadable_position_sends_nothing_and_says_it(tmp_path, monkeypatch, sdk_types,
                                                                                   short):
    """The control: the position itself cannot be read — nothing automatic, not a stop, not a cancel; the alert said."""
    s, entry, px = _prepared(tmp_path, monkeypatch, short=short)
    _uncertain(s, entry)
    s.tn.trader.ex.transport.snapshot = lambda: {"outcome": UNKNOWN, "why": "ConnectionError: no answer"}
    since = len(s.tn.book.calls)
    s.tn.book.fill_part(entry, 30, px=px)
    for _ in range(4):
        s.tn.cycle(dt=61)
    assert [c for c in s.tn.book.calls[since:] if c["verb"] in ("order", "bulk", "modify", "cancel")] == []
    assert [o["sz"] for o in _stops(s.tn)] == [100]         # nothing moved: the stop resting stays as it was
    assert [m for m in s.tn.sent if UNCERTAIN in m]


@pytest.mark.parametrize("short", [False, True], ids=["long", "short"])
def test_a_stop_whose_answer_is_lost_but_read_resting_is_never_sent_again_every_cycle(tmp_path, monkeypatch, sdk_types,
                                                                                      short):
    """The bound on the fresh path itself: every stop placement lands at the exchange and its answer is lost — each new
    stop is itself in doubt. Read resting by the next fresh reading, for the quantity held, it protects: one stop per
    quantity read, never one more each cycle."""
    s, entry, px = _prepared(tmp_path, monkeypatch, short=short)
    _uncertain(s, entry)
    placed, original = [], s.tn.book.order

    def order(name, is_buy, sz, p, order_type, reduce_only, cloid):
        if "trigger" in order_type:
            placed.append(sz)
            original(name, is_buy, sz, p, order_type, reduce_only, cloid)   # it rests at the exchange …
            raise ConnectionError("no answer")                              # … and the answer is lost
        return original(name, is_buy, sz, p, order_type, reduce_only, cloid)
    s.tn.book.order = order
    s.tn.book.fill_part(entry, 30, px=px)
    for _ in range(8):
        s.tn.cycle()
        assert _covered(s.tn, short)
    assert placed == [130.0], placed                        # one stop for the 130 read, never re-sent each cycle


@pytest.mark.parametrize("short", [False, True], ids=["long", "short"])
def test_a_position_read_on_the_other_side_gets_no_stop_guessed_for_it(tmp_path, monkeypatch, sdk_types, short):
    """The bound on a fresh reading that contradicts the trade: a long read short (or the reverse) is not this trade's
    position — no stop is sized on it, the alert stands."""
    s, entry, px = _prepared(tmp_path, monkeypatch, short=short)
    _uncertain(s, entry)
    s.tn.book.positions["COINA"] = D(50) if short else D(-50)
    since = len(s.tn.book.calls)
    for _ in range(3):
        s.tn.cycle()
    assert [c for c in s.tn.book.calls[since:] if c["verb"] in ("order", "bulk", "modify")] == []
