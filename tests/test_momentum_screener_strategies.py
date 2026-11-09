"""THE SCREENER OF THE STRATEGIES IN SERVICE (Strategy Builder v2 mandate §2.2, §7.6), on
example data: with a second, invented strategy in service, its plan and Momentum's on the
same asset are two rows — each with its own entry, stop, Target, RR and page — and every
row names its strategy, without a version; the header has no strategy selector. Today only
Momentum is in service: this is example data, and no order or activation changes."""
from __future__ import annotations

import pytest

from openinterests.research.momentum_breakout import trades, ui
from tests.test_momentum_web_contract import FICHES


def test_an_open_position_is_listed_on_positions_and_the_strategy_names_stay():
    #: a position is listed on Positions, not on Markets (Vincent, 2026-10-13); its row the v4's (Portfolio mandate
    #: §1.3): size · value, price and P&L — its strategy is its page's
    html = trades.positions_body(FICHES, marks={"AAVE": "182.5"}, capture=None)
    assert 'data-coin="AAVE" data-kind="held"' in html and "Momentum Breakout Swing" not in html
    assert ui.strategy_name({"specialist": "momentum-breakout-swing"}) == "Momentum Breakout Swing"
    assert ui.strategy_name({}) == "Momentum Breakout Swing" and ui.strategy_name({"specialist": "range-reclaim"}) == "Range reclaim"


def _styled(html: str) -> str:
    """The page with the site's stylesheet inlined, as the dashboard serves it."""
    return html.replace(f'<link rel="stylesheet" href="{ui.STYLE_FILE}">', f"<style>{ui.assets()[ui.STYLE_FILE]}</style>")


@pytest.mark.render
@pytest.mark.parametrize("width", [400, 1280])
def test_the_strategy_s_name_and_the_list_s_states_are_seen_at_both_widths(tmp_path, width):
    """Seen, not only present in the HTML: a position row's size · value on a phone, its Size column on a desktop, and
    the states of the Strategies list, at both widths (Markets lists no plan any more: revision 6, A4)."""
    playwright = pytest.importorskip("playwright.sync_api")
    from openinterests.research.strategies import momentum, pages, store
    held = ui.shell("Portfolio", "Portfolio", trades.positions_body(FICHES, marks={"AAVE": "182.5"}, capture=None))
    store.seed(tmp_path)
    listing = pages.render(tmp_path)["portfolio/playbook/index.html"]
    with playwright.sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page(viewport={"width": width, "height": 900})
        p.set_content(_styled(held))
        row = p.locator(".row[data-kind='held']")
        seen = row.locator(".sub") if width < 900 else row.locator(".col").first
        assert seen.is_visible() and seen.inner_text().replace("\n", " ").startswith("0.5 AAVE")
        p.set_content(_styled(listing))
        sub = p.locator(f'a.row[href="strategies/{momentum.ID}/edit/"] .sub')
        assert sub.is_visible() and sub.inner_text() == "9 conditions · Long"
        b.close()
