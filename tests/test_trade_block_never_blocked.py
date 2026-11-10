"""THE TRADE BLOCK IS NEVER BLOCKED BY THE PROFILE NOR BY THE VOLATILITY (Vincent on the UX-P2 screens, 2026-11-10:
« ne pas bloquer l'utilisateur s'il n'a pas rempli son profil de risque, mais lui permettre de le remplir d'un seul
clic » ; « si le calcul de la volatilité n'est pas disponible, il ne faut pas bloquer le trade » ; « on doit pouvoir
changer le leverage »), on the desk's own scene, through to the order the double receives:

- each setting of the risk profile applies when it is set: the max loss caps the risk, the capital the value, the
  drawdown and a volatility read the daily move; none set, the risk typed alone — « Set › » until one is typed;
- the risk profile not complete, « Set my risk » sits left of the Risk line, a link to its first question missing;
- the Leverage line's ▾ chooses 1× up to the margin rule's, sent as chosen; never above the rule's."""
from __future__ import annotations

import re
from decimal import Decimal as D

from openinterests.research.momentum_breakout import margin as mg, profile, quotes, testnet as tn
from tests.test_asset_page import scene
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

PILL = '<a class="srk" href="/portfolio/risk/set/">Set my risk</a>'


def _send(s, cycles=3):
    for _ in range(cycles):
        s.tn.cycle(dt=2)


def _no_profile(s):
    (s.root / "profile.json").unlink()


def test_no_profile_the_risk_says_set_and_the_pill_opens_set_my_risk(tmp_path, sdk_types):
    s = scene(tmp_path)
    _no_profile(s)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    page = s.desk.asset_page("avax", "0")
    risk = page.split("<span>Risk</span>")[1].split('<div class="hr')[0]
    assert risk.startswith(f'<b class="rkrow">{PILL}<button type="button" class="set" data-sheet="oirisk">Set<i>›</i>')
    #: its sheet: the amount alone — no max loss, no Profile's amount
    sheet = re.search(r'<template id="oirisk" data-title="Risk">(.*?)</template>', page).group(1)
    assert 'data-max=""' in sheet and "data-rk" not in sheet and 'data-close disabled>Confirm' in sheet
    #: no size yet, nothing to press — never a sentence, never « Set my risk » on the button
    assert '<button type="button" class="go" disabled>Place order</button>' in page and "Set my risk</a></div>" not in page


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
    assert "1500 AVAX" in page and '<button type="button" class="go" disabled>Insufficient margin</button>' in page


def test_without_a_drawdown_the_size_is_the_stop_s_and_the_capital_s_and_the_pill_shows(tmp_path, sdk_types):
    s = scene(tmp_path)
    p = profile.read_profile(s.root)
    assert p is not None and profile.read_max_drawdown(s.root) is not None
    import json
    doc = json.loads((s.root / "profile.json").read_text())
    doc.pop("max_drawdown_pct")
    (s.root / "profile.json").write_text(json.dumps(doc))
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


def test_the_leverage_chosen_is_shown_and_sent_and_the_rule_s_clears_it(tmp_path, sdk_types):
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    page = s.desk.asset_page("avax", "0")
    sheet = re.search(r'<template id="oilev" data-title="Leverage">(.*?)</template>', page).group(1)
    #: 10× down to 1×, the rule's in force and marked — choosing it clears the choice
    assert re.findall(r">(\d+)×</button>", sheet) == [str(n) for n in range(10, 0, -1)]
    assert '<button type="button" class="lvc on" data-lv="" data-close>10×</button>' in sheet
    s.desk.prepare("AVAX", {"lev": "3"})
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


def test_a_leverage_chosen_never_goes_above_the_rule_s():
    #: entry 10, stop 9.5: 10× would liquidate before the stop — the rule's highest beyond it, whatever is asked
    top = mg.leverage(D("10"), D("9.5"), 20)
    assert top is not None and top < 20
    assert mg.choose(notional="100", limit="10", stop="9.5", short=False, free="1000", max_leverage=20,
                     at_most=50) == (top, "")
    assert mg.choose(notional="100", limit="10", stop="9.5", short=False, free="1000", max_leverage=20,
                     at_most=2) == (2, "")


def test_without_a_capital_the_sealed_size_is_the_risk_s_at_the_price_prepared(tmp_path, monkeypatch):
    """No capital to bound the size: the sheet seals the risk's size at the price the trade was prepared at; a book
    moved toward the stop gives a larger one, refused — Confirm again."""
    from openinterests.research import manual, recommendations as recs
    monkeypatch.setattr(profile, "_volatility", lambda r, c, now_ms: None)
    m = manual.build(coin="BTC", direction="long", entry={"kind": "market", "price": "100000"}, stop="99000",
                     target="103000", now_ms=1)
    m["forced_risk_usd"] = "300"
    p = profile.attach(tmp_path, recs.as_plan(m), now_ms=1)
    assert p["risk_budget"]["allocated_usd"] is None and tn.allocated(p) is None
    #: 300 / (100 000 − 99 000): $30 000 of BTC, no capital to cap it
    assert tn.size_at(p, D("100000"), 5) == (D("0.3"), "")
    cap = tn.quantity_cap(p, 5)
    assert cap == D("0.3")
    q, why = quotes.quote(p, book="100000", sz_decimals=5, limit_px="101000", free="1000000", max_leverage=10,
                          sealed_qty=cap)
    assert why == "" and D(q["qty"]) <= cap
    q, why = quotes.quote(p, book="99500", sz_decimals=5, limit_px="101000", free="1000000", max_leverage=10,
                          sealed_qty=cap)
    assert q is None and why.endswith("the price moved toward the stop")
