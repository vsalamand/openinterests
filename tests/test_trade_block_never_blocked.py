"""THE TRADE BLOCK IS NEVER BLOCKED BY THE PROFILE NOR BY THE VOLATILITY (Vincent on the UX-P2 screens, 2026-11-10:
« ne pas bloquer l'utilisateur s'il n'a pas rempli son profil de risque, mais lui permettre de le remplir d'un seul
clic » ; « si le calcul de la volatilité n'est pas disponible, il ne faut pas bloquer le trade » ; « on doit pouvoir
changer le leverage »), on the desk's own scene, through to the order the double receives:

- each setting of the risk profile applies when it is set: the max loss caps the risk, the capital the value, the
  drawdown and a volatility read the daily move; none set, the risk typed alone — « Set › » until one is typed;
- the risk profile not complete, « Set my risk » sits left of the Risk line, a link to its first question missing;
- the Leverage line's ▾ chooses 1× up to the asset's maximum on Hyperliquid, sent as chosen; one whose liquidation
  comes before the stop, its button says it."""
from __future__ import annotations

import re
from decimal import Decimal as D

from openinterests.execution import margin as mg
from openinterests.account import profile
from openinterests.orders import quotes
from openinterests.orders import sizing
from tests.test_asset_page import scene
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam
from tests.account_scene import mine

PILL = '<a class="srk" data-back href="/portfolio/risk/set/?from=/asset/avax/">Set my risk</a>'


def _send(s, cycles=3):
    for _ in range(cycles):
        s.tn.cycle(dt=2)


def _no_profile(s):
    (mine(s.root) / "profile.json").unlink()


def test_no_profile_the_risk_says_set_and_the_pill_opens_set_my_risk(tmp_path, sdk_types):
    s = scene(tmp_path)
    _no_profile(s)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    page = s.desk.asset_page("avax", "0")
    #: BESIDE THE STOP (framing 88 §6: no Risk row): the pill, then « Risk › » opening the sheet
    risk = page.split('data-row="stop"><span>Stop</span>')[1].split('<div class="hr')[0]
    assert risk.startswith(f'<b class="hwb">{PILL}<button type="button" class="hat rkhat set" data-sheet="oirisk">Risk<i>›</i>')
    #: its sheet: the amount alone — no max loss, no Profile's amount
    sheet = re.search(r'<template id="oirisk" data-title="Risk">(.*?)</template>', page).group(1)
    assert 'data-max=""' in sheet and "data-rk" not in sheet and 'data-close disabled>Confirm' in sheet
    #: no size yet, nothing to press — never a sentence, never « Set my risk » on the button: « Set a size », as a
    #: signed ticket says it (framing 88, C17)
    assert '<button type="button" class="go" disabled>Set a size</button>' in page and "Set my risk</a></div>" not in page


def test_no_profile_a_risk_typed_sizes_the_order_and_it_is_sent(tmp_path, sdk_types):
    s = scene(tmp_path)
    _no_profile(s)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12", "risk": "100"})
    st = s.desk.asset("AVAX")
    q = st["figures"]["quote"]
    #: 100 / 0.2 = 500 AVAX, $5 100 — no capital to cap it
    assert D(q["qty"]) == D("500") and q["base"] is None and st["why"] is None
    assert s.desk.place("AVAX", q["id"])["ok"]
    _send(s)
    [entry] = s.entries()
    assert D(str(entry["sz"])) == D("500") and D(str(entry["px"])) == D("10.2")


def test_the_free_margin_short_the_button_says_it(tmp_path, sdk_types):
    """No value cap without a capital: the free margin bounds the order — $15 300 at 10× needs $1 530 of the scene's
    $1 000 — and the button says it, never a size to press without its reason."""
    s = scene(tmp_path)
    _no_profile(s)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12", "risk": "300"})
    page = s.desk.asset_page("avax", "0")
    #: SAID UNDER THE SIZE ROW (mock-up 1796555864-7b22, C8, GO of 2026-12-06), « Place order » greyed at its place
    #: NO ⓘ IN THE TICKET (framing 88, C17)
    assert "1500 AVAX" in page and '<span class="szw">Insufficient margin</span>' in page and '<button type="button" class="go" disabled>Place order</button>' in page


def test_without_a_drawdown_the_size_is_the_stop_s_and_the_capital_s_and_the_pill_shows(tmp_path, sdk_types):
    s = scene(tmp_path)
    p = profile.read_profile(s.root)
    assert p is not None and profile.read_max_drawdown(s.root) is not None
    import json
    doc = json.loads((mine(s.root) / "profile.json").read_text())
    doc.pop("max_drawdown_pct")
    (mine(s.root) / "profile.json").write_text(json.dumps(doc))
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    page = s.desk.asset_page("avax", "0")
    #: the scene's max loss $50 at the stop: 250 AVAX
    assert "250 AVAX" in page and PILL in page
    assert re.search(r'data-go="place" data-quote="[0-9a-f]+">Place order', page)          # open, never blocked


def test_a_volatility_not_read_never_blocks_the_order(tmp_path, monkeypatch, sdk_types):
    s = scene(tmp_path)
    monkeypatch.setattr(profile, "_volatility", lambda r, c, now_ms: None)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    q = s.desk.asset("AVAX")["figures"]["quote"]
    assert D(q["qty"]) == D("250")
    assert s.desk.place("AVAX", q["id"])["ok"]
    _send(s)
    [entry] = s.entries()
    assert D(str(entry["sz"])) == D("250")


def test_the_leverage_sheet_goes_to_the_asset_s_maximum_on_hyperliquid(tmp_path, sdk_types):
    """Never a maximum of ours (Vincent, 2026-11-10: « le plus haut, ça vient de la plateforme et ça dépend aussi des
    assets »): AVAX at 40× on the exchange, the sheet goes to 40×; in force, the margin rule's, the highest whose
    liquidation is beyond the stop."""
    s = scene(tmp_path)
    s.tn.book.max_leverage["AVAX"] = 40
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    auto = mg.leverage(D("10.2"), D("10"), 40)
    assert 10 < auto < 40
    page = s.desk.asset_page("avax", "0")
    sheet = re.search(r'<template id="oilev" data-title="Leverage">(.*?)</template>', page).group(1)
    assert f'value="{auto}" data-max="40" data-auto="{auto}"' in sheet and 'type="range" min="1" max="40"' in sheet
    assert f"{auto}× isolated" in page


def test_the_leverage_chosen_is_shown_and_sent_and_the_rule_s_clears_it(tmp_path, sdk_types):
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12", "lev": "3"})
    st = s.desk.asset("AVAX")
    assert st["figures"]["lev"] == 3 and st["figures"]["quote"]["leverage"] == 3
    assert "3× isolated" in s.desk.asset_page("avax", "0")
    assert s.desk.place("AVAX", st["figures"]["quote"]["id"])["ok"]
    _send(s)
    [entry] = s.entries()
    [margin] = s.log("margin")
    assert int(margin["leverage"]) == 3 and D(str(entry["sz"])) == D("250")
    s2 = scene(tmp_path / "again")
    s2.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12", "lev": "3"})
    s2.desk.prepare("AVAX", {"lev": ""})
    assert s2.desk.asset("AVAX")["figures"]["lev"] == 10


def test_a_leverage_whose_liquidation_comes_before_the_stop_its_button_says_it(tmp_path, sdk_types):
    s = scene(tmp_path)
    s.tn.book.max_leverage["AVAX"] = 40
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12", "lev": "40"})
    page = s.desk.asset_page("avax", "0")
    assert "40× isolated" in page and '<button type="button" class="go" disabled>Liquidation before stop</button>' in page
    assert "82.1 AVAX" not in page and "250 AVAX · $2,550" in page                # the figures stay
    assert "quote" not in s.desk.asset("AVAX")["figures"]


def test_the_margin_rule_never_takes_a_leverage_whose_liquidation_is_not_beyond_the_stop():
    #: entry 10, stop 9.5 on a 20× contract: the rule's highest beyond it; one above it asked, refused — never lowered
    top = mg.leverage(D("10"), D("9.5"), 20)
    assert top is not None and top < 20
    assert mg.choose(notional="100", limit="10", stop="9.5", short=False, free="1000", max_leverage=20) == (top, "")
    lev, why = mg.choose(notional="100", limit="10", stop="9.5", short=False, free="1000", max_leverage=20,
                         at_most=top + 1)
    assert lev is None and why.startswith(mg.LIQUIDATION_FIRST)
    assert mg.choose(notional="100", limit="10", stop="9.5", short=False, free="1000", max_leverage=20,
                     at_most=2) == (2, "")


def test_without_a_capital_the_sealed_size_is_the_risk_s_at_the_price_prepared(tmp_path, monkeypatch):
    """No capital to bound the size: the sheet seals the risk's size at the price the trade was prepared at; a book
    moved toward the stop gives a larger one, refused — Confirm again."""
    from openinterests.orders import manual
    from openinterests.ideas import recommendations as recs
    monkeypatch.setattr(profile, "_volatility", lambda r, c, now_ms: None)
    m = manual.build(coin="BTC", direction="long", entry={"kind": "market", "price": "100000"}, stop="99000",
                     target="103000", now_ms=1)
    m["forced_risk_usd"] = "300"
    p = profile.attach(tmp_path, recs.as_plan(m), now_ms=1)
    assert p["risk_budget"]["allocated_usd"] is None and sizing.allocated(p) is None
    #: 300 / (100 000 − 99 000): $30 000 of BTC, no capital to cap it
    assert sizing.size_at(p, D("100000"), 5) == (D("0.3"), "")
    cap = sizing.quantity_cap(p, 5)
    assert cap == D("0.3")
    q, why = quotes.quote(p, book="100000", sz_decimals=5, limit_px="101000", free="1000000", max_leverage=10,
                          sealed_qty=cap)
    assert why == "" and D(q["qty"]) <= cap
    q, why = quotes.quote(p, book="99500", sz_decimals=5, limit_px="101000", free="1000000", max_leverage=10,
                          sealed_qty=cap)
    assert q is None and why.endswith("the price moved toward the stop")
