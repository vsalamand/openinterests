"""THE JOURNAL AND PERFORMANCE SHOW EVERY CLOSED TRADE (Vincent, 2026-10-13).

The Journal was built from the Momentum plans alone: every trade since 2026-10-10 is a recommendation's (WLD #56,
TIA #70, ALGO #60, PYTH #76…) and none showed — the same family as Positions (#899). A recommendation's trade is a
row like a Momentum plan's, one source; a short's close is said « Close short », its P&L and R as the trader
measured them. Performance is rebuilt in the current design (`ui.shell`, the same tabs): open and closed counts,
the realized P&L in dollars and R and the win rate, from the very trades the Journal lists, split by strategy.
"""
from __future__ import annotations

import re
from decimal import Decimal as D

from openinterests.research.momentum_breakout import market, pages as mpages, trades, ui
from tests.test_momentum_trades import AAVE
from tests.test_recommendations_trader import ShortTN
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def short_closed_at_target(tmp_path):
    s = ShortTN(tmp_path)
    s.confirm()
    s.tn.cycle(dt=2)
    s.tn.cycle(dt=11)
    s.tn.tick("3.09")
    for _ in range(3):
        s.tn.cycle(dt=11)
    assert s.tn.held() == 0
    return s


def site(s, marks=None):
    """The live render, Testnet's fills and funding read from the double (lot 4: the Journal is net, from the
    fills and the funding really paid — the double pays none)."""
    sc = s.tn.sc
    kept = trades._read_fills, trades._read_funding
    trades._read_fills = lambda address, **k: s.tn.book.http({"type": "userFills", "user": address})
    trades._read_funding = lambda address, start, **k: []
    try:
        return mpages.render_live(sc.root, mpages.load_fiches(sc.root), rendered_ms=sc.t * 1000,
                                  marks=marks or {"COINA": D("3.09")}, approval_dir=sc.approval)
    finally:
        trades._read_fills, trades._read_funding = kept


def journal_rows(html):
    return re.findall(r'<a class="row ledger" href="([^"]+)"[^>]*>.*?<div class="name">.*?</div><div class="sub">([^<]+)</div>'
                      r'.*?<div class="px (pos|neg)">([^<]+)</div><div class="fig sec">([^<]*)</div>', html)


def test_a_recommendation_s_closed_short_keeps_its_page_its_order_addresses_lead_to_it(tmp_path, sdk_types):
    """THE TRADE JOURNAL IS THE ACCOUNT'S (Portfolio mandate rev. 3 §1.4): its lines are Hyperliquid's fills grouped in
    trades (`tests/test_trade_journal_round_trips.py`, `tests/test_portfolio_stats_journal.py`); the app's closed trade
    keeps its page — which the journal's line opens on the asset's page (`?trade=N`) — and its orders' addresses lead
    to it."""
    s = short_closed_at_target(tmp_path)
    [closed] = s.tn.log("closed")
    assert D(closed["pnl_usd"]) > 0
    files = site(s)
    orders = [k for k in files if k.startswith("order-")]
    targets = {re.search(r'url=([^"]+)"', files[k]).group(1) for k in orders}
    [href] = targets
    assert orders and ui.file_of(href) in files                                  # the closed trade's page
    #: the account's fills not read in the scene: the journal loads, never « No trade closed »
    page = files["portfolio/journal/index.html"]
    assert "oi-sk" in page and "No trade closed" not in page and 'data-view="taken"' not in page


def test_a_short_s_close_is_said_close_short_and_a_long_s_close_long():
    short = dict(AAVE, direction="short")
    ident = AAVE["approval"]["intention_id"]
    summary = {ident: {"closed": {"pnl_usd": "-12.40", "r": "-1.0", "outcome": "stop"}}}
    body = trades.journal_body([short], summary=summary, closes={ident: 1791148828004})
    assert "Close short · " in body and "Close long" not in body
    assert '<div class="px neg">−$12.40</div>' in body and "−1.0R" in body
    body = trades.journal_body([AAVE], summary=summary, closes={ident: 1791148828004})
    assert "Close long · " in body


def test_the_market_history_says_close_short_too():
    short = dict(AAVE, direction="short")
    ident = AAVE["approval"]["intention_id"]
    summary = {ident: {"closed": {"pnl_usd": "5", "r": "0.5", "outcome": "target"}}}
    [row] = market.history_rows([short], "AAVE", summary=summary, closes={ident: 1791148828004}, now_ms=0)
    assert row["title"].endswith("· Close short")


def test_a_trade_page_given_its_own_address_keeps_it():
    """A recommendation numbered as an earlier Momentum card is at `/trade/<n>-<market>` (`pages.rec_href`):
    its Journal row and its page use that address."""
    f = dict(AAVE, href="/trade/35-aave")
    assert ui.page_href(f) == "/trade/35-aave"
    assert [v["href"] for v in market.trade_views(f)] == ["/trade/35-aave"]


# -- Performance, removed ------------------------------------------------------------------------------------------

def test_the_former_performance_address_is_sent_on_to_the_journal(tmp_path, sdk_types):
    """PERFORMANCE REMOVED (manual trade process mandate, revision 6, §0quinquies.6): no page of its own any more; a
    bookmark or an old link lands on the Journal, which carries the net per strategy (its chips, Taken · Not taken)."""
    s = short_closed_at_target(tmp_path)
    files = site(s)
    page = files["performance.html"]
    assert 'url=/portfolio/journal/' in page and "<title>" not in page and 'class="tabs"' not in page
    assert "performance.html" not in files["portfolio/journal/index.html"]


def test_the_journal_rows_keep_their_line_and_p_and_l_on_the_desktop():
    """The desktop hides a row's line and its end where Markets has its columns: the Journal's rows have none —
    they showed the asset's name alone at 1280 px."""
    desk = ui.CSS.split("@media(min-width:900px)")[1:]
    assert any(".row.ledger .sub,.row.ledger .end{display:block}" in d for d in desk)
    body = trades.journal_body([AAVE], summary={AAVE["approval"]["intention_id"]: {
        "closed": {"pnl_usd": "1", "r": "0.1", "outcome": "target"}}}, closes={})
    assert '<a class="row ledger" href=' in body


def test_a_short_plan_not_taken_gains_as_the_price_falls():
    """The reference outcome of a plan not taken: a short's P&L and R with a short's sign."""
    f = dict(AAVE, direction="short", initial_stop="105", size_ref="2",
             entry_window={"triggered_price": "100"}, result={"exit": {"price": "90"}, "state": "closed"})
    assert market.reference_outcome(f) == (D("20"), D("2.0"), False)
    f = dict(f, result={"exit": {"price": "105"}, "state": "closed"})
    assert market.reference_outcome(f) == (D("-10"), D("-1.0"), False)
