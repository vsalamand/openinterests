"""PLAYBOOK LIVES IN THE ACCOUNT MENU (manual trade process mandate §1.6, lot 0): four tabs — Markets, Positions,
Journal, Performance — and Playbook beside Capital and risk and Notifications; its address, its pages, versions and
history unchanged (Vincent, 2026-10-27, « Juste l'onglet »: « strategy » stays everywhere else)."""
import re

from openinterests.research.momentum_breakout import ui


def test_four_tabs_and_no_playbook_tab():
    assert [label for label, _ in ui.TABS] == ["Markets", "Positions", "Journal", "Performance"]
    page = ui.shell("Markets", "Markets", "")
    tabs = re.search(r'<nav class="tabs">(.*?)</nav>', page).group(1)
    desk = re.search(r'<nav class="desk">(.*?)</nav>', page).group(1)
    assert tabs.count("<a ") == 4 and desk.count("<a ") == 4
    assert "Playbook" not in tabs and "Playbook" not in desk


def test_playbook_is_in_the_account_menu_after_capital_and_notifications():
    for network in ("Testnet", None):
        menu = ui.account_menu(network)
        links = re.findall(r'<a href="([^"]+)">([^<]+)</a>', menu)
        assert links == [("profile/capital/", "Capital and risk"), ("profile/notifications/", "Notifications"),
                         ("strategies/", "Playbook")]


def test_the_strategies_pages_keep_their_own_title():
    from openinterests.research.strategies import pages
    import inspect
    src = inspect.getsource(pages)
    assert 'ui.shell("Strategies", "Playbook", body)' in src
