"""THE ACCOUNT'S PAGES DRAWN FOR A DESKTOP (Vincent, 2026-11-10: « oui » to pages, never a window over another): Risk,
Set my risk and Notifications one column of Notifications' width, Risk and Settings on the page's width (framing 61,
N2); Set my risk's Continue under its field; Notifications in Settings' frame, « ‹ Back » and its title."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.app import portfolio_page, profile_page, ui
from openinterests.app import notifications_page


def test_risk_is_on_the_page_s_width_under_the_tabs_settings_in_its_column():
    """Framing 61, N2: Risk on the page's width; Settings one column of 480 (framing 107)."""
    risk = profile_page.risk_page(alloc=D(500), dd=D(50), risk={"mode": "pct", "value": D(1)}, account=None)
    settings = profile_page.settings_page(address=None)
    #: PORTFOLIO'S TABS, NEVER A WAY BACK OF ITS OWN (Vincent, UX-I2: « fais comme sur pump.fun ou Hyperliquid »)
    #: PORTFOLIO'S TABS, ONE PLACE ON EVERY PAGE (review of the journeys): before the page's column, never inside it
    assert portfolio_page.nav("Risk") + '<div class="pfo pfr">' in risk and "‹ Back" not in risk
    assert '<div class="acol"><div class="atop"><h1>Settings</h1>' in settings and "oacct" not in risk + settings


def test_set_my_risk_is_a_passage_with_its_back_arrow_never_portfolio_s_tabs():
    """Framing 107: one question a screen, a back arrow in place of the tabs."""
    page = profile_page.set_page(alloc=None, dd=None, risk=None, account=None)
    assert '<a class="rkback" href="portfolio/risk/" aria-label="Back">' in page
    assert 'class="btabs pnav"' not in page and "‹ Back" not in page


def test_notifications_is_in_settings_frame_never_a_round_button_of_its_own():
    #: ONE FOLLOW SETTING (Vincent, 2026-11-14): the page takes the preference alone, no strategy list
    page = notifications_page.page(prefs={"mode": "close", "times": [], "days": []})
    #: SETTINGS, THE ACCOUNT MENU'S (Vincent, 2026-11-20): its way back to it, no Portfolio tab
    assert '<a href="portfolio/settings/" aria-label="Back to Settings">' in page and "<h1>Notifications</h1>" in page
    assert 'class="btabs pnav"' not in page
    assert 'class="backbtn"' not in page
