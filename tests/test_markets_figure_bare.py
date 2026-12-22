"""A MARKETS CELL SAYS ITS FIGURE ALONE (Vincent, 2026-12-01, on « Spot CVD +3.0% » under the column CVD Spot %:
« pourquoi tu affiche le metric ici ? on le sait puisque c'est le nom de la colonne. On veut juste le chiffre. C'est un
basique de l'ergonomie »): no measure's word in a cell, whatever figure a list ranks by."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.app import columns
from tests import markets_table as tb
from tests.test_markets_themes import BASES, CAP, FACTS


@pytest.mark.parametrize("metric", list(columns.METRICS))
def test_no_cell_carries_its_measure_s_word(metric):
    w = columns.default_window(metric)
    assert columns.figure_text(metric, D("1.5"), w) == columns.value_text(metric, D("1.5"), w)
    page = columns.board(CAP, bases=BASES, extra=FACTS, config=tb.alone({"metric": metric, "order": "highest", "window": w}))
    for coin in tb.coins(page):
        for cls in ("m-ch", "m-ex", "m-vo", "m-oi", "m-oc", "m-fd"):
            if f'class="{cls}' in tb.row(page, coin):
                said = tb.cell(page, coin, cls)[0]
                assert said in ("", "N/A") or not said[0].isalpha(), (metric, cls, said)
