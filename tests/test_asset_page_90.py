"""THE ASSET PAGE, FRAMING 90 (Vincent, 2026-12-09, mock-ups validated: « OK, pour moi, c'est bon, je valide les
maquettes »; openinterests-reviews 90-home-watchlist):

- C24 « quand un indicateur dans une page asset est unavailable, tu le caches par défaut, que ce soit sous le chart ou
  sur la colonne market data, les vignettes »: what the market does not have (no spot, no book) is never drawn; it is
  decided once per asset, so the column keeps the same tiles on 1h, 4h, 24h and 7d; a read that failed keeps its
  place (« Not available » then says a fault, never an absence).
- C25 « la barre de current price […] le même format, exactement le même format que sur TradingView, donc je crois
  que c'est plutôt des petits points, et tu peux la faire de la même couleur que la candle en cours »: the live price
  line dotted (LineStyle.Dotted), coloured by the library as the last candle.
- C26 « sur desktop, les infos de position, toutes les positions ouvertes, order, c'est history […] on les déplace
  sous le bloc de trade dans la colonne de droite »: on a desktop the three tabs sit under the ticket; the chart takes
  the height they leave when no pane is open; the phone keeps them as they are."""
from __future__ import annotations

import re

from openinterests.market import chart


# -- C25: the live price line as TradingView draws it -----------------------------------------------------------------

def test_the_live_price_line_is_dotted_and_coloured_as_the_last_candle():
    got = re.search(r"priceLineColor: \"([^\"]*)\", priceLineStyle: (\d+)", chart.DRAW_JS)
    assert got, "the candles' series names its price line"
    colour, style = got.groups()
    assert style == "1", "LineStyle.Dotted, TradingView's small dots"
    assert colour == "", "an empty colour: the library colours the line as the last candle"


# -- C24: what the market does not have is never drawn ----------------------------------------------------------------

from tests.test_market_data_tiles import _facts  # noqa: E402

from openinterests.app import market_data  # noqa: E402
from openinterests.app import market_page  # noqa: E402
from openinterests.market import chart_indicators  # noqa: E402

PERIODS = ("1h", "4h", "24h", "7d")


def _tiles(html: str) -> list:
    return re.findall(r'<div class="mdc[^"]*" data-t="(\w+)"', html)


def _no_spot(**over):
    """A TradFi market as Markets reads it: no Binance spot, so no spot figure at any period."""
    return _facts(volume_spot={}, spot_volume_change={}, spot_cvd={}, spot_cvd_pct={}, **over)


def test_a_market_without_spot_nor_book_has_no_such_tiles_on_any_period():
    for w in PERIODS:
        html = market_data.column("xyz:NVDA", _no_spot(), period=w, pair=None, books=None, series="/s?coin=xyz-nvda")
        assert _tiles(html) == ["act", "prs", "pos", "fund", "vol", "rsi"], w


def test_a_figure_read_is_never_hidden_even_without_a_listed_venue():
    html = market_data.column("xyz:NVDA", _facts(), period="24h", pair=None, books=None)
    assert "svol" in _tiles(html) and "cvs" in _tiles(html)


def test_a_read_that_failed_keeps_its_place():
    #: AVAX has its Binance spot pair: a spot figure missing is a fault, said, never an absence
    html = market_data.column("AVAX", _no_spot(), period="24h", pair="AVAXUSDT", books="binance:AVAXUSDT")
    assert _tiles(html)[:3] == ["svol", "act", "cvs"]
    assert "Not available" in html


def test_a_pane_the_market_has_not_is_not_offered():
    p = {"indicators": True, "panes": {"series": "/s", "spot": None, "perp": "NVDAUSDT"}}
    menu = market_page.chart_html(p)
    keys = re.findall(r'data-i3="menu" data-k="(\w+)"', menu)
    assert "cvds" not in keys and "cvdp" in keys and "oi" in keys and "fund" in keys
    assert chart_indicators.has_pane({"panes": {"spot": "BTCUSDT", "perp": "BTCUSDT"}}, "cvds")
    #: AND THE BROWSER NEVER DRAWS IT, WHATEVER WAS KEPT ON (`oi.ind3`)
    assert "&& oiP5Has(c, k)" in chart_indicators.IND_JS, "the panes wanted are filtered by what the market has"


# -- C26: Positions, Orders and History under the ticket on a computer --------------------------------------------

def test_on_a_computer_the_tabs_sit_under_the_ticket_and_the_chart_takes_the_centre_s_height():
    from openinterests.app import asset_page
    css = asset_page.CSS
    assert '"pos side"' not in css, "no row of tabs under the chart any more"
    assert css.count('grid-template-areas:"chart side" "chart pos"') == 2, "on every computer screen, short or tall"
    #: the phone's order untouched: Market data, Positions, Orders and History under the ticket, as before
    phone = css.split("@media (max-width:899px)", 1)[1].split("@media", 1)[0]
    assert "chart pos" not in phone
    #: panes open, the candles keep the height they had above the tabs' former row
    assert "clamp(190px,30vh,250px)" not in css.split(".tri.oipg .v6 .dgrid", 1)[1].split("}", 1)[0]
    assert "Math.min(250, Math.max(190, window.innerHeight * .3))" in chart_indicators.IND_JS
