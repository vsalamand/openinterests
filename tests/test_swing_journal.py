"""WHAT HAS PAID, LOT 2 · JOURNAL (swing trader experience mandate §2, §7.7, D4): each line its motif (Target, Stop,
Thesis exit, Time exit, By you, Margin), its version (« v1 ») and its duration (« 3 d », « 5 h »); the strategies'
chips over both views, « All » by default, each chip its own totals."""
from __future__ import annotations

import re

import pytest

from openinterests.research.momentum_breakout import trades
from tests.test_journal_performance_net import AAVE, I1, NETS, OTHER, SUMMARY

H = 3_600_000


def subs(html):
    return re.findall(r'<div class="sub">([^<]+)</div>', html)


def test_every_trader_outcome_has_its_motif():
    said = {o: trades.motif({"i": {"closed": {"outcome": o}}}, {"approval": {"intention_id": "i"}})
            for o in ("target", "stop", "trailing stop", "stop crossed before protection", "thesis exit", "time exit",
                      "closed by you", "cross margin", "liquidation too close")}
    assert said == {"target": "Target", "stop": "Stop", "trailing stop": "Stop",
                    "stop crossed before protection": "Stop", "thesis exit": "Thesis exit",
                    "time exit": "Time exit", "closed by you": "By you", "cross margin": "Margin",
                    "liquidation too close": "Margin"}


def test_the_version_is_the_record_s_and_a_former_momentum_plan_s_is_v6():
    assert trades.version_of({"strategy": {"id": "pullback", "name": "Pullback", "version": 3}}) == 3
    assert trades.version_of({"strategy": {"id": "pullback", "name": "Pullback"}}) is None
    assert trades.version_of({"specialist": "momentum-breakout-swing"}) == 6


def test_the_duration_is_short():
    assert [trades.held_for(0, x) for x in (40 * 60_000, 5 * H, 26 * H, 3 * 24 * H)] == ["40 min", "5 h", "1 d", "3 d"]


def test_each_line_says_its_motif_its_version_and_its_duration():
    summary = {k: dict(v, entry={"avg": "1", "filled": "1", "at_ms": 0}) for k, v in SUMMARY.items()}
    body = trades.journal_body([AAVE, OTHER], summary=summary, closes={I1: 3 * 24 * H, "i2": 5 * H}, nets=NETS)
    #: TWO LINES (UX 1): the trade — side, motif, strategy and version —, then its duration and its close
    got = subs(body)
    assert [got[0].split(" · "), got[1].split(" · ")[0], got[2].split(" · "), got[3].split(" · ")[0]] == [
        ["Close long", "Target", "Momentum Breakout Swing v6"], "3 d", ["Close short", "Stop", "Ttttt"], "5 h"]


def test_the_strategies_chips_all_by_default_each_its_own_totals():
    body = trades.journal_body([AAVE, OTHER], summary=SUMMARY, closes={I1: 2, "i2": 1}, nets=NETS)
    assert re.findall(r'<button class="ch[^"]*" type="button" data-k="([^"]+)">', body) == [
        "all", "Momentum Breakout Swing", "Ttttt"]
    assert '<button class="ch on" type="button" data-k="all">All</button>' in body
    cards = dict(re.findall(r'<div data-chip="([^"]+)"[^>]*><div class="acct"><div><i>Net P&amp;L</i><b[^>]*>([^<]+)</b>',
                            body))
    assert cards == {"all": "+$18.70", "Momentum Breakout Swing": "+$29.10", "Ttttt": "−$10.40"}
    assert body.count('data-strategy="Ttttt"') == 1 and '<div data-chip="Ttttt" hidden>' in body


def test_one_strategy_shows_no_chip():
    body = trades.journal_body([AAVE], summary=SUMMARY, closes={I1: 2}, nets=NETS)
    assert 'class="chips"' not in body and "data-chip" not in body


@pytest.mark.render
def test_a_chip_shows_its_strategy_s_rows_alone_in_a_browser():
    """Seen on the UX 1 screens: the card followed the chip, the rows did not (a flex row ignores `hidden`)."""
    pytest.importorskip("playwright.sync_api")
    from playwright.sync_api import sync_playwright
    from openinterests.research.momentum_breakout import ui
    body = trades.journal_body([AAVE, OTHER], summary=SUMMARY, closes={I1: 2, "i2": 1}, nets=NETS)
    html = "<!doctype html><html><head><style>" + ui.CSS + "</style></head><body>" + body + "</body></html>"
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={"width": 400, "height": 900})
        page.set_content(html)
        page.locator('.chips .ch[data-k="Ttttt"]').click()
        shown = page.evaluate("[].filter.call(document.querySelectorAll('[data-view=taken] .row'), e => e.offsetParent)"
                              ".map(e => e.dataset.strategy)")
        b.close()
    assert shown == ["Ttttt"]


def test_a_chip_without_a_trade_says_none_never_an_outcome_unknown():
    assert "0 trades</span>" in trades._card("Net P&amp;L", None, 0, "trade", 0)
    assert "1 trade · outcome unknown" in trades._card("Net P&amp;L", None, 1, "trade", 0)
