"""AN ASSET'S PAGE OPENED FROM AN IDEA, IN A REAL BROWSER (Vincent, 2026-11-21: « Oui sur un ticket vierge, sans écraser
une préparation »): the blank ticket on the idea's side keeps it at its first gesture; the idea's levels, « Idea stop »
and « Idea target », leave the chart while its card is folded and come back with it; the chart opens on the idea's
unit and Data on its window, the user's last unit kept for the next page."""
from __future__ import annotations

import re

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


def _held(p) -> list:
    return p.evaluate("() => Object.keys((document.getElementById('oichart').oiChart || {}).oiHeld || {}).sort()")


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


def test_a_preparation_saved_keeps_its_side_on_a_page_opened_from_an_idea(tmp_path, sdk_types, browser):
    s, _short = _desk_scene(tmp_path)
    #: made elsewhere — not in a page: a visit keeps it
    assert s.desk.prepare("AVAX", {"direction": "long", "kind": "limit", "entry": "10.2"})["ok"]
    srv = Served(s, tmp_path)
    p = _tab(srv, browser, "/asset/avax/?from=ideas&idea=avax-short")
    assert _side(p) == "long" and s.desk.asset("AVAX")["draft"]["direction"] == "long"
    srv.server.shutdown()


def test_the_idea_s_levels_leave_the_chart_while_its_card_is_folded(tmp_path, sdk_types, browser):
    s, _short = _desk_scene(tmp_path)
    srv = Served(s, tmp_path)
    p = _tab(srv, browser, "/asset/avax/?from=ideas&idea=avax-short")
    p.wait_for_function("() => (document.getElementById('oichart').oiChart || {}).oiHeld", timeout=5000)
    assert _held(p) == ["Idea entry", "Idea stop", "Idea target", "Level"]
    names = p.eval_on_selector_all("#oichart .oiheld", "ns => ns.map(n => n.textContent)")
    assert "Idea stop" in names and "Idea target" in names and "Stop loss" not in names
    #: folded: none of the idea's lines
    p.click(".idea:not(.shut) button.ih")
    p.wait_for_function("() => !Object.keys(document.getElementById('oichart').oiChart.oiHeld).length", timeout=3000)
    assert p.eval_on_selector_all("#oichart .oiheld", "ns => ns.map(n => n.textContent)") == []
    #: still folded after a view read again and a unit switched
    p.evaluate("() => window.oiReplan(window.oiPlanP || {})")
    p.click('#oitf [data-tf="1h"]')
    p.wait_for_function("() => document.querySelector('#oitf [data-tf=\"1h\"]').classList.contains('on')")
    p.wait_for_timeout(300)
    assert _held(p) == []
    #: open again: back
    p.click(".idea:not(.shut) button.ih")
    p.wait_for_function("() => Object.keys(document.getElementById('oichart').oiChart.oiHeld).length === 4", timeout=3000)
    assert _held(p) == ["Idea entry", "Idea stop", "Idea target", "Level"]
    srv.server.shutdown()


def test_the_chart_and_data_open_on_the_idea_s_unit_the_user_s_unit_kept(tmp_path, sdk_types, browser):
    s, _short = _desk_scene(tmp_path)
    srv = Served(s, tmp_path)
    p = _tab(srv, browser, "/asset/avax/?from=ideas&idea=avax-short", tf="1h")
    p.wait_for_timeout(800)
    assert p.eval_on_selector("#oitf button.on", "b => b.dataset.tf") == "4h"
    assert p.eval_on_selector(".dlist", "l => l.dataset.period") == "4h"
    assert p.evaluate("() => localStorage.getItem('oi.tf')") == "1h"
    #: the next page, not opened from an idea, on the user's unit
    q = _tab(srv, browser, "/asset/avax/", tf="1h")
    q.wait_for_function("() => document.querySelector('#oitf button.on').dataset.tf === '1h'", timeout=5000)
    assert re.fullmatch(r"24h", q.eval_on_selector(".dlist", "l => l.dataset.period"))
    srv.server.shutdown()
