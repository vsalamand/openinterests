"""THE END OF A TRADE AND A STOP THAT COVERS ONLY PART OF IT (framing 61 §5.1, S3 and S4; ratified for fixing by
Vincent, 2026-11-14).

S3 — `Trader._exit` cancelled the reduce-only stops FIRST, then asked the entry's remainder to be cancelled without
waiting for it: a remainder that filled after the flat reading reopened a position with no stop until the next cycle,
and nothing exited it. One end condition now: the entry terminal (its remainder read terminal), its fills reconciled,
the position read flat, the exit's outcomes resolved — THE STOP IS CANCELLED LAST; a position reopened meanwhile is
protected (the normal `_protect` path) and exited again.

S4 — after a refused replacement, `_protect` read ANY live stop as « the previous stop stays » and answered protected,
even when that stop covered 1 unit of a position grown to 5; the « level crossed without protection » close was never
reached. Three states now: fully covered, partly covered (a critical alert « partly protected — X of Y », retried
every cycle, never counted protected), not covered; a level crossed while not fully covered closes the whole position
read fresh, reduce-only, as when no stop is accepted. Shorts mirror everything."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from tests import test_recommendations_trader as rtt
from tests.test_close_position_short import ask_close
from tests.test_prepared_entry_trader_lifecycle import _prepared
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

IOC = {"limit": {"tif": "Ioc"}}


def _rests(tn, cloid) -> bool:
    return any(o["cloid"] == cloid for o in tn.book.resting.values())


def _stops(tn) -> list:
    """The trader's own stops resting — never the stop attached to a prepared entry (`parent`), which protects
    nothing before the parent's complete fill."""
    return [o for o in tn.book.resting.values()
            if o["trigger"] is not None and o["reduce_only"] and o.get("parent") is None]


def _covered(tn, short) -> bool:
    """Nothing held, or a stop of ours resting on the closing side for at least the quantity held."""
    held = abs(tn.held())
    return held == 0 or any(o["side"] == ("B" if short else "A") and o["sz"] >= held for o in _stops(tn))


def _watch_stop_cancels(tn, entry) -> list:
    """Every cancel of one of our stops that leaves NO stop resting while the entry's remainder still rests or a
    position is held: the stop was not the last thing cancelled."""
    bad, original = [], tn.book.cancel

    def cancel(name, cloid):
        was_stop = any(o["cloid"] == cloid for o in _stops(tn))
        answer = original(name, cloid)
        if was_stop and not _stops(tn) and (_rests(tn, entry) or tn.held() != 0):
            bad.append({"cloid": cloid, "entry_rests": _rests(tn, entry), "held": tn.held()})
        return answer
    tn.book.cancel = cancel
    return bad


def _refuse_triggers(tn) -> list:
    """Testnet refuses every trigger order from now on (as in `test_close_position_short`); the refusals are listed."""
    refused, original = [], tn.book.order

    def order(name, is_buy, sz, px, order_type, reduce_only, cloid):
        if "trigger" in order_type:
            tn.book.calls.append({"verb": "order", "type": order_type})
            refused.append(sz)
            return {"status": "ok", "response": {"type": "order", "data": {
                "statuses": [{"error": "Invalid trigger price."}]}}}
        return original(name, is_buy, sz, px, order_type, reduce_only, cloid)
    tn.book.order = order
    return refused


def _closes(tn, short) -> list:
    """The reduce-only IOC orders sent on the closing side: the closes, never a stop or a Target."""
    return [c for c in tn.orders(buy=short, reduce_only=True) if c["type"] == IOC]


def _partly(tmp_path, *, short, fraction="0.5"):
    """An entry partly filled, its remainder RESTING under its oid and cloid (the double's model of a limit's
    remainder), the part filled under the trader's own stop."""
    s = (rtt.ShortTN if short else rtt.RecTN)(tmp_path)
    s.tn.book.ioc_fraction, s.tn.book.rest_remainder = D(fraction), True
    s.confirm()
    s.tn.cycle(dt=2)
    s.tn.book.ioc_fraction = D(1)                           # from now on an IOC (a close) fills whole
    s.tn.cycle(dt=11)
    entry = s.proposal()["cloid"]
    assert s.tn.held() != 0 and _rests(s.tn, entry) and len(_stops(s.tn)) == 1
    return s, entry


def _gtc_long(tmp_path, monkeypatch):
    """A prepared GTC entry at 3.30 (Mainnet readiness plan, M3), 100 of it filled and under the trader's stop."""
    s = _prepared(tmp_path, monkeypatch)
    entry = s.proposal()["cloid"]
    s.confirm()
    s.tn.cycle(dt=2)
    s.tn.book.fill_part(entry, 100, px="3.30")
    s.tn.cycle()
    s.tn.cycle()
    assert s.tn.held() == 100 and _rests(s.tn, entry) and [o["sz"] for o in _stops(s.tn)] == [100]
    return s, entry


def _ends_once_the_remainder_is_cancelled(s, entry, short) -> None:
    """The remainder's cancel takes effect at last: it is read terminal, THEN the stops go, then the trade closes."""
    s.tn.book.cancel_noop.discard(entry)
    for _ in range(8):
        s.tn.cycle(dt=30)                                   # a cancel is sent once a minute at most
        assert _covered(s.tn, short)
    assert not _rests(s.tn, entry) and s.tn.held() == 0
    assert not s.tn.book.resting                            # nothing of ours left
    assert len(s.tn.log("closed")) == 1


# -- S3 · the end order -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("side", ["gtc-long", "short"])
def test_a_close_keeps_the_stop_until_the_remainder_is_terminal_and_exits_what_the_remainder_reopens(
        tmp_path, monkeypatch, sdk_types, side):
    short = side == "short"
    s, entry = _partly(tmp_path, short=True) if short else _gtc_long(tmp_path, monkeypatch)
    bad = _watch_stop_cancels(s.tn, entry)
    s.tn.book.cancel_noop.add(entry)                        # the remainder's cancel is answered, without effect
    ask_close(s)
    for _ in range(3):
        s.tn.cycle()
        assert _covered(s.tn, short)
    assert s.tn.held() == 0 and _rests(s.tn, entry)         # flat, the remainder still resting
    s.tn.book.fill_part(entry, 40, px="3.45" if short else "3.30")   # it fills AFTER the flat reading
    assert _covered(s.tn, short), "the position the remainder reopened rests without a stop"
    for _ in range(3):
        s.tn.cycle()
        assert _covered(s.tn, short)
    assert s.tn.held() == 0                                 # the reopened quantity exited
    assert any(c["sz"] == 40.0 for c in _closes(s.tn, short))
    _ends_once_the_remainder_is_cancelled(s, entry, short)
    assert bad == [], "a stop was cancelled before the remainder was terminal"
    assert s.tn.log("closed")[0]["outcome"] == "closed by you"


@pytest.mark.parametrize("short", [False, True], ids=["long", "short"])
def test_a_stop_hit_then_the_remainder_filling_is_protected_and_exited_again(tmp_path, sdk_types, short):
    s, entry = _partly(tmp_path, short=short)
    bad = _watch_stop_cancels(s.tn, entry)
    s.tn.book.cancel_noop.add(entry)
    s.tn.tick("3.75" if short else "3.10")                  # through the stop
    for _ in range(2):
        s.tn.cycle()
    assert s.tn.held() == 0 and _rests(s.tn, entry)
    s.tn.tick("3.45")                                       # the price comes back
    s.tn.book.fill_part(entry, 40, px="3.45")               # the remainder fills after the flat reading
    for _ in range(3):
        s.tn.cycle()
        assert _covered(s.tn, short)
    assert s.tn.held() == 0, "the position the remainder reopened is not exited"
    assert any(c["sz"] == 40.0 for c in _closes(s.tn, short))
    _ends_once_the_remainder_is_cancelled(s, entry, short)
    assert bad == []
    assert s.tn.log("closed")[0]["outcome"] == "stop"       # said by the exit that ended it, never by the reopen


@pytest.mark.parametrize("short", [False, True], ids=["long", "short"])
def test_the_stop_is_the_last_thing_cancelled(tmp_path, sdk_types, short):
    """The Target reached while the remainder still rests: the stop stays until the remainder reads terminal."""
    s, entry = _partly(tmp_path, short=short)
    bad = _watch_stop_cancels(s.tn, entry)
    s.tn.book.cancel_noop.add(entry)
    s.tn.tick("3.09" if short else "3.63")                  # the Target sale executes: flat
    for _ in range(3):
        s.tn.cycle()
    assert s.tn.held() == 0 and _rests(s.tn, entry)
    assert len(_stops(s.tn)) == 1, "the stop was cancelled while the remainder still rests"
    _ends_once_the_remainder_is_cancelled(s, entry, short)
    assert bad == []
    stop_cancels = [i for i, c in enumerate(s.tn.book.calls) if c["verb"] == "cancel"
                    and c["cloid"] != entry and i > max(j for j, x in enumerate(s.tn.book.calls)
                                                        if x["verb"] == "cancel" and x["cloid"] == entry)]
    assert stop_cancels                                     # the stop's cancel follows the remainder's last one


# -- S4 · partial coverage --------------------------------------------------------------------------------------------

@pytest.mark.parametrize("short", [False, True], ids=["long", "short"])
def test_a_stop_covering_part_of_the_position_is_alerted_never_protected_and_closed_once_crossed(
        tmp_path, monkeypatch, sdk_types, short):
    #: 1 unit filled of 389 (short) or 180 (long), under its stop
    s, entry = _partly(tmp_path, short=short, fraction="0.003" if short else "0.006")
    assert abs(s.tn.held()) == 1
    refused = _refuse_triggers(s.tn)
    s.tn.book.fill_part(entry, 4, px="3.45")                # the position grows to 5; the stop still covers 1
    gated = []
    real = s.tn.trader._target_sale
    monkeypatch.setattr(s.tn.trader, "_target_sale", lambda *a, **k: (gated.append(a), real(*a, **k)))
    for n in range(1, 4):
        s.tn.cycle()
        assert len(refused) == n                            # the replacement retried every cycle
    assert abs(s.tn.held()) == 5 and [o["sz"] for o in _stops(s.tn)] == [1]
    alerts = [m for m in s.tn.sent if "partly protected" in m]
    assert len(alerts) == 1 and alerts[0].startswith("⚠️") and "1 of 5" in alerts[0]
    assert not [m for m in s.tn.sent if "the previous stop stays" in m]
    assert gated == []                                      # never counted protected
    s.tn.book.marks["COINA"] = D("3.71" if short else "3.17")   # the level crossed, the 1-unit stop not yet run
    s.tn.cycle()
    assert [c["sz"] for c in _closes(s.tn, short)] == [5.0]  # the whole position, read fresh, reduce-only
    assert s.tn.held() == 0
    assert any(l.get("why") == "stop crossed before protection" for l in s.tn.log("close"))


@pytest.mark.parametrize("short", [False, True], ids=["long", "short"])
def test_a_stop_covering_the_whole_position_after_a_refused_replacement_still_protects(tmp_path, sdk_types, short):
    """Fully covered (the level moved, the new stop refused, the old one still for the whole quantity): the previous
    stop stays — no partial alert, no close while the mark is on the safe side."""
    s, entry = _partly(tmp_path, short=short)
    refused = _refuse_triggers(s.tn)
    trade = s.tn.trader._trades()[0]
    level = D("3.65") if short else D("3.25")
    s.tn.trader._note("level", intention_id=trade["ident"], level=str(level), set=True)
    s.tn.cycle()
    assert refused and len(_stops(s.tn)) == 1
    assert [m for m in s.tn.sent if "the previous stop stays" in m]
    assert not [m for m in s.tn.sent if "partly protected" in m]
    assert not _closes(s.tn, short) and s.tn.held() != 0


@pytest.mark.parametrize("short", [False, True], ids=["long", "short"])
def test_a_reopened_position_no_close_can_fill_is_tried_five_times_then_alerted_under_its_stop(tmp_path, sdk_types,
                                                                                              short):
    """A thin market (Testnet PYTH had no trade for 243 of ~770 hours): the close of what the remainder reopened finds
    no match. It is sent `MAX_CLOSE_ATTEMPTS` times, never once every cycle forever, then said once — under its stop."""
    from openinterests.research.momentum_breakout import trader as T
    s, entry = _partly(tmp_path, short=short)
    s.tn.book.cancel_noop.add(entry)
    s.tn.tick("3.75" if short else "3.10")
    for _ in range(2):
        s.tn.cycle()
    s.tn.tick("3.45")
    s.tn.book.fill_part(entry, 40, px="3.45")
    s.tn.book.ioc_fraction = D(0)                           # no counterpart: every close finds nothing
    for _ in range(T.MAX_CLOSE_ATTEMPTS + 6):
        s.tn.cycle()
        assert _covered(s.tn, short)
    assert len([c for c in _closes(s.tn, short) if c["sz"] == 40.0]) == T.MAX_CLOSE_ATTEMPTS
    [alert] = [x for x in s.tn.sent if "reopened after the exit" in x]
    assert alert.startswith("⚠️") and "40" in alert


# -- Codex adversarial review of this fix (2026-11-14): one budget for every close after the flat reading; the exit's
#    reason is the one that ended the trade, never a recovery fill ------------------------------------------------------

@pytest.mark.parametrize("short", [False, True], ids=["long", "short"])
def test_after_the_flat_reading_the_crossed_level_close_never_bypasses_the_budget(tmp_path, sdk_types, short):
    """A reopened position, its new stop refused and the level crossed, no close ever filling: the crossed-level close
    of `_protect` used to send every cycle on its own; every close after the flat reading shares one budget."""
    from openinterests.research.momentum_breakout import trader as T
    s, entry = _partly(tmp_path, short=short)
    s.tn.book.cancel_noop.add(entry)
    s.tn.tick("3.75" if short else "3.10")
    for _ in range(2):
        s.tn.cycle()
    assert s.tn.held() == 0
    _refuse_triggers(s.tn)
    s.tn.book.ioc_fraction = D(0)
    s.tn.book.fill_part(entry, 40, px="3.45")              # reopened while the price is beyond the stop
    for _ in range(T.MAX_CLOSE_ATTEMPTS + 6):
        s.tn.cycle()
    assert len([c for c in _closes(s.tn, short) if c["sz"] == 40.0]) == T.MAX_CLOSE_ATTEMPTS


@pytest.mark.parametrize("short", [False, True], ids=["long", "short"])
def test_a_retained_stop_filling_what_reopened_after_a_target_exit_never_rewrites_target(tmp_path, sdk_types, short):
    s, entry = _partly(tmp_path, short=short)
    s.tn.book.cancel_noop.add(entry)
    s.tn.tick("3.09" if short else "3.63")                  # the Target sale executes: flat
    for _ in range(3):
        s.tn.cycle()
    assert s.tn.held() == 0
    s.tn.tick("3.45")
    s.tn.book.fill_part(entry, 40, px="3.45")               # the remainder reopens 40
    s.tn.cycle()
    s.tn.tick("3.75" if short else "3.10")                  # the stop kept for them executes
    for _ in range(3):
        s.tn.cycle()
    _ends_once_the_remainder_is_cancelled(s, entry, short)
    assert s.tn.log("closed")[0]["outcome"] == "target"


@pytest.mark.parametrize("short", [False, True], ids=["long", "short"])
def test_close_pressed_while_a_reopen_is_exited_never_rewrites_the_exit_reason(tmp_path, sdk_types, short):
    s, entry = _partly(tmp_path, short=short)
    s.tn.book.cancel_noop.add(entry)
    s.tn.tick("3.75" if short else "3.10")                  # through the stop: flat
    for _ in range(2):
        s.tn.cycle()
    s.tn.tick("3.45")
    s.tn.book.ioc_fraction = D(0)                           # the reopen's close finds nobody yet
    s.tn.book.fill_part(entry, 40, px="3.45")
    s.tn.cycle()
    ask_close(s)
    s.tn.book.ioc_fraction = D(1)
    for _ in range(3):
        s.tn.cycle()
    _ends_once_the_remainder_is_cancelled(s, entry, short)
    assert s.tn.log("closed")[0]["outcome"] == "stop"


@pytest.mark.parametrize("short", [False, True], ids=["long", "short"])
def test_refusals_before_sending_alternating_with_unfilled_closes_still_end_at_the_budget(tmp_path, sdk_types, short):
    """Codex adversarial review, second pass: a refused attempt's boundary was handed out again, and the send that then
    left under it was excused from the budget with the refusal — alternating refusals and unfilled sends never ended."""
    from openinterests.research.machine.execution import ExecutionRefusal
    from openinterests.research.momentum_breakout import trader as T
    s, entry = _partly(tmp_path, short=short)
    s.tn.book.cancel_noop.add(entry)
    s.tn.tick("3.75" if short else "3.10")
    for _ in range(2):
        s.tn.cycle()
    s.tn.tick("3.45")
    s.tn.book.fill_part(entry, 40, px="3.45")
    s.tn.book.ioc_fraction = D(0)
    real, calls = s.tn.trader.ex.close_position, {"n": 0}

    def every_other(**kw):
        calls["n"] += 1
        if calls["n"] % 2:
            raise ExecutionRefusal("COINA: a fresh reading failed before sending")
        return real(**kw)
    s.tn.trader.ex.close_position = every_other
    for _ in range(4 * T.MAX_CLOSE_ATTEMPTS):
        s.tn.cycle()
    assert len([c for c in _closes(s.tn, short) if c["sz"] == 40.0]) == T.MAX_CLOSE_ATTEMPTS
