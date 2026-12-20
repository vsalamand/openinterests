"""THE WEEK'S QUESTION, ITS ANSWER APPLIED (99-pre-order-review-s5, screen 3, Vincent 2026-12-20: « Oui je valide »;
technical design 2.6.0, AD-103 and AD-104; Story S5.7): `coach/<person>/decisions.json` written in one step, read back,
unreadable said; the 00:20 UTC cut-off; the night applies only the answers recorded before its own cut-off, a version
for a decision alone, the fact's row split by horizon so that « Intraday: » never changes swing; a decided unit not
proposed again before 30 more fires; the review's overlay reads the two transitions and nothing else."""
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
    assert dc.read(tmp_path)["decisions"]["T5@intraday"] == {"kind": "trace costs", "answer": "y", "at_ms": PRESS,
                                                             "message_id": 7, "since": False}
    assert [p.name for p in tmp_path.iterdir()] == ["decisions.json"]
    for bad in ("{", "[]", json.dumps({"v": 1, "decisions": []}),
                json.dumps({"v": 1, "decisions": {"T5@intraday": {"answer": "maybe"}}})):
        (tmp_path / "decisions.json").write_text(bad)
        with pytest.raises(dc.Unreadable):
            dc.read(tmp_path)
    with pytest.raises(ValueError):
        dc.answer(dc.read(tmp_path.parent / "none"), "T5@intraday", kind="x", answer="y", at_ms=PRESS, message_id=7)
    assert dc.erase({"v": 1, "decisions": {"T5@intraday": {}}}, "T5@intraday") == {"v": 1, "decisions": {}}


def test_the_night_applies_only_the_answers_recorded_before_its_own_cut_off():
    doc = {"v": 1, "decisions": {
        "T5@intraday": {"kind": "trace costs", "answer": "y", "at_ms": PRESS, "message_id": 7, "since": False},
        "G10@swing": {"kind": "to trace", "answer": "y", "at_ms": _ms(2027, 3, 2, 0, 25), "message_id": 8,
                      "since": False}}}
    assert dc.applied(doc, NIGHT) == {"T5@intraday": {"kind": "trace costs", "answer": "y", "at_ms": PRESS}}
    assert set(dc.applied(doc, _ms(2027, 3, 3, 0, 20, 1))) == {"T5@intraday", "G10@swing"}


def test_a_show_on_intraday_writes_a_version_for_it_alone_and_leaves_swing_as_packaged():
    decided = {"T5@intraday": {"kind": "trace costs", "answer": "y", "at_ms": PRESS}}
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
    #: ERASED (« Change answer » after the night): the row as packaged again
    back, _p = V.next_version(packaged(), doc, {}, now_ms=NIGHT + 2 * DAY, decided={})
    assert rows_of(back, "T5")["intraday"]["trace_only"] is True and back["decided"] == {}


def test_a_hide_on_swing_traces_one_horizon_a_keep_changes_no_row_and_a_row_of_both_horizons_is_split():
    decided = {"G10@swing": {"kind": "to trace", "answer": "y", "at_ms": PRESS},
               "D6@swing": {"kind": "to trace", "answer": "y", "at_ms": PRESS},
               "I1@intraday": {"kind": "to trace", "answer": "n", "at_ms": PRESS}}
    doc, _p = V.next_version(packaged(), None, {}, now_ms=NIGHT, decided=decided)
    g10, d6 = rows_of(doc, "G10"), rows_of(doc, "D6")
    assert (g10["swing"]["trace_only"], g10["swing"]["colour"]) == (True, "trace") and g10["intraday"]["colour"] == "amber"
    assert d6["swing"] is not d6["intraday"] and d6["swing"]["trace_only"] and not d6["intraday"]["trace_only"]
    assert rows_of(doc, "I1")["intraday"]["colour"] == "amber" and not rows_of(doc, "I1")["intraday"]["trace_only"]
    cat = cm.Catalogue(cm._overlay(packaged(), doc))
    assert cat.row("D6", "swing")["trace_only"] and not cat.row("D6", "intraday")["trace_only"]
    assert cat.row("G10", "swing")["colour"] == "trace"


def test_the_overlay_reads_the_two_transitions_and_nothing_else():
    own = {"version": "v0003.0002", "base": "v0003", "decided": {
        "UR-2@swing": {"kind": "to trace", "answer": "y"},              # a red row may go to trace on his word
        "D7@swing": {"kind": "trace costs", "answer": "y"},             # D7 is not trace: nothing
        "I2:amber@swing": {"kind": "to trace", "answer": "y"},          # I2 by its band: never
        "NOTHING@swing": {"kind": "to trace", "answer": "y"},           # a status row: never
        "D4@intraday": {"kind": "trace costs", "answer": "n"},          # a Keep: nothing
        "G5@swing": {"kind": "to trace", "answer": "y", "colour": "red"}}, "rows": []}
    cat = cm.Catalogue(cm._overlay(packaged(), own))
    assert cat.row("UR-2", "swing")["trace_only"] and not cat.row("UR-2", "intraday")["trace_only"]
    assert cat.row("D7", "swing")["colour"] == "amber" and cat.row("I2", "swing")["colour"] == "red"
    assert cat.row("NOTHING", "swing")["colour"] == "white" and cat.row("D4", "intraday")["trace_only"]
    assert cat.row("G5", "swing")["colour"] == "trace"
    assert cm.Catalogue(cm._overlay(packaged(), dict(own, decided="x"))).row("UR-2", "swing")["colour"] == "red"


def test_a_decided_unit_is_proposed_again_only_after_30_more_fires():
    decided = {"G10@swing": {"kind": "to trace", "answer": "n", "at_ms": PRESS}}
    e = {"G10@swing": effect("0.2")}
    _d, proposals = V.next_version(packaged(), None, e, now_ms=NIGHT, decided=decided, fires_after={"G10@swing": 29})
    assert proposals == []
    _d, proposals = V.next_version(packaged(), None, e, now_ms=NIGHT, decided=decided, fires_after={"G10@swing": 30})
    assert [p["unit"] for p in proposals] == ["G10@swing"]
    #: A « SHOW » APPLIED: T5 intraday is shown now, a kept effect below 0 is no « to trace » proposal
    shown = {"T5@intraday": {"kind": "trace costs", "answer": "y", "at_ms": PRESS}}
    _d, proposals = V.next_version(packaged(), None, {"T5@intraday": effect("-0.3")}, now_ms=NIGHT, decided=shown,
                                   fires_after={"T5@intraday": 40})
    assert proposals == []


def test_the_night_reads_the_decisions_and_keeps_the_version_s_own_when_the_file_is_unreadable(tmp_path):
    from tests.test_coach_night import NET, _night, _tree
    root = _tree(tmp_path)
    person = root / NET / "coach" / "vincent"
    person.mkdir(parents=True)
    dc.write(person, dc.answer(dc.read(person), "T5@intraday", kind="trace costs", answer="y",
                               at_ms=_ms(2026, 12, 13, 9), message_id=7))
    from tests.test_coach_night import MONDAY
    got = _night(tmp_path, root, MONDAY)
    current = json.loads((person / "catalogue" / "current.json").read_text())
    assert current["decided"] == {"T5@intraday": {"kind": "trace costs", "answer": "y",
                                                  "at_ms": _ms(2026, 12, 13, 9)}}, got
    (person / "decisions.json").write_text("{")
    got = _night(tmp_path, root, MONDAY + DAY)
    assert got["persons"]["vincent"]["decisions"] == "unreadable"
    assert json.loads((person / "catalogue" / "current.json").read_text())["decided"] == current["decided"]
