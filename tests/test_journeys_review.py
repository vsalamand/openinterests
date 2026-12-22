"""THE REVIEW OF THE JOURNEYS (2026-11-12, Vincent: « prends de la hauteur et mets-toi à la place d'un utilisateur ») —
the ordinary defects found and closed, each its counter-case."""
from __future__ import annotations

import re
from decimal import Decimal as D

import pytest

from openinterests.app import asset_page, portfolio_page, trades, ui
from tests.test_markets_columns_browser import browser  # noqa: F401
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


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
    numbers = [("AVAX", 1_762_948_800_000, 7, "Spot bid · Breakout")]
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
@pytest.mark.journey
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
            #: A PHONE'S LIST AND A DESKTOP'S TABLE (framing 61, N2), filtered alike
            for width, rows in ((400, ".jrow:visible"), (1280, ".jj .jr:visible")):
                p = br.new_page(viewport={"width": width, "height": 800})
                p.goto(f"http://127.0.0.1:{srv.server_address[1]}/portfolio/journal/?origin=Spot%20bid%20%C2%B7%20Breakout")
                shown = [x.get_attribute("href") for x in p.locator(rows).all()]
                assert shown == [portfolio_page.trade_href(a)] and p.inner_text(".jfilter .fchip") == "Spot bid · Breakout · 1"
                p.close()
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
    from openinterests.app import history_figures as hf
    T, fills = _trip_fills()
    trips = hf.round_trips(fills)
    numbers = [("BTC", T + 3_600_000, 72, None, D("8"))]          # its record: number 72, $8 at risk
    [btc] = [t for t in trips if t["coin"] == "BTC"]
    journal = portfolio_page.journal_rows(trips, numbers)
    [row] = asset_page.history_rows(trips, numbers, "BTC")
    assert "+$19.96" in journal and row["net"] == "+$19.96" and row["r"] == "+2.5R"   # 19.96 ÷ 8
    assert (row["entry"], row["exit"], row["size"]) == ("$100.00", "$110.00", "2 BTC") and row["key"] == btc["closed_ms"]
    assert "$100.00 → $110.00" in journal and "2 BTC" in journal


def test_a_trade_no_record_identifies_has_no_r_and_its_journal_line_opens_it():
    """The objection (IMPORTANT): a Journal line led to the asset's page without its trade — a trade made outside the
    app opened nothing. Every line now opens its own closed trade in History, marked; no R where no risk is recorded."""
    from openinterests.app import history_figures as hf
    T, fills = _trip_fills()
    trips = hf.round_trips(fills)
    [eth] = [t for t in trips if t["coin"] == "ETH"]
    assert portfolio_page.trade_href(eth, ()) == f"{ui.asset_href('ETH')}?closed={eth['closed_ms']}"
    [row] = asset_page.history_rows(trips, (), "ETH")
    assert row["r"] == "—" and row["side"] == "Short" and row["net"] == "+$99.96"
    tab = asset_page.history_tab([row], chosen=eth["closed_ms"])
    assert 'class="td sel s0"' in tab and 'class="hcard sel"' in tab


def test_an_app_trade_s_old_address_by_its_number_still_opens_its_closed_trade():
    from openinterests.app import history_figures as hf
    T, fills = _trip_fills()
    trips = hf.round_trips(fills)
    numbers = [("BTC", T + 3_600_000, 72, None, None)]
    assert asset_page.chosen_of(trips, numbers, "BTC", trade="72", closed=None) == T + 3_600_000
    assert asset_page.chosen_of(trips, numbers, "BTC", trade=None, closed=str(T + 3_600_000)) == T + 3_600_000
    assert asset_page.chosen_of(trips, numbers, "BTC", trade="9", closed="x") is None


# -- D3: the phone's landing in Markets (Vincent, 2026-11-13) ---------------------------------------------------------
def test_a_phone_lands_on_the_first_column_with_rows_ideas_or_not():
    """Counter-case observed (review of the journeys): the phone opened on an empty Trade Ideas — most of the day. The
    ideas no longer in Markets (Strategies mandate §6): its general rule, the first column with rows."""
    from openinterests.app import columns
    from tests.test_ideas_markets import IDEAS, STRATS
    from tests.test_markets_views import BASES, CAP, FACTS, NO_FILTER
    #: M2: THE FIRST COLUMN THAT FILLS THE SCREEN, ELSE THE FULLEST — here Movers' Most traded, every market's
    cfg = dict(columns.default(), view="movers", scope=NO_FILTER)
    for ideas in ([], IDEAS):
        page = columns.board(CAP, bases=BASES, extra=FACTS, config=cfg, ideas=ideas, strategies=STRATS)
        assert 'class="rd ideas' not in page and '<section class="rd ph" data-col="2">' in page


@pytest.mark.render
@pytest.mark.journey
def test_a_phone_s_choice_stays_on_reload(tmp_path, browser):
    """D3: without a choice remembered, the first column with rows; a choice made stays."""
    from openinterests.app import columns
    from tests.test_ideas_markets import IDEAS, STRATS
    from tests.test_markets_columns_browser import Scene, _open
    from tests.test_markets_views import BASES, CAP, FACTS
    scene = Scene(tmp_path, kept=False)
    #: MOVERS (formerly Overview, framing 93-markets-levels): the columns this choice was measured on
    (scene.site / "markets" / "index.html").write_text(ui.shell("Markets", "Markets", columns.board(
        CAP, bases=BASES, extra=FACTS, config=dict(columns.load(scene.root), view="movers"), ideas=IDEAS,
        strategies=STRATS)))
    p = _open(browser, scene.serve(), width=400)
    shown = lambda: p.evaluate("document.querySelector('.rd.ph').dataset.col")      # noqa: E731
    #: M2: THE FIRST COLUMN THAT FILLS THE SCREEN, ELSE THE FULLEST — Most traded here
    assert shown() == "2"
    #: A CHOICE MADE (the chips): kept on reload
    p.evaluate("localStorage.setItem('oiTab.movers','0')")                        # Movers, formerly Overview
    p.reload()
    assert shown() == "0"


@pytest.mark.render
@pytest.mark.journey
def test_on_a_phone_the_positions_tab_exists_and_opens(tmp_path, sdk_types, browser):
    """Framing 74, lot 1 (criterion 3; inventory §4.6): the Positions tab, hidden on a phone until then (review of the
    journeys: the trade panel said the position once), is shown at both widths — first, the page opening on it while a
    position is held; the script that brought a phone back to Data is gone."""
    import re
    from tests.test_asset_page import Served, _confirmed, scene
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    srv = Served(s, tmp_path)
    for width in (400, 1280):
        p = browser.new_page(viewport={"width": width, "height": 900})
        p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
        p.goto(srv.url())
        js = ("[].filter.call(document.querySelectorAll('.bpanel'),function(x){return x.offsetHeight>0;})"
              ".map(function(x){return x.dataset.panel;})")
        if width < 900:
            #: framing 106, mock-ups validated 2026-12-21: a phone opens on its chart, Positions its third tab
            assert p.get_attribute(".dgrid", "data-pt") == "chart" and p.evaluate(js) == [], width
            p.click('.dtabs3 [data-pt="pos"]')
        assert p.is_visible('.btabs [data-tab="Positions"]')
        assert p.evaluate(js) == ["Positions"], width
    srv.server.shutdown()


# -- the independent review of 989672ec ------------------------------------------------------------------------------
def test_the_minute_s_render_keeps_a_closed_manual_trade_s_record_for_history(tmp_path, sdk_types, monkeypatch):
    """Independent review, finding 7: the render called `trades.pages` twice, the second — the ended recommendations
    alone — rewriting the file the first had written: a manual trade closed lost its number, origin and risk."""
    from openinterests.app import pages
    from tests.test_asset_page import _confirmed, registry_ident, scene
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    s.fill_at("12.1")
    writes, write = [], trades._write_nets
    monkeypatch.setattr(trades, "_write_nets", lambda root, nets: (writes.append(sorted(nets)), write(root, nets)))
    pages.render_live(s.root, pages.load_fiches(s.root), rendered_ms=s.now_ms(), approval_dir=s.tn.sc.approval)
    #: once, with every trade the Journal lists — never a part of them
    assert writes == [[registry_ident(s)]]


def test_an_app_trade_is_recognised_by_its_own_exit_fill_never_by_a_time_window():
    """Independent review, finding 2 (its probe): the app's #5 closed at T+60 s and a trade made outside the app at
    T+150 s — the outside one took #5's origin and an invented R. A record now names the instant of its own last exit
    fill (`trades.net_of`), and only the round trip that ends at that fill is its trade."""
    from openinterests.app import history_figures as hf
    from tests.test_trade_journal_round_trips import T, fill
    fills = [fill(T, "B", "1", "0", "100", tid=1), fill(T + 60_000, "A", "1", "1", "101", pnl="1", tid=2),
             fill(T + 90_000, "B", "1", "0", "100", tid=3), fill(T + 150_000, "A", "1", "1", "99", pnl="-1", tid=4)]
    trips = hf.round_trips(fills)
    numbers = [("BTC", T + 60_000, 5, "Spot bid", D("0.5"))]
    rows = {r["key"]: r for r in asset_page.history_rows(trips, numbers, "BTC")}
    assert rows[T + 150_000]["r"] == "—" and rows[T + 150_000]["side"] == "Long"
    assert rows[T + 60_000]["side"] == "Long · Spot bid" and rows[T + 60_000]["r"] == "+2.0R"
    assert asset_page.chosen_of(trips, numbers, "BTC", trade="5", closed=None) == T + 60_000
    #: a record whose exit fill is not the round trip's end — a minute apart — names none
    assert asset_page.history_rows(trips, [("BTC", T + 120_000, 5, "Spot bid", D("0.5"))], "BTC")[0]["r"] == "—"


def test_a_trade_s_record_names_its_last_exit_fill():
    from tests.test_trade_page_lot4 import _open
    from tests.test_trade_page_signal import io
    f = io()
    known = {9: [{"fee": "0.05", "px": "0.16", "sz": "300", "side": "A", "time": 1}],
             10: [{"fee": "0.05", "px": "0.15", "sz": "200", "side": "B", "time": 7},
                  {"fee": "0.05", "px": "0.15", "sz": "100", "side": "B", "time": 9}]}
    got = trades.net_of(f, [{"intent": "open", "oid": 9}, {"intent": "close", "oid": 10}], known, [])
    assert got["exit_ms"] == 9                          # a short: its exit is the buy back


def test_a_refresh_in_place_keeps_the_trade_the_journal_opened(tmp_path, sdk_types):
    """Independent review, finding 1: the page's view every minute redrew History without its trade — unmarked, and on a
    phone the card moved to the newest trade. The view asked with the page's address keeps it."""
    from tests.test_asset_page import _confirmed, kept_closed, scene
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    s.fill_at("12.1")
    at = kept_closed(s)
    assert "hcard sel" in s.desk.asset_view("AVAX", closed=str(at))["panes"]["History"]
    assert "hcard sel" in s.desk.asset_view("AVAX", trade="1")["panes"]["History"]
    assert "hcard sel" not in s.desk.asset_view("AVAX")["panes"]["History"]
    #: the page's script asks its view with its own address's trade
    assert 'u.get("closed")' in asset_page.SCRIPT and 'u.get("trade")' in asset_page.SCRIPT


@pytest.mark.render
@pytest.mark.journey
def test_on_a_laptop_the_trade_the_journal_opened_is_in_view(tmp_path, sdk_types, browser):
    """Independent review, finding 5: at 1 280 × 800 the trade opened from the Journal sat under the fold."""
    import re
    from tests.test_asset_page import Served, _confirmed, kept_closed, scene
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    s.fill_at("12.1")
    at = kept_closed(s)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 800})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url() + f"?closed={at}")
    #: THE ROW SHOWN, the right column's on a computer (framing 90, C26, second review of 7f424033): in view inside its
    #: column's scroll and in the window
    row = p.locator('.bpanel[data-panel="History"] .crow[aria-current]')
    row.wait_for(state="visible")
    box, col = row.bounding_box(), p.locator(".dright").bounding_box()
    assert max(0, col["y"]) <= box["y"] <= min(800, col["y"] + col["height"]) - box["height"]
    srv.server.shutdown()


def test_an_open_position_s_fees_and_funding_stand_apart_beside_its_p_and_l(tmp_path, sdk_types):
    """Independent review, finding 4: D1 took the fees and funding out of the asset page's P&L, and nothing showed them
    any more where a manual position is followed. Its panel says them apart, under the P&L — « unknown » unread."""
    import re
    from tests.test_asset_page import _confirmed, scene
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    panel = s.desk.asset_page("avax").split('id="oiprep"')[1].split('class="bact"')[0]
    labels = re.findall(r'<div class="hr[^"]*"><span>([^<]+)</span>', panel)
    assert labels[:3] == ["P&amp;L", "Fees", "Funding"]          # two rows (framing 106, lot 6)


def test_a_hip3_position_on_its_asset_page_is_read_on_its_own_dex(monkeypatch):
    """Vincent's question on the review (2026-11-13: « les HIP-3 […] est-ce qu'on en a tenu compte ? »): Portfolio reads
    every DEX, the asset page read the main one only — an xyz: position had none of Hyperliquid's figures there, its P&L
    the record's, not D1's. It now asks its own DEX, as the order path does (`margin.state_query`)."""
    from openinterests.app import web_decide
    asked = []
    desk = web_decide.Desk.__new__(web_decide.Desk)
    desk.service = type("S", (), {"_testnet_info": lambda self, body: asked.append(body) or {}})()
    desk._account = lambda: "0xabc"
    desk._hl_account("xyz:GOLD")
    assert asked[-1] == {"type": "clearinghouseState", "user": "0xabc", "dex": "xyz"}
    desk._hl_account("BTC")
    assert asked[-1] == {"type": "clearinghouseState", "user": "0xabc"}


@pytest.mark.render
@pytest.mark.journey
def test_after_an_action_history_still_marks_the_trade_the_journal_opened(tmp_path, sdk_types, browser):
    """Vincent, 2026-11-13: « conserve le trade sélectionné dans History après les actions qui redessinent la page »."""
    import re
    from tests.test_asset_page import Served, _confirmed, kept_closed, scene
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    s.fill_at("12.1")
    at = kept_closed(s)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url() + f"?closed={at}")
    assert p.locator(".ptab .td.sel").count() > 0
    with p.expect_response(re.compile(r"/api/asset/prepare")):
        p.click('#oiprep [data-set="side"][data-v="short"], #oiprep button:text("Short")')
    p.wait_for_timeout(600)
    assert p.locator(".ptab .td.sel").count() > 0
    srv.server.shutdown()


def test_a_hip3_trade_is_collected_kept_rebuilt_and_opened_like_any_other(tmp_path, sdk_types):
    """Vincent, 2026-11-13 (« n'attends pas mon premier trade ») — a SCENE, never his account. Hyperliquid's public
    `userFills` of an account trading xyz: markets (read on 2026-11-13) carries each HIP-3 fill with its DEX's prefix
    (« xyz:NVDA »); here, such fills kept as Portfolio keeps them: the Journal's line names xyz:GOLD and opens its page,
    whose History shows the same trade — prefix, figures and R from the app's record."""
    import json
    from openinterests.account import history as account_history
    from openinterests.app import history_figures as hf
    from openinterests.execution import network
    from openinterests.market import capture
    from tests.test_asset_page import scene
    s = scene(tmp_path)
    t = s.now_ms()
    capture.append(s.root, {"t_ms": t - 30_000, "ctx": {"AVAX": ["2000000", "10.5", "10.5", "-0.00001", "50000000"],
                                                       "xyz:GOLD": ["900", "3900", "3900", "0.00001", "8e7"]},
                            "prev_day": {"AVAX": "10", "xyz:GOLD": "3880"}})
    fills = [{"coin": "xyz:GOLD", "time": t - 7_200_000, "side": "B", "sz": "0.5", "startPosition": "0", "px": "3880",
              "closedPnl": "0", "fee": "0.43", "dir": "Open Long", "tid": 11, "oid": 21},
             {"coin": "xyz:GOLD", "time": t - 3_600_000, "side": "A", "sz": "0.5", "startPosition": "0.5", "px": "3910",
              "closedPnl": "15", "fee": "0.44", "dir": "Close Long", "tid": 12, "oid": 22}]
    folder = account_history.folder(s.root, network.current())
    folder.mkdir(parents=True, exist_ok=True)
    (folder / account_history.FILLS_FILE).write_text(json.dumps({"rows": fills, "read_at_ms": t}))
    #: AND ITS FUNDING AS PORTFOLIO KEEPS IT: $0.20 paid in the trade's hour (history report S4: one net after funding)
    funding = [{"time": t - 5_400_000, "delta": {"type": "funding", "coin": "xyz:GOLD", "usdc": "-0.20"}}]
    (folder / "portfolio").mkdir(exist_ok=True)
    (folder / "portfolio" / trades.FUNDING_FILE).write_text(json.dumps({"rows": funding, "next_ms": t, "read_at_ms": t}))
    (s.root / trades.NETS_FILE).write_text(json.dumps({"x": {"coin": "xyz:GOLD", "exit_ms": str(t - 3_600_000),
                                                             "number": "4", "risk_usd": "10"}}))
    [trip] = hf.netted(fills, funding)
    row = portfolio_page.journal_rows([trip], [("xyz:GOLD", t - 3_600_000, 4, None, D("10"))])
    href = re.search(r'href="([^"]+)"', row).group(1)
    assert href == f"/asset/xyz-gold/?closed={t - 3_600_000}" and "+$13.93" in row
    page = s.desk.asset_page("xyz-gold", None, None, None, str(t - 3_600_000))
    hist = page.split('data-panel="History"')[1].split("</div></div>")[0]
    assert '<span class="td sel s0">' in hist and "+$13.93" in hist and "+1.4R" in hist and "0.5 GOLD" in hist

@pytest.mark.render
@pytest.mark.journey
def test_use_this_plan_folds_the_idea_and_brings_the_trade_block_forward(tmp_path, sdk_types, browser):
    """Vincent, 2026-11-13: « quand je clique sur Use this plan […] il n'y a aucune interaction, aucune animation […] le
    bouton pour continuer est caché » — once the block holds the plan, the idea's card folds, the block is marked a moment
    and its button has the focus."""
    import re
    from openinterests.ideas import trade_ideas as ideas
    from tests.test_asset_page import Served, scene
    from tests.test_ideas_asset import _idea
    s = scene(tmp_path)
    t = s.now_ms()
    ideas.install(s.root, now_iso="2026-11-12T12:00:00.000Z")
    close = t // (4 * 3_600_000) * (4 * 3_600_000)
    idea = _idea(coin="AVAX", id=f"x-AVAX-{close}", close_ms=close, judged_at_ms=close + 60_000,
                 valid_until_ms=close + 24 * 3_600_000,
                 plan={"entry": "10.35", "stop": "10.9", "target": "9.25", "r": "2"},
                 trigger={"n": "20", "level": "10.46", "close": "10.45", "high": "10.6", "low": "10.4", "open": "10.55",
                          "t": close - 4 * 3_600_000})
    ideas.save(s.root, {"ideas": {idea["id"]: idea}, "judged": {}, "how": {}}, now_ms=t)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 800})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url() + f"?idea={idea['id']}")
    assert p.is_visible("[data-use]")
    #: « COPY TRADE », IN THE IDEA'S SIDE'S COLOUR (Vincent, 2026-11-15: « Le CTA devrait s'appeler autrement, peut-être
    #: Copy trade ? », « pareil, aligne la couleur sur la direction du trade »): a Short's, red
    assert p.inner_text("[data-use]") == "Copy trade"
    #: the asset page's own red and green since framing 106 (DIRECTION §3.1: `--oi-t-down`, `--oi-t-up`)
    p.wait_for_function("getComputedStyle(document.querySelector('[data-use]')).backgroundColor === 'rgb(240, 97, 109)'",
                        timeout=3000)
    with p.expect_response(re.compile(r"/api/asset/prepare")):
        p.click("[data-use]")
    p.wait_for_selector(".idea.used")
    assert not p.is_visible(".idea.used .ib")
    assert p.evaluate("document.getElementById('oiprep').classList.contains('flash')")
    assert p.evaluate("!!document.activeElement && document.activeElement.closest('#oiprep') !== null")
    #: ON THE TERMINAL (framing 74, lot 1, criterion 14): the ticket brought into view WITHIN the right panel, which
    #: scrolls in itself — the page never scrolls
    p.wait_for_timeout(800)
    assert p.evaluate("window.scrollY") == 0 and p.evaluate("document.documentElement.scrollHeight") == 800
    assert p.evaluate("""(() => { const s = document.querySelector('.dside').getBoundingClientRect(),
      g = document.querySelector('#oiprep .go').getBoundingClientRect(); return g.top >= s.top && g.bottom <= s.bottom; })()""")
    #: FOLDED, NEVER LOCKED (Vincent, 2026-11-15, BERA: « je ne peux pas déplier le bloc idea »): its header unfolds the
    #: card the plan came from, and folds it again — it says which
    assert p.get_attribute(".idea.used .ih", "aria-expanded") == "false"
    p.click(".idea .ih")
    assert p.is_visible(".idea .ib") and p.get_attribute(".idea .ih", "aria-expanded") == "true"
    p.click(".idea .ih")
    assert not p.is_visible(".idea .ib") and p.get_attribute(".idea .ih", "aria-expanded") == "false"
    #: THE TICKET'S ACT IN ITS SIDE'S COLOUR (Vincent, 2026-11-15: « aligner la couleur avec la direction du trade ?
    #: vert = long, rouge = short »): a Short's « Place order » and its mark, red; a Long's, green
    colour = "getComputedStyle(document.querySelector('#oiprep .go')).backgroundColor"
    p.wait_for_function(colour + " === 'rgb(240, 97, 109)'", timeout=3000)
    p.evaluate("document.getElementById('oiprep').classList.add('flash')")
    assert "240, 97, 109" in p.evaluate("getComputedStyle(document.getElementById('oiprep')).boxShadow")
    with p.expect_response(re.compile(r"/api/asset/prepare")):
        p.click('#oiprep [data-set="direction"][data-v="long"]')
    p.wait_for_function("!document.getElementById('oiprep').classList.contains('sh')")
    p.evaluate("document.querySelector('#oiprep .go').disabled = false")   # the Short's levels refuse a Long: its colour
    p.wait_for_function(colour + " === 'rgb(61, 214, 140)'", timeout=3000)      # past its transition
    srv.server.shutdown()


def test_the_builder_being_edited_is_never_reloaded_by_the_minute():
    """Vincent, 2026-11-13: « au bout d'un moment, le builder saute et ça m'efface la fenêtre de sélection des
    conditions » — the minute's refresh reloads a page whose content changed unless it says it is being edited
    (`builder_page.STILL`, read by `ui`'s refresh); the simple Builder did not say it."""
    from openinterests.app import builder_page
    from openinterests.ideas.strategies import builder_simple
    from openinterests.ideas.strategies import starting
    page = builder_simple.page(None, "x", starting.STARTING[1][2], name="Short build-up · Breakdown")
    assert builder_page.STILL in page


def test_the_builder_s_size_row_never_takes_the_user_out_of_the_builder():
    """Vincent, 2026-11-13: « Your risk settings […] me ramène sur la page des risques du portfolio, donc ça me sort
    complètement du builder » — the row says the rule, without leaving; a size of the strategy's own is for the framing."""
    from openinterests.ideas.strategies import builder_simple
    assert 'href="portfolio/risk/"' not in builder_simple.SCRIPT
    assert 'row("size","Size","Your risk settings",null,true)' in builder_simple.SCRIPT


def test_a_strategy_s_actions_stand_at_the_top_of_its_fiche(tmp_path):
    """Vincent, 2026-11-13: « je ne vois même pas le bouton Éditer […] pas de bonnes pratiques de ne pas avoir un accès
    direct aux actions » — Edit and Duplicate under its name, before its parts. Archive comes with Strategies."""
    from openinterests.ideas import trade_ideas as ideas
    from openinterests.app import playbook
    ideas.install(tmp_path, now_iso="2026-11-12T12:00:00.000Z")
    html = playbook.fiche(tmp_path, "short-build-up-breakdown")
    assert html.index('class="pbact"') < html.index(">Conditions<") and html.index('class="pbh"') < html.index('class="pbact"')
