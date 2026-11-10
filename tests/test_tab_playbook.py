"""TWO TABS, MARKETS AND PORTFOLIO (Portfolio mandate §1.1, lot A): the phone's bottom bar Markets · Search · Portfolio,
the desktop's top bar Markets · Portfolio with the search icon; no account menu — « Testnet » a label at the top right;
Positions, the Journal, Capital and risk and the Playbook are Portfolio's views."""
import re

from openinterests.research.momentum_breakout import ui


def test_two_tabs_on_the_desktop_three_on_the_phone_s_bottom_bar():
    assert [label for label, _ in ui.TABS] == ["Markets", "Portfolio"]
    page = ui.shell("Markets", "Markets", "", network="Testnet")
    tabs = re.search(r'<nav class="tabs">(.*?)</nav>', page).group(1)
    desk = re.search(r'<nav class="desk">(.*?)</nav>', page).group(1)
    assert re.findall(r'href="([^"]+)">', desk) == ["index.html", "portfolio/"]
    assert re.findall(r'href="([^"]+)"><svg', tabs) == ["index.html", "search.html", "portfolio/"]
    assert re.findall(r"</svg>(\w+)</a>", tabs) == ["Markets", "Search", "Portfolio"]
    for gone in ("Playbook", "Performance", "Positions", "Journal", "acctm", "Capital and risk"):
        assert gone not in page


def test_the_search_page_lights_search_on_the_phone_and_markets_on_the_desktop():
    page = ui.shell("Search", "Search", "", network="Testnet")
    assert '<a class="on" href="search.html"><svg' in page
    assert '<a class="on" href="index.html">Markets</a>' in page


def test_testnet_is_a_label_at_the_top_right_then_the_account_chip():
    with ui.account("0x2e50aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa6ba7", 3):
        page = ui.shell("Portfolio", "Portfolio", "", network="Testnet")
    top = re.search(r'<div class="top">(.*?)</div>', page).group(1)
    assert (top.index('class="iconbtn nsearch"') < top.index('<span class="netl">Testnet</span>')
            < top.index('class="achip" data-sheet="oiacct">0x2e50…6ba7 ▾</button>'))
    menu = re.search(r'<template id="oiacct" data-title="0x2e50…6ba7 · Testnet">(.*?)</template>', page).group(1)
    assert re.findall(r'href="([^"]+)">([^<]+)<', menu) == [
        ("portfolio/risk/", "Risk"), ("portfolio/journal/", "Trade journal"), ("portfolio/playbook/", "Playbook"),
        ("portfolio/settings/", "Settings")]
    assert "<details" not in page and "odot" not in top


def test_a_risk_profile_to_set_dots_the_chip_and_risk_never_on_a_guess():
    addr = "0x2e50aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa6ba7"
    with ui.account(addr, 1):
        page = ui.shell("Portfolio", "Portfolio", "", network="Testnet")
    assert page.count('class="odot"') == 2                      # the chip, and Risk in its menu
    assert re.search(r'href="portfolio/risk/">Risk<i class="odot"', page)
    for steps in (3, None):                                      # complete, or unread: no dot
        with ui.account(addr, steps):
            assert "odot" not in ui.shell("Portfolio", "Portfolio", "", network="Testnet")


def test_no_account_read_no_chip_and_mainnet_names_no_network(monkeypatch):
    from openinterests.research.momentum_breakout import network as net
    assert "achip" not in ui.shell("Markets", "Markets", "", network="Testnet")
    monkeypatch.setattr(net, "shown", lambda: None)                  # Mainnet: no network is ever named
    with ui.account("0x2e50aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa6ba7", 3):
        page = ui.shell("Markets", "Markets", "")
    assert 'data-title="0x2e50…6ba7"' in page and "Mainnet" not in page


def test_the_info_button_and_the_sheet_are_one_component():
    i = ui.info("from 8 Nov 15:54 to 9 Nov 17:46")
    assert 'class="oii"' in i and 'data-tip="from 8 Nov 15:54 to 9 Nov 17:46"' in i
    t = ui.sheet("oiset", "Settings", "<div class=\"srow\">x</div>")
    assert t == '<template id="oiset" data-title="Settings"><div class="srow">x</div></template>'
    js = ui.assets()[ui.SCRIPT_FILE]
    assert js.count("window.oiUI=") == 1 and 'closest(".oii,[data-sheet]")' in js


def test_the_strategies_pages_keep_their_own_title():
    from openinterests.research.strategies import pages
    import inspect
    src = inspect.getsource(pages)
    assert 'ui.shell("Playbook", "Portfolio", portfolio_page.frame("Playbook", ' in src
