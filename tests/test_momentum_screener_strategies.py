"""THE STRATEGIES IN SERVICE ON THE LISTS (Strategy Builder v2 mandate §2.2, §7.6), on example data: a position names
its strategy, without a version. Markets shows no strategy's plan since the manual trade process' lot 0 (A4): its rows
say their market's state, seen at both widths."""
from __future__ import annotations

import pytest

from openinterests.research.momentum_breakout import trades, ui
from tests.test_momentum_web_contract import FICHES


def test_an_open_position_names_its_strategy():
    #: a position names its strategy on Positions; Markets says its side and number alone
    html = trades.positions_body(FICHES, marks={"AAVE": "182.5"}, capture=None)
    assert '● Open' in html and '<span class="by">Momentum Breakout Swing</span>' in html
    assert ui.strategy_name({"specialist": "momentum-breakout-swing"}) == "Momentum Breakout Swing"
    assert ui.strategy_name({}) == "Momentum Breakout Swing" and ui.strategy_name({"specialist": "range-reclaim"}) == "Range reclaim"


def _styled(html: str) -> str:
    """The page with the site's stylesheet inlined, as the dashboard serves it."""
    return html.replace(f'<link rel="stylesheet" href="{ui.STYLE_FILE}">', f"<style>{ui.assets()[ui.STYLE_FILE]}</style>")


@pytest.mark.render
@pytest.mark.parametrize("width", [400, 1280])
def test_the_strategy_s_name_and_the_list_s_states_are_seen_at_both_widths(tmp_path, width):
    """Seen, not only present in the HTML: Markets' state of a market in position, the strategy's name on a position
    row, and the states of the Strategies list, at a phone's width and a desktop's — the desktop hides the row's
    subtitle where the volume has its own column."""
    playwright = pytest.importorskip("playwright.sync_api")
    from openinterests.research.strategies import momentum, pages, store
    cap = {"t_ms": 1791101000000, "ctx": {"AAVE": ["476447.7", "182.23", "182.24", "-0.0000044866", "10488289.26"],
                                          "BTC": ["37787.77", "84409.0", "84438.5", "0.0000125", "2055427596.4"]}}
    screener = ui.shell("Markets", "Markets", ui.markets_body(FICHES, capture=cap))
    held = ui.shell("Positions", "Positions", trades.positions_body(FICHES, marks={"AAVE": "182.5"}, capture=None))
    store.seed(tmp_path)
    listing = pages.render(tmp_path)["strategies/index.html"]
    with playwright.sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page(viewport={"width": width, "height": 900})
        p.set_content(_styled(screener))
        state = p.locator(".row[data-coin='AAVE'] .by")
        assert state.is_visible() and state.inner_text() == "Long · #3"
        assert p.locator(".row[data-coin='BTC'] .by").inner_text() == ""
        p.set_content(_styled(held))
        row = p.locator(".row[data-kind='position']")
        assert row.locator(".by").is_visible() and row.locator(".by").inner_text() == "Momentum Breakout Swing"
        p.set_content(_styled(listing))
        sub = p.locator(f'a.row[href="strategies/{momentum.ID}/edit/"] .sub')
        assert sub.is_visible() and sub.inner_text() == "9 conditions · Long"
        b.close()
