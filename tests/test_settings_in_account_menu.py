"""SETTINGS IN THE ACCOUNT MENU, NO LONGER A TAB OF PORTFOLIO (Vincent, 2026-11-20: « Settings devrait être plutôt dans
le menu du profil dans le corner droit, plutôt que dans Portfolio »): one place — the account menu's row leads to it;
Portfolio's tabs and its phone menu no longer name it; its page and Notifications' draw no Portfolio tab."""
from __future__ import annotations

import re

from openinterests.app import notifications_page, portfolio_page, profile_page, ui

ADDR = "0x" + "ab" * 20


def _menu(page: str) -> str:
    return re.search(r'<template id="oiacct" data-title="Account">(.*?)</template>', page).group(1)


def test_the_account_menu_leads_to_settings_before_sign_out():
    with ui.account(ADDR, 3):
        menu = _menu(ui.shell("Markets", "Markets", "", network="Testnet"))
    assert '<a class="srow aset" href="portfolio/settings/"><span>Settings</span></a>' in menu
    #: ITS COPY CLOSES IT; no chevron, no label (framing 107)
    assert re.search(rf'data-copy="{ADDR}" data-close><svg.*?</svg>Copy</button>', menu) and "›" not in menu and "Address" not in menu


def test_portfolio_s_tabs_and_phone_menu_no_longer_name_settings():
    assert "Settings" not in dict(portfolio_page.PAGES)
    assert "Settings" not in portfolio_page.nav("Portfolio")


def test_settings_and_notifications_draw_no_portfolio_tab():
    with ui.account(ADDR, 3):
        settings = profile_page.settings_page(address=ADDR, notifications=True)
        notes = notifications_page.page(prefs={"mode": "off", "times": [], "days": []})
    for page in (settings, notes):
        assert 'class="btabs pnav"' not in page
    assert '<h1>Settings</h1>' in settings
    assert 'href="portfolio/settings/"' in notes          # its way back to Settings
