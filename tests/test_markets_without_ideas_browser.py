"""MARKETS WITHOUT THE TRADE IDEAS COLUMN, IN A REAL BROWSER (Strategies mandate rev. 1, §6 and §8, lot D): a profile
that kept a column of ideas reads back with its other columns in their place — drawn by the script as the server
writes them, at 1280 and on a phone —; a gesture on another column is kept and the column set aside never lost; the
phone's switcher lists the columns drawn and lands on the first with rows."""
from __future__ import annotations

import json
import re

import pytest

from openinterests.research.momentum_breakout import columns
from tests.test_markets_columns_browser import Scene, _board, _open, _same_as_the_server, _settled, browser  # noqa: F401
from tests.test_markets_without_ideas import _saved

playwright = pytest.importorskip("playwright.sync_api")


def _scene(tmp_path):
    scene = Scene(tmp_path, kept=False)
    (scene.root / "profile.json").write_text(json.dumps({"markets": {
        "columns": _saved(0), "phone": 0, "set_at_ms": 5,
        "scope": {"tf": "24h", "types": [], "where": []}, "scope_set_at_ms": 7}}))
    scene.render()
    return scene


def test_the_others_drawn_in_their_place_and_a_gesture_loses_nothing(tmp_path, browser):
    scene = _scene(tmp_path)
    p = _open(browser, scene.serve())
    cols = lambda: p.evaluate("[...document.querySelectorAll('.board [data-col]')].map(e=>+e.dataset.col)")  # noqa: E731
    assert cols() == [1, 2, 3] and p.locator(".board .rd.ideas").count() == 0
    _same_as_the_server(p, scene)
    p.click('[data-col="2"] [data-act="order"]')
    p.wait_for_selector('[data-col="2"] [aria-label="Highest first"]')
    _settled(p)
    kept = columns.load(scene.root)["columns"]
    assert columns.is_ideas(kept[0]) and kept[2]["order"] == "highest" and cols() == [1, 2, 3]
    _same_as_the_server(p, scene)


@pytest.mark.journey
def test_a_phone_lands_on_the_first_column_drawn_and_its_switcher_lists_only_those(tmp_path, browser):
    scene = _scene(tmp_path)
    p = _open(browser, scene.serve(), width=400)
    shown = lambda: [i for i in range(4) if p.is_visible(f'[data-col="{i}"]')]      # noqa: E731
    assert shown() == [1]
    p.click('[data-col="1"] [data-act="menu"]')
    assert p.locator(".cpop [data-sw]:not([data-sw=add]):not([data-sw=edit])").all_inner_texts() == [
        "Open interest %\n✓", "Price %", "Funding rate %"]
    p.click('.cpop [data-sw="3"]')
    p.wait_for_selector('[data-col="3"] .ctn:text("Funding rate %")')
    assert shown() == [3]
    p.reload()
    assert shown() == [3]


def test_an_asset_s_pane_named_by_the_ideas_place_is_redrawn_as_the_server_wrote_it(tmp_path, browser):
    """A kept `?from=0` (the ideas' place) or no `from`: the server writes the view's first other column there; the
    pane's script redraws that same column, never an empty pane."""
    from tests.test_markets_columns import BASES, CAP, FACTS
    scene = _scene(tmp_path)
    cfg, table = columns.load(scene.root), columns.facts(CAP, BASES, FACTS)
    html = ('<div class="board">' + columns.column(table, columns.view_columns(cfg)[0], states={}, hrefs={}, index=0,
                                                   scope=cfg["scope"]) + "</div>"
            + columns.data(table, cfg, states={}, hrefs={}, only=0))
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route("**/*", lambda r: r.abort())
    p.set_content(html)
    #: the phone's « 1/3 », drawn by the pane's script alone, as before this lot (`asset_page` passes no count)
    pane = lambda: re.sub(r'<span class="nth">[^<]*</span>', "", _board(p))      # noqa: E731
    before = pane()
    p.evaluate("oiColumns.draw()")
    assert pane() == before and '<span class="ctn">Open interest %</span>' in before and 'data-col="0"' in before
