"""THE TRADE BLOCK ON THE PROFILE (Portfolio mandate rev. 3 §1.6), on the desk's own scene: Risk ▾ opens its sheet —
the Profile's amount and the max loss; the button names what blocks; paused or unread, the trade's RR and leverage stay;
its page carries the account's chip and the risk dot, as every page of the render."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D

from openinterests.account import profile
from openinterests.execution import trader
from tests.test_asset_page import scene
from tests.test_wiring_frontier import sdk_types  # noqa: F401
from tests.account_scene import mine

T = 1_794_300_000_000


def prepared(tmp_path, monkeypatch, vol="0.05"):
    s = scene(tmp_path)
    profile.write_profile(s.root, "10000", at_ms=T)
    profile.write_max_drawdown(s.root, "20", at_ms=T)
    profile.write_risk(s.root, "pct", "1", at_ms=T)
    monkeypatch.setattr(profile, "_volatility", lambda r, c, now_ms: None if vol is None else D(vol))
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    return s


def panel(page):
    return page.split('id="oiprep"')[1].split('<div class="bact">')[0]


def test_the_size_on_the_profile_and_risk_s_sheet(tmp_path, monkeypatch, sdk_types):
    s = prepared(tmp_path, monkeypatch)
    page = s.desk.asset_page("avax", "0")
    #: 41.87 / (10.2 × 5 %) = 82.09… → 82.1 AVAX at 2 decimals' 0.1 step; its risk 82.1 × 0.2
    assert "82.1 AVAX · $837" in page and '<button type="button" class="hat rkhat" data-sheet="oirisk"' in page
    sheet = re.search(r'<template id="oirisk" data-title="Risk">(.*?)</template>', page).group(1)
    assert 'data-rk="$16.42">$16.42</button>' in sheet and 'data-rk="$100">$100</button>' in sheet
    assert 'data-max="100"' in sheet


def test_a_forced_risk_sizes_and_above_the_max_its_sheet_stays_reachable(tmp_path, monkeypatch, sdk_types):
    s = prepared(tmp_path, monkeypatch)
    s.desk.prepare("AVAX", {"risk": "40"})
    assert "200 AVAX" in s.desk.asset_page("avax", "0")                       # 40 / 0.2, under the capital's 980
    s.desk.prepare("AVAX", {"risk": "150"})
    page = s.desk.asset_page("avax", "0")
    #: SAID UNDER THE SIZE ROW (mock-up 1796555864-7b22, C8, GO of 2026-12-06), « Place order » greyed at its place
    assert '<span class="szw">Max $100</span>' in page and '<button type="button" class="go" disabled>Place order</button>' in page and 'data-sheet="oirisk"' in page


def test_no_volatility_the_order_is_sized_and_open(tmp_path, monkeypatch, sdk_types):
    page = prepared(tmp_path, monkeypatch, vol=None).desk.asset_page("avax", "0")
    #: 100 / 0.2 = 500, under the capital's 980: the daily move does not bound it (Vincent, 2026-11-10)
    assert "500 AVAX" in panel(page) and "10× isolated" in panel(page) and "Volatility unavailable" not in page
    assert re.search(r'data-go="place" data-quote="[0-9a-f]+">Place order', page)


def test_paused_the_button_says_it_the_rr_and_the_leverage_stay(tmp_path, monkeypatch, sdk_types):
    s = prepared(tmp_path, monkeypatch)
    real = trader.read_state
    monkeypatch.setattr(trader, "read_state", lambda r, now: dict(real(r, now) or {}, open=False))
    page = s.desk.asset_page("avax", "0")
    assert '<button type="button" class="go" disabled>New orders paused</button>' in page
    assert "9.0" in panel(page) and "10× isolated" in panel(page)


def test_without_a_drawdown_set_my_risk_left_of_risk_and_the_page_s_account_chip_dotted(tmp_path, monkeypatch, sdk_types):
    s = prepared(tmp_path, monkeypatch)
    doc = json.loads((mine(s.root) / "profile.json").read_text())
    doc.pop("max_drawdown_pct")
    (mine(s.root) / "profile.json").write_text(json.dumps(doc))
    page = s.desk.asset_page("avax", "0")
    #: BESIDE THE STOP, BEFORE ITS RISK (framing 88 §6: no Risk row)
    assert '<a class="srk" data-back href="/portfolio/risk/set/?from=/asset/avax/">Set my risk</a><button type="button" class="hat rkhat" ' \
           'data-sheet="oirisk"' in page and '<a class="go"' not in page
    #: THE ACCOUNT CHIP OPENS THE ACCOUNT MENU (framing 61, N3), DOTTED while the risk profile is to set
    assert 'class="achip" data-sheet="oiacct"' in page and 'class="odot"' in page


def test_a_max_loss_set_in_dollars_reopens_as_its_share_of_the_capital(tmp_path):
    from openinterests.app import profile_page
    page = profile_page.set_page(alloc=D("500"), dd=D("20"), risk={"mode": "usd", "value": "5"}, account=None)
    assert '<input name="loss" inputmode="decimal" autocomplete="off" value="1">' in page
