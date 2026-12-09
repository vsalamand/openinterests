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
from tests.test_orders_manage import s  # noqa: F401 — the fixture: the relay over Hyperliquid's double
from tests.test_orders_relay import t  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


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

def test_on_a_computer_the_tabs_sit_under_the_ticket_in_one_scroll_and_the_chart_takes_the_centre_s_height():
    from openinterests.app import asset_page
    css = asset_page.CSS
    assert '"pos side"' not in css and '"chart pos"' not in css, "no row of tabs under the chart, nor a second row"
    assert css.count('grid-template-areas:"chart side"') == 2, "on every computer screen, short or tall"
    #: THE RIGHT COLUMN ONE SCROLL (review of bd317f9c, finding 1): the ticket then the tabs in its flow, never a tabs'
    #: area squeezed to its bar by a tall ticket
    assert ".tri .v6 .dright{align-self:stretch;min-height:0;overflow:auto;" in css
    assert ".dright{display:contents}" in css, "on a phone the wrapper is no box: its order unchanged"
    #: panes open, the candles keep the height they had above the tabs' former row; the frame its whole height, the
    #: freed height the panes' (review of bd317f9c, I2)
    assert "clamp(190px,30vh,250px)" not in css.split(".tri.oipg .v6 .dgrid", 1)[1].split("}", 1)[0]
    js = chart_indicators.IND_JS
    assert "Math.min(250, Math.max(190, window.innerHeight * .3))" in js
    assert "Math.max(term ? el.oiH0 : 0, tall)" in js and "(c.oiP5Hx || oiP5H(n)) - 1" in js


def _positions():
    from decimal import Decimal as D
    out = []
    for coin, long, size, entry, mark, pnl, liq, stop in (
            ("BTC", True, "0.12", "46210", "48141", "231.70", "41020", "44280"),
            ("ETH", False, "1.5", "1409.8", "1435.0", "-37.80", "1612.4", "1491.2"),
            ("xyz:NVDA", True, "40", "121.40", "122.01", "24.40", "98.10", None)):
        out.append({"coin": coin, "long": long, "size": D(size), "value": D(size) * D(mark), "entry": D(entry),
                    "mark": D(mark), "pnl": D(pnl), "roe": D("0.05"), "liq": D(liq), "lev": 10,
                    "stop": D(stop) if stop else None, "target": None, "may": {},
                    #: the risk recorded at its entry (`relay.account_read`); NVDA opened elsewhere, none
                    "risk": abs(D(entry) - D(stop)) * D(size) if stop else None})
    return out


def test_the_right_column_s_positions_are_two_line_rows_each_a_link_to_its_asset():
    from openinterests.app import account_bar, ui
    html = account_bar.compact({"positions": _positions(), "net": "test"})
    rows = re.findall(r'<a class="crl" href="([^"]+)"[^>]*>(.*?)</a>', html)
    assert [h for h, _ in rows] == [ui.asset_href(c) for c in ("BTC", "ETH", "xyz:NVDA")]
    btc = re.sub(r"<[^>]+>", "", rows[0][1])
    assert "BTC · Long 0.12" in btc and "+$231.70" in btc and "+1.0R" in btc
    assert "$46,210 → $48,141" in btc and "Liq. $41,020" in btc
    #: no stop, no R: its ROE; and every row follows the price as the table does
    assert "+5.0%" in re.sub(r"<[^>]+>", "", rows[2][1]) and html.count('data-kind="held"') == 3


def test_a_row_keeps_its_gestures_behind_its_menu_as_the_table_s_line():
    """Framing 74, lot 3 (« gérer en place ») kept by C26, which moves the tabs and never removes them: each row's « ⋯ »
    holds its stop's and its Target's gestures by the table's rules, then Reduce and Close."""
    from openinterests.app import account_bar
    may = {"BTC": {"move_stop": True}, "ETH": {"move_stop": False}, "xyz:NVDA": {"reduce": False, "set_target": False}}
    ps = [dict(p, may=may[p["coin"]], target=p["entry"] * 2 if p["coin"] == "ETH" else None) for p in _positions()]
    html = account_bar.compact({"positions": ps, "net": "test"})
    rows = re.findall(r'<div class="crow cpl"(.*?)</details></div>', html)
    menus = [re.findall(r'data-lg="(\w+)"((?: disabled)?)', r) for r in rows]
    assert menus == [[("move_stop", ""), ("target", ""), ("reduce", ""), ("close", "")],
                     [("move_target", ""), ("reduce", ""), ("close", "")],
                     [("stop", ""), ("reduce", " disabled"), ("close", "")]]
    assert all('<details class="lgm"><summary class="lgk" title="Manage position">' in r for r in rows)
    #: the whole tab: the table for nobody's narrow screen kept, the rows beside it
    tab = account_bar.tab({"positions": _positions(), "net": "test"})
    assert '<div class="apos">' in tab and '<div class="pcmp">' in tab


def test_a_row_s_r_is_counted_in_the_risk_the_ticket_counts_never_its_current_stop():
    """Second review of 7f424033 (A): after « Move stop » the row said +21.5R while the ticket said +1.0R. The row's R
    is the trade's initial risk as recorded (`relay.account_read`, the ticket's `_live_risk`); a position opened
    elsewhere has none recorded: its ROE, as before."""
    from decimal import Decimal as D
    from openinterests.app import account_bar
    moved = [dict(p, risk=D("231.70") if p["coin"] == "BTC" else None, stop=D("46300") if p["coin"] == "BTC"
                  else p["stop"]) for p in _positions()]
    html = account_bar.compact({"positions": moved, "net": "test"})
    btc, eth = (re.sub(r"<[^>]+>", "", r) for r in re.findall(r'<a class="crl"[^>]*>(.*?)</a>', html)[:2])
    assert "+1.0R" in btc and 'data-risk="231.70"' in html
    assert "R" not in eth.split("Liq.")[0].replace("Short", "") and "+5.0%" in eth


def test_the_account_s_read_carries_each_position_s_recorded_risk_its_stop_moved_or_not(s):  # noqa: F811
    from tests.test_orders_manage import held, play
    from tests.test_orders_relay import A
    held(s)
    risk = s._state(A).opened("AVAX")["risk"]
    assert risk
    assert play(s, "move_stop", price="10.2")[0] == 200
    row = account_bar_row(s.account_read(A)["tab"], "AVAX")
    assert f'data-risk="{risk}"' in row


def account_bar_row(html: str, coin: str) -> str:
    return next(r for r in re.findall(r'<div class="crow cpl"[^>]*>', html) if f'data-coin="{coin}"' in r)


def test_history_and_orders_rows_name_the_asset_its_side_and_its_facts():
    from openinterests.app import asset_page
    hist = asset_page.history_tab([{"at_ms": 1, "key": 1, "number": None, "coin": "BTC", "day": "2 Dec", "side": "Long",
                                    "size": "0.12 BTC", "entry": "$46,210", "exit": "$47,745", "net": "+$184.20",
                                    "tone": "pos", "r": "1.8R", "held": "6 h"}])
    text = re.sub(r"<[^>]+>", " ", hist.split('<div class="pcmp">', 1)[1])
    assert "BTC · Long · 2 Dec" in text and "+$184.20 · 1.8R" in text
    assert "0.12 BTC · $46,210 → $47,745" in text and "Held 6 h" in text
    orders = asset_page.orders_tab({"coin": "BTC"}, [{"at_ms": 0, "type": "Limit buy", "entry": "$45,000", "stop": "$44,000",
                                                      "target": "—", "size": "0.1 BTC", "status": "On the book",
                                                      "open": True}])
    text = re.sub(r"<[^>]+>", " ", orders.split('<div class="pcmp">', 1)[1])
    assert "BTC · Limit buy 0.1" in text and "$45,000" in text and "On the book" in text


def test_an_empty_tab_says_so_in_one_line():
    from openinterests.app import asset_page
    html = asset_page.tabs({"Market data": "x"})
    for tab, words in (("Positions", "No open positions"), ("Orders", "No open orders"), ("History", "No trades yet")):
        assert re.search(rf'data-panel="{tab}" data-empty="{words}"[^>]*></div>', html)
    assert ".bpanel:empty::before{content:attr(data-empty)" in asset_page.CSS


def test_a_market_s_spot_tile_and_its_pane_follow_one_rule():
    from openinterests.app import asset_page
    for coin in ("BTC", "xyz:EUR", "xyz:NVDA", "AVAX"):
        pane = asset_page.panes_of(coin, "/s")["spot"] is not None
        tile = "cvs" not in market_data.absent(coin, {}, "binance:x")
        assert pane == tile, coin
    assert asset_page.panes_of("xyz:EUR", "/s")["spot"], "xyz:EUR read by EURUSDT: its pane as its tile"
