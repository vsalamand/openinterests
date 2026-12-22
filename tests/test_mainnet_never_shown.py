"""MAINNET IS NEVER SHOWN (Vincent, 2026-11-22, verbatim: « Le champ Mainnet Funding doit s'appeler seulement Funding
aussi sur mainnet. On n'affiche jamais "Mainnet" dans le produit. »). It retires the one exception of 2026-11-14 — on
Testnet, an idea's prices, Mainnet's, named beside the order's (« Market data · Mainnet », « Mainnet funding »,
« Mainnet price », « Trigger · Mainnet », « Mainnet prices ») — and every text that still said the word: the notes of
the plan's page, the risk alerts, the Telegram cards' « · Mainnet », a declared venue, Testnet's refusals.

Rendered here where the two networks differ (`network.two_networks()`, Testnet), the case that named it: no page
fragment, no message carries the word. « Testnet » stays where it is said today. No figure changes: labels only."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.app import asset_page, columns, idea_card, idea_list, pages
from openinterests.execution import network
from openinterests.execution import testnet as tn
from openinterests.notify import momentum_texts as tg
from openinterests.notify import recommendations as rt
from tests import markets_table
from tests.momentum_v3_example import v3_fiche
from tests.test_ideas_use_plan import _idea
from tests.test_momentum_telegram import closed
from tests.test_recommendations_trader import a_rec

F = {"mark": D("10.5"), "volume": D("1000000"), "oi": D("1000000"), "funding": D("0.0001"), "price_change": {}}


@pytest.fixture(autouse=True)
def _two_networks(monkeypatch):
    monkeypatch.setenv("OI_NETWORK", "testnet")
    assert network.two_networks()


def test_the_asset_s_header_and_ticket_never_show_mainnet():
    head = asset_page.head("SOL", F, live_mark=True)
    ticket = asset_page.prepare_panel({"coin": "SOL", "draft": {"direction": "long", "kind": "limit"}})
    funding = asset_page.funding_row("0.000683", {"qty": "84.6", "value": "$307"}, "long")
    assert "<em>Testnet mark</em>" in head and "<span>Testnet price</span>" in ticket       # Testnet, said as today
    assert "<span>Funding</span>" in funding
    for html in (head, ticket, funding):
        assert "Mainnet" not in html, html


def test_an_idea_s_card_and_the_lists_of_ideas_never_show_mainnet():
    idea = _idea()
    card = idea_card.block(idea["coin"], [idea], {"funding": "-0.01"}, mark="3955", price="3955", chosen=None, use=True)
    assert "<span>Price</span>" in card and '<div class="ig">Trigger</div>' in card and "<span>Funding</span>" in card
    listed = idea_list.section([dict(idea, coin="SOL")], {}, strategies=[], states={}, now_ms=0)
    spec = {"metric": "price_change", "window": "24h", "order": "highest"}
    from tests.test_markets_views import BASES, CAP, FACTS
    column = columns.board(CAP, bases=BASES, extra=FACTS, config=markets_table.alone(spec)).split('<script id="oidata"')[0]
    for html in (card, listed, column):
        assert "Mainnet" not in html, html


def test_the_plan_s_rules_and_its_testnet_trade_never_show_mainnet():
    f = dict(v3_fiche(), testnet_trade={"no_trade": None, "sent_ms": None, "closed": None, "deliveries": {}})
    assert "Testnet trade" in "".join(pages._testnet_rows(f))
    assert "Mainnet" not in "".join(pages._testnet_rows(f))
    assert "Mainnet" not in pages.journal_row(closed())


def test_the_telegram_texts_never_show_mainnet():
    over = {"exposure_at_press": {"over": ["COINA 2.25 % over the 1.5 % per-instrument benchmark"]}}
    texts = {
        #: a recommendation's card, its price Mainnet's: « Price … · 02:00 », and its alert « Risk alert »
        "plan_card": tg.plan_card(v3_fiche() | over, 1, price=(D("3.45"), 0), testnet=None),
        #: Testnet's own refusal at a price past the plan's stop
        "refusal": tg.approval_refusal(v3_fiche(), (D("3.10"), 0), testnet=True),
        #: a position declared on Mainnet: « Hyperliquid »
        "position": tg.position_view(closed(), 21),
        #: a recommendation of either direction, with its price
        "long": rt.card(a_rec(0), 1, price=(D("2"), 0), off=None),
        "short": rt.card(a_rec(0, direction="short"), 1, price=(D("2"), 0), off=None),
        "lines": "\n".join(rt.trade_lines(a_rec(0), (D("2"), 0))),
        #: Testnet's refusals for the networks' prices apart, or the plan's unread
        "unread": tn.why_no_trade(plan=v3_fiche(), mark="3.45", positions=[], open_orders=[], undetermined=False,
                                  in_flight=[], mainnet=None, divergence=D("0.01")),
        "apart": tn.why_no_trade(plan=v3_fiche(), mark="3.45", positions=[], open_orders=[], undetermined=False,
                                 in_flight=[], mainnet="3.30", divergence=D("0.01")),
    }
    assert "⚠️ Risk alert: COINA" in texts["plan_card"] and "· Hyperliquid\n" in texts["position"]
    assert texts["unread"] and texts["apart"] and texts["refusal"]
    for name, text in texts.items():
        assert "Mainnet" not in text, (name, text)
