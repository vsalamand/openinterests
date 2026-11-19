"""PORTFOLIO › RISK AND SET MY RISK (Portfolio mandate rev. 3 §1.5, the v9 mockups, the GPT review's precisions): three
lines — the trading capital, the tolerated drawdown and its daily swing with its ⓘ (« a tolerance, not a limit »), the
max loss and its share of the account —, each reopening its question; Set my risk's three screens, one figure each, the
product's chips, the amounts each answer gives; the desk writes the drawdown."""
from __future__ import annotations

import re
from decimal import Decimal as D

import pytest

from openinterests.account import profile
from openinterests.research.momentum_breakout import profile_page, web_decide
from tests.test_asset_page import browser  # noqa: F401 — the fixture

T = 1_794_300_000_000


def _set(root):
    profile.write_profile(root, "10000", at_ms=T)
    profile.write_max_drawdown(root, "20", at_ms=T)
    profile.write_risk(root, "pct", "1", at_ms=T)


def _render(root, account=D("978.18"), monkeypatch=None):
    from openinterests.research.momentum_breakout import portfolio_page
    with portfolio_page.given(VALUE=account):
        return profile_page.render(root, address=None, strategy_dexes=(), now_ms=T)


def test_risk_three_lines_their_amounts_the_tolerance_tip_and_the_share_of_the_account(tmp_path, monkeypatch):
    _set(tmp_path)
    page = _render(tmp_path, monkeypatch=monkeypatch)["portfolio/risk/index.html"]
    rows = re.findall(r'<div class="pset rk"><span>([^<]+)(?:<button[^>]*data-tip="([^"]+)"[^>]*>.*?</button>)?</span>'
                      r'<a href="([^"]+)"><b>([^<]+)</b><i>›</i>(?:<small>([^<]+)</small>)?</a></div>', page)
    #: A PHONE'S LINES (framing 61, N2): the max drawdown's daily move to the cent, the max loss without the share of the
    #: account — the account's value has its own line
    day = profile.daily_target(D(10000), D(20)).quantize(D("0.01"))
    assert rows == [("Trading capital", "", "portfolio/risk/set/?q=1&amp;from=/portfolio/risk/", "$10,000", ""),
                    ("Max drawdown", profile_page.DD_TIP, "portfolio/risk/set/?q=2&amp;from=/portfolio/risk/", f"20% · ${day}/day", ""),
                    ("Max loss per trade", "", "portfolio/risk/set/?q=3&amp;from=/portfolio/risk/", "1% · $100", "")]
    assert '<div class="pset"><span>Account value</span><b>$978.18</b></div>' in page
    assert "Set my risk</a>" not in page and "Usable" not in page and "of account" not in page


def test_risk_incomplete_says_dashes_and_set_my_risk_opens_the_first_missing(tmp_path, monkeypatch):
    profile.write_profile(tmp_path, "10000", at_ms=T)
    page = _render(tmp_path, monkeypatch=monkeypatch)["portfolio/risk/index.html"]
    #: the drawdown and the max loss not set (the phone's lines; the free margin is the desktop card's)
    assert page.count("<b>—</b>") == 2 and 'href="portfolio/risk/set/?q=2&amp;from=/portfolio/risk/">Set my risk</a>' in page


def test_without_the_account_no_share_said(tmp_path, monkeypatch):
    _set(tmp_path)
    page = _render(tmp_path, account=None, monkeypatch=monkeypatch)["portfolio/risk/index.html"]
    assert "of account" not in page and "1% · $100" in page and "<span>Account value</span><b>—</b>" in page


def test_set_my_risk_three_screens_one_figure_each(tmp_path, monkeypatch):
    profile.write_profile(tmp_path, "10000", at_ms=T)
    page = _render(tmp_path, monkeypatch=monkeypatch)["portfolio/risk/set/index.html"]
    assert 'data-first="2"' in page and 'data-account="978.18"' in page and 'data-capital="10000"' in page
    steps = re.findall(r'<div class="mrstep">Set my risk · (\d) of 3</div><div class="mrq">([^<]+)</div>', page)
    assert steps == [("1", "What is your trading capital?"), ("2", "How far can your trading capital fall from its peak?"),
                     ("3", "The most you accept to lose on one trade?")]
    assert 'data-fill="978.18" data-for="capital">Account $978.18</button>' in page
    assert re.findall(r'data-fill="([\d.]+)" data-for="drawdown"( class=on)?', page) == [
        ("10", ""), ("20", " class=on"), ("30", "")]
    assert re.findall(r'data-fill="([\d.]+)" data-for="loss"( class=on)?', page) == [("0.5", ""), ("1", " class=on"),
                                                                                    ("2", "")]
    assert "daily swing per trade" in page and profile_page.DD_TIP in page and "of account" in page
    assert page.count('class="btn go" data-save=') == 3 and ">Save</button>" in page and '<nav class="tabs">' not in page
    #: the amounts in the page's words: capital × drawdown ÷ 2.5 ÷ √365, the loss and its share
    assert "c*dd/100/2.5/Math.sqrt(365)" in page and "/api/profile/drawdown" in page


def test_the_desk_writes_the_drawdown_and_refuses_what_is_not_a_percentage(tmp_path):
    class Desk:
        service = type("S", (), {"_momentum": tmp_path})()
        clock = staticmethod(lambda: T / 1000)
    d = Desk()
    code, body = web_decide.Desk.set_drawdown(d, "20")
    assert code == 200 and body["max_drawdown_pct"] == "20" and profile.read_max_drawdown(tmp_path) == D("20")
    assert web_decide.Desk.set_drawdown(d, "120")[0] == 400 and profile.read_max_drawdown(tmp_path) == D("20")


@pytest.mark.render
def test_set_my_risk_says_the_daily_swing_as_risk_does_to_the_cent(tmp_path, browser):
    """Scene S-A rehearsal, 2026-11-19: 20 % of $25 said « $0 daily swing per trade » on Set my risk's step 2, « $0.10
    daily swing » on Risk — one figure, one rounding: Risk's, to the cent, its decimals only when it has some."""
    profile.write_profile(tmp_path, "25", at_ms=T)
    profile.write_max_drawdown(tmp_path, "20", at_ms=T)
    page = _render(tmp_path)["portfolio/risk/set/index.html"]
    p = browser.new_page()
    p.route(re.compile(r"^(?!about:).*"), lambda r: r.abort())
    p.set_content(page)
    p.evaluate("document.querySelectorAll('[data-q]').forEach(s => { s.hidden = false; })")
    shown = lambda: p.inner_text("[data-dt]")                                             # noqa: E731
    assert shown() == profile_page._set_usd(profile.daily_target(D(25), D(20))) == "$0.10"
    for capital, dd in (("10000", "20"), ("10000", "30"), ("5000", "10")):
        p.fill('input[name="capital"]', capital)
        p.fill('input[name="drawdown"]', dd)
        assert shown() == profile_page._set_usd(profile.daily_target(D(capital), D(dd)))
    p.close()
