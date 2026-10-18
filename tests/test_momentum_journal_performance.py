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


def test_the_journal_lists_a_recommendation_s_closed_short(tmp_path, sdk_types):
    s = short_closed_at_target(tmp_path)
    [closed] = s.tn.log("closed")
    files = site(s)
    rows = journal_rows(files["journal.html"])
    assert len(rows) == 1
    href, sub, cls, pnl, r = rows[0]
    assert sub.startswith("Close short · ") and cls == "pos" and D(closed["pnl_usd"]) > 0
    assert pnl == market.money(D(closed["pnl_usd"])) and r == market.r_text(D(closed["r"]))
    #: its row opens the closed trade's page, which exists
    assert ui.file_of(href) in files
    #: the summary counts it
    assert "1 trade · " in files["journal.html"] and "No trade closed yet." not in files["journal.html"]


def test_a_recommendation_s_order_addresses_lead_to_its_closed_trade(tmp_path, sdk_types):
    s = short_closed_at_target(tmp_path)
    files = site(s)
    href = journal_rows(files["journal.html"])[0][0]
    orders = [k for k in files if k.startswith("order-")]
    assert orders and all(f'url={href}"' in files[k] for k in orders)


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


# -- Performance ---------------------------------------------------------------------------------------------------

def test_performance_is_rendered_in_the_current_design_from_the_journal_s_trades(tmp_path, sdk_types):
    s = short_closed_at_target(tmp_path)
    [closed] = s.tn.log("closed")
    files = site(s)
    page = files["performance.html"]
    #: the current shell: its tabs, Performance active; nothing of the former dashboard
    assert '<a class="on" href="performance.html">' in page and 'href="strategies/"' in page
    for gone in ("Screener", "Plans' reference", "Plans&#x27; reference", "Retired paper pilot", "EMA"):
        assert gone not in page
    assert market.money(D(closed["pnl_usd"])) in page and market.r_text(D(closed["r"])) in page
    #: THE SUMMARY UNDER THE EXECUTED NET (UX 1, Vincent 2026-10-18): won, lost, open
    assert re.search(r"<i>Executed · net</i>.*?<span>[^<]*1 won · 0 lost · 0 open</span>", page)
    #: split by strategy: the recommendation's
    assert "Divergence fade" in page


def test_performance_counts_the_open_positions_of_every_strategy(tmp_path, sdk_types):
    s = ShortTN(tmp_path)
    s.confirm()
    s.tn.cycle(dt=2)
    s.tn.cycle(dt=11)
    assert s.tn.held() == -389
    page = site(s, marks={"COINA": D("3.40")})["performance.html"]
    assert re.search(r"<span>[^<]* · 1 open</span>", page)
    assert re.search(r"<i>Executed · net</i><b[^>]*>—</b>", page)        # lot 4: net, two readings


def test_performance_body_on_values():
    ident = AAVE["approval"]["intention_id"]
    other = dict(AAVE, plan_id="p2", approval=dict(AAVE["approval"], intention_id="i2", number=99),
                 direction="short", strategy={"id": "fade", "name": "Divergence fade"})
    summary = {ident: {"closed": {"pnl_usd": "30.00", "r": "1.5", "outcome": "target"}},
               "i2": {"closed": {"pnl_usd": "-10.00", "r": "-1.0", "outcome": "stop"}}}
    body = trades.performance_body([AAVE, other], summary=summary, closes={}, positions=[])
    assert re.search(r"<i>Realized P&amp;L</i><b class=\"pos\">\+\$20\.00</b></div><span>2 trades · \+0\.5R</span>", body)
    assert re.search(r"<i>Win rate</i><b[^>]*>50 %</b></div><span>1 won · 1 lost</span>", body)
    assert "Momentum" in body and "Divergence fade" in body


def test_the_journal_and_performance_rows_keep_their_line_and_p_and_l_on_the_desktop():
    """The desktop hides a row's line and its end where Markets has its columns: the Journal's and
    Performance's rows have none — they showed the asset's name alone at 1280 px."""
    desk = ui.CSS.split("@media(min-width:900px)")[1]
    assert ".row.ledger .sub,.row.ledger .end{display:block}" in desk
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
