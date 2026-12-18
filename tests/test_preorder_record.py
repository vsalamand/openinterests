"""THE REVIEW'S RECORD (epic-pre-order-review, S1.4; technical design 2.0.0 §3 « The trace », AT-20; PRD 4.4 « Measure »):
a session opens at the first settled state with a flag, keyed by its original order; it ends sent or changed at the
first entry journaled on its market within 60 minutes of its last settled state, abandoned 60 minutes after that state
with none. The rows said today are those of the state at the press of each entry sent today on that market. The journal
not read is never « no entry »: no outcome, nothing said."""
from __future__ import annotations

import json

from openinterests.preorder import record as rc

T0 = 1_797_242_400_000                    # 2026-12-14 10:00 UTC
MIN = 60_000
TICKET = {"side": "long", "type": "limit", "entry": "662", "stop": "650", "target": "690", "size": "1.5",
          "leverage": "3"}
RED = {"id": "I2", "left": "Stop just past PDL", "right": "$650.00", "colour": "red", "horizon": "swing",
       "levels": ["PDL"]}
AMBER = {"id": "D7", "left": "Against the 1D downtrend", "right": "ADX 31", "colour": "amber", "horizon": "swing",
         "levels": []}
NOTHING = {"id": "NOTHING", "left": "✓ Nothing flagged", "right": "", "colour": "white"}


def drawn(t, shown, ticket=TICKET, coin="ETH", session=None, alert=None) -> dict:
    return {"kind": "drawn", "t_ms": t, "coin": coin, "ticket": dict(ticket), "shown": shown, "fired": [],
            "session": session, "hash": f"h{t}", "alert_id": alert}


def held(t, session, coin="ETH", h=None) -> dict:
    return {"kind": "held", "t_ms": t, "coin": coin, "session": session, "hash": h}


def entry(at, cloid="0xc1", coin="ETH", **over) -> dict:
    e = {"coin": coin, "at": at, "long": True, "gtc": True, "limit": "662", "qty": "1.5", "stop": "650",
         "target": "690", "cloid": cloid}
    e.update(over)
    return e


def journal(*es) -> dict:
    return {f"{e['coin']}@{e['at']}": e for e in es}


KEY = f"ETH@{T0}"


def flagged_session(*more) -> list:
    """A flagged original settled at T0, its later settled states at `more`."""
    return [drawn(T0, [RED]), held(T0 + 3_000, KEY)] + [held(t, KEY) for t in more]


def test_at20_a_flagged_session_with_no_entry_for_60_minutes_is_abandoned():
    lines = flagged_session()
    assert rc.outcomes(lines, journal(), T0 + 3_000 + 59 * MIN)[0]["outcome"] == rc.OPEN
    got = rc.outcomes(lines, journal(), T0 + 3_000 + 61 * MIN)
    assert got == [{"session": KEY, "original_t_ms": T0, "outcome": rc.ABANDONED, "entry": None, "alert_id": None}]


def test_at20_an_entry_equal_to_the_original_is_sent_with_its_cloid():
    got = rc.outcomes(flagged_session(), journal(entry(T0 + 10 * MIN, cloid="0xabc")), T0 + 11 * MIN)
    assert got[0]["outcome"] == rc.SENT and got[0]["entry"] == {"cloid": "0xabc", "at": T0 + 10 * MIN}


def test_at20_a_different_stop_is_changed():
    """The state at the press (the last drawn line before the entry) is the order sent."""
    lines = flagged_session() + [drawn(T0 + 9 * MIN, [RED], ticket=dict(TICKET, stop="655"), session=KEY)]
    got = rc.outcomes(lines, journal(entry(T0 + 10 * MIN, stop="655")), T0 + 11 * MIN)
    assert got[0]["outcome"] == rc.CHANGED and got[0]["entry"]["cloid"] == "0xc1"


def test_at20_a_target_set_on_the_position_after_the_send_leaves_it_sent():
    """The relay rewrites the journal's line at each later gesture (a target set, a stop removed, a limit modified):
    the outcome reads the order at its press, never the position as managed since (reviews of 1de0a541)."""
    got = rc.outcomes(flagged_session(), journal(entry(T0 + 10 * MIN, target="720", stop=None)), T0 + 30 * MIN)
    assert got[0]["outcome"] == rc.SENT


def test_at20_an_entry_on_the_other_side_is_changed():
    got = rc.outcomes(flagged_session(), journal(entry(T0 + 10 * MIN, long=False)), T0 + 11 * MIN)
    assert got[0]["outcome"] == rc.CHANGED


def test_the_original_is_the_first_flagged_settled_state_not_a_later_change():
    """The session keeps its original: a later settled state at another stop, then an entry at that stop, is changed."""
    lines = flagged_session() + [drawn(T0 + 5 * MIN, [RED], ticket=dict(TICKET, stop="655"), session=KEY),
                                 held(T0 + 5 * MIN + 3_000, KEY)]
    got = rc.outcomes(lines, journal(entry(T0 + 6 * MIN, stop="655")), T0 + 7 * MIN)
    assert got[0]["outcome"] == rc.CHANGED


def test_a_settled_state_keeps_the_session_open_past_60_minutes_from_its_original():
    lines = flagged_session(T0 + 50 * MIN, T0 + 100 * MIN)
    assert rc.outcomes(lines, journal(), T0 + 140 * MIN)[0]["outcome"] == rc.OPEN
    assert rc.outcomes(lines, journal(entry(T0 + 150 * MIN)), T0 + 151 * MIN)[0]["outcome"] == rc.SENT


def test_an_entry_more_than_60_minutes_after_the_last_settled_state_ends_nothing_but_abandons():
    got = rc.outcomes(flagged_session(), journal(entry(T0 + 90 * MIN)), T0 + 91 * MIN)
    assert got[0]["outcome"] == rc.ABANDONED


def test_an_entry_on_another_market_or_before_the_original_is_not_the_session_s():
    es = journal(entry(T0 + 5 * MIN, coin="BTC"), entry(T0 - MIN))
    assert rc.outcomes(flagged_session(), es, T0 + 6 * MIN)[0]["outcome"] == rc.OPEN


def test_a_session_with_its_outcome_written_is_not_given_again():
    lines = flagged_session() + [{"kind": "outcome", "t_ms": T0 + 70 * MIN, "coin": "ETH", "session": KEY,
                                  "outcome": rc.ABANDONED}]
    assert rc.outcomes(lines, journal(), T0 + 80 * MIN) == []


def test_the_journal_not_read_gives_no_outcome_never_abandoned():
    assert rc.outcomes(flagged_session(), None, T0 + 5 * 60 * MIN) == []


def test_the_outcome_carries_the_original_s_alert():
    lines = [drawn(T0, [RED], alert="0123456789abcdef"), held(T0 + 3_000, KEY)]
    assert rc.outcomes(lines, journal(), T0 + 2 * 60 * MIN)[0]["alert_id"] == "0123456789abcdef"


def test_a_market_s_price_is_its_mark_never_compared_its_risk_sized_size_neither():
    """What the book moves is not a change: a Market's price, and its size when the Profile's risk sized it (reviews
    of d15c1a82)."""
    market = dict(TICKET, type="market", size_typed=False)
    assert rc.same_order(market, dict(market, entry="663.4", size="1.48"))
    typed = dict(market, size_typed=True)
    assert rc.same_order(typed, dict(typed, entry="663.4"))
    assert not rc.same_order(typed, dict(typed, size="2"))
    assert not rc.same_order(market, typed)                   # a size typed instead of the risk's
    #: THE RISK OR THE LEVERAGE CHOSEN FOR THE TRADE, the size the book did not move (reviews of 2e912f64)
    assert not rc.same_order(market, dict(market, size="0.75", risk_typed="25"))
    assert not rc.same_order(market, dict(market, leverage_typed="20"))
    assert not rc.same_order(TICKET, market)                  # a limit's original, a Market sent: changed
    assert not rc.same_order(TICKET, dict(TICKET, entry="661"))


def test_a_limit_sent_as_a_market_before_its_review_was_recorded_is_changed_by_the_journal_s_type():
    """The journal's `gtc` is written at the send and never rewritten: a type changed before its review was recorded
    still reads changed (review of d15c1a82)."""
    got = rc.outcomes(flagged_session(), journal(entry(T0 + 10 * MIN, gtc=None)), T0 + 11 * MIN)
    assert got[0]["outcome"] == rc.CHANGED


def test_the_open_session_until_it_ends_then_none():
    lines = flagged_session()
    assert rc.open_session(lines, "ETH", journal(), T0 + 10 * MIN) == KEY
    assert rc.open_session(lines, "BTC", journal(), T0 + 10 * MIN) is None
    assert rc.open_session(lines, "ETH", journal(entry(T0 + 5 * MIN)), T0 + 10 * MIN) is None
    assert rc.open_session(lines, "ETH", journal(), T0 + 2 * 60 * MIN) is None
    #: THE JOURNAL NOT READ: whether an entry ended it is unknown — no session, never one that may be over
    assert rc.open_session(lines, "ETH", None, T0 + 10 * MIN) is None


def test_a_state_drawn_yesterday_is_not_said_today():
    """An entry sent today with no review drawn today before it (pending, refused): yesterday's rows were not said
    today (review of 1de0a541)."""
    day = T0 // rc.DAY_MS * rc.DAY_MS
    lines = [drawn(day - 60 * MIN, [AMBER])]
    assert rc.said_today(lines, "ETH", journal(entry(day + MIN)), day + 10 * MIN) == []


def test_said_today_is_the_press_state_s_flag_rows_of_today_s_entries_with_their_side():
    day = T0 // rc.DAY_MS * rc.DAY_MS
    lines = [drawn(day - 2 * MIN, [AMBER]),                     # yesterday's send
             drawn(T0, [RED, AMBER]), drawn(T0 + MIN, [AMBER]),  # the press state of the entry at T0 + 2 min
             drawn(T0 + 3 * MIN, [RED]),                         # typed after the send, never sent
             drawn(T0 + 4 * MIN, [NOTHING], coin="BTC")]
    es = journal(entry(day - MIN), entry(T0 + 2 * MIN))
    got = rc.said_today(lines, "ETH", es, T0 + 10 * MIN)
    assert got == [{"id": "D7", "horizon": "swing", "side": "long", "levels": [], "left": AMBER["left"],
                    "right": AMBER["right"]}]
    assert rc.said_today(lines, "ETH", journal(), T0 + 10 * MIN) == []
    #: THE JOURNAL NOT READ: nothing known said, every row shown
    assert rc.said_today(lines, "ETH", None, T0 + 10 * MIN) is None


def test_the_tail_reads_each_line_once_and_what_was_appended_since(tmp_path, monkeypatch):
    rc.append(tmp_path, {"kind": "drawn", "v": 1, "t_ms": T0, "coin": "ETH", "ticket": TICKET, "shown": [RED],
                         "facts": [{"id": "I2", "fired": True}, {"id": "D7", "fired": False}], "hash": "a"})
    tail = rc.Tail()
    got = tail.lines(tmp_path, T0 - rc.LOOKBACK_MS, T0 + MIN)
    assert [(x["kind"], x["fired"]) for x in got] == [("drawn", ["I2"])]
    reads = []
    real = rc.light
    monkeypatch.setattr(rc, "light", lambda line: (reads.append(line["kind"]), real(line))[1])
    rc.append(tmp_path, {"kind": "held", "v": 1, "t_ms": T0 + 3_000, "coin": "ETH", "session": None, "hash": "a"})
    got = tail.lines(tmp_path, T0 - rc.LOOKBACK_MS, T0 + MIN)
    assert [x["kind"] for x in got] == ["drawn", "held"] and reads == ["held"]
    #: A LINE BEING WRITTEN, NOT WHOLE YET, IS READ AT THE NEXT REQUEST
    with rc.path_of(tmp_path, T0).open("a") as f:
        f.write(json.dumps({"kind": "held", "t_ms": T0 + 4_000, "coin": "ETH"})[:10])
    assert len(tail.lines(tmp_path, T0 - rc.LOOKBACK_MS, T0 + MIN)) == 2


def test_each_month_in_its_own_file_read_across_the_month_s_turn(tmp_path):
    jan = 1_798_761_600_000                                   # 2027-01-01 00:00 UTC
    rc.append(tmp_path, {"kind": "held", "v": 1, "t_ms": jan - MIN, "coin": "ETH", "session": None, "hash": "a"})
    rc.append(tmp_path, {"kind": "held", "v": 1, "t_ms": jan + MIN, "coin": "ETH", "session": None, "hash": "b"})
    assert sorted(p.name for p in (tmp_path / "preorder").iterdir()) == ["reviews-2026-12.jsonl", "reviews-2027-01.jsonl"]
    assert [x["hash"] for x in rc.Tail().lines(tmp_path, jan - rc.LOOKBACK_MS, jan + 2 * MIN)] == ["a", "b"]
