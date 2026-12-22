"""THREE TABS, HOME · MARKETS · PORTFOLIO (lot H1, D7; formerly Markets · Watchlist · Portfolio, framing 61, S1 and N1;
Vincent 2026-11-18; formerly two, Portfolio mandate §1.1): the same
three in the desktop's top bar and the phone's bottom bar; Search a field with its shortcut on a desktop, an icon in the
phone's top bar (N4); the account chip opens the account menu — the address to copy and the network —, never Portfolio,
already in the bar (N3); « Testnet » no longer a label of the bar; Positions, the Journal, Risk and the Playbook are
Portfolio's tabs."""
import re

from openinterests.app import ui

ADDR = "0x2e50aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa6ba7"


def test_three_tabs_home_markets_portfolio_in_both_bars():
    """Lot H1 (D7: « Home, Markets, Portfolio »; RETRAIT-SURFACES: the Watchlist out of the bar)."""
    assert [label for label, _ in ui.TABS] == ["Home", "Markets", "Portfolio"]
    page = ui.shell("Markets", "Markets", "", network="Testnet")
    tabs = re.search(r'<nav class="tabs">(.*?)</nav>', page).group(1)
    desk = re.search(r'<nav class="desk">(.*?)</nav>', page).group(1)
    assert re.findall(r'href="([^"]+)">', desk) == ["home/", "markets/", "portfolio/"]
    assert re.findall(r'>(\w+)</a>', desk) == ["Home", "Markets", "Portfolio"]
    assert re.findall(r'href="([^"]+)"><svg', tabs) == ["home/", "markets/", "portfolio/"]
    assert re.findall(r"</svg>(\w+)</a>", tabs) == ["Home", "Markets", "Portfolio"]
    assert "Watchlist" not in tabs + desk
    #: NO TAB OF THESE (the account's positions are the top bar's button since framing 74, lot 1: its sheet's title)
    bars = tabs + desk
    for gone in ("Playbook", "Performance", "Positions", "Journal", "acctm", "Capital and risk"):
        assert gone not in bars
    assert "Playbook" not in page and "Capital and risk" not in page


def test_search_stays_reachable_on_every_page_and_lights_markets():
    """On a phone Search left the bottom bar for the Watchlist: its icon is in the top bar of every page, a detail page's
    too; its page lights Markets in both bars."""
    for page in (ui.shell("Markets", "Markets", ""), ui.shell("BTC", "Markets", "", tabs=False),
                 ui.shell("Portfolio", "Portfolio", "")):
        top = re.search(r'<div class="top">(.*?)</div><template id="oipos"', page).group(1)
        assert '<a class="sfind" href="search.html" data-palette aria-label="Search"' in top
        assert "<kbd>⌘K</kbd>" in top
    page = ui.shell("Search", "Search", "", network="Testnet")
    assert '<a class="on" aria-current="page" href="markets/"><svg' in page and (
        '<a class="on" aria-current="page" href="markets/">Markets</a>' in page)


def test_the_phone_s_bar_names_its_page_unless_the_page_has_its_own_title():
    assert '<b class="ttl">Portfolio</b>' in ui.shell("Portfolio", "Portfolio", "")
    assert 'class="ttl"' not in ui.shell("Watchlist", "Watchlist", "", heading=False)
    assert 'class="ttl"' not in ui.shell("BTC", "Markets", "", tabs=False)


def test_the_script_remembers_the_home_tab_for_an_asset_s_page():
    """The tab remembered for an asset's page reads the tab's word: an asset opened from the Home lights the Home (lot
    H1); the Watchlist's word no longer a tab remembered."""
    js = ui.assets()[ui.SCRIPT_FILE]
    assert 'here==="Home"||here==="Markets"||here==="Portfolio"' in js and 'here==="Watchlist"' not in js
    assert '"Strategies"' not in js


def test_the_chip_opens_the_account_menu_never_portfolio_and_the_network_lives_there():
    with ui.account(ADDR, 3):
        page = ui.shell("Portfolio", "Portfolio", "", network="Testnet")
    top = re.search(r'<div class="top">(.*?)<div class="page', page).group(1)
    chip = re.search(r'<button type="button" class="achip"[^>]*>', top).group(0)
    assert 'data-sheet="oiacct"' in chip and "href" not in chip
    assert 'class="achip" href' not in page and "netl" not in page
    assert top.index('class="sfind"') < top.index('class="achip"')
    menu = re.search(r'<template id="oiacct" data-title="Account">(.*?)</template>', page).group(1)
    assert "<span>0x2e50…6ba7</span>" in menu and f'data-copy="{ADDR}"' in menu
    assert '<span>Network</span><b class="anet">Testnet</b>' in menu
    assert "portfolio/" not in menu.replace('href="portfolio/settings/"', "")   # no link to Portfolio; Settings' only
    assert "<details" not in page and "odot" not in top


def test_a_risk_profile_to_set_dots_the_chip_and_risk_never_on_a_guess():
    with ui.account(ADDR, 1):
        page = ui.shell("Portfolio", "Portfolio", "", network="Testnet")
    assert page.count('class="odot"') == 2      # the chip and its menu's « Set my risk » (framing 107); Risk's tab its own
    assert re.search(r'class="achip"[^>]*><span class="aad">0x2e50…6ba7</span><svg class="aic"[^>]*>.*?</svg>'
                     r'<i class="odot"', page)
    for steps in (3, None):                                      # complete, or unread: no dot
        with ui.account(ADDR, steps):
            assert "odot" not in ui.shell("Portfolio", "Portfolio", "", network="Testnet")


def test_no_account_read_no_chip_and_mainnet_names_no_network(monkeypatch):
    from openinterests.execution import network as net
    assert "achip" not in ui.shell("Markets", "Markets", "", network="Testnet")
    monkeypatch.setattr(net, "shown", lambda: None)                  # Mainnet: no network is ever named
    with ui.account(ADDR, 3):
        page = ui.shell("Markets", "Markets", "")
    assert ">0x2e50…6ba7<" in page and "Mainnet" not in page and "Network" not in page


def test_the_info_button_and_the_sheet_are_one_component():
    i = ui.info("from 8 Nov 15:54 to 9 Nov 17:46")
    assert 'class="oii"' in i and 'data-tip="from 8 Nov 15:54 to 9 Nov 17:46"' in i
    t = ui.sheet("oiset", "Settings", "<div class=\"srow\">x</div>")
    assert t == '<template id="oiset" data-title="Settings"><div class="srow">x</div></template>'
    js = ui.assets()[ui.SCRIPT_FILE]
    assert js.count("window.oiUI=") == 1 and 'closest(".oii,[data-sheet]")' in js


def test_the_strategies_pages_keep_their_own_title_and_light_strategies():
    from openinterests.app import strategy_pages as pages, playbook
    import inspect
    src = inspect.getsource(pages)
    assert 'ui.redirect(library.FOLLOWED)' in src                   # the Playbook is Library's « Followed »
    assert 'ui.shell("Library", "Watchlist", LIST_CSS + ideas_page.CSS + library.page(' \
        in inspect.getsource(playbook)
    assert 'html = ui.shell("Watchlist", "Watchlist", LIST_CSS + ideas_page.CSS + ideas_page.page(' \
        in inspect.getsource(playbook)
