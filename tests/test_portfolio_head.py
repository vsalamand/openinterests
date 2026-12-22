"""PORTFOLIO'S HEAD (Portfolio mandate rev. 3 §1.2, the v9 mockups): the value and ⋯ on its line; each period's change
with a ⓘ giving its bounds; the pill while new orders are paused or unknown; the risk profile's card while it is not
complete; the periods 24H · 7D · 30D · ALL; each period's curve. Unread or stale: every figure loading, blurred, the
pill — never 0, never a former value that looks current."""
from __future__ import annotations

import json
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
ADDR = "0x2e50aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa6ba7"


def test_the_value_and_each_period_s_change_with_its_bounds_then_the_points_of_its_curves():
    html = pf.head(_portfolio(), now_ms=NOW)
    assert '<b class="pbal">$978.18</b>' in html
    assert re.findall(r'<span class="pchg" data-per="(\w+)"><b class="(\w*)">([^<]+)</b>', html) == [
        ("day", "pos", "+$13.22"), ("week", "pos", "+$26.99"), ("month", "neg", "−$4.10"), ("allTime", "", "$0.00")]
    assert html.count('class="oii"') == 4 and 'data-tip="P&amp;L of the period\n9 Nov 09:40 to 10 Nov 09:40"' in html
    assert re.findall(r'data-c="(\w+)">(\w+)<', html) == [("day", "24h"), ("week", "7d"), ("month", "30d"), ("allTime", "All")]
    points = json.loads(re.search(r'id="oipfc">(.*?)</script>', html).group(1))
    assert list(points) == ["day", "week", "month", "allTime"] and points["day"]["value"][-1] == [NOW, 978.18]
    assert points["month"]["pnl"] == [[NOW - 720 * H, 0.0], [NOW, -4.1]]
    assert "oi-sk" not in html and "Data delayed" not in html


def test_a_period_s_change_not_read_is_never_zero():
    doc = _portfolio()
    doc["periods"]["month"].pop("pnlHistory")
    html = pf.head(doc, now_ms=NOW)
    assert '<span class="pchg" data-per="month"><b class="na">N/A</b></span>' in html and "+$26.99" in html


def test_the_risk_profile_to_set_on_the_alert_line_and_its_tab():
    with ui.account(ADDR, 1):
        html = pf.frame("Portfolio", "")
    assert 'href="portfolio/risk/">Risk<i class="odot"' in html
    [card] = re.findall(r'<a class="rkal jnal" href="portfolio/risk/set/">.*?</a>', html)
    assert "Risk profile<i>1 of 3</i>" in card and "Set my risk" in card


@pytest.mark.parametrize("steps", [3, None])
def test_no_line_and_no_dot_when_the_profile_is_complete_or_unread(steps):
    with ui.account(ADDR, steps):
        html = pf.frame("Portfolio", "")
    assert 'class="rkal jnal"' not in html and "odot" not in pf.nav("Portfolio")


@pytest.mark.parametrize("state", [None, {"open": False}, {}])
def test_the_line_unless_the_trader_says_new_orders_open(state):
    assert pf.account_line(state) == "New orders paused" and pf.account_line(OPEN) == ""
    with ui.account(ADDR, 1), pf.given(LINE=pf.account_line(state)):          # it stands alone, before the profile's
        html = pf.frame("Portfolio", "")
    assert html.count('class="rkal jnal"') == 1 and "<span>New orders paused</span>" in html


@pytest.mark.usefixtures("r7")                 # R7's pause, pinned (tests/conftest.py)
@pytest.mark.parametrize("portfolio, late", [(None, False), (_portfolio(at_ms=NOW - pf.STALE_MS - 1), True),
                                             ({"periods": {}, "at_ms": NOW}, False)])
def test_unread_or_stale_every_figure_loading_never_a_former_value(portfolio, late):
    html = pf.head(portfolio, now_ms=NOW)
    assert "$" not in html and "oipfc" not in html
    assert html.count("oi-sk") == 2 and '<div class="pfc wt"></div>' in html       # the value, the change; the curve
    assert ('<span class="pflate" role="status">Data delayed</span>' in html) is late
    assert pf.account_line(OPEN, known=pf._known(portfolio, NOW)) == "New orders paused" and 'data-c="day"' in html


def test_money_reads_as_hyperliquid_s():
    assert pf._usd(D("1234.5")) == "$1,234.50" and pf._usd(D("-6.155"), sign=True) == "−$6.16"
    assert pf._usd(D("0"), sign=True) == "$0.00" and pf._usd(D("13.224"), sign=True) == "+$13.22"


def test_the_live_render_s_portfolio_carries_the_head(tmp_path, monkeypatch):
    from openinterests.account import history as account_history
    from openinterests.app import pages
    monkeypatch.setattr(account_history, "portfolio", lambda *a, **k: _portfolio())
    monkeypatch.setattr(pages, "trader_account", lambda root: "0x2e50aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa6ba7")
    files = pages.render_live(tmp_path, [], rendered_ms=NOW)
    assert '<b class="pbal">$978.18</b>' in files["portfolio/index.html"]
    assert "pbal" not in files["portfolio/journal/index.html"] and pf.HEAD == ""


@pytest.mark.render
@pytest.mark.parametrize("width", [400, 1280])
def test_a_period_sets_the_change_and_the_curve_and_the_address_the_p_and_l_its_own(width, monkeypatch):
    from playwright.sync_api import sync_playwright
    monkeypatch.setenv("OI_NETWORK", "testnet")
    with ui.account(ADDR, 3):
        _given(monkeypatch, HEAD=pf.head(_portfolio(), now_ms=NOW), NOW_MS=NOW)
        files = {"index.html": ui.shell("Portfolio", "Portfolio", pf.frame("Portfolio", "")), **ui.assets()}
    with sync_playwright() as pw:
        b, p = _page(pw, width, files)
        change = lambda: [e.inner_text().strip() for e in p.locator(".pchg").all() if e.is_visible()]           # noqa: E731
        assert change() == ["+$26.99"] and p.locator('[data-c="week"]').get_attribute("aria-pressed") == "true"
        assert p.locator(".pfc svg").is_visible() and p.url == SITE
        line = p.locator(".pfc svg").inner_html()
        p.click('[data-c="month"]')
        assert change() == ["−$4.10"] and p.url == SITE + "?per=30d"
        p.click('button[data-pfm="pnl"]')
        assert "curve=pnl" in p.url and p.locator(".pfc svg").inner_html() != line
        assert p.locator(".pbal").is_visible() is False and p.locator('button[data-pfm="pnl"]').get_attribute("aria-pressed") == "true"
        p.reload()
        assert change() == ["−$4.10"] and p.locator('button[data-pfm="pnl"]').get_attribute("aria-pressed") == "true"
        p.click('[data-c="week"]')
        p.click('button[data-pfm="value"]')
        assert p.url == SITE and p.locator(".pbal").inner_text() == "$978.18"
        b.close()
