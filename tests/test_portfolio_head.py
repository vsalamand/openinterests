"""PORTFOLIO'S HEAD (Portfolio mandate rev. 3 §1.2, the v9 mockups): the value and ⋯ on its line; each period's change
with a ⓘ giving its bounds; the pill while new orders are paused or unknown; the risk profile's card while it is not
complete; the periods 24H · 7D · 30D · ALL; each period's curve. Unread or stale: every figure loading, blurred, the
pill — never 0, never a former value that looks current."""
from __future__ import annotations

import re
from decimal import Decimal as D

import pytest

from openinterests.app import portfolio_page as pf, ui
from tests.portfolio_figures import given as _given

NOW = 1_794_300_000_000                                 # 2026-11-10 08:40 UTC, 09:40 in Paris
H = 3_600_000
SITE = "http://oi.test/"
KINDS = {".js": "application/javascript", ".css": "text/css"}


def _page(pw, width, files):
    """A headless page serving `files` at SITE, the network outside refused."""
    b = pw.chromium.launch()
    p = b.new_page(viewport={"width": width, "height": 800})

    def site(route):
        path = route.request.url[len(SITE):].split("?")[0]
        body = files.get(path or "index.html")
        route.fulfill(status=200 if body is not None else 404, body=body or "",
                      content_type=KINDS.get(path[path.rfind("."):], "text/html"))
    p.route(SITE + "**", site)
    p.route(re.compile(r"https://.*"), lambda q: q.abort())
    p.route_web_socket(re.compile(r"wss://.*"), lambda ws: None)
    p.goto(SITE)
    return b, p


def _portfolio(at_ms=NOW, value="978.18"):
    def period(span, pnl):
        t0 = NOW - span
        return {"accountValueHistory": [[t0, "964.96"], [NOW - span // 2, "970.00"], [NOW, value]],
                "pnlHistory": [[t0, "0.0"], [NOW, pnl]]}
    return {"periods": {"day": period(24 * H, "13.22"), "week": period(168 * H, "26.99"),
                        "month": period(720 * H, "-4.10"), "allTime": period(1500 * H, "0.0")},
            "at_ms": at_ms, "fresh": True}


OPEN = {"open": True}


def test_the_value_its_menu_and_each_period_s_change_with_its_bounds():
    with ui.account("0x2e50aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa6ba7", 3):
        html = pf.head(_portfolio(), OPEN, now_ms=NOW)
    assert re.search(r'<div class="pval"><div class="pbal">\$978\.18</div><button type="button" class="pfmenu pfstats"', html)
    changes = re.findall(r'<div class="pchg" data-per="(\w+)"><b class="(\w*)">([^<]+)</b> (\w+)', html)
    assert changes == [("day", "pos", "+$13.22", "24h"), ("week", "pos", "+$26.99", "7d"),
                       ("month", "neg", "−$4.10", "30d"), ("allTime", "", "$0.00", "all")]
    assert html.count('class="oii"') == 4 and 'data-tip="from 9 Nov 09:40 to 10 Nov 09:40"' in html
    assert re.findall(r'data-c="(\w+)">(\w+)<', html) == [("day", "24H"), ("week", "7D"), ("month", "30D"),
                                                          ("allTime", "ALL")]
    assert re.findall(r'<svg class="pcurve" data-per="(\w+)"', html) == ["day", "week", "month", "allTime"]
    assert "ppill" not in html and "prisk" not in html and "oi-sk" not in html


def test_stats_its_button_and_the_dot_on_the_risk_tab_while_the_profile_is_to_set():
    """Review of the journeys (2026-11-12): Portfolio's tabs reach Risk, the Trade journal, the Playbook and Settings —
    ⋯ repeated them; on a phone, Stats is its own button; the green dot is on the Risk tab while the profile is to set."""
    with ui.account("0x2e50aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa6ba7", 1):
        html = pf.head(_portfolio(), OPEN, now_ms=NOW)
        tabs = pf.nav("Portfolio")
    assert '<button type="button" class="pfmenu pfstats" data-sheet="oistats">Stats</button>' in html
    assert "oimenu" not in html and "⋯" not in html
    assert 'href="portfolio/risk/">Risk<i class="odot"' in tabs
    card = re.search(r'<div class="prisk">(.*?)</a></div>', html).group(1)
    assert "<b>Risk profile</b><span>1 of 3</span>" in card and 'href="portfolio/risk/set/">Set my risk' in card


@pytest.mark.parametrize("steps", [3, None])
def test_no_card_and_no_dot_when_the_profile_is_complete_or_unread(steps):
    with ui.account("0x2e50aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa6ba7", steps):
        html = pf.head(_portfolio(), OPEN, now_ms=NOW)
    assert "prisk" not in html and "odot" not in html


@pytest.mark.parametrize("state", [None, {"open": False}, {}])
def test_the_pill_unless_the_trader_says_new_orders_open(state):
    html = pf.head(_portfolio(), state, now_ms=NOW)
    assert '<div class="ppill"><i></i>New orders paused</div>' in html


@pytest.mark.usefixtures("r7")                 # R7's pause, pinned (tests/conftest.py)
@pytest.mark.parametrize("portfolio", [None, _portfolio(at_ms=NOW - pf.STALE_MS - 1), {"periods": {}, "at_ms": NOW}])
def test_unread_or_stale_every_figure_blurred_and_the_pill_never_a_former_value(portfolio):
    html = pf.head(portfolio, OPEN, now_ms=NOW)
    assert "$978.18" not in html and "$0.00" not in html and "+$13.22" not in html and "pcurve\" data-per" not in html
    assert html.count('oi-sk') == 3                              # the value, the change, the curve
    assert "New orders paused" in html and 'class="pfmenu pfstats"' in html and "data-c=\"day\"" in html


def test_money_reads_as_hyperliquid_s():
    assert pf._usd(D("1234.5")) == "$1,234.50" and pf._usd(D("-6.155"), sign=True) == "−$6.16"
    assert pf._usd(D("0"), sign=True) == "$0.00" and pf._usd(D("13.224"), sign=True) == "+$13.22"


def test_the_live_render_s_portfolio_carries_the_head(tmp_path, monkeypatch):
    from openinterests.account import history as account_history
    from openinterests.app import pages
    monkeypatch.setattr(account_history, "portfolio", lambda *a, **k: _portfolio())
    monkeypatch.setattr(pages, "trader_account", lambda root: "0x2e50aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa6ba7")
    files = pages.render_live(tmp_path, [], rendered_ms=NOW)
    assert '<div class="pbal">$978.18</div>' in files["portfolio/index.html"]
    assert "pbal" not in files["portfolio/journal/index.html"] and pf.HEAD == ""


@pytest.mark.render
@pytest.mark.parametrize("width, first", [(400, "day"), (1280, "week")])
def test_the_period_24h_on_a_phone_7d_on_a_desktop_a_chip_sets_it_the_menu_under_its_button(width, first, monkeypatch):
    from playwright.sync_api import sync_playwright
    monkeypatch.setenv("OI_NETWORK", "testnet")
    with ui.account("0x2e50aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa6ba7", 1):
        _given(monkeypatch, HEAD=pf.head(_portfolio(), OPEN, now_ms=NOW))
        files = {"index.html": ui.shell("Portfolio", "Portfolio", pf.frame("Portfolio", "")), **ui.assets()}
    with sync_playwright() as pw:
        b, p = _page(pw, width, files)
        shown = lambda: [e.get_attribute("data-per") for e in p.locator("[data-per]").all() if e.is_visible()]  # noqa: E731
        assert shown() == [first, first]                                # its change and its curve
        p.click('[data-c="month"]')
        assert shown() == ["month", "month"] and "−$4.10" in p.locator(".pchg[data-per=month]").inner_text()
        if width < 900:                    # Stats, its own button (review of the journeys): the tabs reach the pages
            p.click(".pfmenu.pfstats")
            assert p.locator(".cpop").count() == 1                         # the Stats sheet, opened
            assert p.locator(".cpop .mrow").count() == 0
        else:                                                            # ⋯ is a phone's; the chip opens the account
            assert not p.locator(".pfmenu").is_visible() and p.locator(".achip").is_visible()
        b.close()
