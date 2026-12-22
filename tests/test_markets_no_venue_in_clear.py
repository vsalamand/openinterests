"""NO SOURCE IN CLEAR IN MARKETS (Vincent, 2026-12-01: « pour les sources, cache les toujours derrière des i, ça ne sert
à rien de les afficher en plein »): no venue in a column's description, its combined rule, its foot, or under a value —
the venues live behind the ⓘ (the metrics' sheets, `metrics.sheet`) and in the asset's Data tab."""
from __future__ import annotations

import re

from openinterests.app import columns, markets_filters
from tests import markets_table as tb
from tests.test_markets_default_view import BASES, CAP, FACTS, NO_FILTER

VENUES = re.compile(r"Binance|Coinbase|Hyperliquid")


def test_no_description_names_a_venue():
    assert [m for m, x in columns.METRICS.items() if VENUES.search(x["desc"])] == []


def test_no_combined_rule_names_a_venue():
    spec = {"metric": "price_change", "window": "24h", "source": "Binance",
            "where": [{"metric": "oi_change", "op": "above", "v": ["0"]}]}
    assert not VENUES.search(columns.rule_text(spec) or "")


def test_the_page_names_no_venue_but_behind_its_i():
    for view in columns.VIEW_IDS:
        page = columns.board(CAP, bases=BASES, extra=FACTS, config=dict(columns.default(), view=view, scope=NO_FILTER))
        assert not VENUES.search(tb.words(tb.drawn(page))), view
    #: THE FLOWS' VENUES BEHIND THEIR ⓘ, one for each of the two figures
    assert set(re.findall(r'data-g="source" data-m="([^"]+)"', tb.drawn(page))) == set(markets_filters.SOURCES)
    assert all(VENUES.search(x[1]) for x in markets_filters.SOURCES.values())
