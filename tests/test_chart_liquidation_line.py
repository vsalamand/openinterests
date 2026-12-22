"""THE LIQUIDATION ON THE CHART (Vincent, 2026-11-25 15:46, looking at an open BTC short on Mainnet: « le niveau de
liquidation n'est pas affiché sur le chart ? »). The position's liquidation price was said in the side panel
(« Liq. price ») and the Position tab only. While a position is held and Hyperliquid states its `liquidationPx`, the
chart draws it as the position's other lines — dashed, named « Liquidation », its own colour (the app's amber, apart
from the stop's red, the Target's green and the entry's blue) — read again with the position, so that a reduce or a
leverage change moves it; none when Hyperliquid states none. It is not an order: never dragged."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D


from openinterests.app import market_page as market
from openinterests.app import ui
from tests.test_asset_page import _confirmed, browser, scene  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

AMBER = "#E9B44C"
CHART = "document.getElementById('oichart').oiChart"


def _held(page: str) -> dict:
    p = json.loads(re.search(r'oiTimeframes\(document.getElementById\("oichart"\),document.getElementById\("oitf"\),'
                             r'(\{.*?\})\);', page).group(1))
    return {x["title"]: x for x in p["held"]}


def test_the_amber_is_the_app_s_own_and_apart_from_the_other_lines():
    assert f"--oi-amber:{AMBER}" in ui.CSS
    assert market.LIQ_COLOUR == AMBER and AMBER not in ("#F0616D", "#3DD68C", "#58a6ff")


def test_the_lines_of_a_position_say_its_liquidation_when_hyperliquid_states_one():
    pos = {"entry": D("98000")}
    lines = market.held_lines(pos, [], {}, liq=D("104250.5"))
    liq = [x for x in lines if x["title"] == "Liquidation"]
    assert liq == [{"price": 104250.5, "title": "Liquidation", "color": AMBER, "name": "Liquidation"}]
    assert "role" not in liq[0]                                     # the planned prices' dashed line, as the stop's
    assert [x["title"] for x in market.held_lines(pos, [], {}, liq=None)] == ["Entry"]
    assert [x["title"] for x in market.held_lines(pos, [], {})] == ["Entry"]


def test_the_asset_page_draws_it_and_moves_it_as_the_position_is_read_again(tmp_path, sdk_types):
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    s.tn.book.liq_px = "9.1"
    held = _held(s.desk.asset_page("avax"))
    #: ON THE ASSET PAGE IN ITS RED, TAGGED « Liq. price » (framing 106, lot 6b: `position-open-1280`)
    assert held["Liquidation"]["price"] == 9.1 and held["Liquidation"]["color"] == "#F0616D"
    assert held["Liquidation"]["tag"] == "Liq. price"
    assert held["Liquidation"]["name"] == "Liquidation" and "Stop" in held and "Target" in held
    #: a reduce or a leverage change: Hyperliquid states another price, the page's next read draws it
    s.tn.book.liq_px = "9.45"
    s.tn.cycle()
    assert _held(s.desk.asset_page("avax"))["Liquidation"]["price"] == 9.45


def test_no_line_when_hyperliquid_states_no_liquidation(tmp_path, sdk_types):
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    s.tn.book.liq_px = None
    s.tn.book.leverage["AVAX"] = ("isolated", 1)                     # a long at 1×: Hyperliquid states none
    page = s.desk.asset_page("avax")
    said = re.search(r'<span>Liq\. price</span><b class="">(.*?)</b>', page)
    assert said and re.sub(r"<[^>]+>", "", said.group(1)) == "—"     # the panel says none, as Hyperliquid
    held = _held(page)
    assert "Liquidation" not in held and "Entry" in held


def test_the_liquidation_is_never_dragged():
    """Only the ticket's Entry, Stop and Target follow the pointer (lot 6): the liquidation is not an order."""
    from openinterests.app import asset_page
    grab = asset_page.SCRIPT[asset_page.SCRIPT.index("var DG=null"):asset_page.SCRIPT.index("function dragTo(")]
    assert 'RN={entry:"Entry",stop:"Stop",target:"Target"}' in grab and "Object.keys(RN)" in grab
    assert "Liquidation" not in grab
