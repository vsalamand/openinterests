"""THE JOURNAL AND PERFORMANCE, NET — the swing product mandate, revision 4, lot 4; awaiting UX-1 (openinterests-
reviews 19-lot4-book-netR). Each closed trade net after fills, fees and the funding really paid, its strategy on its
line; Performance per strategy and for the portfolio in two readings never summed, executed and reference, the count
beside every total; an unknown net counted apart, never as zero."""
from __future__ import annotations

import copy
import re
from decimal import Decimal as D

from openinterests.research.momentum_breakout import trades
from tests.test_momentum_journal_performance import AAVE

I1 = AAVE["approval"]["intention_id"]
OTHER = dict(copy.deepcopy(AAVE), plan_id="p2", approval=dict(AAVE["approval"], intention_id="i2", number=99),
             direction="short", strategy={"id": "fade", "name": "Ttttt"})
SUMMARY = {I1: {"closed": {"pnl_usd": "30.00", "r": "1.5", "outcome": "target"}},
           "i2": {"closed": {"pnl_usd": "-10.00", "r": "-1.0", "outcome": "stop"}}}
NETS = {I1: {"net_usd": D("29.10"), "r_net": D("1.46")}, "i2": {"net_usd": D("-10.40"), "r_net": D("-1.04")}}


def text(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>", "", html, flags=re.S))).strip()


def test_the_journal_lists_each_trade_net_with_its_strategy():
    t = text(trades.journal_body([AAVE, OTHER], summary=SUMMARY, closes={I1: 2, "i2": 1}, nets=NETS))
    assert "Net P&amp;L +$18.70 2 trades · +0.4R" in t
    #: ITS MOTIF AND ITS VERSION (swing trader experience mandate, lot 2)
    assert "Close long · Target · Momentum Breakout Swing v6 " in t and "+$29.10 +1.5R" in t
    assert "Close short · Stop · Ttttt " in t and "−$10.40 −1.0R" in t


def test_a_trade_whose_net_is_unknown_is_a_dash_counted_apart():
    t = text(trades.journal_body([AAVE, OTHER], summary=SUMMARY, closes={}, nets={I1: NETS[I1], "i2": {}}))
    assert "Net P&amp;L +$29.10 2 trades · +1.5R · 1 unknown" in t and "Close short · Stop · Ttttt — " in t + " "


def test_performance_reads_two_readings_per_strategy_and_for_the_portfolio_never_summed():
    untaken = dict(approval=None, trades=[], execution={"state": "not entered"})
    ref = dict(copy.deepcopy(AAVE), plan_id="p3", **untaken,
               result={"state": "final", "net_usd": "1.24", "final_r_net": "1.84",
                       "exit": {"price": "4", "reason": "trailing stop"}})
    incomplete = dict(copy.deepcopy(AAVE), plan_id="p4", **untaken,
                      result={"state": "incomplete", "net_usd": None, "exit": {"price": "4", "reason": "initial stop"}})
    t = text(trades.performance_body([AAVE, OTHER, ref, incomplete], summary=SUMMARY, closes={}, positions=[],
                                     nets=NETS))
    #: THE EXECUTED NET AND A COMPACT SUMMARY FIRST (UX 1, Vincent 2026-10-18), the open positions in it
    assert "Executed · net +$18.70 2 trades · +0.4R · 1 won · 1 lost · 0 open" in t
    #: AAVE's own reference follow is incomplete in the fixture: every ended follow counts, its net or unknown — its
    #: scope and its coverage said
    assert re.search(r"Reference · net \+\$1\.24 Momentum Breakout Swing · 1 of \d plans known · \+1\.8R", t)
    assert re.search(r"Momentum Breakout Swing Reference \+\$1\.24 · 1 of \d plans known \+\$29\.10 "
                     r"1 trade · \+1\.5R", t)
    #: the strategies before the execution's measures and the reference
    assert t.index("Momentum Breakout Swing Reference") < t.index("Execution") < t.index("Reference · net")
    assert "Ttttt No reference −$10.40 1 trade · −1.0R" in t
    assert "+$19.94" not in t                                   # never executed + reference


def test_the_journal_not_taken_is_net_a_dash_where_the_follow_is_incomplete():
    """Vincent, 2026-10-14 (« ok sur tout »): Not taken in net, « — » where the follow is incomplete, the count beside
    the total — the rule of Performance's reference reading."""
    untaken = dict(approval=None, trades=[], execution={"state": "not entered"}, status="closed")
    final = dict(copy.deepcopy(AAVE), plan_id="p3", instrument="SOL", **untaken,
                 result={"state": "final", "net_usd": "1.24", "final_r_net": "1.84",
                         "exit": {"price": "4", "reason": "trailing stop", "at": "2026-10-05T00:00:00.000Z"}})
    incomplete = dict(copy.deepcopy(AAVE), plan_id="p4", instrument="ETH", **untaken,
                      result={"state": "incomplete", "net_usd": None,
                              "exit": {"price": "4", "reason": "initial stop", "at": "2026-10-05T00:00:00.000Z"}})
    body = trades.journal_body([final, incomplete], summary={}, closes={}, nets={})
    t = text(body.split('data-view="not" hidden')[1])
    assert "Reference · net +$1.24 2 plans · +1.8R · 1 unknown" in t
    assert "+$1.24 +1.8R" in t and t.endswith("ETH Plan ended · Mon 5 Oct 02:00 —") and "incomplete" not in t


def test_without_nets_the_pages_read_as_before():
    assert "Realized P&amp;L" in trades.performance_body([AAVE, OTHER], summary=SUMMARY, closes={}, positions=[])
    assert "Realized P&amp;L" in trades.journal_body([AAVE], summary=SUMMARY, closes={})
