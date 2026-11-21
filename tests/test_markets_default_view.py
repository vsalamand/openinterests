"""MARKETS OPENS ON A REFERENCE VIEW, PREFERENCES KEPT (Vincent, 2026-11-21, overall review point 2: « Oui, Explore à un
geste et préférences conservées. »; point 3: « Crypto comme filtre initial uniquement ; HIP-3 reste inclus. »).

A profile that kept nothing — a visitor included — opens on Overview: Price %, Volume Perps $, Open interest %, Funding,
as Hyperliquid, Coinglass and CoinGecko list markets; Explore stays in the views' menu. A profile that kept columns, a
view or a proposed view changed opens on what it kept, never moved. Each column's big figure says what it measures where
a % could be read as the price; « Volume × » is « Rel. volume ». The initial filter's type is Crypto — HIP-3 markets of
that type in it, every market in « All »."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D

from openinterests.research.momentum_breakout import columns, metrics
from tests import account_scene
from tests.test_markets_views import BASES, CAP, FACTS, NO_FILTER, VINCENT

#: A HIP-3 MARKET OF THE CRYPTO TYPE (Hyperliquid's own `perpCategories`): in « Crypto », as any crypto
HIP3 = dict(CAP, ctx=dict(CAP["ctx"], **{"para:TOTAL2": ["400000", "2", "2", "0.00001", "5000000"]}),
            categories=dict(CAP["categories"], **{"para:TOTAL2": "crypto"}))


def write(tmp, markets):
    (account_scene.mine(tmp) / "profile.json").write_text(json.dumps({"risk": {"x": 1}, "markets": markets}))


def shape(cols):
    return [(c["metric"], c["order"], c.get("window")) for c in cols]


def section(page, i):
    return page.split(f'data-col="{i}"')[1].split("</section>")[0]


def figure(page, i, coin):
    return re.search(r'class="px cv[^"]*">([^<]*)</div>', section(page, i).split(f'data-coin="{coin}"')[1]).group(1)


# -- decision 2: the view that opens ---------------------------------------------------------------------------------

REFERENCE = [("price_change", "highest", "24h"), ("volume_usd", "highest", "24h"), ("oi_change", "highest", "24h"),
             ("funding", "lowest", "%/yr")]


def test_a_profile_that_kept_nothing_opens_on_overview_the_reference_columns(tmp_path):
    for got in (columns.default(), columns.load(tmp_path)):
        assert got["view"] == "overview" and got["mine"] is False
        assert shape(columns.view_columns(got)) == REFERENCE
    page = columns.board(CAP, bases=BASES, extra=FACTS, config=dict(columns.default(), scope=NO_FILTER))
    assert ">Overview<svg" in page
    titles = re.findall(r'<span class="ctn">([^<]*)</span>', page.split('<script id="oidata"')[0])
    assert titles == ["Price %", "Volume Perps $", "Open interest %", "Funding rate %"]
    #: EACH RANKED AS THE REFERENCE LISTS: the biggest move, the biggest volume, the biggest OI change first
    assert [c for c, _ in columns.ranked(columns.facts(CAP, BASES, FACTS), columns.PROPOSED["overview"][1],
                                         scope=NO_FILTER)[0]][:2] == ["BTC", "SOL"]


def test_explore_stays_one_gesture_away_in_the_views_menu():
    ids = [v for v, _ in columns.VIEWS]
    assert ids[:2] == ["overview", "explore"] and "explore" in columns.PROPOSED
    page = columns.board(CAP, bases=BASES, extra=FACTS, config=columns.default())
    doc = json.loads(page.split('<script id="oidata" type="application/json">')[1].split("</script>")[0])
    assert ["explore", "Explore"] in doc["views"] and doc["config"]["view"] == "overview"


def test_a_profile_that_kept_its_preferences_opens_on_them_never_moved(tmp_path):
    #: « MY COLUMNS » KEPT: they open, byte for byte
    write(tmp_path, VINCENT)
    got = columns.load(tmp_path)
    assert got["view"] == "mine" and columns.view_columns(got) == VINCENT["columns"]
    #: EXPLORE CHOSEN AND KEPT: Explore opens
    columns.save_view(tmp_path, "explore")
    assert columns.load(tmp_path)["view"] == "explore"
    #: A VIEW CHOSEN WITHOUT ANY COLUMN KEPT (a visitor's former opening, Explore, kept by a choice): that view
    p2 = tmp_path / "p2"
    p2.mkdir()
    write(p2, {"views": {"view": "explore", "custom": {}}, "views_set_at_ms": 3})
    assert columns.load(p2)["view"] == "explore"
    write(p2, {"views": {"view": "pxoi", "custom": {}}, "views_set_at_ms": 4})
    assert columns.load(p2)["view"] == "pxoi"
    #: A PROPOSED VIEW CHANGED: its columns as changed, never the product's
    mine = [{"metric": "volume_x", "order": "highest", "window": "24h"}, {"metric": "rsi", "order": "lowest", "window": "1D"}]
    write(p2, {"views": {"view": "overview", "custom": {"overview": {"columns": mine}}}, "views_set_at_ms": 5})
    got = columns.load(p2)
    assert got["view"] == "overview" and columns.view_columns(got) == mine
    #: A FILTER KEPT, NO VIEW: the filter untouched, the new opening view
    write(p2, {"scope": NO_FILTER, "scope_set_at_ms": 6})
    got = columns.load(p2)
    assert got["scope"] == NO_FILTER and got["view"] == "overview"


# -- decision 2: the big figure says what it is ----------------------------------------------------------------------

def test_each_big_figure_says_what_it_measures_where_a_percent_could_be_read_as_the_price():
    page = columns.board(CAP, bases=BASES, extra=FACTS, config=dict(columns.default(), scope=NO_FILTER))
    #: PRICE % THE ONE BARE %, the price's
    assert figure(page, 0, "AERO") == "+5.0%"
    #: OPEN INTEREST %: « OI »; FUNDING: its unit
    assert figure(page, 2, "SOL") == "OI +12.5%"
    assert figure(page, 3, "SOL") == "8.8%/yr"
    page = columns.board(CAP, bases=BASES, extra=FACTS, config=dict(columns.default(), view="flows", scope=NO_FILTER))
    #: CVD SPOT %, the spot buyers' share — never a green % read as the price (the review: « 258× », « +25.5% »)
    assert figure(page, 0, "AERO") == "Spot CVD +25.5%"
    assert figure(page, 2, "AERO") == "Spot CVD +25.5%"
    for m, x, w, said in (("volume_change", D("40"), "24h", "Vol +40.0%"), ("cvd_perps_pct", D("-9.5"), "24h", "Perps CVD −9.5%"),
                          ("spot_volume_change", D("3"), "24h", "Spot vol +3.0%"), ("funding", D("0.0012"), "%/h", "0.0012%/h"),
                          ("funding", D("0.01"), "%/8h", "0.0100%/8h"), ("volume_x", D("258.2"), "24h", "258×"),
                          ("price_change", D("-3.2"), "24h", "−3.2%"), ("volume_usd", D("40000000"), "24h", "$40.0M")):
        assert columns.figure_text(m, x, w) == said, m
    #: THE SAME IN THE PAGE'S SCRIPT, which redraws the rows
    assert "D.fw" in columns.SCRIPT and json.loads(
        page.split('<script id="oidata" type="application/json">')[1].split("</script>")[0])["fw"] == columns.FIGURE_WORD


def test_volume_x_is_named_rel_volume_its_figure_a_multiple():
    assert metrics.REGISTRY["volume_x"]["name"] == "Rel. volume" and columns.METRICS["volume_x"]["name"] == "Rel. volume"
    cfg = {"columns": [{"metric": "volume_x", "order": "highest", "window": "24h"}], "phone": 0, "scope": NO_FILTER}
    page = columns.board(CAP, bases=BASES, extra=FACTS, config=cfg)
    assert '<span class="ctn">Rel. volume</span>' in page and figure(page, 0, "AERO") == "7.5×"


# -- decision 3: Crypto, the initial filter only ---------------------------------------------------------------------

def test_the_initial_filter_is_crypto_hip3_crypto_in_it_all_still_offered(tmp_path):
    assert columns.INITIAL_SCOPE["types"] == ["Crypto"]
    got = columns.load(tmp_path)
    assert got["scope"]["types"] == ["Crypto"] and "scope_v" not in got
    table = columns.facts(HIP3, BASES, FACTS)
    spec = columns.PROPOSED["overview"][1]
    listed = [c for c, _ in columns.ranked(table, spec, scope=got["scope"])[0]]
    #: STOCKS OUT OF THE OPENING; A HIP-3 MARKET OF THE CRYPTO TYPE IN IT
    assert "xyz:NVDA" not in listed and "BTC" in listed and "para:TOTAL2" in listed
    #: ALL CHOSEN, KEPT: every market, HIP-3 stocks included — never put back to Crypto
    columns.save_scope(tmp_path, {"tf": "24h", "types": [], "where": got["scope"]["where"]}, at_ms=30)
    got = columns.load(tmp_path)
    assert got["scope"]["types"] == []
    listed = [c for c, _ in columns.ranked(table, spec, scope=got["scope"])[0]]
    assert "xyz:NVDA" in listed and "para:TOTAL2" in listed
    #: A FILTER KEPT BEFORE, ALL, IS NEVER TURNED INTO CRYPTO
    write(tmp_path, VINCENT)
    assert columns.load(tmp_path)["scope"]["types"] == []


def test_categories_unread_the_initial_crypto_never_empties_the_board():
    """A capture that failed to read Hyperliquid's categories: the first DEX's markets are Crypto, as when the categories
    do not list them — the visitor's opening has its rows, never « Data delayed »; a builder DEX's market undetermined."""
    unread = dict(HIP3, categories={})
    page = columns.board(unread, bases=BASES, extra=FACTS, config=columns.default())
    head = page.split('<script id="oidata"')[0]
    assert 'data-coin="BTC"' in head and 'data-coin="SOL"' in head and "Data delayed" not in head
    assert 'data-coin="xyz:NVDA"' not in head and 'data-coin="para:TOTAL2"' not in head
    #: « ALL »: every market, the builder DEX's included
    page = columns.board(unread, bases=BASES, extra=FACTS, config=dict(columns.default(), scope=NO_FILTER))
    assert 'data-coin="xyz:NVDA"' in page.split('<script id="oidata"')[0]
