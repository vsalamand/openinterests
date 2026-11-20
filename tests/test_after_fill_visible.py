"""LOT 6B, WHAT THE TRADER SEES (UX-1 mock-up, not validated — this file goes with the draft PR only): the rule after
the fill on the trade card before Approve, on the position's card with the closes left, on the Telegram card, the
Journal's line saying a rule's exit, and the Builder's module."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.research import exit_rules as xr
from openinterests.research.momentum_breakout import trade_view
from openinterests.app import trades, web
from openinterests.research.strategies import editor as ed
from openinterests.research.strategies import trade_top
from tests.test_trade_page_v6 import CAP, NOW, TTTTT, _decide, io, text

TIME = {"kind": "time_exit", "n": 12, "timeframe": "4h"}
C = {"kind": "structural_exit", "timeframe": "4h", "level": "c", "name": "C", "price": "1.9728", "side": "below"}


@pytest.mark.parametrize("rule, shown", [(None, "Stop · Target"), ({"kind": "hold"}, "Stop · Target"),
                                         (TIME, "12 × 4H"), (C, "4H close < C 1.9728"),
                                         (dict(C, side="above", name="C′"), "4H close > C′ 1.9728")])
def test_the_rule_reads_as_one_value(rule, shown):
    assert xr.text(rule) == shown


def test_the_rule_is_on_the_trade_card_before_approve(tmp_path):
    f = io()
    f["exit_rule"] = TIME
    t = text(_decide(tmp_path, f, CAP))
    card = t[t.index("Entry"):t.index("Positioning")]
    assert card[card.index("Target") + 2:card.index("Target") + 4] == ["Exit rule", "12 × 4H"]


def test_the_position_s_card_counts_the_closes_left():
    f = io()
    f["exit_rule"] = TIME
    f["execution"] = dict(f["execution"], state="declared",
                          declared={"entry_price": "0.16", "size": "300", "at": "2026-10-13T06:40:00.000Z"})
    f["approval"] = {"intention_id": "x", "number": 77}
    f["status"] = "active"
    hl = {"size": D("-300"), "entry": D("0.16"), "pnl": D("3"), "value": D("45"), "liq": D("0.2"),
          "leverage": 4, "cross": False, "funding": D("0"), "margin": D("11")}
    top = {"sig": trade_top.of(f, TTTTT), "check": {"rows": [], "at_ms": NOW}, "spot": None, "venues": "—"}
    page = trade_view.position_page(f, web.position(f, D("0.15")), hl, [], top=top, p=None, capture=CAP, now_ms=NOW,
                                    perps=None)
    t = text(page)
    from datetime import datetime
    fill = int(datetime.fromisoformat("2026-10-13T06:40:00+00:00").timestamp() * 1000)
    left = xr.remaining(TIME, fill, NOW)
    assert t[t.index("Exit rule") + 1] == f"12 × 4H · {left} left" and 0 < left < 12


def test_the_journal_says_a_rule_s_exit():
    assert trades.RULE_EXITS == {"thesis exit": "Thesis exit", "time exit": "Time exit"}
    summary = {"x": {"closed": {"outcome": "thesis exit"}}}
    assert trades._outcome(summary, {"approval": {"intention_id": "x"}}) == "thesis exit"


def test_the_builder_sets_the_module(tmp_path):
    from openinterests.research.strategies import store
    store.seed(tmp_path)
    e = ed.Editor(tmp_path)
    e.create("timed", "Timed")
    e.edit("timed", {"op": "result", "kind": "plan:composed"})
    #: A NEW STRATEGY IS IN THE CONTRACT'S FORM: no exit after N candles (R2, Builder cadrage 42, § 3)
    with pytest.raises(ed.Refused, match="no exit after N candles"):
        e.edit("timed", {"op": "compose", "modules": {"after_fill": {"kind": "time_exit", "n": "12"}}})
    e.edit("timed", {"op": "compose", "modules": {"after_fill": {"kind": "hold"}}})
    assert store.draft(tmp_path, "timed")["result"]["composition"]["after_fill"] == {"kind": "hold"}
    from openinterests.research.strategies import catalogue
    assert set(catalogue.payload()["composer"]["after_fill"]["kinds"]) == {"hold", "time_exit", "structural_exit"}


def test_the_telegram_line_escapes_the_comparison_once():
    from openinterests.research.momentum_breakout import telegram as tg
    from tests import test_recommendations_trader as rtt
    from openinterests.research import recommendations_telegram as rt
    r = rtt.a_rec(0, direction="short", exit_rule=dict(C, side="above", name="C′"))
    assert "Exit rule <b>4H close &gt; C′ 1.9728</b>" in rt.card(r, 1, off=None)
    assert "&amp;" not in rt.card(r, 1, off=None) and tg is not None



# -- revision 2 (Vincent, 2026-10-14): « Exit rule » only when a rule is added to the stop and the Target ----------

@pytest.mark.parametrize("rule", [None, {"kind": "hold"}])
def test_a_hold_adds_no_line_before_approve(tmp_path, rule):
    f = io()
    if rule:
        f["exit_rule"] = rule
    t = text(_decide(tmp_path, f, CAP))
    assert "Exit rule" not in t


@pytest.mark.parametrize("rule", [None, {"kind": "hold"}])
def test_a_hold_s_telegram_card_is_the_card_of_today(rule):
    from tests import test_recommendations_trader as rtt
    from openinterests.research import recommendations_telegram as rt
    r = rtt.a_rec(0, direction="short", **({"exit_rule": rule} if rule else {}))
    assert "Exit rule" not in rt.card(r, 1, off=None)
    r = rtt.a_rec(0, **({"exit_rule": rule} if rule else {}))         # a long: Momentum's card
    assert "Exit rule" not in rt.card(r, 1, off=None)
