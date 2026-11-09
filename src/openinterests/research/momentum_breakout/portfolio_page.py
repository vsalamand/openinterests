"""PORTFOLIO, THE SECOND TAB (Portfolio mandate §1.1 – §1.3, lot A): one page per view — Positions, the opening view,
History, Risk and Playbook — under one header and one bar of views. The former pages' bodies live here: Positions'
(`trades.positions_body`), the Journal's (`trades.journal_body`), Capital and risk's (`profile_page.capital_body`)
and the Playbook's (`strategies.pages.catalogue_body`); later lots replace them view by view. Their former addresses
answer 301 (`scripts/machine/dashboard_server.py`, `former_address`) and keep a page that sends on (`ui.redirect`).
"""
from __future__ import annotations

from . import ui

#: THE FOUR VIEWS, their words (§1.13) and their addresses
VIEWS = (("Positions", "/portfolio/"), ("History", "/portfolio/history/"), ("Risk", "/portfolio/risk/"),
         ("Playbook", "/portfolio/playbook/"))
HREFS = dict(VIEWS)
#: THE FORMER PAGES, each sent on to its view: the page left at the former address
FORMER = {"positions.html": "Positions", "journal.html": "History", "performance.html": "History",
          "profile/capital/index.html": "Risk", "strategies/index.html": "Playbook"}


def file_of(view: str) -> str:
    return ui.file_of(HREFS[view])


def views(active: str) -> str:
    """The bar of views, the active one lit."""
    return ('<nav class="pviews">' + "".join(f'<a class="{"on" if v == active else ""}" href="{href.lstrip("/")}">{v}</a>'
                                            for v, href in VIEWS) + "</nav>")


def page(view: str, body: str, *, head: str = "", gear: str = "") -> str:
    """A view of Portfolio: the header (`head`), the bar of views, then the view's body; Portfolio lit in the tabs."""
    return ui.shell("Portfolio" if view == "Positions" else view, "Portfolio",
                    f'<div class="pfo">{head}{views(view)}{body}</div>', gear=gear)


def former(path: str) -> str:
    """The page left at a former address (`FORMER`), sending on to its view."""
    return ui.redirect(HREFS[FORMER[path]])
