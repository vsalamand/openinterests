"""MARKETS, THE COLUMN OF EVERY MARKET (manual trade process mandate §1.5, §1.7, lot 0): the default reading « All
markets · Open interest » lists every market of the latest capture, by open interest in dollars (the unread last, then
the name), in the existing compact rows; each row says its market's state on its sub-line — nothing, its order on the
book, its position with its number — and, holding a trade, opens that trade's page; no strategy's plan and no Watching
(A4); Search keeps its name field alone."""
from __future__ import annotations

import re
from decimal import Decimal as D

from openinterests.research.momentum_breakout import ui

#: contracts, mark, oracle, funding, 24h volume — open interest in dollars = contracts × mark
CAPTURE = {"t_ms": 1_791_000_000_000, "ctx": {
    "BTC": ["30000", "84000", "84010", "0.0000125", "2000000000"],     # $2.52B
    "ETH": ["600000", "2400", "2401", "0.00001", "900000000"],         # $1.44B
    "ENA": ["90000000", "0.41", "0.41", "-0.00002", "90000000"],       # $36.9M
    "AAVE": ["100000", "182.3", "182.35", "0.000001", "10000000"],     # $18.23M
    "ZRO": ["9115000", "2", "2", "0", "1000000"],                      # $18.23M: the same level as AAVE, after it by name
    "xyz:GOLD": ["1000", "2500", "2500", "0", "500000"],               # $2.5M, a builder's market
}}


def fiche(coin, *, number, short=False, open_=False, partial=False):
    f = {"instrument": coin, "plan_id": f"p-{coin}", "direction": "short" if short else "long",
         "status": "active" if open_ else "closed", "approval": {"intention_id": f"i-{number}", "number": number},
         "execution": {"state": "declared" if open_ else "not entered",
                       "declared": {"entry_price": "3.5", "size": "10", "at": "2026-11-01T10:00:00.000Z"} if open_ else None}}
    return dict(f, partial={"rest": "5"}) if partial else f


def rows(html: str) -> list:
    return re.findall(r'<(?:a|div) class="row"[^>]*data-coin="([^"]+)"', html)


def row_of(html: str, coin: str) -> str:
    return re.search(r'(<(a|div) class="row"[^>]*data-coin="%s".*?</\2>)(?=<(?:a|div) class="row"|<script|$)' % re.escape(coin),
                     html, re.S).group(1)


def state_of(html: str, coin: str) -> str:
    return re.search(r'<div class="sub named"><span class="by">(.*?)</span></div>', row_of(html, coin)).group(1)


def test_the_default_reading_lists_every_market_of_the_capture_by_open_interest():
    body = ui.markets_body([], capture=CAPTURE)
    assert "All markets · Open interest" in body
    assert rows(body) == ["BTC", "ETH", "ENA", "AAVE", "ZRO", "xyz:GOLD"]
    assert 'class="sub oi">OI $2.5B<' in row_of(body, "BTC")


def test_a_market_held_but_not_captured_stays_listed_last_its_figures_unread():
    held = {"SUI": {"size": D("-12")}}
    body = ui.markets_body([], capture=CAPTURE, held=held)
    assert rows(body)[-1] == "SUI"
    sui = row_of(body, "SUI")
    assert "OI —" in sui and 'oi-sk' in sui and "$0" not in sui            # the price waits for its tick, never $0


def test_each_row_says_its_market_s_state():
    position_long, position_short = fiche("BTC", number=3, open_=True), fiche("ETH", number=7, short=True, open_=True)
    partly = fiche("ENA", number=5, open_=True, partial=True)
    resting, sending = fiche("AAVE", number=4), fiche("ZRO", number=6, short=True)
    orders = [{"state": "resting", "px": D("180.5"), "fiche": resting},
              {"state": "sending", "px": D("2.1"), "fiche": sending},
              {"state": "partly", "px": D("0.40"), "fiche": partly}]
    body = ui.markets_body([position_long, position_short, partly], capture=CAPTURE, orders=orders,
                           held={"xyz:GOLD": {"size": D("-1")}, "BTC": {"size": D("2")}})
    assert state_of(body, "BTC") == '<span class="pos">Long</span> · #3'
    assert state_of(body, "ETH") == '<span class="neg">Short</span> · #7'
    assert state_of(body, "ENA") == '<span class="pos">Long</span> · Partly filled · #5'
    assert state_of(body, "AAVE") == '<span class="pos">Long</span> · Limit $180.50 · #4'
    assert state_of(body, "ZRO") == '<span class="neg">Short</span> · Sending · #6'
    #: the account's own position without a trade of ours: its side alone — never an empty, idle row
    assert state_of(body, "xyz:GOLD") == '<span class="neg">Short</span>'
    idle = ui.markets_body([], capture=CAPTURE)
    assert {state_of(idle, c) for c in rows(idle)} == {""}


def test_a_market_holding_a_trade_opens_that_trade_s_page_an_idle_one_opens_nothing():
    resting = fiche("AAVE", number=4)
    body = ui.markets_body([fiche("BTC", number=3, open_=True)], capture=CAPTURE,
                           orders=[{"state": "resting", "px": D("180.5"), "fiche": resting}],
                           held={"xyz:GOLD": {"size": D("1")}})
    assert row_of(body, "BTC").startswith('<a class="row" href="/trade/3"')
    assert row_of(body, "AAVE").startswith('<a class="row" href="/trade/4"')
    for coin in ("ETH", "ENA", "ZRO", "xyz:GOLD"):
        assert row_of(body, coin).startswith('<div class="row"') and "href=" not in row_of(body, coin)


def test_no_strategy_plan_and_no_watching_on_markets():
    """A4: a recommendation to decide lives in Telegram and its page — its market's row is a market's, idle."""
    plan = dict(fiche("ETH", number=9), status="active", target={"price": "2600"}, initial_stop="2300",
                strategy={"name": "Pullback in a trend"}, decision={"choice": "pending"},
                entry_window={"state": "waiting"}, signal_expires_at="2100-01-01T00:00:00.000Z",
                execution={"state": "not entered", "suggested": {"entry_price": "2400"}, "declared": None})
    body = ui.markets_body([plan], capture=CAPTURE)
    assert state_of(body, "ETH") == "" and row_of(body, "ETH").startswith('<div class="row"')
    for word in ("RR", "Pullback in a trend", "Watching", "Target", "Last scan", "Next scan", 'data-kind="plan"'):
        assert word not in body
    assert "watching" not in ui.pages.__code__.co_varnames


def test_search_keeps_its_name_field_and_lists_nothing_before_a_name_is_typed():
    body = ui.search_body([fiche("BTC", number=3, open_=True)], capture=CAPTURE)
    assert 'id="q" type="search"' in body and 'href="index.html">Cancel' in body
    assert rows(body) == ["BTC", "ETH", "ENA", "AAVE", "ZRO", "xyz:GOLD"]           # Markets' rows, in Markets' order
    assert body.count(" hidden>") == 6 and " Vol" not in body
    assert row_of(body, "BTC").startswith('<a class="row" href="/trade/3"')
    assert "r.hidden=!q||" in body
