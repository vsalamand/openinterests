"""PORTFOLIO'S STATS AND TRADE JOURNAL (Portfolio mandate rev. 3 §1.4), on the Testnet account's real answers of
2026-11-09 (tests/fixtures/portfolio): each period's four parts shown add up to the result shown, a part not read « — »,
never 0; one journal line per trade closed, its net and fees; a desktop's card of the five latest; an app's trade opens
its History on the asset's page."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D
from pathlib import Path

from openinterests.app import history_figures as hf
from openinterests.app import portfolio_page as pf
from tests.portfolio_figures import given as _given, said

DOC = json.loads((Path(__file__).parent / "fixtures" / "portfolio" / "testnet-2026-11-09.json").read_text())
PF = {"periods": dict(DOC["portfolio"]), "at_ms": int(DOC["now"]), "fresh": True}
FILLS = {"rows": DOC["fills"], "complete_from_ms": None}


def _tiles(html, period):
    block = re.search(rf'<div class="pstat" data-per="{period}">(.*?)</div></div>', html).group(1)
    return re.findall(r'<div class="pfkv"><span>([^<]+)</span><b class="[^"]*">([^<]*)</b>', block)


def test_each_period_s_four_parts_shown_add_up_to_its_result_shown():
    html = pf.stats(PF, FILLS, DOC["funding"])
    tiles = _tiles(html, "week")
    assert tiles == [("Trades", "+$13.01"), ("Fees", "−$0.09"), ("Funding", "+$1.15"), ("Open P&amp;L change", "+$0.01")]
    for p in ("day", "week", "month", "allTime"):
        shown = hf.shown(hf.period_figures(PF, p, FILLS, DOC["funding"], None))
        assert shown["trades"] - shown["fees"] + shown["funding"] + shown["open_change"] == shown["result"]
        assert shown["result"] == D(str(PF["periods"][p]["pnlHistory"][-1][1])).quantize(D("0.01"))


def test_a_part_not_read_says_so_and_an_unread_portfolio_loads():
    tiles = _tiles(pf.stats(PF, FILLS, None), "week")
    assert dict(tiles)["Funding"] == "N/A" and dict(tiles)["Open P&amp;L change"] == "N/A" and dict(tiles)["Trades"] == "+$13.01"
    unread = pf.stats(None, FILLS, DOC["funding"])
    assert unread.count("oi-sk") == 16 and "$" not in unread


def test_the_journal_one_line_per_trade_closed_its_net_and_fees():
    trades = hf.round_trips(DOC["fills"])
    rows = re.findall(r'class="dy">([^<]+)</span>.*?<a class="jna" href="([^"]+)">.*?class="jnk">(\w+)</span></a> <span '
                      r'class="\w+">(\w+)</span></span><span role="cell" class="n10">[^<]+</span><span role="cell" class="n10">'
                      r'([^<]+)</span><span role="cell" class="en">([^<]+)</span><span role="cell" class="ex">([^<]+)</span>'
                      r'<span role="cell" class="fe">([^<]+)</span><span role="cell" class="net ?(\w*)">([^<]+)</span>',
                      pf.journal_body(trades))
    assert len(rows) == 23
    assert rows[0] == ("4 Nov", f"/asset/btc/?closed={trades[0]['closed_ms']}", "BTC", "Long", "0.00385", "$76,621", "$80,001",
                       "$0.09", "pos", "+$12.92")
    bnb = next(r for r in rows if r[2] == "BNB")
    assert bnb[8:] == ("", "$0.00")                                  # +$0.0047: no gain at the cents shown
    assert "Deposit" not in pf.journal_body(trades)


def test_every_trade_opens_its_own_closed_trade_on_the_asset_s_page():
    """The app's or not (Vincent, 2026-11-13): the line names its close; the app's number names the same closed trade when
    its record's last exit fill is that close — never another one."""
    from openinterests.app import asset_page
    trips = hf.round_trips(DOC["fills"])
    [t] = [x for x in trips if x["coin"] == "AAVE"]
    assert t["net"].quantize(D("0.01")) == D("-1.96")                    # the app's AAVE #3, net of its fees
    assert pf.trade_href(t) == f"/asset/aave/?closed={t['closed_ms']}"
    assert asset_page.chosen_of(trips, [("AAVE", t["closed_ms"], 3)], "AAVE", trade="3", closed=None) == t["closed_ms"]
    assert asset_page.chosen_of(trips, [("AAVE", t["closed_ms"] + 30_000, 3)], "AAVE", trade="3", closed=None) is None


def test_unread_fills_load_never_none_and_no_trade_says_so():
    assert "oi-sk" in pf.journal_body(None).replace(pf.JOURNAL_JS, "") and "No trades yet" not in pf.journal_body(None)
    none = pf.journal_body([]).replace(pf.JOURNAL_JS, "")
    assert "No trades yet" in none and "oi-sk" not in none


def test_beside_the_curve_balances_then_stats_a_phone_s_each_a_sheet(monkeypatch):
    """Framing 107: Balances — where the money is —, then Stats; the risk settings are Risk's tab, the trades the Trade
    history tab, one place each."""
    _given(monkeypatch, STATS=pf.stats(PF, FILLS, DOC["funding"]))
    frame = pf.frame("Portfolio", "<p>x</p>")
    aside = re.search(r'<aside class="pfside">.*?</aside>', frame, re.S).group(0)
    assert aside.index("<h2>Balances</h2>") < aside.index('<h2 class="pfsh">Stats</h2>') and "jnr" not in aside
    assert '<template id="oistats" data-title="Stats">' in frame and '<template id="oibals" data-title="Balances">' in frame
    assert frame.index("<p>x</p>") < frame.index('data-sheet="oibals"') < frame.index('data-sheet="oistats"') < frame.index('class="pfside"')


def _total(html, period):
    return said(re.search(rf'<div data-per="{period}">(<div class="jnsum.*?</div>|<div class="jnone">.*?</div>)</div>', html).group(1))


def test_trade_history_the_period_s_last_trades_its_total_of_them_all_first():
    """Framing 107: the Trade journal's row, newest first, eight a computer and five a phone; each period's count, wins, fees and
    net first, of every trade of that period — not of those listed —, then the way to them all."""
    now = int(DOC["now"])
    trades = hf.round_trips(DOC["fills"])
    html = pf.trade_table(trades, (), now)
    for p, days in (("week", 7), ("month", 30), ("allTime", 99999)):
        of = [t for t in trades if t["closed_ms"] >= now - days * 86_400_000]
        net, fees = (sum((D(str(t[k])) for t in of), D(0)) for k in ("net", "fees"))
        won = sum(1 for t in of if D(str(t["net"])).quantize(D("0.01")) > 0)
        assert _total(html, p) == f"{len(of)} trade{'' if len(of) == 1 else 's'} {won} win{'' if won == 1 else 's'} {pf._usd(fees)} {pf._usd(net, sign=True)}"
        assert len(re.findall(rf'data-in="[^"]*\b{p}\b', html)) == min(len(of), 8)
        assert len(re.findall(rf'data-ph="[^"]*\b{p}\b', html)) == min(len(of), 5)
    assert len(trades) > 8 and f'href="portfolio/journal/"><span class="co">All {len(trades)} trades</span>' in html
    first = html[html.index('<div class="jnr"'):]
    assert "$76,621" in first.split("</div>")[0] and "$80,001" in first.split("</div>")[0]


def test_a_net_not_read_makes_its_period_s_total_n_a_never_a_part_shown_as_the_whole():
    now = int(DOC["now"])
    trades = [dict(t) for t in hf.round_trips(DOC["fills"])]
    trades[0]["net"] = None
    assert _total(pf.trade_table(trades, (), now), "allTime").endswith(" N/A") and "win" not in _total(pf.trade_table(trades, (), now), "allTime")


def test_funding_each_payment_its_period_s_sum_is_stats_funding():
    """Each payment, the period's sum first — the very figure Stats says for that period."""
    now = int(DOC["now"])
    html = pf.funding_table(DOC["funding"], now)
    stats = pf.stats(PF, FILLS, DOC["funding"])
    for p in ("week", "month"):
        assert _total(html, p).split()[-1] == dict(_tiles(stats, p))["Funding"]
    assert html.count('class="jnr pff" role="row" data-fd=') == min(len(DOC["funding"]), pf.FUNDING_ROWS)


def test_unread_history_and_funding_load_never_none():
    assert "oi-sk" in pf.trade_table(None, (), 1) and "oi-sk" in pf.funding_table(None, 1)
    assert "No trades yet" in pf.trade_table([], (), 1) and "No funding" in pf.funding_table([], 1)


import pytest  # noqa: E402


@pytest.mark.render
@pytest.mark.parametrize("width", [400, 1280])
def test_the_journal_s_lines_keep_their_figures_at_both_widths(width, monkeypatch):
    """The independent review of UX-P2: on a desktop the journal's page showed the asset and its side alone. A phone's
    line keeps its figures; a desktop's is a row of the table (framing 61, N2), its figures in their columns."""
    from playwright.sync_api import sync_playwright
    from openinterests.app import ui
    from tests.test_portfolio_head import _page
    monkeypatch.setenv("OI_NETWORK", "testnet")
    page = ui.shell("Trade journal", "Portfolio", pf.frame("Trade journal", pf.journal_body(hf.round_trips(DOC["fills"]))))
    with sync_playwright() as pw:
        b, p = _page(pw, width, {"index.html": page, **ui.assets()})
        row = p.locator(".jnr").first
        for cls, said in (("en", "$76,621"), ("ex", "$80,001"), ("net", "+$12.92"), ("dy", "4 Nov")):
            assert row.locator(f".{cls}").is_visible() and row.locator(f".{cls}").inner_text() == said
        b.close()


def test_the_period_s_net_is_the_exact_nets_summed_then_rounded_once():
    """Testnet, 2026-11-10: twelve nets rounded each then summed said −$26.22; their exact sum, −$26.211, is −$26.21 —
    Stats' Trades minus Fees. Two trades of −$0.004 each: −$0.01, never $0.00."""
    trades = [{"coin": "BTC", "side": "Long", "entry": D(1), "exit": D(1), "size": D(1), "opened_ms": 0,
               "closed_ms": 1_000, "net": D("-0.004"), "fees": D("0.004")} for _ in range(2)]
    html = pf.trade_table(trades, (), 2_000)
    assert _total(html, "day") == "2 trades 0 wins $0.01 −$0.01"
