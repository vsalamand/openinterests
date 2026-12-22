"""PORTFOLIO › RISK AND SET MY RISK, drawn by framing 107 (validated by Vincent on 2026-12-22): « Sizing »'s four rows,
each with its effect in dollars and its « Edit », one dialog for every setting; the size of a trade in exact dollars; Set
my risk's three questions; what is not set or not read said so, never a zero; the desk writes the drawdown and the style."""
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


def _render(root, account=D("978.18")):
    from openinterests.app import portfolio_page
    with portfolio_page.given(VALUE=account):
        return profile_page.render(root, address=None, strategy_dexes=(), now_ms=T)


def _words(html):
    html = re.sub(r"<style.*?</style>|<script.*?</script>|<button type=\"button\" class=\"oii\".*?</button>", " ", html, flags=re.S)
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


def _rows(page):
    """« Sizing »'s rows, their words; and each row's edit, `(which, value)` or None."""
    body = page[page.index('<div class="rkrows">'):]
    rows = [r.split("<aside", 1)[0] for r in body.split('<div class="rkrow">')[1:]]
    edit = [re.search(r'data-edit="(\w+)" data-value="([^"]*)"', r) for r in rows]
    return [_words(r).removesuffix(" Edit") for r in rows], [m and m.groups() for m in edit]


def test_risk_s_rows_say_each_setting_its_effect_and_its_edit(tmp_path):
    _set(tmp_path)
    page = _render(tmp_path)["portfolio/risk/index.html"]
    day = profile.daily_target(D(10000), D(20)).quantize(D("0.01"))
    words, edits = _rows(page)
    assert words[:3] == ["Trading capital $10,000 Account value $978.18 Available to trade N/A "
                         "Above the account value +$9,021.82",
                         f"Max drawdown 20% Daily move ${day}", "Max loss per trade 1% A stop hit loses −$100.00 + fees"]
    assert edits == [("capital", "10000"), ("dd", "20"), ("loss", "1"), ("style", "swing")]
    assert "Set my risk</a>" not in page and "of account" not in page


def test_risk_incomplete_says_not_set_and_set_my_risk_opens_the_first_missing(tmp_path):
    profile.write_profile(tmp_path, "10000", at_ms=T)
    page = _render(tmp_path)["portfolio/risk/index.html"]
    words, edits = _rows(page)
    assert words[1:3] == ["Max drawdown Not set", "Max loss per trade Not set"] and edits[1:3] == [None, None]
    assert 'href="portfolio/risk/set/?q=2&amp;from=/portfolio/risk/">Set my risk</a>' in page
    assert "Size of a trade Risk profile 1 of 3 Set my risk" in _words(page)


def test_an_account_not_read_is_never_a_zero(tmp_path):
    _set(tmp_path)
    page = _render(tmp_path, account=None)["portfolio/risk/index.html"]
    words, _ = _rows(page)
    assert words[0] == "Trading capital $10,000 Account value N/A Available to trade N/A"
    assert 'data-account=""' in page and "$0" not in _words(page)


def test_a_max_loss_in_dollars_keeps_its_amount_and_reopens_as_its_share(tmp_path):
    _set(tmp_path)
    profile.write_risk(tmp_path, "usd", "50", at_ms=T)
    words, edits = _rows(_render(tmp_path)["portfolio/risk/index.html"])
    assert words[2] == "Max loss per trade $50 A stop hit loses −$50.00 + fees" and edits[2] == ("loss", "0.5")


def test_set_my_risk_three_screens_one_figure_each(tmp_path):
    profile.write_profile(tmp_path, "10000", at_ms=T)
    page = _render(tmp_path)["portfolio/risk/set/index.html"]
    assert 'data-first="2"' in page and 'data-account="978.18"' in page and 'data-capital="10000"' in page
    asks = [" ".join(re.sub("<[^>]+>", " ", q).split()) for q in re.findall(r"<h1>(.*?)</h1>", page)]
    assert asks == ["What is your trading capital?", "How far can your trading capital fall from its peak?",
                    "The most you accept to lose on one trade?"]
    assert [w for w in ("1 of 3", "2 of 3", "3 of 3") if w in _words(page)] == ["1 of 3", "2 of 3", "3 of 3"]
    assert 'data-fill="978.18">Account $978.18</button>' in page
    assert re.findall(r'data-fill="([\d.]+)">[\d.]+%', page) == ["10", "20", "30", "0.5", "1", "2"]
    assert re.findall(r'<input name="(\w+)"[^>]*value="([^"]*)"', page) == [("capital", "10000"), ("drawdown", "20"),
                                                                           ("loss", "1")]
    assert "daily move per trade" in page and profile_page.DD_TIP in page and "of account" in page
    #: « daily move »: « swing » keeps one sense on the page's words (S5)
    assert "swing" not in re.sub(r"<script.*?</script>", "", page, flags=re.S).lower()
    #: A PASSAGE (framing 107): no Portfolio tabs above it
    assert len(re.findall("data-save=", re.sub(r"<script.*?</script>", "", page, flags=re.S))) == 3
    assert 'aria-label="Portfolio"' not in page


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


EX = {"coin": "BTC", "vol": D("0.031"), "loss": D("1.90"), "by_loss": D("1.90") / D("0.031"),
      "by_day": D("0.7955") / D("0.031"), "capital": D(190), "value": D("0.7955") / D("0.031")}
FIG = dict(alloc=D(190), dd=D(20), risk={"mode": "pct", "value": D(1)}, account=D("193.45"), free=D("26.33"))


def _limits(now=D(10), last="-16.40"):
    return {"view": {"state": "active", "limits": {"day_loss_pct": now, "trades_per_day": 5}, "capital": D(190),
                     "waiting": {}, "reached": None, "since": None,
                     "last": {"t_ms": T, "ok": True, "day_pnl_usd": last, "day_loss_pct": "8.63", "trades": 0,
                              "realized_usd": "-6.10", "open_usd": "-10.30"},
                     "history": [{"at_ms": T, "day_loss_pct": str(now), "trades_per_day": 5}]},
            "latest": D(250), "notif": True}


def test_the_example_is_exact_dollars_the_smaller_named():
    words = _words(profile_page.risk_page(**FIG, example=EX))
    assert ("Size of a trade BTC, 3.1% daily range From the max loss per trade $61.29 From the daily move $25.66 "
            "Position the smaller of the two $25.66") in words and "≈" not in words
    small = dict(EX, capital=D(20), value=D(20))
    words = _words(profile_page.risk_page(**FIG, example=small))
    assert "From the trading capital $20.00 Position the smallest $20.00" in words


def test_without_btc_s_daily_range_the_example_is_not_read_and_swing_says_no_figure():
    """UNKNOWN is never FLAT: no figure invented; Intraday's « Off » needs no read."""
    page = profile_page.risk_page(**FIG)
    assert "From the max loss per trade N/A From the daily move N/A Position N/A" in _words(page)
    assert _rows(page)[0][3] == "Style Swing"
    assert _rows(profile_page.risk_page(**FIG, style="intraday"))[0][3] == "Style Intraday BTC, target too close Off"


@pytest.mark.parametrize("style, value, row", [(None, "Swing", "under 3.1%"), ("swing", "Swing", "under 3.1%"),
                                               ("intraday", "Intraday", "Off")])
def test_the_style_row_says_its_value_and_g1_s_figure_or_off(style, value, row):
    page = profile_page.risk_page(**FIG, example=EX, style=style)
    words, edits = _rows(page)
    assert words[3] == f"Style {value} BTC, target too close {row}" and edits[3] == ("style", style or "swing")
    assert profile_page.STYLE_TIP in page


def test_every_inline_script_of_risk_and_set_my_risk_runs_under_the_served_policy():
    """The page's policy allows only the inline scripts the served list holds (`policy.scripts`, `page_scripts`), else
    « Edit » opens nothing on the served page (independent review of 5eacd4f6)."""
    from openinterests.app import policy
    figures = {k: v for k, v in FIG.items() if k != "free"}
    for page in (profile_page.risk_page(**FIG), profile_page.risk_page(**FIG, limits=_limits()),
                 profile_page.set_page(**figures)):
        sent = policy.scripts(page)
        bodies = [b for a, b in re.findall(r"<script([^>]*)>(.*?)</script>", page, re.S | re.I)
                  if "src=" not in a and "application/json" not in a]
        assert any("/api/profile/" in b for b in bodies)
        assert [b[:60] for b in bodies if policy._sha(b) not in sent] == []


# -- in a real browser: each « Edit », what it posts, what a refusal says --------------------------------------------

def _open(browser, page, answers, *, width=1280, url="https://oi.test/portfolio/risk/"):
    """`page` served under the product's policy, its script and style files too; each POST kept and answered."""
    import json

    from openinterests.app import policy, ui
    posted, files = [], ui.assets()
    p = browser.new_page(viewport={"width": width, "height": 860})

    def route(r):
        u = r.request.url
        if r.request.method == "POST" and "/api/profile/" in u:
            posted.append((u.split("/api/profile/")[1], json.loads(r.request.post_data)))
            got = answers.pop(0) if answers else {"ok": True}
            if got.get("held") is not None:                            # answered later, by the test
                return got["held"].append(r)
            return r.fulfill(status=200 if got.get("ok") else 400, content_type="application/json", body=json.dumps(got))
        if r.request.resource_type == "document":
            return r.fulfill(status=200, content_type="text/html", body=page,
                             headers={"Content-Security-Policy": policy.scripts(page)})
        name = u.split("/")[-1].split("?")[0]
        if name in files:
            return r.fulfill(status=200, content_type="text/css" if name.endswith("css") else "text/javascript",
                             body=files[name])
        return r.abort()
    p.route(re.compile(r"^(?!about:).*"), route)
    p.goto(url)
    return p, posted


@pytest.mark.render
@pytest.mark.parametrize("which, title, typed, effect, posted", [
    ("capital", "Trading capital", "1,5", "", ("allocated", {"amount": "1.5"})),
    ("dd", "Max drawdown", "30", "Daily move per trade $1.19", ("drawdown", {"value": "30"})),
    ("loss", "Max loss per trade", "2", "A stop hit loses −$3.80", ("risk", {"mode": "pct", "value": "2"})),
    ("day_loss", "Daily loss limit", "6", "Limit $11.40", ("limits", {"which": "day_loss", "value": "6"})),
    #: RAISED: from 00:00 UTC, on the capital in force then
    ("day_loss", "Daily loss limit", "12", "Limit $30.00 From 00:00 UTC", ("limits", {"which": "day_loss", "value": "12"})),
    ("trades", "Trades per day", "6", "From 00:00 UTC", ("limits", {"which": "trades", "value": "6"}))])
def test_each_edit_opens_the_same_dialog_and_posts_what_is_typed(browser, which, title, typed, effect, posted):
    p, sent = _open(browser, profile_page.risk_page(**FIG, example=EX, limits=_limits()), [])
    p.click(f'[data-edit="{which}"]')
    assert p.inner_text(".rkdlg h2") == title
    p.fill(".rkdlg input", "")
    assert p.is_disabled(".rkdlg [data-go]")
    p.fill(".rkdlg input", typed)
    assert " ".join(p.inner_text(".rkdlg .rkeff").split()) == effect
    p.click(".rkdlg [data-go]")
    p.wait_for_selector(".oitoast")                                   # read again from the page, « Saved » said once
    assert sent == [posted] and p.inner_text(".oitoast b") == "Saved" and p.locator(".rkdlg").count() == 0
    p.close()


@pytest.mark.render
def test_a_save_refused_keeps_the_value_and_says_why_until_the_next_key(browser):
    p, sent = _open(browser, profile_page.risk_page(**FIG, limits=_limits()),
                    [{"ok": False, "say": "% up to 100"}, {"ok": False}, {"ok": True}])
    p.click('[data-edit="day_loss"]')
    p.fill(".rkdlg input", "120")
    p.keyboard.press("Enter")
    p.wait_for_function("document.querySelector('.rkdlg .rksay').textContent === '% up to 100'")
    assert p.input_value(".rkdlg input") == "120"
    p.fill(".rkdlg input", "8")
    assert p.inner_text(".rkdlg .rksay") == ""
    p.click(".rkdlg [data-off]")                                      # « Turn off », refused too
    p.wait_for_function("document.querySelector('.rkdlg .rksay').textContent === 'Not saved'")
    assert sent[1] == ("limits", {"which": "day_loss", "value": None})
    #: THE MINUTE'S REFRESH WAITS FOR IT (`ui.LIVE_JS`, `[data-still]`): a typed value is never lost to a reload
    assert p.locator(".rkdlg[data-still]").count() == 1
    p.keyboard.press("Escape")
    assert p.locator(".rkdlg").count() == 0
    p.close()


@pytest.mark.render
def test_the_style_opens_on_the_style_set_and_saves_the_one_pressed(browser):
    p, sent = _open(browser, profile_page.risk_page(**FIG, example=EX), [{"ok": False, "say": "Not saved"}])
    p.click('[data-edit="style"]')
    pressed = lambda: p.eval_on_selector_all(".rkdlg [data-v]", "b => b.map(x => [x.textContent, x.getAttribute('aria-pressed')])")  # noqa: E731,E501
    assert pressed() == [["Swing", "true"], ["Intraday", "false"]]
    assert " ".join(p.inner_text(".rkeff").split()) == "BTC, target too close under 3.1%"
    p.click(".rkdlg [data-v=intraday]")
    assert pressed() == [["Swing", "false"], ["Intraday", "true"]]
    assert " ".join(p.inner_text(".rkeff").split()) == "BTC, target too close Off"
    p.click(".rkdlg [data-go]")
    p.wait_for_function("document.querySelector('.rksay').textContent === 'Not saved'")
    assert sent == [("style", {"value": "intraday"})]
    p.close()


@pytest.mark.render
def test_a_phone_keeps_the_account_value_only_and_saved_never_covers_the_row_edited(browser):
    """Vincent, 2026-11-13, on the phone's free margin and amber line: « on s'en fout de ça, supprime »."""
    p, _sent = _open(browser, profile_page.risk_page(**dict(FIG, alloc=D(250)), example=EX, limits=_limits()), [], width=400)
    text = p.inner_text(".page")
    assert "Account value" in text and "Available to trade" not in text and "Above the account value" not in text
    assert p.evaluate("document.documentElement.scrollWidth") == 400
    p.click('[data-edit="style"]')
    p.click(".rkdlg [data-go]")
    p.wait_for_selector(".oitoast")
    p.wait_for_function("""() => { const t = document.querySelector('.oitoast').getBoundingClientRect(),
      r = document.querySelector('[data-edit="style"]').closest('.rkrow').getBoundingClientRect();
      return r.bottom <= t.top; }""", timeout=3000)
    p.close()


@pytest.mark.render
def test_set_my_risk_says_the_daily_move_as_risk_does_to_the_cent(browser):
    """Scene S-A rehearsal, 2026-11-19: « $0 » on Set my risk, « $0.10 » on Risk — one figure, one rounding."""
    figures = dict(alloc=D(25), dd=D(20), risk=None, account=None)
    p, _sent = _open(browser, profile_page.set_page(**figures), [], url="https://oi.test/portfolio/risk/set/?q=2")
    p.wait_for_selector("[data-q='2']:not([hidden])")
    for capital, dd in (("25", "20"), ("10000", "20"), ("10000", "30"), ("5000", "10")):
        p.evaluate("v => { document.querySelector('input[name=capital]').value = v; }", capital)
        p.fill('input[name="drawdown"]', dd)
        assert p.inner_text("[data-dt]") == profile_page.cents(profile.daily_target(D(capital), D(dd)))
    p.close()


@pytest.mark.render
def test_set_my_risk_goes_back_a_question_refuses_in_place_and_waits_for_a_value(browser):
    figures = dict(alloc=None, dd=None, risk=None, account=D(500))
    p, sent = _open(browser, profile_page.set_page(**figures), [{"ok": True}, {"ok": False, "say": "% up to 100"}],
                    url="https://oi.test/portfolio/risk/set/?from=/portfolio/risk/")
    go = "section:not([hidden]) [data-save]"
    assert p.is_disabled(go) and p.get_attribute("section:not([hidden]) .rkback", "href") == "/portfolio/risk/"
    p.click("section:not([hidden]) [data-fill]")
    assert p.input_value('input[name="capital"]') == "500.00" and not p.is_disabled(go)
    p.click(go)
    p.wait_for_selector("[data-q='2']:not([hidden])")
    p.fill('input[name="drawdown"]', "120")
    p.click(go)
    p.wait_for_function("document.querySelector('[data-q=\"2\"] .rksay').textContent === '% up to 100'")
    p.fill('input[name="drawdown"]', "30")
    assert p.inner_text("[data-q='2'] .rksay") == ""
    p.click("[data-q='2'] .rkback")
    assert p.input_value("section:not([hidden]) input") == "500.00"
    assert [w for w, _b in sent] == ["allocated", "drawdown"] and p.url.endswith("from=/portfolio/risk/")
    p.close()


def _answer(held, body):
    import json
    held.pop().fulfill(status=200 if body.get("ok") else 400, content_type="application/json", body=json.dumps(body))


@pytest.mark.render
@pytest.mark.parametrize("which, typed, sent, say", [
    #: « 10,000 » IS AMBIGUOUS (`typed.plain`): never guessed, sent as typed, the server's refusal said in place
    ("capital", "10,000", {"amount": "10,000"}, "Positive amount only"), ("capital", "0", {"amount": "0"}, "Positive amount only"),
    ("capital", "$10,000", {"amount": "10000"}, ""), ("dd", "1,000", {"value": "1,000"}, "% up to 100"),
    #: A SIGN ALONE IS NEVER SENT EMPTY: an empty limit is « Turn off »
    ("day_loss", "%", {"which": "day_loss", "value": "%"}, "% up to 100")])
def test_a_number_the_server_refuses_is_answered_in_the_dialog(browser, tmp_path, which, typed, sent, say):
    #: what the server's own parser makes of what is sent
    value = sent.get("amount") or sent.get("value")
    if say:
        with pytest.raises(ValueError):
            profile._positive(value, "")
    else:
        assert profile._positive(value, "") == D(10000)
    p, posted = _open(browser, profile_page.risk_page(**FIG, limits=_limits()), [{"ok": False, "say": say or "Not saved"}])
    p.click(f'[data-edit="{which}"]')
    p.fill(".rkdlg input", typed)
    p.click(".rkdlg [data-go]", timeout=3000)
    p.wait_for_function("document.querySelector('.rksay').textContent !== ''")
    assert posted[0][1] == sent and p.inner_text(".rksay") == (say or "Not saved")
    p.close()


@pytest.mark.render
def test_set_my_risk_answers_10_000_with_the_server_s_refusal(browser):
    p, sent = _open(browser, profile_page.set_page(alloc=None, dd=None, risk=None, account=D(500)),
                    [{"ok": False, "say": "Positive amount only"}], url="https://oi.test/portfolio/risk/set/")
    p.fill('input[name="capital"]', "10,000")
    p.click("section:not([hidden]) [data-save]", timeout=3000)
    p.wait_for_function("document.querySelector('.rksay').textContent === 'Positive amount only'")
    assert sent == [("allocated", {"amount": "10,000"})]
    p.close()


@pytest.mark.render
@pytest.mark.parametrize("capital, pct", [("100.50", "1"), ("101.50", "1"), ("190", "5.26"), ("1234.56", "0.35")])
def test_the_dialog_and_the_questions_say_the_row_s_cent(browser, capital, pct):
    """One amount, one rounding (`cents`, half to even): $100.50 at 1 % is $1.00 on the row and in the dialog."""
    figures = dict(alloc=D(capital), dd=D(20), risk={"mode": "pct", "value": D(pct)}, account=D("193.45"))
    page, lim = profile_page.risk_page(**figures), _limits(now=D(pct))
    row = profile_page.cents(D(capital) * D(pct) / 100)
    assert f"A stop hit loses −{row} + fees" in _words(page)
    lim["view"].update(capital=D(capital))
    p, _ = _open(browser, profile_page.risk_page(**figures, limits=lim), [])
    p.click('[data-edit="loss"]')
    assert " ".join(p.inner_text(".rkeff").split()) == f"A stop hit loses −{row}"
    p.keyboard.press("Escape")
    assert f"Limit {pct}% {row}" in _words(p.content())
    p.click('[data-edit="day_loss"]')
    assert " ".join(p.inner_text(".rkeff").split()) == f"Limit {row}"
    p.close()
    p, _ = _open(browser, profile_page.set_page(**figures), [], url="https://oi.test/portfolio/risk/set/?q=3")
    assert p.inner_text("[data-ml]") == row
    p.close()


@pytest.mark.render
def test_a_save_in_flight_locks_the_dialog_and_its_refusal_is_never_lost(browser):
    held = []
    p, sent = _open(browser, profile_page.risk_page(**FIG, limits=_limits()), [{"held": held}, {"held": held}])
    p.click('[data-edit="day_loss"]')
    p.fill(".rkdlg input", "8")
    p.keyboard.press("Enter")
    locked = "[...document.querySelectorAll('.rkdlg input,.rkdlg [data-go],.rkdlg [data-off]')].every(x => x.disabled)"
    p.wait_for_function(locked)
    #: CLOSED BEFORE THE ANSWER, another opened: locked too, one save at a time
    p.keyboard.press("Escape")
    p.click('[data-edit="dd"]')
    assert p.evaluate(locked)
    _answer(held, {"ok": False, "say": "Trading capital not set"})
    p.wait_for_selector(".oitoast.no")
    assert p.inner_text(".oitoast b") == "Trading capital not set" and p.inner_text(".oitoast span") == "Daily loss limit"
    assert p.inner_text(".rkdlg .rksay") == "" and not p.is_disabled(".rkdlg input")
    p.fill(".rkdlg input", "30")
    p.click(".rkdlg [data-go]")
    p.wait_for_function(locked)
    _answer(held, {"ok": False, "say": "Not saved"})
    p.wait_for_function("document.querySelector('.rksay').textContent === 'Not saved'")
    assert not p.is_disabled(".rkdlg [data-go]") and p.input_value(".rkdlg input") == "30" and len(sent) == 2
    p.close()


@pytest.mark.render
def test_set_my_risk_is_locked_while_its_answer_is_saved(browser):
    held = []
    p, sent = _open(browser, profile_page.set_page(alloc=D(190), dd=None, risk=None, account=D(500)), [{"held": held}],
                    url="https://oi.test/portfolio/risk/set/")
    p.click("section:not([hidden]) [data-save]")
    p.wait_for_function("[...document.querySelectorAll('section:not([hidden]) input,section:not([hidden]) button:not(.oii)')]"
                        ".every(x => x.disabled)")
    _answer(held, {"ok": False, "say": "% up to 100"})
    p.wait_for_function("document.querySelector('[data-q=\"2\"] .rksay').textContent === '% up to 100'")
    assert not p.is_disabled("section:not([hidden]) input") and not p.is_disabled("section:not([hidden]) [data-save]")
    p.close()


@pytest.mark.render
@pytest.mark.parametrize("width", [400, 1280])
def test_a_refusal_never_moves_the_field(browser, width):
    """« Un message ne déplace jamais un élément »: the dialog's, and the question's, whose field keeps the keyboard."""
    top = "document.querySelector('.rkfield:not([hidden] *)').getBoundingClientRect().top"
    for page, go in ((profile_page.risk_page(**FIG, limits=_limits()), ".rkdlg [data-go]"),
                     (profile_page.set_page(alloc=None, dd=None, risk=None, account=D(500)), "section:not([hidden]) [data-save]")):
        p, _ = _open(browser, page, [{"ok": False}], width=width)
        if "rkdlg" in go:
            p.click('[data-edit="day_loss"]')
            p.wait_for_timeout(200)                                    # its entrance
        p.fill(".rkfield:visible input", "8")
        before = p.evaluate(top)
        p.click(go)
        p.wait_for_function("[...document.querySelectorAll('.rksay')].some(x => x.textContent === 'Not saved')")
        assert p.evaluate(top) == before and p.evaluate("document.activeElement.tagName") == "INPUT"
        p.close()
