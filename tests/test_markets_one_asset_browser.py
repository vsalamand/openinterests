"""ONE ASSET ON EVERY COLUMN, IN A REAL BROWSER (Vincent, 2026-11-21, on the validation page: « un petit filtre aussi pour
afficher un seul asset sur toutes les colonnes affichées dans la page »): a name typed in Markets' « Asset » field keeps
that market alone in every column drawn — beyond the scope and a column's own filter, its value shown where it is read —;
the field emptied, the columns as before."""
from __future__ import annotations

import pytest

from openinterests.app import ui
from openinterests.app import columns
from tests.test_asset_page import browser  # noqa: F401
from tests.test_markets_default_view import HIP3
from tests.test_markets_views import BASES, FACTS

pytestmark = pytest.mark.render
SITE = "http://oi.test/"
ROWS = """() => [...document.querySelectorAll('.board section.rd')].map(s =>
  [...s.querySelectorAll('.row[data-coin]')].map(r => r.dataset.coin))"""


def _page(browser, width, types=("Crypto",)):  # noqa: F811
    #: a scope that keeps the stocks out: « Crypto »
    board = columns.board(HIP3, bases=BASES, extra=FACTS,
                          config=dict(columns.default(), scope={"tf": "24h", "types": list(types), "where": []}))
    html = (f'<!doctype html><html><head><meta name="viewport" content="width=device-width"><link rel="stylesheet" '
            f'href="oi.css"></head><body><div class="wrap">{board}</div></body></html>')
    css = ui.assets()[ui.STYLE_FILE]
    p = browser.new_page(viewport={"width": width, "height": 900})
    p.route("**/*", lambda r: r.fulfill(body=css, content_type="text/css") if r.request.url.endswith(".css")
            else r.fulfill(body=html, content_type="text/html") if r.request.url == SITE else r.abort())
    p.goto(SITE)
    return p


#: ON A COMPUTER: A PHONE HAS ONE SEARCH, THE TOP BAR'S, WHICH OPENS ANY MARKET (M2)
@pytest.mark.parametrize("width", (1280,))
def test_a_name_typed_keeps_that_market_alone_in_every_column(browser, width):  # noqa: F811
    p = _page(browser, width)
    before = p.evaluate(ROWS)
    assert any(len(c) > 1 for c in before) and "xyz:NVDA" not in sum(before, [])   # « Crypto » keeps NVDA out
    p.fill("#oiq", "btc")
    got = p.evaluate(ROWS)
    assert got and all(c == ["BTC"] for c in got if c), got
    #: BEYOND THE SCOPE: a market the opening's filter keeps out
    p.fill("#oiq", "nvda")
    assert {tuple(c) for c in p.evaluate(ROWS) if c} == {("xyz:NVDA",)}
    #: A COLUMN'S OWN CONDITION STILL HOLDS (M2): NVDA, falling, is no gainer
    assert p.evaluate(ROWS)[0] == []
    p.fill("#oiq", "")
    assert p.evaluate(ROWS) == before
    p.close()


def test_the_phone_has_one_search_the_top_bars(browser):  # noqa: F811
    p = _page(browser, 400)
    assert not p.is_visible("#oiq")
    p.close()


def test_a_name_typed_under_filters_that_keep_nothing_shows_its_market_not_no_match(browser):  # noqa: F811
    """Codex on 036576e2: filters that keep no market say « No market matches »; a name typed shows its market — never
    that sentence beside it —, a name that names none says it alone, without « Clear filters »."""
    p = _page(browser, 1280, types=("FX",))
    assert "No market matches" in p.inner_text("#oiempty")
    p.fill("#oiq", "btc")
    assert all(c == ["BTC"] for c in p.evaluate(ROWS) if c) and p.is_hidden("#oiempty")
    p.fill("#oiq", "zzz")
    assert p.inner_text("#oiempty").strip() == "No market matches"
    p.close()
