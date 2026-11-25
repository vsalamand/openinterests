"""THE APP'S TAB CARRIES THE BRAND'S MARK (Vincent, 2026-11-25, the app's tab on Mainnet showing the browser's globe: « tu
n'as pas appliqué les assets de partout ? »): every page of the app names the same icon as the landing
(`web/landing/assets/favicon.svg`), inline — no file to serve, nothing a visitor's request is refused for (the app
answered `/favicon.ico` 401: not a public file)."""
from __future__ import annotations

from pathlib import Path
from urllib.parse import unquote

from openinterests.app import ui

LANDING_ICON = (Path(__file__).resolve().parents[1] / "web" / "landing" / "assets" / "favicon.svg").read_text().strip()


def _icon(page: str) -> str:
    head = page.split("</head>", 1)[0]
    marker = '<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,'
    assert marker in head, head[:400]
    return unquote(head.split(marker, 1)[1].split('"', 1)[0])


def test_every_page_of_the_app_names_the_landing_s_icon():
    for page in (ui.shell("Markets", "Markets", "<p>x</p>", network="mainnet", common=True),
                 ui.shell("BTC", "Markets", "<p>x</p>", network="mainnet", tabs=False)):
        assert _icon(page) == LANDING_ICON
