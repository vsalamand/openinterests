"""AN ASSET'S PAGE OPENED FROM AN IDEA, IN A REAL BROWSER (Vincent, 2026-11-21: « Oui sur un ticket vierge, sans écraser
une préparation »): the blank ticket on the idea's side keeps it at its first gesture; the idea's levels, « Idea stop »
and « Idea target », leave the chart while its card is folded and come back with it; the chart opens on the idea's
unit and Data on its window, the user's last unit kept for the next page."""
from __future__ import annotations


import pytest

from tests.test_asset_idea_list import _desk_scene
from tests.test_asset_page import Served, browser  # noqa: F401 — the fixture
from tests.test_chart_unit_fallback import Reads
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

pytestmark = [pytest.mark.render, pytest.mark.journey]
FILLED = "#oiprep:not(.twait)"


def _tab(srv, browser, path, *, tf=None):
    p = browser.new_page(viewport={"width": 1280, "height": 860})
    #: Hyperliquid's candles answered, every other host refused
    Reads(p, serve=True)
    if tf:
        p.add_init_script(f"try{{if(!localStorage.getItem('oi.tf'))localStorage.setItem('oi.tf','{tf}');}}catch(e){{}}")
    p.goto(f"http://127.0.0.1:{srv.port}{path}")
    p.wait_for_selector(FILLED)
    return p


def _side(p) -> str:
    return p.eval_on_selector('#oiprep [data-set="direction"].s, #oiprep [data-set="direction"].l', "b => b.dataset.v")


def test_a_blank_ticket_from_a_short_idea_keeps_its_side_at_its_first_gesture(tmp_path, sdk_types, browser):
    s, _short = _desk_scene(tmp_path)
    srv = Served(s, tmp_path)
    p = _tab(srv, browser, "/asset/avax/?from=ideas&idea=avax-short")
    assert _side(p) == "short"
    assert p.get_attribute('#oiprep [data-set="kind"][data-v="market"]', "aria-pressed") == "true"
    #: its first gesture, Limit: the ticket stays a Short, saved so
    p.click('#oiprep [data-set="kind"][data-v="limit"]')
    p.wait_for_selector('#oiprep [data-set="kind"][data-v="limit"][aria-pressed="true"]:not([disabled])')
    p.wait_for_function("() => !document.querySelector('#oiprep[data-side]')", timeout=5000)
    assert _side(p) == "short" and s.desk.asset("AVAX")["draft"]["direction"] == "short"
    srv.server.shutdown()
