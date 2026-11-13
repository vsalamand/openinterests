"""THE REVIEW OF THE JOURNEYS (2026-11-12, Vincent: « prends de la hauteur et mets-toi à la place d'un utilisateur ») —
the ordinary defects found and closed, each its counter-case."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.research.momentum_breakout import asset_page, portfolio_page, trades, ui


def test_on_testnet_the_asset_header_waits_for_the_order_network_s_mark_never_mainnet_s_first():
    """Counter-case observed on the served product: BTC's page drew Mainnet's $71,522 then Testnet's $73,219 — the P&L
    of a Testnet position read at the wrong price for its first seconds."""
    f = {"mark": D("71522"), "price_change": {"24h": D("-4.3")}, "volume": D("3.4e9"), "oi": D("2.8e9"),
         "funding": D("0.000012")}
    testnet = asset_page.head("BTC", f, live_mark=True)
    assert "71,522" not in testnet and 'data-px' in testnet and "oi-sk" in testnet
    assert '<span data-px>$71,522</span>' in asset_page.head("BTC", f)


def test_portfolio_s_tabs_stand_before_every_page_s_column_and_say_risk_to_set():
    """Counter-case observed: the tabs started at 28, 320, 336 or 66 px depending on the page — inside each column."""
    with ui.account("0x2e50aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa6ba7", 1):
        page = portfolio_page.frame("Risk", "<p>x</p>")
        assert page.startswith(portfolio_page.nav("Risk")) and 'Risk<i class="odot"' in page


def test_a_position_says_stop_then_target_on_a_phone_as_on_a_desktop():
    assert trades._tpsl_line(D("126217"), D("58250")) == '<div class="sub">Stop · Target $58,250 · $126,217</div>'


def test_the_journal_says_a_trade_s_origin_as_the_mandate_promised():
    """Trade Ideas mandate §7 (« la position, l'historique et le Journal disent l'origine »): observed on the served
    product, no row said it. A round trip matched to the app's trade carries its idea's name; a free trade nothing."""
    t = {"coin": "AVAX", "side": "Long", "entry": D("10.6"), "exit": D("11.6"), "size": D("98.81"), "net": D("98"),
         "fees": D("0.4"), "closed_ms": 1_762_948_800_000}
    numbers = [("AVAX", 1_762_948_860_000, 7, "Spot bid · Breakout")]
    row = portfolio_page.journal_rows([t], numbers)
    assert '<span class="by">Spot bid · Breakout</span>' in row and "?closed=" in row
    table = portfolio_page.trade_table([t], numbers, 1_762_948_900_000)
    assert '<small class="by">Spot bid · Breakout</small>' in table
    assert "class=\"by\"" not in portfolio_page.journal_rows([t], [("AVAX", 1_762_948_860_000, 7, None)])


def test_portfolio_s_position_names_the_idea_it_came_from():
    """Trade Ideas mandate §7: « la position dit l'origine » — a manual trade from an idea named, a free one not."""
    pos = {"size": D("98.81"), "entry": D("10.605"), "value": None, "pnl": None}
    idea = {"origin": "manual", "idea_name": "Spot bid · Breakout", "instrument": "AVAX"}
    free = {"origin": "manual", "instrument": "AVAX"}
    assert '<span class="by">Spot bid · Breakout</span>' in trades._position("AVAX", pos, D("10.5"), f=idea, read=False)
    assert 'class="by"' not in trades._position("AVAX", pos, D("10.5"), f=free, read=False)


def test_your_trades_open_only_that_strategy_s_trades():
    """Independent review of the journeys: « Your trades » opened the whole Journal; the Journal now keeps the rows of
    the origin asked (`?origin=`), says the filter and clears it."""
    t = {"coin": "AVAX", "side": "Long", "entry": D("10"), "exit": D("11"), "size": D("1"), "net": D("1"),
         "fees": D("0"), "closed_ms": 1_762_948_800_000}
    page = portfolio_page.journal_body([t], ())
    assert 'get("origin")' in page and ".jrow" in page and 'href="portfolio/journal/">Clear' in page


@pytest.mark.render
def test_the_journal_filtered_by_an_origin_shows_only_its_trades(tmp_path):
    import os
    import threading
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
    from playwright.sync_api import sync_playwright
    a = {"coin": "AVAX", "side": "Long", "entry": D("10"), "exit": D("11"), "size": D("1"), "net": D("1"), "fees": D("0"),
         "closed_ms": 1_762_948_800_000}
    b = dict(a, coin="SUI", closed_ms=1_762_948_000_000)
    numbers = [("AVAX", 1_762_948_800_000, 7, "Spot bid · Breakout")]
    os.environ.setdefault("OI_NETWORK", "testnet")
    (tmp_path / "portfolio" / "journal").mkdir(parents=True)
    for k, v in ui.assets().items():
        (tmp_path / k).write_text(v)
    (tmp_path / "portfolio" / "journal" / "index.html").write_text(
        ui.shell("Trade journal", "Portfolio", portfolio_page.frame("Trade journal", portfolio_page.journal_body([a, b], numbers))))

    class H(SimpleHTTPRequestHandler):
        def __init__(s, *x, **k):
            super().__init__(*x, directory=str(tmp_path), **k)

        def log_message(s, *x):
            return
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch(**({"executable_path": os.environ["OI_CHROMIUM"]} if os.environ.get("OI_CHROMIUM") else {}))
            p = br.new_page()
            p.goto(f"http://127.0.0.1:{srv.server_address[1]}/portfolio/journal/?origin=Spot%20bid%20%C2%B7%20Breakout")
            shown = [x.inner_text().split("\n")[0] for x in p.locator(".jrow:visible").all()]
            assert shown == ["AVAX"] and p.inner_text(".jfilter .fchip") == "Spot bid · Breakout · 1"
            br.close()
    finally:
        srv.shutdown()


# -- D2 and the Journal's destination (Vincent, 2026-11-13) -----------------------------------------------------------
def _trip_fills():
    from tests.test_trade_journal_round_trips import T, fill
    #: an app's BTC long — 2 at 100, out at 110 (+$20 closed, $0.04 fees) — and an ETH short opened outside the app
    return T, [fill(T, "B", "2", "0", "100", fee="0.02", tid=1), fill(T + 3_600_000, "A", "2", "2", "110", pnl="20",
                                                                     fee="0.02", tid=2),
               fill(T + 10, "A", "1", "0", "3000", coin="ETH", tid=3),
               fill(T + 7_200_000, "B", "1", "-1", "2900", pnl="100", fee="0.03", coin="ETH", tid=4)]


def test_one_closed_trade_says_the_same_figures_in_the_journal_and_in_its_history():
    """Counter-case observed on the served product (review of the journeys, D2): BTC closed on 4 Nov said +$12.92 in the
    Journal and +$14.07 in its History — two reconstructions. One now: the account's fills (Portfolio mandate §1.4),
    its net Σ closedPnl − Σ fee; its R on the initial risk its record keeps."""
    from openinterests.research.momentum_breakout import history_figures as hf
    T, fills = _trip_fills()
    trips = hf.round_trips(fills)
    numbers = [("BTC", T + 3_600_000 + 30_000, 72, None, D("8"))]          # its record: number 72, $8 at risk
    [btc] = [t for t in trips if t["coin"] == "BTC"]
    journal = portfolio_page.journal_rows(trips, numbers)
    [row] = asset_page.history_rows(trips, numbers, "BTC")
    assert "+$19.96" in journal and row["net"] == "+$19.96" and row["r"] == "+2.5R"   # 19.96 ÷ 8
    assert (row["entry"], row["exit"], row["size"]) == ("$100.00", "$110.00", "2 BTC") and row["key"] == btc["closed_ms"]
    assert "$100.00 → $110.00" in journal and "2 BTC" in journal


def test_a_trade_no_record_identifies_has_no_r_and_its_journal_line_opens_it():
    """The objection (IMPORTANT): a Journal line led to the asset's page without its trade — a trade made outside the
    app opened nothing. Every line now opens its own closed trade in History, marked; no R where no risk is recorded."""
    from openinterests.research.momentum_breakout import history_figures as hf
    T, fills = _trip_fills()
    trips = hf.round_trips(fills)
    [eth] = [t for t in trips if t["coin"] == "ETH"]
    assert portfolio_page.trade_href(eth, ()) == f"{ui.asset_href('ETH')}?closed={eth['closed_ms']}"
    [row] = asset_page.history_rows(trips, (), "ETH")
    assert row["r"] == "—" and row["side"] == "Short" and row["net"] == "+$99.96"
    tab = asset_page.history_tab([row], chosen=eth["closed_ms"])
    assert 'class="td sel s0"' in tab and 'class="hcard sel"' in tab


def test_an_app_trade_s_old_address_by_its_number_still_opens_its_closed_trade():
    from openinterests.research.momentum_breakout import history_figures as hf
    T, fills = _trip_fills()
    trips = hf.round_trips(fills)
    numbers = [("BTC", T + 3_600_000, 72, None, None)]
    assert asset_page.chosen_of(trips, numbers, "BTC", trade="72", closed=None) == T + 3_600_000
    assert asset_page.chosen_of(trips, numbers, "BTC", trade=None, closed=str(T + 3_600_000)) == T + 3_600_000
    assert asset_page.chosen_of(trips, numbers, "BTC", trade="9", closed="x") is None
