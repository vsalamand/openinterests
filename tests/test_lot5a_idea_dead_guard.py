"""LOT 5a, AN IDEA DEAD BEFORE THE SEND (framing 61 §5.3, « Idée morte avant l'envoi »; §5.2 « Son origine »; ratified by
Vincent 2026-11-14).

A trade born from an idea is refused at Confirm, and nothing is sent at the trader's last validation, the reason said,
when the idea has ended: its validity end passed, or the price touched its ORIGINAL Stop or Target (from its origin,
whatever the ticket set) at any instant since the signal close — seen on the idea's own prices (Mainnet): the closed
1-hour candles, then the closed 1-minute candles since the last hour, then the mark now. A crossing seen is written once
and never revived. Candles unread or with a gap: refused. A free trade and a record from before the rule keep today's."""
from __future__ import annotations

import re

import pytest

from openinterests.research import manual
from openinterests.research import recommendations as recs
from openinterests.research.momentum_breakout import idea_card, ui
from tests.test_asset_page import scene
from tests.test_ideas_asset import _idea
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

H, M = 3_600_000, 60_000
NEW_KEYS = ("valid_until_ms", "stop", "target", "network")


def _at(s, ms) -> str:
    """An instant as the refusal says it: Paris time, its day when not the scene's today (`ui.until`)."""
    return re.sub(r"<[^>]+>", "", ui.until(ms, s.now_ms()))


def _scene(tmp_path):
    """The idea closed at the hour h0 (« 12:00 »); the clock at h0 + 25 min (« 12:25 »): no 1-hour candle closed yet."""
    s = scene(tmp_path)
    h0 = s.now_ms() // H * H
    s.tn.cycle(dt=(h0 + 25 * M - s.now_ms()) // 1000)
    return s, h0


def _plan(s, h0, short=False, ends=10 * H):
    p = {"entry": "10.8", "stop": "11", "target": "9", "r": "2"} if short else \
        {"entry": "10.2", "stop": "10", "target": "12", "r": "2"}
    return idea_card.plan_of(_idea("short" if short else "long", coin="AVAX", id="spot-bid-breakout-AVAX-1",
                                   name="Spot bid · Breakout", strategy="spot-bid-breakout", plan=p, close_ms=h0,
                                   valid_until_ms=h0 + ends))


def _touch(s, iv, t, low, high):
    s.tn.main.moves.setdefault(("AVAX", iv), {})[t] = (low, high)


def _confirm(s, plan, *edits):
    assert s.desk.prepare("AVAX", plan)["ok"]
    for e in edits:                                     # the ticket edited before Place order
        assert s.desk.prepare("AVAX", e)["ok"]
    st = s.desk.approve_asset("AVAX")["state"]
    return st["plan_id"], s.desk.press(st["plan_id"], "confirm", quote_at=st["quote"]["id"])


def _sent(s):
    s.tn.cycle(dt=2)
    s.tn.cycle()
    return s.entries()


def _refused(got, why):
    assert not got["ok"] and got["say"] == f"Not placed — {why}", got


# -- refused at Confirm, nothing sent ------------------------------------------------------------------------------

def test_a_stop_touched_in_a_minute_then_left_refuses_confirm_written_once(tmp_path, sdk_types):
    s, h0 = _scene(tmp_path)
    _touch(s, "1m", h0 + 10 * M, "9.95", "10.5")         # 12:10, the price back above by 12:25
    pid, got = _confirm(s, _plan(s, h0))
    _refused(got, f"the idea's stop was touched at {_at(s, h0 + 10 * M)}")
    assert _sent(s) == []
    s.tn.main.moves.clear()                             # the minute forgotten: a crossing seen is never revived
    st = s.desk.approve_asset("AVAX")["state"]
    _refused(s.desk.press(st["plan_id"], "confirm", quote_at=st["quote"]["id"]),
             f"the idea's stop was touched at {_at(s, h0 + 10 * M)}")
    assert _sent(s) == []
    [m] = manual.read(s.root)
    assert [e["reason"] for e in recs.events_of(s.root, m["id"]) if e.get("kind") == "idea_dead"] == ["stop"]


def test_a_crossing_after_confirm_and_before_the_send_sends_nothing(tmp_path, sdk_types):
    s, h0 = _scene(tmp_path)
    _pid, got = _confirm(s, _plan(s, h0))
    assert got["ok"], got
    _touch(s, "1m", h0 + 25 * M, "9.9", "10.5")          # the minute of Confirm, closed before the send's last check
    s.tn.cycle(dt=70)
    s.tn.cycle()
    assert s.entries() == []
    assert [l["why"] for l in s.log("no_trade")] == [f"the idea's stop was touched at {_at(s, h0 + 25 * M)}"]


def test_the_idea_s_original_stop_judges_whatever_the_ticket_set(tmp_path, sdk_types):
    s, h0 = _scene(tmp_path)
    _touch(s, "1m", h0 + 5 * M, "9.95", "10.5")          # under the idea's 10, above the ticket's 9.9
    _pid, got = _confirm(s, _plan(s, h0), {"stop": "9.9"})
    _refused(got, f"the idea's stop was touched at {_at(s, h0 + 5 * M)}")
    assert _sent(s) == []


def test_an_idea_past_its_validity_refuses_confirm(tmp_path, sdk_types):
    s, h0 = _scene(tmp_path)
    _pid, got = _confirm(s, _plan(s, h0, ends=20 * M))
    _refused(got, f"the idea ended at {_at(s, h0 + 20 * M)}")
    assert _sent(s) == []


@pytest.mark.parametrize("how", ["unread", "gap", "hour gap"])
def test_candles_unread_or_with_a_gap_refuse_confirm(tmp_path, sdk_types, how):
    s, h0 = _scene(tmp_path)
    plan = _plan(s, h0)
    if how == "unread":
        s.tn.main.unread.add("1m")
    elif how == "gap":
        s.tn.main.moves[("AVAX", "1m")] = {h0 + 7 * M: None}
    else:                                               # an idea closed 3 hours ago, one hour missing
        plan = _plan(s, h0 - 3 * H)
        s.tn.main.moves[("AVAX", "1h")] = {h0 - 2 * H: None}
    _pid, got = _confirm(s, plan)
    _refused(got, "the idea's prices could not be read")
    assert _sent(s) == []


@pytest.mark.parametrize("short", [False, True])
def test_the_target_touched_in_a_closed_hour_refuses_confirm(tmp_path, sdk_types, short):
    s, h0 = _scene(tmp_path)
    _touch(s, "1h", h0 - H, *(("8.9", "10.5") if short else ("10.5", "12.1")))
    _pid, got = _confirm(s, _plan(s, h0 - 2 * H, short))
    _refused(got, f"the idea's Target was touched at {_at(s, h0 - H)}")
    assert _sent(s) == []


def test_a_short_s_stop_touched_in_a_minute_refuses_confirm(tmp_path, sdk_types):
    s, h0 = _scene(tmp_path)
    _touch(s, "1m", h0 + 12 * M, "10.5", "11.02")
    _pid, got = _confirm(s, _plan(s, h0, short=True))
    _refused(got, f"the idea's stop was touched at {_at(s, h0 + 12 * M)}")
    assert _sent(s) == []


def test_the_minute_not_closed_is_seen_through_the_mark(tmp_path, sdk_types):
    s, h0 = _scene(tmp_path)
    s.tn.main.marks["AVAX"] = "9.98"
    _pid, got = _confirm(s, _plan(s, h0))
    _refused(got, f"the idea's stop was touched at {_at(s, s.now_ms())}")


@pytest.mark.parametrize("during", ["its prices' read", "the isolation"])
def test_an_idea_ending_during_the_send_s_reads_sends_nothing(tmp_path, sdk_types, monkeypatch, during):
    """Its end judged on the clock after the guard's own reads, and again just before the order leaves (Codex, 2026-11-14)."""
    s, h0 = _scene(tmp_path)
    _pid, got = _confirm(s, _plan(s, h0, ends=30 * M))
    assert got["ok"], got

    def late(f):
        def slow(*a, **k):
            s.tn.sc.t += 600                            # ten minutes in this read: past the idea's end at 12:30
            return f(*a, **k)
        return slow
    if during == "its prices' read":
        s.tn.main._prices = late(s.tn.main._prices)
    else:
        monkeypatch.setattr(s.tn.trader, "_isolate", late(s.tn.trader._isolate))
    s.tn.cycle(dt=2)
    s.tn.cycle()
    assert s.entries() == []
    assert [l["why"] for l in s.log("no_trade")] == [f"the idea ended at {_at(s, h0 + 30 * M)}"]
    if during == "its prices' read":                    # judged at once: no margin set for an idea already over
        assert s.log("margin") == []


# -- controls: today's behaviour ---------------------------------------------------------------------------------

@pytest.mark.parametrize("which", ["idea", "free", "before"])
def test_untouched_free_and_earlier_trades_are_placed_as_today(tmp_path, sdk_types, which):
    s, h0 = _scene(tmp_path)
    plan = _plan(s, h0)
    if which == "free":
        plan = {k: v for k, v in plan.items() if k != "origin"}
    elif which == "before":                             # an origin written before this lot: no levels recorded
        plan = dict(plan, origin={k: v for k, v in plan["origin"].items() if k not in NEW_KEYS})
    if which != "idea":                                 # the idea's stop touched: neither is judged by it
        _touch(s, "1m", h0 + 10 * M, "9.95", "10.5")
    _pid, got = _confirm(s, plan)
    assert got["ok"], got
    assert len(_sent(s)) == 1 and s.log("no_trade") == []
