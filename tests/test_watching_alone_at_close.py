"""WATCHING ALONE AT A CLOSE (Vincent, 2026-10-30, « watching-alone »): at each close, the included strategies'
Watching changes with nothing to decide are said in the recaps' own message — the close's moment, its Watching, Markets,
no deadline, no button —, once, never for an older close, never for a strategy left out; a list with something to
decide is unchanged, and a recommendation of that close later rides on that message, never a second one."""
from __future__ import annotations

import json

from tests.test_recaps import _armed, former_left_out, sent
from tests.test_recommendations_telegram import SOL, Scene, pinned

LAST = "2026-10-10T14:00:00.000Z"                       # 16:00 Paris, the close just passed (now 16:58)


def test_a_close_with_only_a_wait_armed_says_it_once_without_a_button(tmp_path):
    s = Scene(tmp_path, scan=False)
    _armed(s.root, "2026-10-10T08:00:00.000Z", "WLD", "ttttt")              # an older close: never caught up
    _armed(s.root, LAST, "COINC", "ttttt")
    _armed(s.root, LAST, "COINA", "ttttt", "invalidated")
    s.run()
    [m] = s.double.envoyes.values()
    pinned("rec-list-watching-alone.html", m["text"])
    assert m["text"].splitlines()[:3] == ["<b>Close · 16:00 Paris</b>", "", "<b>Watching</b>"]
    assert "COINC · ttttt · armed" in m["text"] and "COINA · ttttt · invalidated" in m["text"]
    assert "WLD" not in m["text"] and "Valid until" not in m["text"] and not m.get("reply_markup")
    s.run()
    assert len(sent(s)) == 1


def test_a_former_left_out_list_silences_nothing(tmp_path):
    """Was « a strategy left out says nothing »: the per-strategy « In recaps » switch is gone (ONE FOLLOW SETTING,
    Vincent 2026-11-14), a list saved before no longer read — its Watching change is said with the others'."""
    s = Scene(tmp_path, scan=False)
    former_left_out(s.root, "fade")
    _armed(s.root, LAST, "COINC", "ttttt")
    _armed(s.root, LAST, "AAVE", "fade")
    s.run()
    [text] = sent(s)
    assert "COINC · ttttt · armed" in text and "AAVE" in text


def test_a_close_with_something_to_decide_keeps_its_list_unchanged(tmp_path):
    a, b = Scene(tmp_path / "a", SOL, scan=False), Scene(tmp_path / "b", SOL, scan=False)
    for s in (a, b):
        _armed(s.root, "2026-10-10T12:00:00.000Z", "COINC", "ttttt")       # SOL's close: rides on its list
    _armed(b.root, LAST, "COINA", "ttttt", "expired")                       # a later close's change: its own message
    a.run(), b.run()
    assert len(sent(a)) == 1 and "COINC · ttttt · armed" in sent(a)[0]
    assert len(sent(b)) == 2 and sent(a)[0] in sent(b)                     # SOL's list, word for word


def test_a_recommendation_of_that_close_later_rides_on_it_never_a_second_message(tmp_path):
    s = Scene(tmp_path, scan=False)
    _armed(s.root, LAST, "COINC", "ttttt")
    s.run()
    assert len(s.double.envoyes) == 1                                       # said alone first
    late = dict(SOL, close=LAST, issued_at="2026-10-10T14:03:00.000Z")
    (s.root / "recommendations" / f"{late['id']}.json").write_text(json.dumps(late))
    s.run()
    assert len(s.double.envoyes) == 1
    [m] = s.double.envoyes.values()
    assert "SOL" in m["text"] and m["text"].count("<b>Watching</b>") == 1
