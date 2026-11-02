"""THE ENDS OF A MANUAL ORDER, A CLOSED LIST (manual trade process mandate §1.4, A2): a limit resting ends by Cancel, its
Target or its stop reached before the fill, the GO over, a Profile that no longer gives its sealed size, or its full
fill — never by time, a strategy's version, nor the trader's absence. « Cancelled » is established at the terminal
read only."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.research import recommendations as recs
from openinterests.research.machine.l4.approved_order import millisecondes
from openinterests.research.paper.model import utc
from tests.manual_scene import Manual
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture


def _resting(tmp_path, *, short=False):
    s = Manual(tmp_path, mark="9.5" if short else "10.5")
    m = s.create(kind="limit", direction="short" if short else "long", price="10", stop="10.5" if short else "9.5",
                 target="8" if short else "12")
    line, _q = s.confirm(m)
    s.tn.cycle(dt=2)
    assert s._entry_resting(line)
    return s, m, line


def _rests(s, line):
    return any(o["cloid"] == line["cloid"] for o in s.tn.book.resting.values())


Manual._entry_resting = lambda self, line: _rests(self, line)


def _cancels(s):
    return [l["why"] for l in s.log("entry_cancel")]


def _ends(s, line, why):
    for _ in range(4):
        s.tn.cycle()
    assert _cancels(s) == [why]
    assert [c for c in s.tn.book.calls if c["verb"] == "cancel" and c["cloid"] == line["cloid"]]
    assert not _rests(s, line) and s.held() == 0


def test_cancel_ends_the_order_resting(tmp_path, sdk_types):
    s, m, line = _resting(tmp_path)
    recs.revoke(s.root, m["id"], at_ms=s.now_ms())
    _ends(s, line, "cancelled by you")


@pytest.mark.parametrize("short, mark, why", [
    (False, "12", "the Target was reached before the fill"),
    (False, "9.5", "the stop was reached before the fill"),
    (True, "8", "the Target was reached before the fill"),
    (True, "10.5", "the stop was reached before the fill"),
])
def test_the_target_or_the_stop_first_ends_it(tmp_path, sdk_types, short, mark, why):
    s, _m, line = _resting(tmp_path, short=short)
    s.tn.book.marks["AVAX"] = D(mark)
    _ends(s, line, why)


def test_the_go_over_ends_it(tmp_path, sdk_types):
    s, _m, line = _resting(tmp_path)
    s.tn.write_go(not_after=utc(s.tn.sc.t + 5))
    for _ in range(4):
        s.tn.cycle()
    assert len(_cancels(s)) == 1 and "orders are not authorized" in _cancels(s)[0] and not _rests(s, line)


def test_a_profile_that_no_longer_gives_its_size_ends_it_never_resized(tmp_path, sdk_types):
    from tests.profile_scene import set_profile
    s, _m, line = _resting(tmp_path)
    set_profile(s.root, "10000", risk=("usd", "20"))
    for _ in range(4):
        s.tn.cycle()
    assert len(_cancels(s)) == 1 and _cancels(s)[0].startswith("the profile no longer gives the sealed size")
    assert not any(c["verb"] == "order" and not c["reduce_only"] for c in s.tn.book.calls[-6:])


def test_no_end_of_time_it_rests_past_its_send_authorisation_mark_s_any_reading(tmp_path, sdk_types):
    """The « no end » mark is never read as an end: thirty days later, the limit still rests."""
    s, _m, line = _resting(tmp_path)
    assert millisecondes(line["not_after"]) == recs.NO_END_MS
    s.tn.write_go(not_after=utc(s.tn.sc.t + 60 * 86_400))      # a GO that lasts: only time passes
    for _ in range(3):
        s.tn.cycle(dt=10 * 86_400)
    assert _rests(s, line) and _cancels(s) == []
    sent = s.log("sent")[-1]
    assert sent["tif"] == "Gtc" and "until_ms" not in sent


def test_strategies_versions_changing_end_nothing(tmp_path, sdk_types):
    from tests.test_recommendations_trader import _register
    s, _m, line = _resting(tmp_path)
    for v in (1, 2, 3):
        _register(s.root, ("activate", v), strategy="fade")
        s.tn.cycle()
    _register(s.root, ("deactivate", 3), strategy="fade")
    _register(s.root, ("deactivate", 6), strategy="momentum-breakout-swing")
    s.tn.cycle()
    assert _rests(s, line) and _cancels(s) == []


def test_the_rest_of_a_part_filled_survives_versions_changing_and_ends_with_its_exit(tmp_path, sdk_types):
    from tests.test_recommendations_trader import _register
    s, _m, line = _resting(tmp_path)
    s.tn.book.fill_part(line["cloid"], 50)
    s.tn.cycle()
    for v in (1, 2, 3):
        _register(s.root, ("activate", v), strategy="fade")
        s.tn.cycle()
    assert _rests(s, line) and s.held() == 50 and _cancels(s) == []


def test_the_trader_stopped_cancels_nothing_its_restart_reads_the_same_order_and_its_stop(tmp_path, sdk_types):
    s, _m, line = _resting(tmp_path)
    s.tn.trader.close()
    s.tn.sc.t += 3600                                         # an hour without a trader: nothing happens
    s.tn.book.t = s.tn.sc.t * 1000
    assert _rests(s, line) and _cancels(s) == []
    s.tn.restart()
    for _ in range(3):
        s.tn.cycle()
    assert _rests(s, line) and _cancels(s) == []
    assert len(s.entries()) == 1                              # sent once, never again
    #: ITS STOP ATTACHED STILL GOES WITH IT: filled after the restart, protected at the record's stop
    s.fill_at("10")
    assert s.held() == D(str(line["quantity"]))
    assert {D(str(o["trigger"])) for o in s.resting(trigger=True)} == {D("9.5")}


def test_cancelled_is_established_at_the_terminal_read_only(tmp_path, sdk_types):
    s, m, line = _resting(tmp_path)
    s.tn.book.cancel_noop.add(line["cloid"])                  # the exchange answers, the order still rests
    recs.revoke(s.root, m["id"], at_ms=s.now_ms())
    s.tn.cycle()
    assert _cancels(s) == ["cancelled by you"] and _rests(s, line)
    assert not s.log("closed")                                # not ended while it rests
    s.tn.book.cancel_noop.discard(line["cloid"])
    for _ in range(2):
        s.tn.cycle(dt=61)
    assert not _rests(s, line) and s.log("closed")


@pytest.mark.parametrize("kind, price", [("market", "10.5"), ("limit", "10")])
def test_a_manual_trade_cancelled_between_confirm_and_the_send_sends_nothing(tmp_path, sdk_types, kind, price):
    s = Manual(tmp_path, mark="10.5")
    m = s.create(kind=kind, price=price, stop="9.5", target="12")
    s.confirm(m)
    recs.revoke(s.root, m["id"], at_ms=s.now_ms())
    s.tn.cycle(dt=2)
    assert s.entries() == [] and [l["why"] for l in s.log("no_trade")] == ["this manual trade was cancelled"]
