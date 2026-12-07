"""THE INTERFACE CORRECTIONS QUEUED ON 2026-11-14/15 (Vincent: « une seule mention discrète « Market data · Mainnet »
regroupant volume, open interest et Funding, distincte de « Testnet mark » […] sans nouvelle refonte »; « go pour les
correctifs », 2026-11-15):
- the asset's header and the idea card's funding name no network (Vincent, 2026-11-22: « On n'affiche jamais "Mainnet"
  dans le produit », which retires « Market data · Mainnet » and « Mainnet funding »);
- the position's table at 1 280 px breaks each figure where it reads (entry, then « → mark »; P&L, then its R and ROE;
  stop, then Target), never in the middle of one; wide, one line;
- the chart's legend on a phone keeps the close and its change, never three lines over the price lines;
- no price line runs through the legend (Vincent, 2026-11-15: « la capture après montre encore Target traverser son
  texte »): the frame starts under it, at every width.

Each runs in the CI's journeys lane (Vincent, 2026-11-15: « Intègre aussi les nouveaux tests de navigateur à la voie
CI des parcours »)."""
from __future__ import annotations


import pytest

from openinterests.app import asset_page
from openinterests.app import idea_card
from tests.test_ideas_asset import ROW, _idea
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam
from tests.test_asset_page import browser  # noqa: F401 — the fixture

from decimal import Decimal as D

F = {"mark": D("10.5"), "volume": D("1000000"), "oi": D("1000000"), "funding": D("0.0001"), "price_change": {}}


@pytest.mark.parametrize("net", ["testnet", "mainnet"])
def test_the_header_never_names_mainnet(monkeypatch, net):
    monkeypatch.setenv("OI_NETWORK", net)
    for live in (True, False):
        head = asset_page.head("SOL", F, live_mark=live)
        assert "Mainnet" not in head and "Market data" not in head


@pytest.mark.parametrize("net", ["testnet", "mainnet"])
def test_the_card_s_funding_is_said_funding_on_both_networks(monkeypatch, net):
    long = _idea(direction="long")
    rate = "0.01"                                                                 # a long pays: shown
    monkeypatch.setenv("OI_NETWORK", net)
    row = idea_card._funding(long, rate)
    assert "<span>Funding</span>" in row and "Mainnet" not in row
