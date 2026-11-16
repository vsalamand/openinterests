"""A DETOUR COMES BACK TO THE IDEA CONSULTED (Vincent, 2026-11-16: « Corrige aussi le retour après « Set my risk » :
retrouver exactement l'idée consultée, sans substitution si elle est terminée ou introuvable »; defect reported by the
framing session: the asset page's « Set my risk » sent `from=/asset/avax/`, its `?idea=` and its column dropped).

A link marked `data-back` carries, when followed, the address of the page it is followed from — its idea, the column it
was opened from — in its `from`; Set my risk ends there. The asset page then opens that idea, or says it ended or was
not found (issue #1320's rule, « the one the address names open, never another »): the return never chooses an idea."""
from __future__ import annotations

import re
from urllib.parse import parse_qs, urlsplit

import pytest

from tests.test_asset_idea_list import _desk_scene
from tests.test_asset_page import Served, browser  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam
from tests.account_scene import mine

OPEN = '.idea [aria-expanded="true"]'


def _followed(srv, browser, path):
    """The asset page at `path`, its « Set my risk » followed: the address it asked (Set my risk itself stubbed)."""
    p = browser.new_page(viewport={"width": 1280, "height": 860})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    asked = []
    p.route(re.compile(r".*/portfolio/risk/set/.*"),
            lambda r: (asked.append(r.request.url), r.fulfill(status=200, content_type="text/html", body="<p id=set>set</p>")))
    p.goto(f"http://127.0.0.1:{srv.port}{path}")
    p.wait_for_selector("#oiprep a.srk")
    p.click("#oiprep a.srk")
    p.wait_for_selector("#set")
    return p, asked[0]


@pytest.mark.parametrize("idea, says", [("avax-long", None), ("gone", "Idea not found")])
def test_set_my_risk_carries_the_page_s_idea_and_column_back(tmp_path, sdk_types, browser, idea, says):
    s, _short = _desk_scene(tmp_path)
    (mine(s.root) / "profile.json").unlink()                      # the risk profile not complete: « Set my risk » shown
    srv = Served(s, tmp_path)
    path = f"/asset/avax/?from=ideas&idea={idea}"
    p, asked = _followed(srv, browser, path)
    back = parse_qs(urlsplit(asked).query)["from"][0]
    assert back == path, asked                              # failed before: `/asset/avax/`
    #: the way back opens that idea, or says it is not found — never another one open
    p.goto(f"http://127.0.0.1:{srv.port}{back}")
    p.wait_for_selector("#oiprep")
    if says is None:
        assert p.get_attribute(OPEN, "data-idea") == idea
    else:
        assert says in p.inner_text("body") and p.query_selector(OPEN) is None
    srv.server.shutdown()


@pytest.mark.parametrize("how", ["keyboard", "context menu"])
def test_the_link_holds_the_way_back_before_any_click(tmp_path, sdk_types, browser, how):
    """Codex's adversarial review of 7d217c56: opened from the context menu or the keyboard (« Open link in new tab »),
    the link had no click to complete it — the bare asset was the way back, and its first idea open. The link holds the
    page's address as soon as it is reached."""
    s, _short = _desk_scene(tmp_path)
    (mine(s.root) / "profile.json").unlink()
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 860})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    path = "/asset/avax/?from=ideas&idea=avax-short"
    p.goto(f"http://127.0.0.1:{srv.port}{path}")
    p.wait_for_selector("#oiprep a.srk")
    if how == "keyboard":
        p.focus("#oiprep a.srk")
    else:
        p.dispatch_event("#oiprep a.srk", "contextmenu")
    href = p.get_attribute("#oiprep a.srk", "href")
    assert parse_qs(urlsplit(href).query)["from"][0] == path, href
    srv.server.shutdown()
