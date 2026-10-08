"""THE SCREENER OF THE STRATEGIES IN SERVICE (Strategy Builder v2 mandate §2.2, §7.6), on
example data: with a second, invented strategy in service, its plan and Momentum's on the
same asset are two rows — each with its own entry, stop, Target, RR and page — and every
row names its strategy, without a version; the header has no strategy selector. Today only
Momentum is in service: this is example data, and no order or activation changes."""
from __future__ import annotations

import copy
import re

from openinterests.research.momentum_breakout import ui
from tests.test_momentum_web_contract import FICHES, SCAN_04, _before_the_trade


def test_two_strategies_on_one_asset_make_two_rows_each_named():
    momentum_plan = _before_the_trade()
    other = copy.deepcopy(momentum_plan)
    other.update(specialist="pullback-4h", plan_id=momentum_plan["plan_id"].replace("mbs-", "pb4-"))
    other["target"] = dict(other["target"], price="190.00")
    if other.get("approval"):                                  # approval numbers are one counter for every plan
        other["approval"] = dict(other["approval"], number=other["approval"]["number"] + 1)
    at = momentum_plan["execution"]["suggested"]["at_ms"] + 60_000 if "at_ms" in momentum_plan["execution"]["suggested"] else None
    now = at or 1791101000000
    capture = {"t_ms": now, "ctx": {"AAVE": ["476447.7", "182.23", "182.24", "-0.0000044866", "10488289.26"]}}
    html = ui.screener_body([momentum_plan, other], scan=SCAN_04, capture=capture, testnet_marks={}, now_ms=now)
    rows = re.findall(r'<a class="row[^"]*" href="([^"]+)"[^>]*data-coin="AAVE" data-kind="plan"[^>]*data-target="([^"]+)"', html)
    assert len(rows) == 2 and rows[0][0] != rows[1][0] and {t for _h, t in rows} == {momentum_plan["target"]["price"], "190.00"}
    assert html.count('<span class="by">Momentum Breakout Swing</span>') == 1 and html.count('<span class="by">Pullback 4h</span>') == 1
    assert 'class="strat bare">Strategies in service' in html and "<button class=\"strat\"" not in html
    assert not re.search(r"\bv\d+\b", re.sub(r"<[^>]+>", " ", html.split("Strategies in service", 1)[1]))   # no version shown


def test_an_open_position_names_its_strategy():
    html = ui.screener_body(FICHES, scan=SCAN_04, capture=None, testnet_marks={"AAVE": "182.5"}, now_ms=1791108000000)
    assert '● Open' in html and '<span class="by">Momentum Breakout Swing</span>' in html
    assert ui.strategy_name({"specialist": "momentum-breakout-swing"}) == "Momentum Breakout Swing"
    assert ui.strategy_name({}) == "Momentum Breakout Swing" and ui.strategy_name({"specialist": "range-reclaim"}) == "Range reclaim"
