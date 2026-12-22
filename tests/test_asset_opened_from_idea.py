"""AN ASSET'S PAGE OPENED FROM AN IDEA (Vincent, 2026-11-21, on « la page d'un actif ouverte depuis une idée : le ticket
prend le sens et le type d'entrée de l'idée ; les niveaux de l'idée nommés « Idea stop » et « Idea target » sur le
graphique, seulement tant que sa carte est ouverte ; le graphique et Data s'ouvrent sur l'unité de l'idée » — « Oui sur
un ticket vierge, sans écraser une préparation »):

- a blank ticket takes the idea's side; its order type stays Market — the idea has no entry type of its own, only its
  bound, which « Copy trade » turns into a Limit with its levels; a preparation saved is never overwritten;
- the idea's levels on the chart are « Idea stop » and « Idea target », the ticket's keep theirs;
- the chart and Data open on the idea's unit (4h: 4h and 4h; Daily: 1d and 24h); a page not opened from an idea, as
  before."""
from __future__ import annotations

import json
import re

from openinterests.account import files as af
from openinterests.app import asset_page
from openinterests.app import columns, idea_card
from tests.test_asset_idea_list import LIVE, NOW, STRATS, _desk_scene
from tests.test_ideas_asset import _idea
from tests.test_markets_columns import BASES, CAP, FACTS
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _side(panel: str) -> str:
    """The side the ticket shows: its pressed Long or Short."""
    return "short" if re.search(r'data-v="short" class="s"', panel) else "long"


def _kind(panel: str) -> str:
    return "limit" if re.search(r'data-v="limit" aria-pressed="true"', panel) else "market"


# -- 1. the blank ticket takes the idea's side ----------------------------------------------------------------------

def test_a_blank_ticket_opened_from_a_short_idea_is_a_short_at_market(tmp_path, sdk_types):
    s, _short = _desk_scene(tmp_path)
    v = s.desk.asset_view("AVAX", idea="avax-short")
    assert v["state"]["draft"]["direction"] == "short" and _side(v["panel"]) == "short"
    #: ITS ORDER TYPE STAYS MARKET: the idea's Limit at its bound is « Copy trade »'s, with its levels
    assert _kind(v["panel"]) == "market" and 'data-set="kind" data-v="market"' in v["panel"]
    #: the page's first gesture keeps that side (`data-side`, sent with it)
    assert 'data-side="short"' in v["panel"]
    #: the same with its ideas asked, as every later view asks it
    assert _side(s.desk.asset_view("AVAX", idea="avax-short", ideas=True)["panel"]) == "short"
    #: nothing saved by a view
    from openinterests.orders import manual
    assert manual.draft(s.root, "AVAX") is None


def test_a_page_not_opened_from_an_idea_keeps_the_long_at_market(tmp_path, sdk_types):
    s, _short = _desk_scene(tmp_path)
    for v in (s.desk.asset_view("AVAX"), s.desk.asset_view("AVAX", idea="never-shown"),
              s.desk.asset_view("AVAX", idea="btc-short")):          # another asset's idea is not this page's
        assert _side(v["panel"]) == "long" and "data-side" not in v["panel"]


def test_a_preparation_saved_is_never_overwritten_by_the_idea(tmp_path, sdk_types):
    s, _short = _desk_scene(tmp_path)
    assert s.desk.prepare("AVAX", {"direction": "long", "kind": "limit", "entry": "10.2"})["ok"]
    for v in (s.desk.asset_view("AVAX", idea="avax-short"), s.desk.asset_view("AVAX", idea="avax-short", ideas=True)):
        assert v["state"]["draft"]["direction"] == "long" and v["state"]["draft"]["entry"] == "10.2"
        assert _side(v["panel"]) == "long" and _kind(v["panel"]) == "limit" and "data-side" not in v["panel"]


def test_the_trader_s_page_opened_from_an_idea_draws_its_ticket_on_the_idea_s_side(tmp_path, sdk_types):
    s, _short = _desk_scene(tmp_path)
    page = s.desk.asset_page("avax", "ideas", None, "avax-short")
    prep = page.split('id="oiprep"')[1].split("</div></div></div>")[0]
    assert 'data-v="short" class="s"' in prep
    assert 'data-v="short" class="s"' not in s.desk.asset_page("avax", "0", None, None).split('id="oiprep"')[1][:2000]


def test_the_page_for_nobody_opened_from_an_idea_draws_the_visitor_s_ticket_on_its_side(tmp_path, sdk_types):
    s, _short = _desk_scene(tmp_path)
    with af.common():
        page = s.desk.asset_page("avax", "ideas", None, "avax-short")
        plain = s.desk.asset_page("avax", "0", None, None)
    visit = page.split('<template id="oivisit">')[1].split("</template>")[0]
    assert _side(visit) == "short" and _kind(visit) == "market"
    assert _side(plain.split('<template id="oivisit">')[1].split("</template>")[0]) == "long"


def test_a_gesture_sent_with_the_idea_s_side_keeps_it(tmp_path, sdk_types):
    """The page's first gesture on the blank ticket names its side (`SCRIPT`'s `send`, `data-side`): saved so."""
    s, _short = _desk_scene(tmp_path)
    got = s.desk.prepare("AVAX", {"kind": "limit", "direction": "short", "page": True})
    assert got["ok"] and _side(got["panel"]) == "short" and _kind(got["panel"]) == "limit"
    assert "data-side" not in got["panel"]                                 # saved: no longer blank


# -- 2. the idea's levels named the idea's ---------------------------------------------------------------------------

def test_the_idea_s_levels_on_the_chart_are_idea_stop_and_idea_target():
    got = idea_card.lines(_idea())
    #: its entry too (review 85): « Idea entry »
    assert [(x["title"], x["name"]) for x in got] == [("Level", "20-candle low"), ("Idea entry", "Idea min sell"),
                                                      ("Idea stop", "Idea stop"), ("Idea target", "Idea target")]
    #: each marked the idea's: the page draws them only while its card is open
    assert all(x["idea"] is True for x in got)


def test_the_ticket_s_lines_keep_their_names(tmp_path, sdk_types):
    s, _short = _desk_scene(tmp_path)
    assert s.desk.prepare("AVAX", {"direction": "short", "kind": "limit", "entry": "10.4", "stop": "11",
                                   "target": "9.2"})["ok"]
    held = s.desk.asset_view("AVAX", idea="avax-short", ideas=True)["chart"]["held"]
    #: AND THE TICKET'S LIQ. PRICE (framing 106, lot 6b)
    assert [x["name"] for x in held] == ["Entry", "Stop loss", "Target", "Liquidation"]
    assert not any(x.get("idea") for x in held)


# -- 3. the chart and Data open on the idea's unit ------------------------------------------------------------------

def _page(idea, live):
    return asset_page.page(idea["coin"] if idea else "BTC", capture=CAP, bases=BASES, config=columns.default(),
                           origin=None, states={}, hrefs={},
                           state={"panel": "prepare", "coin": "BTC", "now": "100000", "draft": {}},
                           candles=[], now_ms=NOW, net="main", extra=FACTS, ideas=(live, STRATS, frozenset()),
                           idea=idea["id"] if idea else None, from_ideas=idea is not None)


def _chart(page: str) -> dict:
    return json.loads(re.search(r'oiTimeframes\(document\.getElementById\("oichart"\),document\.getElementById\("oitf"\),'
                                r'(\{.*?\})\);</script>', page).group(1))


def _data_period(page: str) -> str:
    return re.search(r'<button type="button" role="tab" data-p="([^"]+)" aria-selected="true"', page).group(1)


def test_the_chart_and_data_open_on_a_4h_idea_s_unit():
    four = next(i for i in LIVE if i["id"] == "btc-short")
    page = _page(four, LIVE)
    assert _chart(page)["open_tf"] == "4h" and _data_period(page) == "4h"
    assert '<div class="dchart" data-idea-tf="4h">' in page


def test_the_chart_and_data_open_on_a_daily_idea_s_unit():
    daily = dict(next(i for i in LIVE if i["id"] == "btc-short"), unit="Daily")
    page = _page(daily, [daily if i["id"] == "btc-short" else i for i in LIVE])
    assert _chart(page)["open_tf"] == "1d" and _data_period(page) == "24h"
    assert '<div class="dchart" data-idea-tf="1d">' in page


def test_a_page_not_opened_from_an_idea_opens_as_before():
    page = _page(None, LIVE)                       # BTC's first idea open by default: not the page's origin
    assert "open_tf" not in _chart(page) and _data_period(page) == "24h" and '<div class="dchart">' in page


def test_the_view_says_data_s_window_of_the_idea_the_page_was_opened_from(tmp_path, sdk_types):
    s, _short = _desk_scene(tmp_path)
    assert s.desk.asset_view("AVAX", idea="avax-short")["tf"] == "4h"
    assert s.desk.asset_view("AVAX")["tf"] == "24h"
