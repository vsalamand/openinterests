"""PORTFOLIO, THE SECOND TAB (Portfolio mandate rev. 3, §1.1 – §1.3): its page — the value, the periods, the curve,
the positions — and the pages its one menu opens (⋯ on a phone, the account chip on a desktop): Risk, Trade journal,
Playbook, Settings, each with its way back and the bottom bar (the v9 mockups). The former pages' bodies live here until
their lots replace them: Positions' (`trades.positions_body`), the Journal's (`trades.journal_body`), Capital and risk's
(`profile_page.capital_body`) and the Playbook's (`strategies.pages.catalogue_body`). Their former addresses answer 301
(`scripts/machine/dashboard_server.py`, `former_address`) and keep a page that sends on (`ui.redirect`).
"""
from __future__ import annotations

from . import ui

#: PORTFOLIO AND THE PAGES OF ITS MENU, their words (§1.9) and their addresses
PAGES = (("Portfolio", "/portfolio/"), ("Risk", "/portfolio/risk/"), ("Trade journal", "/portfolio/journal/"),
         ("Playbook", "/portfolio/playbook/"), ("Settings", "/portfolio/settings/"))
HREFS = dict(PAGES)
#: THE FORMER PAGES, each sent on to its page: the page left at the former address
FORMER = {"positions.html": "Portfolio", "journal.html": "Trade journal", "performance.html": "Trade journal",
          "profile/capital/index.html": "Risk", "strategies/index.html": "Playbook"}


def file_of(name: str) -> str:
    return ui.file_of(HREFS[name])


def page(name: str, body: str) -> str:
    """Portfolio, or a page of its menu: its way back to Portfolio and its title, then its body; Portfolio lit in the
    tabs, the bottom bar kept (the v9 mockups: « ‹ Back » on the label's line)."""
    if name == "Portfolio":
        return ui.shell("Portfolio", "Portfolio", f'<div class="pfo">{body}</div>')
    return ui.shell(name, "Portfolio", f'<div class="pfo"><a class="back sec" href="portfolio/">‹ Back</a>'
                                       f'<div class="ptitle">{ui.h(name)}</div>{body}</div>')


def former(path: str) -> str:
    """The page left at a former address (`FORMER`), sending on to its page."""
    return ui.redirect(HREFS[FORMER[path]])
