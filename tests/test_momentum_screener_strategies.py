"""THE SCREENER OF THE STRATEGIES IN SERVICE (Strategy Builder v2 mandate §2.2, §7.6), on
example data: with a second, invented strategy in service, its plan and Momentum's on the
same asset are two rows — each with its own entry, stop, Target, RR and page — and every
row names its strategy, without a version; the header has no strategy selector. Today only
Momentum is in service: this is example data, and no order or activation changes."""
from __future__ import annotations


from openinterests.app import trades, ui
from tests.test_momentum_web_contract import FICHES


def test_an_open_position_names_its_strategy():
    #: a position is listed on Positions, not on Markets (Vincent, 2026-10-13)
    html = trades.positions_body(FICHES, marks={"AAVE": "182.5"}, capture=None)
    assert '<span class="by">Momentum Breakout Swing</span>' in html
    assert ui.strategy_name({"specialist": "momentum-breakout-swing"}) == "Momentum Breakout Swing"
    assert ui.strategy_name({}) == "Momentum Breakout Swing" and ui.strategy_name({"specialist": "range-reclaim"}) == "Range reclaim"
