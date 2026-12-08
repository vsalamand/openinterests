"""THE ASSET PAGE, REVIEW 85'S NEXT LOT (Vincent, 2026-12-01, GO of review 85: « améliorer la hauteur utile du
graphique mobile ; garantir la lisibilité des niveaux proches et des étiquettes ; supprimer les symboles ≈ du ticket tout
en conservant une distinction explicite entre valeurs estimées et certaines. Pas de modification du design system »).

- The ticket says no figure with a sign before it: a figure estimated at the price now — a Market's RR, its value, a
  risk at a quote — carries « Estimated at the price now » behind a ⓘ beside its row's name; a certain one, none. The
  server's control and R8 unchanged: the ticket changes its display only.
- No ⓘ before a figure on the ticket: beside the row's name.
- On a phone, the chart a useful height (Hyperliquid's mobile chart, measured 2026-12-01 at 400 px: 420 px).
- Each line's name in its line's colour: names pushed apart by levels close together still say which line they name."""
from __future__ import annotations

import re

import pytest

from openinterests.app import asset_page, idea_card
from openinterests.app import market_page as market
from tests.test_asset_page import scene, text
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

SIGNS = re.compile(r"[≈≤≥~]\s*[$\d−-]")
EST = asset_page.EST_TIP


def _labels(html):
    """Each row's name, and whether a ⓘ saying « Estimated at the price now » stands beside it."""
    return {re.sub(r"<[^>]+>", "", n).strip(): f'data-tip="{EST}"' in n
            for n in re.findall(r'<div class="hr[^"]*"[^>]*><span>(.*?)</span>', html)}


def test_a_market_s_estimated_figures_say_so_beside_their_name_never_by_a_sign(tmp_path, sdk_types):
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "market", "direction": "long", "stop": "10", "target": "12"})
    html = asset_page.panel(s.desk.asset("AVAX"))
    assert not SIGNS.search(text(html)), text(html)
    got = _labels(html)
    #: NO ⓘ IN THE TICKET (framing 88, C17, Vincent 2026-12-08: « Tu mets des i partout »), the estimate's included
    assert not any(got.values()) and 'class="oii"' not in html, got


def test_a_limit_s_figures_are_certain_no_estimate_said(tmp_path, sdk_types):
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "direction": "long", "entry": "10.2", "stop": "10", "target": "12"})
    html = asset_page.panel(s.desk.asset("AVAX"))
    assert not SIGNS.search(text(html)) and EST not in html, text(html)


def test_a_new_quote_s_block_says_the_market_s_estimate_beside_its_names_and_a_limit_s_none():
    """« New price - confirm again » (independent review of lot 2, finding 4): the block itself rendered."""
    q = {"id": "q1", "limit_px": "10.6", "book": "10.52", "qty": "95.96", "risk_usd": "50", "leverage": 5}
    for kind, est in (("market", True), ("limit", False)):
        m = {"kind": kind, "direction": "long", "stop": "10", "target": "12"}
        html = asset_page._confirm_block({"coin": "AVAX", "trade": m, "plan_id": "p1", "rev": "1"}, m, q)
        assert not SIGNS.search(text(html)), text(html)
        got = _labels(html)
        assert (got["RR"], got["Size"], got["Leverage"]) == (est, est, False), (kind, got)


def test_a_market_without_a_quote_still_says_its_figures_are_estimated():
    """Independent review of lot 2, finding 1: a Market's size typed before any quote, a quote refused, no risk set —
    its figures are read at the price now all the same."""
    from openinterests.app import asset_page as a
    state = {"coin": "AVAX", "panel": "prepare", "draft": {"direction": "long", "kind": "market", "stop": "10",
                                                            "target": "12"},
             "figures": {"rr": "3.0", "liq": "$9.9584", "at": "10.5"}, "now": "10.5"}
    html = a.prepare_panel(state)
    got = _labels(html)
    #: NO ⓘ IN THE TICKET (framing 88, C17): RR and Liq. price read at the price now all the same, said by no ⓘ
    assert not any(got.values()) and 'class="oii"' not in html, got


def test_the_size_field_s_value_beside_it_carries_no_sign():
    js = asset_page.SCRIPT
    assert '"≈ "' not in js and "'≈ '" not in js


def test_no_tip_stands_before_a_figure_on_the_ticket(tmp_path, sdk_types):
    """Vincent, 2026-11-30: never an icon before a figure — a ⓘ goes beside its row's name."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "market", "direction": "long", "stop": "10", "target": "12"})
    html = asset_page.panel(s.desk.asset("AVAX"))
    assert not re.search(r'<b[^>]*>\s*<button[^>]*class="oii"', html), html


# -- in the browser --------------------------------------------------------------------------------------------------

# -- a size typed refused, its way back (Vincent, 2026-12-06) ------------------------------------------------------

@pytest.mark.parametrize("typed,back", [({"size": "100000"}, "size"), ({"size": "0.0001"}, "size")])
def test_a_size_typed_refused_says_why_at_its_field_and_offers_its_way_back(tmp_path, sdk_types, typed, back):
    """« refus explicite et manière de revenir à une taille cotable »: the refusal said under the Size row where the
    size was typed (mock-up 1796555864-7b22, C8), « Reset size » beside it clears the size typed (the Profile's rule
    again), the Size row marked, « Place order » greyed; the Profile's own size, none."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", dict({"kind": "limit", "direction": "long", "entry": "10.2", "stop": "10", "target": "12"},
                                **typed))
    html = asset_page.panel(s.desk.asset("AVAX"))
    label = re.search(r'<div class="szx" role="status"><span class="szw">([^<]+)', html)
    assert label and asset_page.size_refused(label.group(1).replace("&#x27;", "'")), text(html)
    assert f'data-szback="{back}">Reset size</button></div>' in html and 'class="hr ef szr no"' in html
    assert '<button type="button" class="go" disabled>Place order</button>' in html
    assert html.index('data-row="size"') < html.index('class="szx"') < html.index('data-row="stop"'), text(html)
    s.desk.prepare("AVAX", {"size": ""})
    html = asset_page.panel(s.desk.asset("AVAX"))
    assert "data-szback" not in html and 'szr no"' not in html, text(html)
