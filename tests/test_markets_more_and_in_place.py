"""MARKETS GOES ON AND STAYS PUT (Vincent's test, 2026-11-03): « pourquoi toutes les colonnes d'assets sont limitées à
50, alors qu'il y en a 186 … charger la suite » — the next fifty when the list's end comes into view; and the minute's
new figures drawn in place, never a reload that loses the scroll and the rows loaded."""
from __future__ import annotations

import re

import pytest

from openinterests.research.momentum_breakout import columns
from openinterests.app import ui
from tests.test_markets_columns import BASES, CAP, FACTS
from tests.test_markets_columns_browser import Scene, browser  # noqa: F401 — the fixture


#: A HUNDRED AND TWENTY MARKETS, their open interests apart
BIG = dict(CAP, ctx={f"C{i:03d}": [str(1000 + i), "2.5", "2.5", "0.00001", str(5_000_000 + i)] for i in range(120)})


class Big(Scene):
    capture = BIG

    def render(self) -> str:
        files = ui.pages([], capture=self.capture, now_ms=CAP["t_ms"], held={}, bases=BASES,
                         config=columns.load(self.root), extra=FACTS)
        for k, v in files.items():
            (self.site / k).parent.mkdir(parents=True, exist_ok=True)
            (self.site / k).write_text(v)
        return files["markets/index.html"]


def _rows(p, col=0) -> int:
    return p.locator(f'[data-col="{col}"] .row').count()


def test_the_list_goes_on_past_fifty_when_its_end_comes_into_view(tmp_path, browser):
    scene = Big(tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(scene.serve())
    assert _rows(p) == 50 and "50 of 120" in p.inner_text('[data-col="0"] .rfoot')
    p.locator('[data-col="0"] .rfoot').scroll_into_view_if_needed()
    p.wait_for_function("() => document.querySelectorAll('[data-col=\"0\"] .row').length === 100")
    assert "100 of 120" in p.inner_text('[data-col="0"] .rfoot')
    p.locator('[data-col="0"] .rfoot').scroll_into_view_if_needed()
    p.wait_for_function("() => document.querySelectorAll('[data-col=\"0\"] .row').length === 120")
    assert "120 markets" in p.inner_text('[data-col="0"] .rfoot')


def test_the_minute_s_figures_are_drawn_in_place_the_scroll_and_rows_kept(tmp_path, browser):
    scene = Big(tmp_path)
    url = scene.serve()
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    #: THE PAGE'S CLOCK AT THE CAPTURE'S TIME: on today's date the scene's capture would be late and the page, on its own
    #: clock (« D4 », 821ef29a), would empty the board — the scroll lost to the data delayed, not to the minute
    import datetime
    p.clock.install(time=datetime.datetime.fromtimestamp(CAP["t_ms"] / 1000, datetime.timezone.utc))
    p.goto(url)
    p.evaluate("window.oiSamePage = 1")
    p.locator('[data-col="0"] .rfoot').scroll_into_view_if_needed()
    p.wait_for_function("() => document.querySelectorAll('[data-col=\"0\"] .row').length === 100")
    y = p.evaluate("window.scrollY")
    scene.capture = dict(BIG, ctx=dict(BIG["ctx"], C000=["1000", "3.75", "3.75", "0.00001", "5000000"]))
    scene.render()
    p.clock.run_for(62_000)
    p.wait_for_function("() => document.querySelector('[data-coin=\"C000\"] [data-px]').textContent === '$3.7500'")
    assert p.evaluate("window.oiSamePage") == 1 and _rows(p) == 100 and p.evaluate("window.scrollY") == y


def test_any_column_is_named_from_its_menu(tmp_path, browser):
    """Vincent's test, 2026-11-03: « on ne peut pas renommer cette colonne » — a name without any condition."""
    scene = Big(tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(scene.serve())
    p.click('[data-col="0"] [data-act="menu"]')
    p.fill(".cpop .pname", "Big money")
    p.click(".cpop .pgo")
    p.wait_for_selector('[data-col="0"] .ctn:text("Big money")')
    assert columns.load(scene.root)["columns"][0]["name"] == "Big money"
