"""WHAT DEMANDS MY ATTENTION, LOT 3 · THE POSITION CARD (swing trader experience mandate §1, §2, §7.4): « To the stop »
in $ and in R of the initial risk, from the price now to the stop that RESTS (none: said in amber, never the plan's);
« Thesis » read on the engine's fact — « Holds » only on a « thesis_checked » —, with the rule, its unit, the close
checked, its value, the level and its hour; the margin's three states beside the leverage; filled against planned; the time open
in days and hours."""
from __future__ import annotations

import copy
import re
from decimal import Decimal as D

from openinterests.research import recommendations as recs
from openinterests.app import market_page as market, web
from openinterests.research.momentum_breakout import trade_view
from tests.test_recommendations_proposal import SOL

FILL_MS = 1_791_640_000_000
RULE = {"kind": "structural_exit", "timeframe": "4h", "level": "c", "name": "C", "price": "106", "side": "below"}
STOP = {"intent": "protect", "open": True, "trigger": "109.34", "qty": "2"}       # the journal's own: its quantity


def card(events=(), *, mark="112.93", orders=(STOP,), facts=None, rule=RULE):
    r = copy.deepcopy(SOL)
    r["exit_rule"] = rule
    r["events"] = list(r.get("events") or []) + list(events)
    f = recs.as_fiche(r, events=[{"kind": "filled", "intention_id": "rec-1", "at_ms": FILL_MS, "entry_price": "110.93",
                                  "size": "2"}], attempt="rec-1", number=7, now_ms=FILL_MS + 3_600_000)
    pos = web.position(f, D(mark))
    return trade_view.position_card(f, pos, None, list(orders), None, FILL_MS + 3_600_000, facts)


def rows(html):
    return dict(re.findall(r'<div class="hr"><span>([^<]+)</span><b[^>]*>(.*?)</b></div>', html))


def test_to_the_stop_is_from_the_price_now_to_the_resting_stop_in_dollars_and_r():
    #: long 2 from 110.93, stop 109.34 resting, price 112.93: 2 × (109.34 − 112.93) = −7.18; risk 2 × 1.59 = 3.18
    assert rows(card())["To the stop"] == "−$7.18 · −2.3R"
    assert rows(card(orders=()))["To the stop"] == '<em class="amb">no stop resting</em>'


def test_the_exit_rule_and_its_last_checked_state_are_one_row_never_deduced_from_an_absence():
    """One row (Vincent, 2026-10-18): the rule — its unit, its level — then the engine's last fact since the fill."""
    assert rows(card())["Exit rule"] == "4H close &lt; C $106.00 <em>No close yet</em>"
    held = {"kind": "thesis_checked", "holds": True, "intention_id": "rec-1", "close_ms": FILL_MS + 14_400_000,
            "close": "111.2", "level": "106", "timeframe": "4h"}
    assert rows(card([held]))["Exit rule"].startswith("4H close &lt; C $106.00 <em>Holds · close $111.20 · ")
    broken = dict(held, kind="thesis_invalid", close="105.5", close_ms=FILL_MS + 28_800_000)
    assert rows(card([held, broken]))["Exit rule"].startswith("4H close &lt; C $106.00 <em>Invalid · close $105.50 · ")
    assert "Thesis" not in rows(card([held]))
    #: a time exit has no thesis: its rule alone
    assert rows(card(rule={"kind": "time_exit", "n": 2, "timeframe": "4h"}))["Exit rule"].startswith("2 × 4H")


def test_the_margin_s_three_states_and_the_quantity_filled_against_planned():
    #: THE MARGIN'S STATE BESIDE THE LEVERAGE, NEVER BESIDE THE VALUE (independent review of b70bcb7: « $1,169 margin ✓ »
    #: read as a margin of $1,169)
    assert "margin ✓" in rows(card(facts={"margin": True}))["Leverage"]
    assert '<span class="amb">margin not read</span>' in rows(card(facts={"margin": None}))["Leverage"]
    assert '<span class="neg">margin at fault</span>' in rows(card(facts={"margin": False}))["Leverage"]
    assert "margin" not in rows(card(facts={}))["Leverage"]
    assert all("margin" not in rows(card(facts={"margin": m}))["Size"] for m in (True, None, False))
    assert rows(card(facts={"planned": "3"}))["Size"].startswith("2 of 3 SOL")


def test_the_facts_are_the_trader_s_last_margin_read_and_the_quantity_sent():
    lines = [{"event": "sent", "intention_id": "rec-1", "quantity": "3"},
             {"event": "margin_checked", "intention_id": "rec-1", "holds": None},
             {"event": "margin_checked", "intention_id": "rec-1", "holds": True},
             {"event": "margin_checked", "intention_id": "other", "holds": False}]
    assert market.trade_facts_of(lines, "rec-1") == {"planned": "3", "margin": True}


def test_the_time_open_is_in_days_and_hours():
    assert [trade_view.held_text(x) for x in (40 * 60_000, 5 * 3_600_000, 51 * 3_600_000, 48 * 3_600_000)] == [
        "40 min", "5 h", "2 d 3 h", "2 d"]
