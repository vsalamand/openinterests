"""MARKETS OPENS ON A REFERENCE VIEW, PREFERENCES KEPT (Vincent, 2026-11-21, overall review point 2: « Oui, Explore à un
geste et préférences conservées. »; point 3: « Crypto comme filtre initial uniquement ; HIP-3 reste inclus. »).

A profile that kept nothing — a visitor included — opens on Levels (framing 93-markets-levels, Vincent 2026-12-14:
« Markets Levels puis Movers »); Movers, formerly Overview: Price %, Volume Perps $, Open interest %, Funding, as
Hyperliquid, Coinglass and CoinGecko list markets; Explore stays in the views' menu. A profile that kept columns, a
view or a proposed view changed opens on what it kept, never moved. Each column's big figure says what it measures where
a % could be read as the price; « Volume × » is « Rel. volume ». The initial filter's type is Crypto — HIP-3 markets of
that type in it, every market in « All »."""
from __future__ import annotations

import json
from decimal import Decimal as D

from openinterests.app import columns
from openinterests.market import metrics
from tests import account_scene
from tests import markets_table as tb
from tests.test_markets_views import BASES, CAP, FACTS, NO_FILTER, VINCENT

#: A HIP-3 MARKET OF THE CRYPTO TYPE (Hyperliquid's own `perpCategories`): in « Crypto », as any crypto
HIP3 = dict(CAP, ctx=dict(CAP["ctx"], **{"para:TOTAL2": ["400000", "2", "2", "0.00001", "5000000"]}),
            categories=dict(CAP["categories"], **{"para:TOTAL2": "crypto"}))


def write(tmp, markets):
    (account_scene.mine(tmp) / "profile.json").write_text(json.dumps({"risk": {"x": 1}, "markets": markets}))


def shape(cols):
    return [(c["metric"], c["order"], c.get("window")) for c in cols]


# -- decision 2: the view that opens ---------------------------------------------------------------------------------

#: M2 (validated by Vincent on 2026-12-01: « ok pour Markets »): Movers' (formerly Overview's) Gainers, Losers, Most
#: traded, Heavy volume
REFERENCE = [("price_change", "highest", "24h"), ("price_change", "lowest", "24h"), ("volume_usd", "highest", "24h"),
             ("volume_x", "highest", "24h")]


def test_a_profile_that_kept_nothing_opens_on_levels_movers_the_reference_columns(tmp_path):
    for got in (columns.default(), columns.load(tmp_path)):
        assert got["view"] == "levels" and got["mine"] is False
        assert shape(columns.view_columns(dict(got, view="movers"))) == REFERENCE
    page = columns.board(CAP, bases=BASES, extra=FACTS, config=dict(columns.default(), scope=NO_FILTER))
    assert 'class="on" data-view="levels"' in page
    #: « ALL », A VIEW OF THE THEME'S LISTS (framing 107), then its lists in the metrics' words (`columns.SAY`)
    assert [n for _i, n, _c in tb.lists(page)] == ["All", "Prev day", "Prev week", "Prev month", "Quarter, year"]
    page = columns.board(CAP, bases=BASES, extra=FACTS, config=dict(columns.default(), view="movers", scope=NO_FILTER))
    assert [n for _i, n, _c in tb.lists(page)] == ["All", "Gainers", "Losers", "Most traded", "Heavy volume"]
    #: EACH RANKED AS THE REFERENCE LISTS: the biggest volume first
    assert [c for c, _ in columns.ranked(columns.facts(CAP, BASES, FACTS), columns.PROPOSED["movers"][2],
                                         scope=NO_FILTER)[0]][:2] == ["BTC", "SOL"]


def test_a_profile_that_kept_its_preferences_opens_on_them_never_moved(tmp_path):
    #: « MY COLUMNS » KEPT, RETIRED SINCE (M2, Vincent 2026-11-30: « pas besoin de garder les colonnes enregsitrées »):
    #: the profile opens on Levels, the first theme, its filter kept
    write(tmp_path, VINCENT)
    got = columns.load(tmp_path)
    assert got["view"] == "levels" and columns.view_columns(got) == list(columns.PROPOSED["levels"])
    assert got["scope"]["where"][-1] == VINCENT["scope"]["where"][0]
    #: A THEME CHOSEN AND KEPT: it opens
    columns.save_view(tmp_path, "flows")
    assert columns.load(tmp_path)["view"] == "flows"
    #: A RETIRED VIEW CHOSEN BEFORE: Levels, the first theme
    p2 = tmp_path / "p2"
    p2.mkdir()
    write(p2, {"views": {"view": "explore", "custom": {}}, "views_set_at_ms": 3})
    assert columns.load(p2)["view"] == "levels"
    #: A THEME CHANGED: its columns as changed, never the product's — kept under Overview, it opens Movers (framing 93)
    mine = [{"metric": "volume_x", "order": "highest", "window": "24h"}, {"metric": "rsi", "order": "lowest", "window": "1D"}]
    write(p2, {"views": {"view": "overview", "custom": {"overview": {"columns": mine}}}, "views_set_at_ms": 5})
    got = columns.load(p2)
    assert got["view"] == "movers" and columns.view_columns(got) == mine
    #: A FILTER KEPT SINCE THE FLOOR, NO VIEW: the filter untouched, the opening theme
    write(p2, {"scope": NO_FILTER, "scope_set_at_ms": 6, "scope_floor": True})
    got = columns.load(p2)
    assert got["scope"] == NO_FILTER and got["view"] == "levels"


# -- decision 2, replaced on 2026-12-01: the big figure alone, its column's title says what it is ---------------------

def test_each_figure_is_the_figure_alone_its_head_says_what_it_measures():
    """Vincent, 2026-12-01: « On veut juste le chiffre »."""
    page = columns.board(CAP, bases=BASES, extra=FACTS, config=dict(columns.default(), view="movers", scope=NO_FILTER))
    assert tb.cell(page, "AERO", "m-ch") == ("+5.0%", "pos") and tb.cell(page, "SOL", "m-oc") == ("+12.5%", "pos")
    assert tb.cell(page, "AERO", "m-rv") == ("7.5×", "")
    page = columns.board(CAP, bases=BASES, extra=FACTS, config=tb.alone(columns.PROPOSED["flows"][0], "flows"))
    assert tb.cell(page, "AERO", "m-cs") == ("+25.5%", "pos")
    for m, x, w, said in (("volume_change", D("40"), "24h", "+40.0%"), ("cvd_perps_pct", D("-9.5"), "24h", "−9.5%"),
                          ("spot_volume_change", D("3"), "24h", "+3.0%"), ("funding", D("0.0012"), "%/h", "0.0012%"),
                          ("funding", D("8.76"), "%/yr", "8.8%"),
                          ("funding", D("0.01"), "%/8h", "0.0100%"), ("volume_x", D("258.2"), "24h", "258×"),
                          ("price_change", D("-3.2"), "24h", "−3.2%"), ("volume_usd", D("40000000"), "24h", "$40.0M")):
        assert columns.figure_text(m, x, w) == said, m


def test_volume_x_is_named_rel_volume_its_figure_a_multiple():
    assert metrics.REGISTRY["volume_x"]["name"] == "Rel. volume" and columns.METRICS["volume_x"]["name"] == "Rel. volume"
    page = columns.board(CAP, bases=BASES, extra=FACTS,
                         config=tb.alone({"metric": "volume_x", "order": "highest", "window": "24h"}))
    assert tb.lists(page)[0][1] == "Rel. volume" in tb.heads(page) and tb.cell(page, "AERO", "m-ex") == ("7.5×", "")


# -- decision 3: Crypto, the initial filter only ---------------------------------------------------------------------

def test_the_initial_filter_is_all_every_market_in_it(tmp_path):
    """Vincent, 2026-11-21, on the validation page: « pas en crypto, il faut que ce soit sur tous les markets […] ici on
    fait une app de trading d'assets digitaux, pas de crypto seulement »: Markets opens on « All »."""
    assert columns.INITIAL_SCOPE["types"] == []
    got = columns.load(tmp_path)
    assert got["scope"]["types"] == [] and "scope_v" not in got
    table = columns.facts(HIP3, BASES, FACTS)
    spec = columns.PROPOSED["movers"][2]
    listed = [c for c, _ in columns.ranked(table, spec, scope=got["scope"])[0]]
    #: STOCKS, INDICES AND CRYPTO, HIP-3 INCLUDED
    assert "xyz:NVDA" in listed and "BTC" in listed and "para:TOTAL2" in listed


def test_categories_unread_the_opening_never_empties_the_board():
    """A capture that failed to read Hyperliquid's categories: « All » keeps every market — the visitor's board has its
    rows, never « Data delayed » (Movers: this capture holds no level facts for Levels, the opening theme)."""
    unread = dict(HIP3, categories={})
    page = columns.board(unread, bases=BASES, extra=FACTS, config=dict(columns.default(), view="movers"))
    head = page.split('<script id="oidata"')[0]
    assert 'data-coin="BTC"' in head and 'data-coin="xyz:NVDA"' in head and "Data delayed" not in head
