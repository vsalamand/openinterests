"""ONE ADDRESS PER OBJECT, AND THE POSITION FIRST (Vincent, 2026-10-06, SUI #17).

« Il faut revoir les URL et les slugs » — a market, a trade (the same address
from the plan to decide to the trade closed) and each order (the same address
open or filled); every former address leads to the new one, Telegram's older
links included. A trade running shows the position first, as Hyperliquid states
it — its leverage as set there, never the exposure on the account —, its
entry, stop and Target drawn and named on the chart, and the market's figures
one at a time.
"""
from __future__ import annotations

import json
from decimal import Decimal as D
from pathlib import Path

from openinterests.research.machine.l4 import registry
from openinterests.research.momentum_breakout import market, pages, ui

DATA = Path(__file__).parent / "fixtures" / "momentum" / "web" / "data"
SUI = json.loads((DATA / "mbs-SUI-2026100508-2026100516.json").read_text())
HL = market.parse_account(json.loads((DATA / "clearinghouse-SUI.json").read_text()))
JOURNAL = json.loads((DATA / "journal-SUI.json").read_text())


def test_each_object_has_its_readable_address():
    assert ui.market_href("SUI") == "/momentum-breakout/sui"
    assert ui.trade_href("SUI", 17) == "/momentum-breakout/sui/trade/17"
    assert ui.order_href("SUI", 17, 61800000001) == "/momentum-breakout/sui/trade/17/orders/61800000001"
    assert ui.market_href("xyz:BRENTOIL") == "/momentum-breakout/xyz-brentoil"
    assert ui.file_of(ui.trade_href("SUI", 17)) == "momentum-breakout/sui/trade/17/index.html"
    assert ui.page_href(SUI) == "/momentum-breakout/sui/trade/17"


def test_every_page_resolves_its_links_from_the_root():
    page = ui.shell("x", "Screener", "<p>x</p>")
    assert '<base href="/">' in page and page.index("<base") < page.index("oi.css")


def test_a_former_address_leads_to_the_new_one():
    page = ui.redirect("/momentum-breakout/sui/trade/17")
    assert 'http-equiv="refresh" content="0; url=/momentum-breakout/sui/trade/17"' in page
    assert 'location.replace("/momentum-breakout/sui/trade/17")' in page


def test_a_number_proposed_again_leads_to_its_plan_s_trade_now(tmp_path):
    """Card #5 rejected, its plan proposed again as #9: /trade/5 leads to /trade/9."""
    w = registry.Writer(tmp_path / "intentions.jsonl")
    for n in (5, 9):
        w.append({"event": "proposée", "strategy_id": "paper:momentum-breakout-swing",
                  "intention_id": f"paper-momentum-breakout-swing-{n}-20261006T0719Z",
                  "objective": f"x · plan {SUI['plan_id']}", "coin": "SUI"})
    w.close()
    numbers = pages.card_numbers(tmp_path)
    assert numbers == {5: SUI["plan_id"], 9: SUI["plan_id"]}
    f = dict(SUI, approval=dict(SUI["approval"], number=9))
    files = market.pages([f], root=None, capture=None, marks={}, scan=None, now_ms=1791277025012,
                         numbers=numbers)
    assert 'url=/momentum-breakout/sui/trade/9"' in files["momentum-breakout/sui/trade/5/index.html"]


def test_the_position_is_first_as_hyperliquid_states_it():
    orders = market.orders_of(JOURNAL, SUI, entry_avg="1.1987")
    page = market.running_view(SUI, candles=[], capture=None, marks={"SUI": D("1.2065")}, account=D("99.07"),
                               now_ms=1791277025012, orders=orders, history=[], hl=HL["positions"]["SUI"])
    #: THE CHART FIRST, then the strategy, the position in five lines, the orders' link
    #: (Vincent, 2026-10-06: « il faut voir le chart dès qu'on ouvre la page »)
    assert page.index('class="tchart"') < page.index('class="fchip ro"') < page.index('class="held')
    block = page[page.index('class="held'):page.index('class="olink')]
    top = block[:block.index('class="hrs"')]
    assert "Long · 10× cross" in top and "+$1.28" in top and "+0.3R" in top
    shown = block[:block.index('class="more"')]
    labels = ["Size", "Entry → Mark", "Stop", "Target", "Liq. · Margin"]
    assert [shown.index(f"<span>{k}</span>") for k in labels] == sorted(shown.index(f"<span>{k}</span>")
                                                                        for k in labels)
    assert shown.count('class="hr"') == 5
    for value in ("164.2 SUI · $198", "$1.1987 → <span data-px>$1.2065</span>", "$1.1763 · −$3.68",
                  "$1.2923 · +$15.37 · RR 4.2", "$0.70411 · $19.81 cross"):
        assert f">{value}</b>" in shown, value
    more = block[block.index('class="more"'):]
    assert "+6.5 %" in more and "0.7 % of $500" in more                     # folded, never lost
    assert "since" not in block and "Take profit" not in block and "Stop loss" not in block
    assert "2.0×" not in page and "leverage on the Testnet account" not in page
    assert "Sells the whole position" not in page                          # said at Confirm close only


def test_the_chart_draws_the_position_from_what_rests_on_testnet():
    orders = market.orders_of(JOURNAL, SUI, entry_avg="1.1987")
    from openinterests.research.momentum_breakout import web
    lines = market.held_lines(web.position(SUI, D("1.2065")), orders, SUI)
    assert [(l["title"], l["price"]) for l in lines] == [("Entry", 1.1987), ("Stop", 1.1763),
                                                          ("Target", 1.2923)]


def test_the_market_is_one_strip_under_its_name_and_the_orders_one_link():
    """« Le bloc Orders n'apporte rien » — and the market's figures, « pas au niveau ou mal
    placé » in a block, are one strip under the market's name (2026-10-06)."""
    capture = json.loads((DATA / "capture-SUI.json").read_text())
    orders = market.orders_of(JOURNAL, SUI, entry_avg="1.1987")
    page = market.running_view(SUI, candles=[{"t": 1791264000000, "o": "1.19", "h": "1.21", "l": "1.18",
                                              "c": "1.2"}], capture=capture, marks={"SUI": D("1.2065")},
                               account=None, now_ms=1791277025012, orders=orders, history=[],
                               hl=HL["positions"]["SUI"])
    assert page.index('class="hrow"') < page.index('class="mstrip"') < page.index('id="oichart"')
    assert 'class="mkt"' not in page and "data-funding" in page
    link = page[page.index('class="olink"'):]
    assert link.startswith('class="olink" href="/momentum-breakout/sui/trade/17/orders"')
    assert "2 open · 3 in all" in link[:300] and 'class="ord"' not in page
    #: A TESTNET TRADE'S CHART reads Testnet's candles, as its price and position
    assert '"net":"test"' in page
