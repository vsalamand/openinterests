"""THE SIZE LINE, EDITABLE (Vincent, 2026-11-19, after a live trade: « ce n'est pas facile de définir le bon Risk pour
arriver à un montant précis de size. Il faudrait pouvoir définir la size » — « ok go »): a size typed in the coin or in
USDC, the risk it gives (size × the distance to the stop at the quote's limit) said as it is typed; kept for this trade,
a risk forced (capital contract R6 §2.2), so the size shown and sent is the size typed, and the loss at the stop stays
within the Profile's max loss; above it, the button says « Max $x ». Size and Risk stay linked: the Risk sheet says the
size its amount gives.
SINCE LOT 4 OF FRAMING 74 (Vincent, 2026-11-27, « ok » on the decision page v3: « la taille d'abord »): the Size sheet
is the ticket's first row itself — its field, its two units, its value beside it with an i « Estimated at the price now » by its name (lot 2: no « ≈ » before a figure), typed in place (`asset_page.size_field`);
its risk said on the ticket's Risk line (`data-rv`); left (Enter, or the field left), it is kept."""
from __future__ import annotations

import re
from decimal import ROUND_DOWN, Decimal as D

import pytest

from openinterests.orders import manual
from openinterests.account import profile
from tests.test_asset_page import Served, browser, scene, text  # noqa: F401 — the browser fixture
from tests.test_portfolio_trade_block import prepared
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam
from tests.account_scene import mine


def sheet(page: str, ident: str) -> str:
    return re.search(rf'<template id="{ident}" data-title="[^"]+">(.*?)</template>', page, re.S).group(1)


def attrs(html: str, ident: str) -> dict:
    tag = re.search(rf'<input id="{ident}"[^>]*>', html).group(0)
    return dict(re.findall(r'data-([a-z0-9]+)="([^"]*)"', tag))


def size_for(typed: str, unit: str, a: dict) -> str:
    """THE PAGE'S ARITHMETIC (`SIZE_JS`), exact: the size typed — in the coin, or USDC at the quote's limit —, rounded
    down to the asset's step: what Confirm sends."""
    step = D(1).scaleb(-int(a["szd"]))
    return format((D(typed) if unit == "coin" else D(typed) / D(a["spx"])).quantize(step, ROUND_DOWN).normalize(), "f")


def test_the_size_line_is_a_field_in_the_coin_with_the_risk_it_gives(tmp_path, monkeypatch, sdk_types):
    s = prepared(tmp_path, monkeypatch)
    page = s.desk.asset_page("avax", "0")
    row = re.search(r'<div class="hr ef szr" data-row="size"><span>Size</span><b class="szf">(.*?)</b></div>', page).group(1)
    a = attrs(row, "oiszi")
    #: THE QUOTE'S LIMIT AND ITS DISTANCE TO THE STOP, the asset's step, the max loss, the trading capital
    assert (a["spx"], a["dist"], a["szd"], a["max"], a["u"], a["cap"]) == ("10.2", "0.2", "2", "100", "coin", "10000")
    #: NEVER `data-px`, A PRICE SHOWN (CI on 5efce855): the live prices wrote it the price and, withdrawn, hid it
    assert "px" not in a and not re.search(r'<input id="oiszi"[^>]* data-px', page)
    assert 'value="82.1"' in row and '<em class="szv">$837</em>' in row
    assert ('<button type="button" class="szu2" data-u="coin" aria-pressed="true">AVAX</button>'
            '<button type="button" class="szu2" data-u="usd" aria-pressed="false">USDC</button>') in row
    #: ITS RISK ON THE TICKET'S RISK LINE, what the page rewrites as a size is typed
    assert '<span data-rv>−$16.42</span>' in page
    #: AND THE RISK SHEET SAYS THE SIZE ITS AMOUNT GIVES, on the same row
    assert '<div class="srow rkd"><span>Size</span><b>82.1 AVAX · $837</b></div>' in sheet(page, "oirisk")
    assert attrs(sheet(page, "oirisk"), "oirk")["dist"] == "0.2"


@pytest.mark.parametrize("typed, unit, shown", [("255", "usd", "25 AVAX · $255"), ("37.379", "coin", "37.37 AVAX"),
                                                ("82.1", "coin", "82.1 AVAX · $837"), ("400", "coin", "400 AVAX")])
def test_a_size_typed_is_the_size_shown_and_quoted(tmp_path, monkeypatch, sdk_types, typed, unit, shown):
    s = prepared(tmp_path, monkeypatch)
    a = attrs(s.desk.asset_page("avax", "0"), "oiszi")
    s.desk.prepare("AVAX", {"size": size_for(typed, unit, a)})
    st = s.desk.asset("AVAX")
    qty = D(shown.split(" ")[0])
    #: THE QUOTE ONE PRESS SENDS CARRIES IT, never one step under (`size_at` rounds the risk's size down)
    assert D(st["figures"]["quote"]["qty"]) == qty == D(st["figures"]["qty"]) and not st.get("why")
    page = s.desk.asset_page("avax", "0")
    assert attrs(page, "oiszi")["v0"] == shown.split(" ")[0]
    assert " · " not in shown or f'<em class="szv">{shown.split(" · ")[1]}</em>' in page
    #: THE LAST OF SIZE AND RISK TYPED HOLDS
    assert manual.draft(s.root, "AVAX").get("risk") is None
    s.desk.prepare("AVAX", {"risk": "10"})
    assert manual.draft(s.root, "AVAX").get("size") is None
    assert attrs(s.desk.asset_page("avax", "0"), "oiszi")["v0"] == "50"


def test_a_market_s_size_typed_stays_as_the_book_moves(tmp_path, monkeypatch, sdk_types):
    """Codex framing (2026-11-19): a risk kept while the price moves is another size — 20 USDC at 10.52 is 1.9 AVAX, the
    same risk near the stop five times more. The size typed is kept; its risk follows the quote."""
    s = prepared(tmp_path, monkeypatch)
    s.desk.prepare("AVAX", {"kind": "market"})
    a = attrs(s.desk.asset_page("avax", "0"), "oiszi")
    q = s.desk.asset("AVAX")["figures"]["quote"]
    #: A MARKET'S SHEET COMPUTES AT ITS QUOTE'S LIMIT, the price its size is sent at
    assert a["spx"] == q["limit_px"] and D(a["dist"]) == abs(D(q["limit_px"]) - D(q["stop"]))
    s.desk.prepare("AVAX", {"size": size_for("200", "usd", a)})
    q = s.desk.asset("AVAX")["figures"]["quote"]
    assert D(q["qty"]) == (D(200) / D(a["spx"])).quantize(D("0.01"), ROUND_DOWN) and D(q["qty"]) * D(q["limit_px"]) <= 200
    for mark in ("10.1", "11.3", "10.03"):
        s.tn.book.marks["AVAX"] = D(mark)
        st = s.desk.asset("AVAX")
        moved = st["figures"]["quote"]
        assert D(moved["qty"]) == D(q["qty"]) and moved["limit_px"] != q["limit_px"], mark
        assert D(moved["risk_usd"]) == (D(moved["qty"]) * abs(D(moved["limit_px"]) - D("10"))).quantize(D("0.01"))


def test_a_size_whose_risk_is_above_the_max_loss_is_refused_at_its_field(tmp_path, monkeypatch, sdk_types):
    s = prepared(tmp_path, monkeypatch)
    s.desk.prepare("AVAX", {"size": "600"})                                     # 600 × 0.2 = $120 > $100
    page = s.desk.asset_page("avax", "0")
    #: SAID UNDER THE SIZE ROW (mock-up 1796555864-7b22, C8, GO of 2026-12-06), « Place order » greyed at its place
    assert '<span class="szw">Max $100</span>' in page and '<button type="button" class="go" disabled>Place order</button>' in page
    #: THE SIZE STAYS REACHABLE TO CORRECT IT, as typed, as Risk
    assert attrs(page, "oiszi")["v0"] == "600" and 'value="600"' in page and 'data-sheet="oirisk"' in page


def test_a_size_above_the_trading_capital_is_refused_never_shrunk_in_silence(tmp_path, monkeypatch, sdk_types):
    s = prepared(tmp_path, monkeypatch)
    profile.write_risk(s.root, "pct", "5", at_ms=1)                              # max loss $500: the capital binds first
    s.desk.prepare("AVAX", {"size": "1000"})                                    # $10,200 > $10,000
    st = s.desk.asset("AVAX")
    assert st["why"] == "Max $10,000" and not (st["figures"] or {}).get("quote")
    page = s.desk.asset_page("avax", "0")
    #: SAID UNDER THE SIZE ROW (mock-up 1796555864-7b22, C8, GO of 2026-12-06), « Place order » greyed at its place
    assert '<span class="szw">Max $10,000</span>' in page and '<button type="button" class="go" disabled>Place order</button>' in page


def test_without_a_risk_set_a_size_typed_sizes_the_order(tmp_path, sdk_types):
    s = scene(tmp_path)
    (mine(s.root) / "profile.json").unlink()                                    # no Profile: no max loss, no capital
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    page = s.desk.asset_page("avax", "0")
    a = attrs(page, "oiszi")
    assert a["v0"] == "" and 'data-sheet="oirisk">Risk<i>' in page
    assert a["spx"] == "10.2" and "cap" not in a
    s.desk.prepare("AVAX", {"size": "5"})
    st = s.desk.asset("AVAX")
    page = s.desk.asset_page("avax", "0")
    assert st["figures"]["quote"]["qty"] in ("5", "5.00") and attrs(page, "oiszi")["v0"] == "5"
    assert '<em class="szv">$51</em>' in page


def test_the_size_typed_is_kept_through_approve_and_every_later_quote(tmp_path, monkeypatch, sdk_types):
    """Codex adversarial (2026-11-19): Approve kept only the risk, and the confirmation's requote divided it by a new
    distance (25 AVAX became 21.52). The record keeps the size; every quote sizes it, its risk at that limit."""
    from openinterests.ideas import recommendations as recs
    from openinterests.orders import sizing
    s = scene(tmp_path)                                                        # max loss $50, capital $10,000
    s.desk.prepare("AVAX", {"kind": "market", "stop": "10", "target": "12", "size": "25"})
    assert D(s.desk.asset("AVAX")["figures"]["quote"]["qty"]) == 25
    assert s.desk.approve_asset("AVAX")["ok"]
    m = manual.live(s.root, "AVAX", s.desk.service._approval_dir)
    assert m["forced_qty"] == "25" and recs.as_plan(m)["forced_qty"] == "25"
    plan = profile.attach(s.root, recs.as_plan(m))
    for limit in ("10.3", "10.605", "11.9"):
        assert sizing.size_at(plan, D(limit), 2) == (D("25.00"), ""), limit
    #: ITS RISK AT A LIMIT FAR FROM THE STOP ABOVE THE MAX LOSS: refused, never a smaller size
    assert sizing.size_at(plan, D("12.1"), 2) == (None, "Max $50")
    #: ITS VALUE ABOVE THE TRADING CAPITAL: refused
    big = dict(plan, forced_qty="990", risk_budget=dict(plan["risk_budget"], max_usd=None))
    assert sizing.size_at(big, D("10.11"), 2) == (None, "Max $10,000")
    assert sizing.size_at(dict(big, forced_qty="980"), D("10.11"), 2) == (D("980.00"), "")
    #: UNDER HYPERLIQUID'S MINIMUM VALUE: refused, as any size
    assert sizing.size_at(dict(plan, forced_qty="0.9"), D("10.3"), 2) == (None, f"the size at $0.27 risk is {sizing.UNDER_MINIMUM}")


@pytest.mark.parametrize("chosen, kept", [({"size": "25"}, {"size": "25"}), ({"risk": "7.5", "lev": "3"},
                                                                             {"risk": "7.5", "lev": 3})])
def test_cancel_before_confirm_gives_back_what_was_chosen_for_this_trade(tmp_path, sdk_types, chosen, kept):
    """Codex adversarial re-pass (2026-11-19): a preparation given back (Cancel before Confirm, an Approve refused) lost
    its typed size — 25 AVAX came back as the Profile's 250 —, its forced risk and its leverage with it."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12", **chosen})
    qty = D(s.desk.asset("AVAX")["figures"]["quote"]["qty"])
    assert s.desk.approve_asset("AVAX")["ok"]
    assert s.desk.cancel_asset("AVAX")["ok"]
    d = manual.draft(s.root, "AVAX")
    assert {k: d.get(k) for k in kept} == kept
    assert D(s.desk.asset("AVAX")["figures"]["quote"]["qty"]) == qty


def _open(p, which):
    p.click(f'[data-sheet="{which}"]')
    p.wait_for_selector(".cpop .rkgo")


def _type(p, value):
    p.fill("#oiszi", value)


@pytest.mark.journey
@pytest.mark.parametrize("width", [400, 1280])
def test_size_typed_risk_follows_and_risk_typed_size_follows(tmp_path, monkeypatch, sdk_types, browser, width):
    s = prepared(tmp_path, monkeypatch)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": width, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.wait_for_selector("#oiszi")
    #: 25 AVAX TYPED IN PLACE: its value beside it, the risk it gives on the Risk line, as it is typed
    _type(p, "25")
    assert p.inner_text("#oiprep .szv") == "$255.00" and p.inner_text("#oiprep [data-rv]") == "−$5.00"
    #: TO THE CENT AS THE QUOTE ROUNDS IT, half to even (at a distance of 0.5): 0.25 AVAX → $0.125 → $0.12; 2.51 AVAX →
    #: $1.255 → $1.26; 2,574.50 AVAX → $1,287.25
    p.evaluate("() => { document.getElementById('oiszi').dataset.hdist = '0.5'; }")
    for typed, said in (("0.25", "−$0.12"), ("2.51", "−$1.26"), ("2574.5", "−$1,287.25")):
        _type(p, typed)
        assert p.inner_text("#oiprep [data-rv]") == said, typed
    p.evaluate("() => { document.getElementById('oiszi').dataset.hdist = '0.2'; }")
    #: A UNIT SWITCHED NEVER CHANGES THE SIZE: 37.37 AVAX → $381.17 → 37.37 AVAX; in USDC the size shown is the one at the price now
    _type(p, "37.37")
    p.click('#oiprep .szu2[data-u="usd"]')
    assert p.input_value("#oiszi") == "381.17" and p.inner_text("#oiprep .szv") == "37.37 AVAX"
    p.click('#oiprep .szu2[data-u="coin"]')
    assert p.input_value("#oiszi") == "37.37" and p.inner_text("#oiprep [data-rv]") == "−$7.47"
    #: $2,601 TYPED IN USDC, LEFT (Enter): the size kept for this trade, the ticket drawn again on it
    p.click('#oiprep .szu2[data-u="usd"]')
    _type(p, "2601")
    p.press("#oiszi", "Enter")
    p.wait_for_function("() => document.getElementById('oiszi').dataset.v0 === '255'")
    assert p.inner_text("#oiprep [data-rv]") == "−$51.00" and manual.draft(s.root, "AVAX")["size"] == "255"
    #: ITS UNIT KEPT ACROSS THE REDRAW (independent review of lot 4, finding 2): still USDC, the size kept said in it
    assert p.input_value("#oiszi") == "2601" and p.get_attribute('#oiprep .szu2[data-u="usd"]', "aria-pressed") == "true"
    #: A SIZE TYPED, NOT KEPT, HOLDS THE BUTTON (finding 1): under the asset's step, or not a number — never the quote
    #: shown before sent beside it
    p.click('#oiprep .szu2[data-u="coin"]')
    assert p.is_enabled("#oiprep .go")
    for bad in ("0.001", "1,234"):
        _type(p, bad)
        p.press("#oiszi", "Enter")
        assert not p.is_enabled("#oiprep .go") and p.input_value("#oiszi") == bad, bad
    _type(p, "255")
    assert p.is_enabled("#oiprep .go")
    #: ABOVE THE MAX LOSS, SAID UNDER THE SIZE ROW (mock-up 1796555864-7b22, C8, GO of 2026-12-06), the field kept as
    #: typed to correct it, the button greyed — never a ticket row added
    _type(p, "600")
    p.press("#oiszi", "Enter")
    p.wait_for_function("() => /Max \\$100/.test((document.querySelector('#oiprep .szx .szw') || {}).textContent || '')")
    assert not p.is_enabled("#oiprep .go") and p.input_value("#oiszi") == "600"
    assert 'class="why"' not in p.inner_html("#oiprep")
    _type(p, "255")
    p.press("#oiszi", "Enter")
    #: THE TICKET DRAWN AGAIN ON 255 KEPT, ITS RISK SHEET WITH IT — never the one drawn after 600 refused, without a
    #: size (full proof of 9a39d679, run 50024887006: « Place order » was already its text, Risk opened before the
    #: redraw, the Profile's 16.42 read): the sheet is drawn with the ticket, its amount waited for, then asserted open
    p.wait_for_function("() => /Place order/.test(document.querySelector('#oiprep .go').textContent)")
    p.wait_for_function("() => { var t = document.getElementById('oirisk'), i = t && t.content.getElementById('oirk');"
                        " return !!i && i.value === '51'; }", timeout=10000)
    #: RISK OPENED AFTER A SIZE TYPED: its amount the size's risk, exact; Confirm unchanged keeps the size
    _open(p, "oirisk")
    assert p.input_value("#oirk") == "51" and p.inner_text(".cpop .rkd b") == "255 AVAX · $2,601"
    p.click(".cpop .rkok")
    p.wait_for_timeout(300)
    assert manual.draft(s.root, "AVAX")["size"] == "255"
    #: RISK TYPED: its sheet says the size it gives; Confirm, the Size field follows
    _open(p, "oirisk")
    p.fill("#oirk", "10")
    assert p.inner_text(".cpop .rkd b") == "50 AVAX · $510"
    p.click(".cpop .rkok")
    p.wait_for_function("() => document.getElementById('oiszi').value === '50'")
    assert p.is_enabled('[data-go="place"]')
    srv.server.shutdown()


def test_a_risk_confirmed_after_a_size_typed_sizes_the_trade_within_the_trading_capital(tmp_path, monkeypatch,
                                                                                         sdk_types):
    """THE CAUSE (Vincent, 2026-12-08, on Mainnet: « je change le risque, je le mets sur 10, et quand je valide, ça reste
    sur 5,67 »): a risk confirmed does clear the size typed (`manual.save_draft`), the risk becomes the size's source;
    the size it gives is then bounded by the trading capital (`sizing.size_at`, R6 §2.2), and the risk shown falls back
    to the capital's at this stop. At a stop 0.05 away, $10,000 buys 980.39 AVAX at 10.2: $49.02 at most."""
    s = prepared(tmp_path, monkeypatch)
    s.desk.prepare("AVAX", {"stop": "10.15"})
    s.desk.prepare("AVAX", {"size": "900"})
    s.desk.prepare("AVAX", {"risk": "60"})
    d, fig = manual.draft(s.root, "AVAX"), s.desk.asset("AVAX")["figures"]
    assert (d.get("size"), d.get("risk")) == (None, "60")
    assert (fig["qty"], fig["risk"]) == ("980.39", "$49.02")


def test_the_ticket_has_no_at_the_stops_after_row_and_reads_no_book_for_it(tmp_path, monkeypatch, sdk_types):
    """Vincent, 2026-12-08, on the ticket: « il faut le supprimer, ça » — « At the stops after » gone from the ticket,
    prepared and confirmed, on every width (one panel); the other positions' book no longer read to say it, at Review
    order either (adversarial review of 8f3b0595, 4): only a strategy's trade card still says it."""
    from openinterests.app import web_decide
    asked = []
    monkeypatch.setattr(web_decide, "stops_after", lambda *a, **k: asked.append(a) or "$-12.00 · 1 without a stop")
    s = prepared(tmp_path, monkeypatch)
    page = s.desk.asset_page("avax", "0")
    assert "At the stops after" not in page and "$-12.00" not in page and not asked
    #: REVIEW ORDER PRESSED ON THE TRADER'S OWN PATH (`test_asset_page._confirmed`'s scene): the panel confirmed
    s = scene(tmp_path / "confirmed")
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    st = s.desk.approve_asset("AVAX")["state"]
    assert st["panel"] == "confirming" and not (st.get("card") or {}).get("after")
    page = s.desk.asset_page("avax")
    assert "At the stops after" not in page and "$-12.00" not in page and not asked


@pytest.mark.journey
@pytest.mark.parametrize("width", [400, 1280])
def test_a_risk_above_the_trading_capital_s_is_said_in_its_sheet_before_confirm(tmp_path, monkeypatch, sdk_types,
                                                                                browser, width):
    """THE RISK SHEET NEVER CONFIRMS A RISK THE SIZE CANNOT CARRY (Vincent, 2026-12-08): a size typed, then a risk the
    trading capital does not allow at this stop: Confirm greyed, its words the most this stop allows, the Size row the
    capital's size and the capital — never a Confirm that changes nothing. Within it, the risk confirmed sizes the
    trade, the size typed cleared, the Size row following the amount as it is typed."""
    s = prepared(tmp_path, monkeypatch)
    s.desk.prepare("AVAX", {"stop": "10.15"})
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": width, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.wait_for_selector("#oiszi")
    _type(p, "900")
    p.press("#oiszi", "Enter")
    p.wait_for_function("() => document.getElementById('oiszi').dataset.v0 === '900'")
    _open(p, "oirisk")
    assert p.input_value("#oirk") == "45"
    p.fill("#oirk", "60")
    #: 980.39 AVAX × 0.05 = $49.0195: the most this stop allows, to the cent as the quote says it
    assert not p.is_enabled(".cpop .rkok") and p.inner_text(".cpop .rkok") == "Max $49.02"
    assert p.inner_text(".cpop .rkd b") == "980.39 AVAX · trading capital $10,000"
    #: THE MAX LOSS'S CHIP ($100) TOO: the capital's bound is the lower here
    p.click('.cpop [data-rk="$100"]')
    assert not p.is_enabled(".cpop .rkok") and p.inner_text(".cpop .rkok") == "Max $49.02"
    #: AN AMOUNT THE QUOTE WOULD SAY AS IT IS NEVER GREYED (adversarial review of 8f3b0595, 2): $49.02 is the capital's
    #: size's risk to the cent; a cent more is not
    p.fill("#oirk", "49.03")
    assert not p.is_enabled(".cpop .rkok") and p.inner_text(".cpop .rkok") == "Max $49.02"
    p.fill("#oirk", "49.02")
    assert p.is_enabled(".cpop .rkok") and p.inner_text(".cpop .rkok") == "Confirm"
    p.fill("#oirk", "40")
    assert p.is_enabled(".cpop .rkok") and p.inner_text(".cpop .rkok") == "Confirm"
    assert p.inner_text(".cpop .rkd b") == "800 AVAX · $8,160"
    p.click(".cpop .rkok")
    p.wait_for_function("() => document.getElementById('oiszi').value === '800'")
    d = manual.draft(s.root, "AVAX")
    assert (d.get("size"), d.get("risk")) == (None, "40") and p.inner_text("#oiprep [data-rv]") == "−$40.00"
    srv.server.shutdown()


@pytest.mark.journey
@pytest.mark.parametrize("width", [400, 1280])
def test_a_risk_kept_above_the_bound_is_said_as_its_sheet_opens_and_the_profile_s_amount_is_never_refused(
        tmp_path, monkeypatch, sdk_types, browser, width):
    """Adversarial review of 8f3b0595, 1 and 2: a risk confirmed earlier, then above what the trading capital carries at
    the stop moved since, is said as the sheet OPENS (Confirm greyed, « Max »), never only once something is typed;
    the Profile's own amount (`risk_auto`, rounded to the cent) is always accepted, its chip and typed alike: it gives
    the sizing back to the Profile."""
    s = prepared(tmp_path, monkeypatch, vol=None)            # the Profile's size the capital's: 980.39 AVAX, $49.02
    s.desk.prepare("AVAX", {"stop": "10.15", "risk": "40"})
    s.desk.prepare("AVAX", {"stop": "10.17"})                # 40 / 0.03 = 1,333 AVAX: above the capital's 980.39
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": width, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.wait_for_selector("#oiszi")
    _open(p, "oirisk")
    assert p.input_value("#oirk") == "40"
    assert not p.is_enabled(".cpop .rkok") and p.inner_text(".cpop .rkok") == "Max $29.41"
    assert p.inner_text(".cpop .rkd b") == "980.39 AVAX · trading capital $10,000"
    #: THE PROFILE'S AMOUNT, $29.41 at this stop (980.39 × 0.03 = 29.4117): accepted, chip and typed
    p.click('.cpop [data-rk="$29.41"]')
    assert p.is_enabled(".cpop .rkok") and p.inner_text(".cpop .rkok") == "Confirm"
    p.fill("#oirk", "29.41")
    assert p.is_enabled(".cpop .rkok")
    p.click(".cpop .rkok")
    for _ in range(30):                                     # the Profile's amount: the risk typed cleared
        if manual.draft(s.root, "AVAX").get("risk") is None:
            break
        p.wait_for_timeout(100)
    assert manual.draft(s.root, "AVAX").get("risk") is None
    srv.server.shutdown()


def test_a_confirmed_risk_the_capital_lowers_later_is_said_on_the_ticket_s_risk_line(tmp_path, monkeypatch,
                                                                                     sdk_types):
    """Adversarial review of 8f3b0595, 3: a risk confirmed within the bound, then the stop moved closer (or the price
    away): the size the capital allows is less than the risk asks, at each quote. The ticket's Risk line says it in
    place, never a row added; within the bound, nothing said. A trading capital of $5,000: its size, 490.19 AVAX at 10.2,
    quoted within the $1,000 available at 10×."""
    from tests.test_portfolio_trade_block import T
    s = prepared(tmp_path, monkeypatch)
    profile.write_profile(s.root, "5000", at_ms=T)
    s.desk.prepare("AVAX", {"stop": "10.1", "risk": "40"})      # 40 / 0.1 = 400 AVAX, within the capital's 490.19
    within = s.desk.asset_page("avax", "0")
    assert "<span data-rv>−$40.00</span>" in within and "· max<" not in within
    s.desk.prepare("AVAX", {"stop": "10.15"})                   # 40 / 0.05 = 800 AVAX: the capital's 490.19
    st = s.desk.asset("AVAX")
    fig = st["figures"]
    assert (fig["quote"]["qty"], fig["risk"]) == ("490.19", "$24.51") and not st.get("why")
    page = s.desk.asset_page("avax", "0")
    #: « max » beside the risk beside the Stop (framing 88 §6: no Risk row); no ⓘ in the ticket (C17)
    assert "<span data-rv>−$24.51 · max</span>" in page
    assert "<span>Stop</span>" in page and "Max at this stop" not in page
    panel = lambda x: x.split('id="oiprep"')[1].split('<div class="bact">')[0]  # noqa: E731
    assert panel(page).count('class="hr') == panel(within).count('class="hr')


@pytest.mark.journey
def test_a_long_size_never_squeezes_its_field_out_of_sight(tmp_path, monkeypatch, sdk_types, browser):
    """CI on 005e5b57 (Linux's wider font, twice): 2,574.5 AVAX typed, its value « ≈ $26,259.90 » beside it took the row
    and the field, `min-width: 0`, shrank to nothing — hidden while being typed in. The field keeps its room; the value
    gives way."""
    s = prepared(tmp_path, monkeypatch)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.wait_for_selector("#oiszi")
    _type(p, "987654321.12")
    assert p.evaluate("document.getElementById('oiszi').getBoundingClientRect().width") >= 48
    _type(p, "37.37")
    assert p.input_value("#oiszi") == "37.37"
