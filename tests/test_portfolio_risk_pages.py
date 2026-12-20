"""PORTFOLIO › RISK AND SET MY RISK (Portfolio mandate rev. 3 §1.5, the v9 mockups, the GPT review's precisions): three
lines — the trading capital, the tolerated drawdown and its daily swing with its ⓘ (« a tolerance, not a limit »), the
max loss and its share of the account —, each reopening its question; Set my risk's three screens, one figure each, the
product's chips, the amounts each answer gives; the desk writes the drawdown."""
from __future__ import annotations

import re
from decimal import Decimal as D

import pytest

from openinterests.account import profile
from openinterests.app import profile_page, web_decide
from tests.test_asset_page import browser  # noqa: F401 — the fixture

T = 1_794_300_000_000


def _set(root):
    profile.write_profile(root, "10000", at_ms=T)
    profile.write_max_drawdown(root, "20", at_ms=T)
    profile.write_risk(root, "pct", "1", at_ms=T)


def _render(root, account=D("978.18"), monkeypatch=None):
    from openinterests.app import portfolio_page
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
    assert "daily move per trade" in page and profile_page.DD_TIP in page and "of account" in page
    #: « daily move »: « swing » keeps one sense on the page's words (S5)
    assert "swing" not in re.sub(r"<script.*?</script>", "", page, flags=re.S).lower()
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


# -- the Profile's style (epic-pre-order-review S5, PO-REQ-82; framing 99-pre-order-review-s5, Vincent 2026-12-20) -----

def _desk(root):
    class Desk:
        service = type("S", (), {"_momentum": root})()
        clock = staticmethod(lambda: T / 1000)
    return Desk()


def test_the_style_is_swing_or_intraday_dated_alone_and_nothing_else_is_written(tmp_path):
    _set(tmp_path)
    assert profile.read_style(tmp_path) is None                                    # Swing until set, said by the page
    code, body = web_decide.Desk.set_style(_desk(tmp_path), "intraday")
    assert (code, body) == (200, {"ok": True, "style": "intraday"}) and profile.read_style(tmp_path) == "intraday"
    doc = profile.to_write(tmp_path)
    assert doc["style_at"] and doc["allocated_usd"] == "10000" and doc["max_drawdown_pct"] == "20"
    for bad in ("Intraday", "scalp", "", None, 1):
        assert web_decide.Desk.set_style(_desk(tmp_path), bad)[0] == 400
    assert profile.read_style(tmp_path) == "intraday"
    #: A PROFILE THAT DOES NOT READ: never written over (`_not_saved`)
    profile.profile_path(tmp_path).write_text("{")
    assert web_decide.Desk.set_style(_desk(tmp_path), "swing") == (503, {"ok": False, "say": "Not saved"})
    assert profile.profile_path(tmp_path).read_text() == "{"


EX = {"coin": "BTC", "vol": D("0.031"), "loss": D(10), "by_loss": D(10) / D("0.031"), "by_day": D(1351),
      "capital": D(10000), "value": D(10) / D("0.031")}


def _cards(page, part):
    """The card labels of the computer's grid (`rkd`) or the phone's cards (`rkp`), in order, one list per grid/card."""
    a = page.index(f'<div class="{part}">')
    b = page.index('<div class="rkp">') if part == "rkd" else page.index("</div></div></div><nav", a)
    body = page[a:b]
    if part == "rkd":
        return [re.findall(r'<div class="rkh"><span>([^<]+)', g) for g in body.split('<div class="rkgrid')[1:]]
    return [re.findall(r'<div class="pset[^"]*"><span>([^<]+)', c) for c in body.split('<div class="psets pcard')[1:]]


def _limits():
    return {"view": {"state": "active", "limits": {"day_loss_pct": D(2), "trades_per_day": 5}, "capital": D(10000),
                     "waiting": {}, "reached": None, "since": None,
                     "last": {"t_ms": T, "ok": True, "day_pnl_usd": "-10.00", "day_loss_pct": "0.10", "trades": 1,
                              "realized_usd": "-10.00", "open_usd": "0.00"},
                     "history": [{"at_ms": T, "day_loss_pct": "2", "trades_per_day": 5}]},
            "latest": D(10000), "notif": True}


def test_the_style_card_third_on_the_day_limits_row_alone_without_them_after_the_limits_on_a_phone():
    figures = dict(alloc=D(10000), dd=D(20), risk={"mode": "usd", "value": D(10)}, account=D("10144.50"),
                   free=D("9732.50"), example=EX)
    page = profile_page.risk_page(**figures, limits=_limits())
    assert _cards(page, "rkd") == [["Trading capital", "Max drawdown", "Max loss per trade"],
                                   ["Daily loss limit", "Trades per day", "Style"]]
    assert [c[0] for c in _cards(page, "rkp")] == ["Trading capital", "Daily loss limit", "Trades per day", "Style",
                                                   "A stop hit loses"]
    alone = profile_page.risk_page(**figures)
    assert _cards(alone, "rkd") == [["Trading capital", "Max drawdown", "Max loss per trade", "Style"]]
    assert [c[0] for c in _cards(alone, "rkp")] == ["Trading capital", "Style", "A stop hit loses"]
    #: EVERY ACCOUNT HAS THE EDIT BUTTON'S AND THE SHEET'S CSS, and the sheet's script
    for p in (page, alone):
        assert "button.rked{" in p and ".psheet.pstyle" in p and "/api/profile/style" in p


@pytest.mark.parametrize("style, value, row", [(None, "Swing", "under 3.1%"), ("swing", "Swing", "under 3.1%"),
                                               ("intraday", "Intraday", "Off")])
def test_the_style_card_says_its_value_and_g1_s_figure_or_off(style, value, row):
    page = profile_page.risk_page(alloc=D(10000), dd=D(20), risk={"mode": "usd", "value": D(10)}, account=None,
                                  example=EX, style=style)
    words = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<style>.*?</style>|<script.*?</script>", "", page,
                                                              flags=re.S)))
    assert f"Style Edit {value} BTC, target too close {row}" in words                        # the computer's card
    assert f"Style {value} › BTC, target too close {row}" in words                           # the phone's card
    assert page.count('data-tip="Swing flags a target under the daily range"') == 2
    assert f'data-style="{style or "swing"}"' in page
    assert "$41.87 daily move" in words and "From the daily move" in words and "daily swing" not in words


def test_without_btc_s_daily_range_no_figure_on_swing_off_on_intraday():
    """UNKNOWN is never FLAT: no example read, no « under » invented; Intraday's « Off » needs no read."""
    figures = dict(alloc=D(10000), dd=D(20), risk={"mode": "usd", "value": D(10)}, account=None)
    assert "target too close" not in profile_page.risk_page(**figures)
    assert profile_page.risk_page(**figures, style="intraday").count(">Off<") == 2


def test_every_inline_script_of_risk_runs_under_the_served_policy():
    """The page's policy allows only the inline scripts the served list holds (`policy.scripts`, `page_scripts`): the
    Style sheet's script listed, else « Edit » opens nothing on the served page (independent review of 5eacd4f6)."""
    from openinterests.app import policy
    figures = dict(alloc=D(10000), dd=D(20), risk={"mode": "usd", "value": D(10)}, account=None, example=EX)
    for page in (profile_page.risk_page(**figures), profile_page.risk_page(**figures, limits=_limits())):
        sent = policy.scripts(page)
        bodies = [b for a, b in re.findall(r"<script([^>]*)>(.*?)</script>", page, re.S | re.I)
                  if "src=" not in a and "application/json" not in a]
        assert any("/api/profile/style" in b for b in bodies)
        assert [b[:60] for b in bodies if policy._sha(b) not in sent] == []


@pytest.mark.render
def test_the_style_sheet_opens_on_the_style_set_and_saves_the_one_pressed(tmp_path, browser):
    """« Edit » opens the served sheet, « Style », Swing pressed; Intraday pressed then « Save » posts it, once — the
    page served with the policy the product sends (`policy.scripts`), so a script it does not allow opens nothing."""
    from openinterests.app import policy
    page = profile_page.risk_page(alloc=D(10000), dd=D(20), risk={"mode": "usd", "value": D(10)}, account=None,
                                  example=EX)
    posted = []
    p = browser.new_page(viewport={"width": 1280, "height": 900})

    def route(r):
        if r.request.url == "https://oi.test/portfolio/risk/":
            return r.fulfill(status=200, content_type="text/html", body=page,
                             headers={"Content-Security-Policy": policy.scripts(page)})
        if r.request.url.endswith("/api/profile/style"):
            posted.append(r.request.post_data)
            return r.fulfill(status=400, content_type="application/json", body='{"ok":false,"say":"Not saved"}')
        return r.abort()
    p.route(re.compile(r"^(?!about:).*"), route)
    p.goto("https://oi.test/portfolio/risk/")
    p.click(".rkd button.rked[data-style]")
    assert p.inner_text(".psheet.pstyle h3") == "Style"
    pressed = lambda: p.eval_on_selector_all(".pstyle .nseg button", "b => b.map(x => [x.textContent, x.getAttribute('aria-pressed')])")  # noqa: E731,E501
    assert pressed() == [["Swing", "true"], ["Intraday", "false"]]
    p.click(".pstyle .nseg button >> text=Intraday")
    assert pressed() == [["Swing", "false"], ["Intraday", "true"]]
    p.click(".pstyle .pgo")
    p.wait_for_function("document.querySelector('.pstyle .psay').textContent === 'Not saved'")
    assert posted == ['{"value":"intraday"}']
    p.close()


@pytest.mark.render
def test_set_my_risk_says_the_daily_move_as_risk_does_to_the_cent(tmp_path, browser):
    """Scene S-A rehearsal, 2026-11-19: 20 % of $25 said « $0 daily move per trade » on Set my risk's step 2, « $0.10
    daily move » on Risk — one figure, one rounding: Risk's, to the cent, its decimals only when it has some."""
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
