"""A MARKETS CELL SAYS ITS FIGURE ALONE (Vincent, 2026-12-01, on « Spot CVD +3.0% » under the column CVD Spot %:
« pourquoi tu affiche le metric ici ? on le sait puisque c'est le nom de la colonne. On veut juste le chiffre. C'est un
basique de l'ergonomie »): no measure's word before the big figure, in any column — the server's row and the page's
script alike; Funding's unit too, its column's header saying it (« %/yr »)."""
from __future__ import annotations

import re
from decimal import Decimal as D

from openinterests.app import columns


def test_no_column_s_big_figure_carries_its_measure_s_word():
    for m, x in columns.METRICS.items():
        w = columns.default_window(m)
        got = columns.figure_text(m, D("1.5"), w)
        said = columns.value_text(m, D("1.5"), w)
        assert got == said, (m, got)
        row = columns.row("BTC", {"mark": D(1), m: {w: D("1.5")}, "oi": D(1), "volume": D(1), "funding": D("0.0001")},
                          spec={"metric": m, "window": w})
        assert not re.search(r'class="px cv[^"]*">[A-Za-z]', row), (m, row)


def test_the_page_s_script_has_no_word_to_put_before_a_figure():
    assert columns.FIGURE_WORD == {}
    assert "function fig(s,t){return t;}" in columns.SCRIPT
