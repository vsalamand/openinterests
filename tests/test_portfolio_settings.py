"""PORTFOLIO'S SETTINGS (Portfolio mandate §1.11, lot A): the ⚙ after « Testnet » in the top bar of Portfolio's views —
and only there — opens one sheet titled « Settings »: Account (short address), Perps, Spot, Usable (what Hyperliquid
lets withdraw: each perp DEX's `withdrawable` summed), Network « Testnet » as a label, Notifications ›. An unread
account says « Unknown », never 0; on Mainnet no network is named."""
from __future__ import annotations

import re

from openinterests.research.momentum_breakout import portfolio_page as pf, profile, ui
from tests.test_momentum_profile import ADDR, NOW, fake_info


def rows(sheet: str) -> list:
    return re.findall(r'class="srow"[^>]*><span>([^<]+)</span><b>([^<]*)</b>', sheet)


def test_the_sheet_says_the_account_its_balances_and_the_network(tmp_path):
    acct = profile.account(tmp_path, ADDR, dexes={"xyz"}, now_ms=NOW,
                           post=fake_info(main=("65.96", "54.04"), dexes={"xyz": ("908164.16", "908176.08")}, spot="899"))
    sheet = pf.settings(acct, ADDR, network="Testnet")
    assert sheet.startswith('<template id="oiset" data-title="Settings">')
    #: Perps 65.96 + 908,164.16; Usable 54.04 + 908,176.08 — six figures, as read
    assert rows(sheet) == [("Account", "0x2e50…6ba7"), ("Perps", "$908,230.12"), ("Spot", "$899.00"),
                           ("Usable", "$908,230.12"), ("Network", "Testnet"), ("Notifications", "›")]
    assert '<a class="srow" href="profile/notifications/">' in sheet


def test_an_unread_account_is_unknown_never_zero(tmp_path):
    acct = profile.account(tmp_path, ADDR, dexes=(), now_ms=NOW, post=fake_info(fail="clearinghouseState"))
    sheet = pf.settings(acct, ADDR, network="Testnet")
    assert [v for k, v in rows(sheet) if k in ("Perps", "Spot", "Usable")] == ["Unknown"] * 3 and "$0" not in sheet
    assert ("Account", "Unknown") in rows(pf.settings({"ok": False, "read": None}, None, network="Testnet"))


def test_on_mainnet_no_network_is_named():
    sheet = pf.settings({"ok": False, "read": None}, ADDR, network=None)
    assert "Network" not in sheet and "Mainnet" not in sheet


def test_the_gear_is_on_portfolio_s_views_only_and_opens_the_sheet(tmp_path):
    with pf.scope(tmp_path, ADDR, now_ms=NOW, dexes={"xyz"}, read=lambda b: [], post=fake_info()):
        view = pf.page("Positions", "")
        markets = ui.shell("Markets", "Markets", "")
    top = re.search(r'<div class="top">(.*?)</div>', view).group(1)
    assert top.index('<span class="netl">Testnet</span>') < top.index('data-sheet="oiset"')
    assert '<template id="oiset" data-title="Settings">' in view and "$81.03" in view
    assert "gear" not in markets and "oiset" not in markets
    assert "gear" not in pf.page("Positions", "")                                 # outside a render: none


def test_the_settings_read_the_account_once_with_risk_s_dexes(tmp_path):
    from openinterests.research.momentum_breakout import profile_page
    post = fake_info()
    with pf.scope(tmp_path, ADDR, now_ms=NOW, dexes={"xyz"}, read=lambda b: [], post=post):
        profile_page.render(tmp_path, address=ADDR, strategy_dexes={"xyz"}, now_ms=NOW)
    profile.account(tmp_path, ADDR, dexes={"xyz"}, now_ms=NOW + 60_000, post=post)
    assert sum(1 for b in post.calls if b["type"] == "spotClearinghouseState") == 1
