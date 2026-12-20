"""THE WEEK'S QUESTION, ITS ANSWER APPLIED (99-pre-order-review-s5, screen 3, Vincent 2026-12-20: « Oui je valide »;
technical design 2.6.0, AD-103 and AD-104; Story S5.7): `coach/<person>/decisions.json` written in one step, read back,
unreadable said; the 00:20 UTC cut-off; a decision pins the row's state his press asked for; a question asked again
keeps the earlier answer as `before`, restored by « Change answer »; the night applies only the answers recorded before
its own cut-off, a version for a decision alone, the fact's row split by horizon so that « Intraday: » never changes
swing; a decided unit not proposed again before 30 more fires; the review's overlay reads the states and nothing
else."""
from __future__ import annotations

import datetime as dt
import json
from decimal import Decimal as D

import pytest

from openinterests.coach import decisions as dc
from openinterests.coach import versions as V
from openinterests.preorder import catalogue as cm

DAY = 86_400_000


def _ms(*a) -> int:
    return int(dt.datetime(*a, tzinfo=dt.timezone.utc).timestamp() * 1000)


#: MONDAY 1 MARCH 2027, 08:04 UTC: the press of the captures, applied by the night of Mar 2 (00:20 UTC)
PRESS = _ms(2027, 3, 1, 8, 4)
NIGHT = _ms(2027, 3, 2, 0, 20, 5)


def packaged():
    return json.loads((cm.HERE / f"{cm.PACKAGED}.json").read_text())


def effect(kept, n1=40, n0=40):
    return {"kept": D(kept), "diff": D(kept), "n": D(20), "n1": n1, "n0": n0, "accounts": {}}


def rows_of(doc, fid):
    return {h: r for r in doc["rows"] if r["id"] == fid for h in r["horizons"]}


def state(kind, s, at=PRESS):
    return {"kind": kind, "state": s, "at_ms": at}


def test_the_cut_off_is_00_20_utc_the_answer_s_date_the_night_that_applies_it():
    assert dc.cutoff_after(PRESS) == _ms(2027, 3, 2, 0, 20)
    assert dc.cutoff_after(_ms(2027, 3, 2, 0, 10)) == _ms(2027, 3, 2, 0, 20)
    assert dc.cutoff_after(_ms(2027, 3, 2, 0, 20)) == _ms(2027, 3, 3, 0, 20)
    assert dc.cutoff_after(_ms(2027, 3, 2, 0, 25)) == _ms(2027, 3, 3, 0, 20)
    assert dc.cutoff_before(NIGHT) == _ms(2027, 3, 2, 0, 20) and dc.cutoff_before(_ms(2027, 3, 2, 0, 10)) == \
        _ms(2027, 3, 1, 0, 20)
    assert dc.day(dc.cutoff_after(PRESS)) == "Mar 2"


def test_decisions_are_written_in_one_step_read_back_and_an_unreadable_file_is_said(tmp_path):
    assert dc.read(tmp_path) == {"v": dc.V, "decisions": {}}
    doc = dc.answer(dc.read(tmp_path), "T5@intraday", kind="trace costs", answer="y", at_ms=PRESS, message_id=7)
    dc.write(tmp_path, doc)
    assert dc.read(tmp_path)["decisions"]["T5@intraday"] == {
        "kind": "trace costs", "answer": "y", "state": "shown", "at_ms": PRESS, "message_id": 7, "since": False,
        "before": None}
    assert [p.name for p in tmp_path.iterdir()] == ["decisions.json"]
    good = dc.read(tmp_path)["decisions"]["T5@intraday"]
    for bad in ("{", "[]", json.dumps({"v": 1, "decisions": []}),
                json.dumps({"v": 1, "decisions": {"T5@intraday": {"answer": "maybe"}}}),
                json.dumps({"v": 1, "decisions": {"T5@intraday": dict(good, state="trace")}}),
                json.dumps({"v": 1, "decisions": {"T5@intraday": dict(good, before=dict(good, before=good))}})):
        (tmp_path / "decisions.json").write_text(bad)
        with pytest.raises(dc.Unreadable):
            dc.read(tmp_path)
    with pytest.raises(ValueError):
        dc.answer(dc.read(tmp_path.parent / "none"), "T5@intraday", kind="x", answer="y", at_ms=PRESS, message_id=7)


def test_each_press_asks_for_a_state_and_a_question_asked_again_keeps_the_earlier_answer_until_changed():
    """« Show » and « Keep orange » ask for « shown », « Hide » and « Keep hidden » for « trace » (review of the design:
    « Keep orange » after an earlier « Show » keeps it orange); « Change answer » on the new question restores the
    earlier answer, on the first question undecides the unit."""
    assert dc.STATES == {("trace costs", "y"): "shown", ("trace costs", "n"): "trace", ("to trace", "y"): "trace",
                         ("to trace", "n"): "shown"}
    first = dc.answer({"v": 1, "decisions": {}}, "T5@intraday", kind="trace costs", answer="y", at_ms=PRESS,
                      message_id=7)
    again = dc.answer(first, "T5@intraday", kind="to trace", answer="n", at_ms=PRESS + 40 * DAY, message_id=31)
    d = again["decisions"]["T5@intraday"]
    assert (d["state"], d["message_id"], d["before"]["message_id"], d["before"]["before"]) == ("shown", 31, 7, None)
    #: A SECOND ANSWER ON THE SAME QUESTION (after « Change answer ») keeps the same earlier answer
    redo = dc.answer(dc.erase(again, "T5@intraday"), "T5@intraday", kind="to trace", answer="y",
                     at_ms=PRESS + 41 * DAY, message_id=31)
    assert redo["decisions"]["T5@intraday"]["before"]["message_id"] == 7
    assert dc.erase(again, "T5@intraday")["decisions"]["T5@intraday"] == dict(first["decisions"]["T5@intraday"])
    assert dc.erase(first, "T5@intraday") == {"v": 1, "decisions": {}}


def test_the_night_applies_only_the_answers_recorded_before_its_own_cut_off():
    t5 = dc.answer({"v": 1, "decisions": {}}, "T5@intraday", kind="trace costs", answer="y", at_ms=PRESS,
                   message_id=7)
    doc = dc.answer(t5, "G10@swing", kind="to trace", answer="y", at_ms=_ms(2027, 3, 2, 0, 25), message_id=8)
    assert dc.applied(doc, NIGHT) == {"T5@intraday": state("trace costs", "shown")}
    assert set(dc.applied(doc, _ms(2027, 3, 3, 0, 20, 1))) == {"T5@intraday", "G10@swing"}
    #: AN ANSWER TO A QUESTION ASKED AGAIN, after the cut-off: the earlier one stays in force for this night
    again = dc.answer(t5, "T5@intraday", kind="to trace", answer="y", at_ms=_ms(2027, 3, 2, 0, 25), message_id=31)
    assert dc.applied(again, NIGHT) == {"T5@intraday": state("trace costs", "shown")}


def test_a_show_on_intraday_writes_a_version_for_it_alone_and_leaves_swing_as_packaged():
    decided = {"T5@intraday": state("trace costs", "shown")}
    first, _p = V.next_version(packaged(), None, {}, now_ms=NIGHT)
    doc, _p = V.next_version(packaged(), first, {}, now_ms=NIGHT + DAY, decided=decided)
    assert doc is not None and [c["kind"] for c in doc["changes"]] == ["decided"]
    t5 = rows_of(doc, "T5")
    assert (t5["intraday"]["trace_only"], t5["intraday"]["colour"]) == (False, "amber")
    assert t5["swing"] == rows_of(packaged(), "T5")["swing"] and doc["decided"] == decided
    #: THE REVIEW READS IT: T5 intraday orange, swing as packaged
    cat = cm.Catalogue(cm._overlay(packaged(), doc))
    assert cat.row("T5", "intraday")["colour"] == "amber" and not cat.row("T5", "intraday")["trace_only"]
    assert cat.row("T5", "swing")["colour"] == "amber" and cat.row("D4", "swing")["trace_only"]
    #: THE SAME DECISION THE NEXT NIGHT: nothing changed, no version
    same, _p = V.next_version(packaged(), doc, {}, now_ms=NIGHT + 2 * DAY, decided=decided)
    assert same is None
    #: « KEEP ORANGE » ON THE QUESTION ASKED AGAIN: still orange, never back to the packaged trace
    kept, _p = V.next_version(packaged(), doc, {}, now_ms=NIGHT + 40 * DAY,
                              decided={"T5@intraday": state("to trace", "shown", PRESS + 39 * DAY)})
    assert rows_of(kept, "T5")["intraday"]["colour"] == "amber"
    #: ERASED (« Change answer » on the first question, after the night): the row as packaged again
    back, _p = V.next_version(packaged(), doc, {}, now_ms=NIGHT + 2 * DAY, decided={})
    assert rows_of(back, "T5")["intraday"]["trace_only"] is True and back["decided"] == {}


def test_the_week_s_file_reads_a_version_holding_a_decision_and_says_nothing_for_it():
    """Review of 75271a0b: a version with a « decided » (or « base ») change read by the next week's file."""
    from openinterests.coach import week
    first, _p = V.next_version(packaged(), None, {}, now_ms=NIGHT)
    doc, _p = V.next_version(packaged(), first, {}, now_ms=NIGHT + DAY,
                             decided={"T5@intraday": state("trace costs", "shown")})
    assert [c["kind"] for c in first["changes"]][:1] == ["base"] and doc["changes"][0]["kind"] == "decided"
    assert week.learned([first, doc]) == []


def test_a_hide_on_swing_traces_one_horizon_a_keep_pins_the_row_and_a_row_of_both_horizons_is_split():
    decided = {"G10@swing": state("to trace", "trace"), "D6@swing": state("to trace", "trace"),
               "I1@intraday": state("to trace", "shown"), "D4@swing": state("trace costs", "trace")}
    doc, _p = V.next_version(packaged(), None, {}, now_ms=NIGHT, decided=decided)
    g10, d6 = rows_of(doc, "G10"), rows_of(doc, "D6")
    assert (g10["swing"]["trace_only"], g10["swing"]["colour"]) == (True, "trace") and g10["intraday"]["colour"] == "amber"
    assert d6["swing"] is not d6["intraday"] and d6["swing"]["trace_only"] and not d6["intraday"]["trace_only"]
    assert rows_of(doc, "I1")["intraday"]["colour"] == "amber" and not rows_of(doc, "I1")["intraday"]["trace_only"]
    assert rows_of(doc, "D4")["swing"]["trace_only"]
    cat = cm.Catalogue(cm._overlay(packaged(), doc))
    assert cat.row("D6", "swing")["trace_only"] and not cat.row("D6", "intraday")["trace_only"]
    assert cat.row("G10", "swing")["colour"] == "trace"


def test_a_stop_colour_the_night_moved_is_never_carried_onto_a_row_his_answer_put_in_trace_and_back():
    effects = {"I1@swing": effect("-0.6")}
    red, _p = V.next_version(packaged(), None, effects, now_ms=NIGHT)
    assert rows_of(red, "I1")["swing"]["colour"] == "red"
    traced, _p = V.next_version(packaged(), red, effects, now_ms=NIGHT + DAY,
                                decided={"I1@swing": state("to trace", "trace")})
    assert rows_of(traced, "I1")["swing"]["colour"] == "trace"
    back, _p = V.next_version(packaged(), traced, effects, now_ms=NIGHT + 2 * DAY, decided={})
    assert rows_of(back, "I1")["swing"]["colour"] in ("amber", "red") and not rows_of(back, "I1")["swing"]["trace_only"]


def test_the_overlay_reads_the_states_and_nothing_else():
    own = {"version": "v0003.0002", "base": "v0003", "decided": {
        "UR-2@swing": {"state": "trace"},                                # a red row may go to trace on his word
        "D7@swing": {"state": "shown"},                                  # D7 is shown already: as packaged
        "I2:amber@swing": {"state": "trace"},                            # I2 by its band: never
        "I2@swing": {"state": "trace"},                                  # I2 at all: never
        "NOTHING@swing": {"state": "trace"},                             # a status row: never
        "NO-TARGET@swing": {"state": "shown"},                           # a white row: never
        "D4@intraday": {"state": "maybe"},                               # an unknown state: nothing
        "G5@swing": {"state": "trace", "colour": "red"}}, "rows": []}
    cat = cm.Catalogue(cm._overlay(packaged(), own))
    assert cat.row("UR-2", "swing")["trace_only"] and not cat.row("UR-2", "intraday")["trace_only"]
    assert cat.row("D7", "swing")["colour"] == "amber" and cat.row("I2", "swing")["colour"] == "red"
    assert cat.row("NOTHING", "swing")["colour"] == "white" and cat.row("D4", "intraday")["trace_only"]
    assert cat.row("NO-TARGET", "swing")["colour"] == "white" and cat.row("G5", "swing")["colour"] == "trace"
    assert cm.Catalogue(cm._overlay(packaged(), dict(own, decided="x"))).row("UR-2", "swing")["colour"] == "red"


def test_a_decided_unit_is_proposed_again_only_after_30_more_fires():
    decided = {"G10@swing": state("to trace", "shown")}
    e = {"G10@swing": effect("0.2")}
    _d, proposals = V.next_version(packaged(), None, e, now_ms=NIGHT, decided=decided, fires_after={"G10@swing": 29})
    assert proposals == []
    _d, proposals = V.next_version(packaged(), None, e, now_ms=NIGHT, decided=decided, fires_after={"G10@swing": 30})
    assert [p["unit"] for p in proposals] == ["G10@swing"]
    #: A « SHOW » APPLIED: T5 intraday is shown now, a kept effect below 0 is no « to trace » proposal
    shown = {"T5@intraday": state("trace costs", "shown")}
    _d, proposals = V.next_version(packaged(), None, {"T5@intraday": effect("-0.3")}, now_ms=NIGHT, decided=shown,
                                   fires_after={"T5@intraday": 40})
    assert proposals == []
    _d, proposals = V.next_version(packaged(), None, {"T5@intraday": effect("0.1")}, now_ms=NIGHT, decided=shown,
                                   fires_after={"T5@intraday": 40})
    assert [(p["kind"], p["unit"]) for p in proposals] == [("to trace", "T5@intraday")]


def test_the_night_reads_the_decisions_and_keeps_the_version_s_own_when_the_file_is_unreadable(tmp_path):
    from tests.test_coach_night import MONDAY, NET, _night, _tree
    root = _tree(tmp_path)
    person = root / NET / "coach" / "vincent"
    person.mkdir(parents=True)
    dc.write(person, dc.answer(dc.read(person), "T5@intraday", kind="trace costs", answer="y",
                               at_ms=_ms(2026, 12, 13, 9), message_id=7))
    got = _night(tmp_path, root, MONDAY)
    current = json.loads((person / "catalogue" / "current.json").read_text())
    assert current["decided"] == {"T5@intraday": state("trace costs", "shown", _ms(2026, 12, 13, 9))}, got
    (person / "decisions.json").write_text("{")
    got = _night(tmp_path, root, MONDAY + DAY)
    assert got["persons"]["vincent"]["decisions"] == "unreadable"
    assert json.loads((person / "catalogue" / "current.json").read_text())["decided"] == current["decided"]
