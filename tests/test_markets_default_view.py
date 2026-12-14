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
import re
from decimal import Decimal as D

from openinterests.app import columns
from openinterests.market import metrics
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
    titles = re.findall(r'<span class="ctn">([^<]*)</span>', page.split('<script id="oidata"')[0])
    assert titles == ["Previous day", "Previous week", "Previous month", "Quarter · Year"]
    page = columns.board(CAP, bases=BASES, extra=FACTS, config=dict(columns.default(), view="movers", scope=NO_FILTER))
    titles = re.findall(r'<span class="ctn">([^<]*)</span>', page.split('<script id="oidata"')[0])
    assert titles == ["Gainers", "Losers", "Most traded", "Heavy volume"]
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

def test_each_big_figure_is_the_figure_alone_its_title_says_what_it_measures():
    page = columns.board(CAP, bases=BASES, extra=FACTS, config=dict(columns.default(), view="movers", scope=NO_FILTER))
    #: PRICE % THE ONE BARE %, the price's
    assert figure(page, 0, "AERO") == "+5.0%"
    #: OPEN INTEREST %, FUNDING: the figure alone (Vincent, 2026-12-01: « On veut juste le chiffre »), the unit in the header
    page = columns.board(CAP, bases=BASES, extra=FACTS, config=dict(columns.default(), view="positioning", scope=NO_FILTER))
    assert figure(page, 0, "SOL") == "+12.5%"
    assert columns.figure_text("funding", D("8.76"), "%/yr") == "8.8%"
    page = columns.board(CAP, bases=BASES, extra=FACTS, config=dict(columns.default(), view="flows", scope=NO_FILTER))
    #: CVD SPOT %, the figure alone under its title
    assert figure(page, 0, "AERO") == "+25.5%"
    for m, x, w, said in (("volume_change", D("40"), "24h", "+40.0%"), ("cvd_perps_pct", D("-9.5"), "24h", "−9.5%"),
                          ("spot_volume_change", D("3"), "24h", "+3.0%"), ("funding", D("0.0012"), "%/h", "0.0012%"),
                          ("funding", D("0.01"), "%/8h", "0.0100%"), ("volume_x", D("258.2"), "24h", "258×"),
                          ("price_change", D("-3.2"), "24h", "−3.2%"), ("volume_usd", D("40000000"), "24h", "$40.0M")):
        assert columns.figure_text(m, x, w) == said, m
    #: THE SAME IN THE PAGE'S SCRIPT, which redraws the rows: the figure alone
    assert "function fig(s,t){return t;}" in columns.SCRIPT and json.loads(
        page.split('<script id="oidata" type="application/json">')[1].split("</script>")[0])["fw"] == columns.FIGURE_WORD


def test_volume_x_is_named_rel_volume_its_figure_a_multiple():
    assert metrics.REGISTRY["volume_x"]["name"] == "Rel. volume" and columns.METRICS["volume_x"]["name"] == "Rel. volume"
    cfg = {"view": "movers", "custom": {"movers": {"columns": [{"metric": "volume_x", "order": "highest", "window": "24h"}]}},
           "scope": NO_FILTER}
    page = columns.board(CAP, bases=BASES, extra=FACTS, config=cfg)
    assert '<span class="ctn">Rel. volume</span>' in page and figure(page, 0, "AERO") == "7.5×"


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


