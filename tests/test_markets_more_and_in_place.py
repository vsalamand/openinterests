"""MARKETS GOES ON AND STAYS PUT (Vincent's test, 2026-11-03): « pourquoi toutes les colonnes d'assets sont limitées à
50, alors qu'il y en a 186 … charger la suite » — the next fifty asked at the list's end; and the minute's
new figures drawn in place, never a reload that loses the scroll and the rows loaded."""
from __future__ import annotations

import re

import pytest

from openinterests.app import columns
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


def _rows(p) -> int:
    return p.locator("#oitable tr[data-coin]").count()


def test_the_minute_s_figures_are_drawn_in_place_the_scroll_and_rows_kept(tmp_path, browser):
    scene = Big(tmp_path)
    url = scene.serve()
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    #: THE PAGE'S CLOCK AT THE CAPTURE'S TIME: on today's date the scene's capture would be late and the page, on its own
    #: clock (« D4 », 821ef29a), would empty the table — the scroll lost to the data delayed, not to the minute
    import datetime
    p.clock.install(time=datetime.datetime.fromtimestamp(CAP["t_ms"] / 1000, datetime.timezone.utc))
    p.goto(url + "?col=0")
    p.evaluate("window.oiSamePage = 1")
    assert _rows(p) == 50
    p.click('[data-g="more"]')
    assert _rows(p) == 100
    p.click('[data-g="more"]')
    assert _rows(p) == 120 and p.locator('[data-g="more"]').count() == 0
    p.evaluate("window.scrollTo(0, 2500)")
    y = p.evaluate("window.scrollY")
    scene.capture = dict(BIG, ctx=dict(BIG["ctx"], C000=["1000", "3.75", "3.75", "0.00001", "5000000"]))
    scene.render()
    p.clock.run_for(62_000)
    p.wait_for_function("() => document.querySelector('[data-coin=\"C000\"]').textContent.includes('$3.7500')")
    assert p.evaluate("window.oiSamePage") == 1 and _rows(p) == 120 and p.evaluate("window.scrollY") == y
