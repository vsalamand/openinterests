"""THE VERSION IN SERVICE GATES NEW ENTRIES ONLY (Vincent, 2026-10-15, review of #976): once a position is open, its
strategy deactivated afterwards changes nothing in its management — the stop and the Target sale are placed and
placed again, the after-fill exits (time exit, structural exit) close it, Close position from the page closes it,
the margin check closes it, and the stop and the Target end it. `activations.not_in_service` is read at the entry's
send only (`trader._send_one`); every test here deactivates the strategy AFTER the entry's fill."""
from __future__ import annotations

import json

from openinterests.research import activations
from tests import test_after_fill_trader as aft
from tests import test_recommendations_trader as rtt
from tests.test_momentum_testnet_trader import TN
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def deactivate(root, ident, version):
    with (root / activations.PATH).open("a") as f:
        f.write(json.dumps({"strategy": ident, "version": version, "event": "deactivate", "by": "Vincent",
                            "at": "t"}) + "\n")
    assert activations.running(root, before=activations.IN_SERVICE_BEFORE_THE_REGISTER).get(ident) is None


def opened_then_deactivated(tmp_path):
    s = rtt.RecTN(tmp_path)
    s.confirm()
    s.tn.cycle(dt=2)                                   # sent and filled
    assert s.tn.held() == 180
    deactivate(s.tn.sc.root, "fade", 1)
    return s


def stops(s):
    return [o for o in s.tn.book.resting.values() if o["trigger"] is not None]


def targets(s):
    return [o for o in s.tn.book.resting.values() if o["trigger"] is None]


def test_the_stop_and_the_target_are_placed_after_a_deactivation(tmp_path, sdk_types):
    s = opened_then_deactivated(tmp_path)
    s.tn.cycle(dt=11)
    assert len(stops(s)) == 1 and len(targets(s)) == 1 and s.tn.held() == 180
    assert s.tn.log("no_trade") == []


def test_the_stop_is_placed_again_resized_and_close_position_ends_it(tmp_path, sdk_types):
    """Momentum's own plan, its strategy deactivated after the fill: a partial close from the page leaves 181 under
    a stop REPLACED at that size (`_protect`), the Target sale kept; the next close ends it « closed by you »."""
    from decimal import Decimal as D
    from tests.test_momentum_close_position import ask_close, until_closed
    from tests.test_momentum_testnet_trader import opened
    tn = opened(tmp_path)
    deactivate(tn.sc.root, "momentum-breakout-swing", 6)
    [target] = [o for o in tn.book.resting.values() if o["trigger"] is None]
    tn.book.ioc_fraction = D("0.5")
    ask_close(tn)
    tn.cycle()
    assert tn.held() == 181
    tn.book.ioc_fraction = D(0)
    tn.cycle()
    [stop] = tn.stops().values()
    assert (stop["sz"], stop["trigger"]) == (181, D("3.18"))
    assert target in tn.book.resting.values()
    tn.book.ioc_fraction = D(1)
    until_closed(tn)
    assert tn.held() == 0 and [l["outcome"] for l in tn.log("closed")] == ["closed by you"]


def test_the_stop_ends_a_position_whose_strategy_was_deactivated(tmp_path, sdk_types):
    s = opened_then_deactivated(tmp_path)
    s.tn.cycle(dt=11)
    s.tn.tick("3.17")                                  # under the stop 3.18
    for _ in range(3):
        s.tn.cycle(dt=11)
    assert s.tn.held() == 0 and [l["outcome"] for l in s.tn.log("closed")] == ["stop"]


def test_the_target_ends_a_position_whose_strategy_was_deactivated(tmp_path, sdk_types):
    s = opened_then_deactivated(tmp_path)
    s.tn.cycle(dt=11)
    s.tn.tick("3.63")                                  # over the Target 3.62
    for _ in range(3):
        s.tn.cycle(dt=11)
    assert s.tn.held() == 0 and [l["outcome"] for l in s.tn.log("closed")] == ["target"]


def test_close_position_from_the_page_closes_it(tmp_path, sdk_types):
    from openinterests.research.momentum_breakout.web_decide import Desk, Sessions
    s = opened_then_deactivated(tmp_path)
    s.tn.cycle(dt=11)
    d = Desk(s.tn.sc.service, Sessions(tmp_path / "sessions.json", clock=lambda: s.tn.sc.t))
    assert d.close(s.r["id"], "close")["ok"]
    assert d.close(s.r["id"], "close_confirm")["ok"]
    for _ in range(3):
        s.tn.cycle(dt=11)
    assert s.tn.held() == 0 and [l["outcome"] for l in s.tn.log("closed")] == ["closed by you"]


def test_a_time_exit_closes_it(tmp_path, monkeypatch, sdk_types):
    s = aft.scene(tmp_path, monkeypatch, aft.TIME)
    deactivate(s.tn.sc.root, "fade", 1)
    aft.until(s, aft.xr.time_due_ms(aft.TIME, aft.fill_ms(s)))
    for _ in range(4):
        s.tn.cycle(dt=11)
    assert s.tn.held() == 0 and [l["outcome"] for l in s.tn.log("closed")] == ["time exit"]


def test_a_structural_exit_closes_it(tmp_path, monkeypatch, sdk_types):
    s = aft.scene(tmp_path, monkeypatch, aft.THESIS)
    deactivate(s.tn.sc.root, "fade", 1)
    aft.write_invalid(s, close_ms=aft.fill_ms(s) + aft.H)
    for _ in range(3):
        s.tn.cycle(dt=11)
    assert s.tn.held() == 0 and [l["outcome"] for l in s.tn.log("closed")] == ["thesis exit"]


def test_the_margin_check_closes_it(tmp_path, sdk_types):
    """Momentum's own plan, its strategy deactivated after the fill: the position found in cross margin is closed."""
    tn = TN(tmp_path)
    tn.notify()
    tn.confirm()
    tn.book._position = (lambda f: lambda c, n: dict(f(c, n), leverage={"type": "cross", "value": 10}))(
        tn.book._position)
    tn.cycle(dt=2)
    deactivate(tn.sc.root, "momentum-breakout-swing", 6)
    for _ in range(3):
        tn.cycle()
    [c] = tn.log("margin_checked")
    assert (c["mode"], c["holds"]) == ("cross", False)
    assert tn.held() == 0 and [l["outcome"] for l in tn.log("closed")] == ["cross margin"]
