"""NO SOURCE IN CLEAR IN MARKETS (Vincent, 2026-12-01: « pour les sources, cache les toujours derrière des i, ça ne sert
à rien de les afficher en plein »): no venue in a column's description, its combined rule, its foot, or under a value —
the venues live behind the ⓘ (the metrics' sheets, `metrics.sheet`) and in the asset's Data tab."""
from __future__ import annotations

import re

from openinterests.app import columns
from tests.test_markets_default_view import BASES, CAP, FACTS, NO_FILTER

VENUES = re.compile(r"Binance|Coinbase|Hyperliquid")


def test_no_description_names_a_venue():
    assert [m for m, x in columns.METRICS.items() if VENUES.search(x["desc"])] == []


def test_no_combined_rule_names_a_venue():
    spec = {"metric": "price_change", "window": "24h", "source": "Binance",
            "where": [{"metric": "oi_change", "op": "above", "v": ["0"]}]}
    assert not VENUES.search(columns.rule_text(spec) or "")


def test_no_column_s_foot_names_a_venue_server_and_script():
    for view in ("overview", "flows"):
        page = columns.board(CAP, bases=BASES, extra=FACTS, config=dict(columns.default(), view=view, scope=NO_FILTER))
        feet = [re.sub(r"<[^>]+>", " ", f) for f in re.findall(r'<div class="rfoot">(.*?)</div>', page)]
        assert feet and not [f for f in feet if VENUES.search(f)], feet
    assert "M[s.metric].source));" not in columns.SCRIPT and '+" · "+(s.source' not in columns.SCRIPT


def test_the_column_editor_offers_a_source_only_where_it_is_a_choice():
    """Ergonomics review of 2026-12-01: a Source row only for a metric of two venues or more, never for a CVD Spot (it
    sums its venues), never a disabled venue."""
    js = columns.SCRIPT
    assert "M[s.metric].sources.length>1&&!SPOT2[s.metric]?'<div class=\"pl\">Source</div>" in js
    pseg = js.split('<div class="pl">Source</div>')[1].split("p.querySelector")[0]
    assert "disabled" not in pseg and "Hyperliquid" not in pseg
