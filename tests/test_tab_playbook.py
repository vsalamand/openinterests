"""THREE TABS, PLAYBOOK IN THE ACCOUNT MENU (manual trade process mandate, revision 6, §0quinquies.6, lot 0): Markets,
Positions, Journal — the Performance page removed (Vincent, 2026-11-02: « elle est nulle et inutilisable »), its
former address sent on to the Journal — and Playbook beside Capital and risk and Notifications; its address, its
pages, versions and history unchanged (Vincent, 2026-10-27, « Juste l'onglet »: « strategy » stays everywhere else)."""
import re

from openinterests.research.momentum_breakout import ui


def test_three_tabs_and_no_playbook_nor_performance_tab():
    assert [label for label, _ in ui.TABS] == ["Markets", "Positions", "Journal"]
    page = ui.shell("Markets", "Markets", "")
    tabs = re.search(r'<nav class="tabs">(.*?)</nav>', page).group(1)
    desk = re.search(r'<nav class="desk">(.*?)</nav>', page).group(1)
    assert tabs.count("<a ") == 3 and desk.count("<a ") == 3
    for gone in ("Playbook", "Performance", "performance.html"):
        assert gone not in tabs and gone not in desk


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
