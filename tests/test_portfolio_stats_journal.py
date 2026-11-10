"""PORTFOLIO'S STATS AND TRADE JOURNAL (Portfolio mandate rev. 3 §1.4), on the Testnet account's real answers of
2026-11-09 (tests/fixtures/portfolio): each period's four parts shown add up to the result shown, a part not read « — »,
never 0; one journal line per trade closed, its net and fees; a desktop's card of the five latest; an app's trade opens
its History on the asset's page."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D
from pathlib import Path

from openinterests.research.momentum_breakout import history_figures as hf, portfolio_page as pf

DOC = json.loads((Path(__file__).parent / "fixtures" / "portfolio" / "testnet-2026-11-09.json").read_text())
PF = {"periods": dict(DOC["portfolio"]), "at_ms": int(DOC["now"]), "fresh": True}
FILLS = {"rows": DOC["fills"], "complete_from_ms": None}


def _tiles(html, period):
    block = re.search(rf'<div class="pstat" data-per="{period}"><h5>([^<]+)</h5>(.*?)</div></div>', html)
    return block.group(1), re.findall(r'<i>([^<]+)</i>(?:<b class="\w*">|<b>)([^<]*)</b>', block.group(2))


def test_each_period_s_four_parts_shown_add_up_to_its_result_shown():
    html = pf.stats(PF, FILLS, DOC["funding"])
    title, tiles = _tiles(html, "week")
    assert title == "Stats · 7D"
    assert tiles == [("Trades", "+$13.01"), ("Fees", "−$0.09"), ("Funding", "+$1.15"), ("Open P&amp;L change", "+$0.01")]
    for p in ("day", "week", "month", "allTime"):
        shown = hf.shown(hf.period_figures(PF, p, FILLS, DOC["funding"], None))
        assert shown["trades"] - shown["fees"] + shown["funding"] + shown["open_change"] == shown["result"]
        assert shown["result"] == D(str(PF["periods"][p]["pnlHistory"][-1][1])).quantize(D("0.01"))


def test_a_part_not_read_says_so_and_an_unread_portfolio_loads():
    _t, tiles = _tiles(pf.stats(PF, FILLS, None), "week")
    assert dict(tiles)["Funding"] == "—" and dict(tiles)["Open P&amp;L change"] == "—" and dict(tiles)["Trades"] == "+$13.01"
    unread = pf.stats(None, FILLS, DOC["funding"])
    assert unread.count("oi-sk") == 16 and "$" not in unread


def test_the_journal_one_line_per_trade_closed_its_net_and_fees():
    trades = hf.round_trips(DOC["fills"])
    rows = re.findall(r'<a class="row hold jrow" href="([^"]+)">.*?<div class="name">(\w+)<span class="pill side[^"]*">(\w+)'
                      r'</span></div><div class="sub">([^<]+)</div><div class="sub">([^<]+)</div></div><div class="end">'
                      r'<div class="fig (\w*)">([^<]+)</div><div class="sub">([^<]+)</div>', pf.journal_body(trades))
    assert len(rows) == 23
    assert rows[0] == ("/asset/btc/", "BTC", "Long", "$76,621 → $80,001", "0.00385 BTC · 4 Nov", "pos", "+$12.92",
                       "fee $0.09")
    bnb = next(r for r in rows if r[1] == "BNB")
    assert bnb[5:7] == ("", "$0.00")                                  # +$0.0047: no gain at the cents shown
    assert "Deposit" not in pf.journal_body(trades)


def test_an_app_s_trade_opens_its_history_on_the_asset_s_page():
    [t] = [x for x in hf.round_trips(DOC["fills"]) if x["coin"] == "AAVE"]
    assert t["net"].quantize(D("0.01")) == D("-1.96")                    # the app's AAVE #3, net of its fees
    assert pf.trade_href(t, [("AAVE", t["closed_ms"] + 30_000, 3)]) == "/asset/aave/?trade=3"
    assert pf.trade_href(t, [("AAVE", t["closed_ms"] + 300_000, 3), ("BTC", t["closed_ms"], 4)]) == "/asset/aave/"


def test_unread_fills_load_never_none_and_no_trade_says_so():
    assert pf.journal_body(None).count("oi-sk") == 3 and pf.journal_body([]) == '<div class="empty">No trade closed</div>'


def test_a_desktop_s_cards_stats_and_the_five_latest_trades(monkeypatch):
    monkeypatch.setattr(pf, "STATS", pf.stats(PF, FILLS, DOC["funding"]))
    monkeypatch.setattr(pf, "TRADES", hf.round_trips(DOC["fills"]))
    cards = pf.side_cards()
    assert cards.count('class="row hold jrow"') == 5 and 'href="portfolio/journal/">All trades ›' in cards
    assert "$76,621 → $80,001 · 4 Nov" in cards and "fee " not in cards
    frame = pf.frame("Portfolio", "<p>x</p>")
    assert '<template id="oistats" data-title="">' in frame and frame.index("pmain") < frame.index("pcards")


import pytest  # noqa: E402


@pytest.mark.render
@pytest.mark.parametrize("width", [400, 1280])
def test_the_journal_s_lines_keep_their_figures_at_both_widths(width, monkeypatch):
    """The independent review of UX-P2: on a desktop the journal's page showed the asset and its side alone."""
    from playwright.sync_api import sync_playwright
    from openinterests.research.momentum_breakout import ui
    from tests.test_portfolio_components import _page
    monkeypatch.setenv("OI_NETWORK", "testnet")
    page = ui.shell("Trade journal", "Portfolio", pf.frame("Trade journal", pf.journal_body(hf.round_trips(DOC["fills"]))))
    with sync_playwright() as pw:
        b, p = _page(pw, width, {"index.html": page, **ui.assets()})
        row = p.locator(".jrow").first
        assert row.locator(".sub").first.is_visible() and "$76,621 → $80,001" in row.inner_text()
        assert row.locator(".end .fig").is_visible() and "+$12.92" in row.inner_text()
        b.close()
