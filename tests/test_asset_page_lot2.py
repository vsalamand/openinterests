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
from tests.test_asset_chart_ergonomics import _bars, _open, _payload, IDEA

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
    assert got["RR"] and got["Size"], got                         # at the price now: estimated, said beside its name
    assert not got["Stop"] and not got["Target"] and not got["Leverage"], got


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
    got = _labels(a.prepare_panel(state))
    assert got["RR"] and got["Liq. price"], got
    #: no value shown beside the size, no ⓘ (an estimate of nothing)
    assert not got["Size"], got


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

@pytest.mark.render
def test_a_phone_s_chart_has_a_useful_height():
    """The page's own CSS, at 400 px: the chart's box at least 340 px high (main's: 240)."""
    from openinterests.app import ui
    style = ui.assets()["oi.css"]

    def steps(page):
        page.add_style_tag(content=style)
        page.wait_for_timeout(300)
        return page.evaluate("document.getElementById('oichart').getBoundingClientRect().height")
    html_wrap = '<div class="page wide tri"><div class="v6"><div class="dgrid"><div class="dchart">{}</div></div></div></div>'
    #: the box's height the page's own CSS alone (the bench's fixed one left out; independent review of lot 2, finding 2)
    got = _open(_payload(_bars(), IDEA), width=800, steps=steps, wrap=html_wrap, box="")
    assert got >= 340, got


@pytest.mark.render
def test_each_line_s_name_is_written_in_its_line_s_colour():
    def steps(page):
        return page.evaluate("Object.fromEntries([...document.querySelectorAll('#oichart .oiheld')]"
                             ".map(n => [n.textContent, getComputedStyle(n).color]))")
    got = _open(_payload(_bars(), IDEA), steps=steps)
    #: the colours the plan's names already read in (R3, reviews/47): Stop loss red, Target green, Entry blue; a level grey
    assert got["Idea stop"] == "rgb(255, 123, 114)" and got["Idea target"] == "rgb(86, 212, 176)", got
    assert got["20-candle high"] == "rgb(201, 201, 196)" and got["Idea max buy"] == "rgb(158, 203, 255)", got


@pytest.mark.render
def test_a_name_never_lies_on_the_price_s_line():
    """Independent review of lot 2, finding 3: « Idea max buy » laid on the dashed live price as the price neared its
    bound — read as the price's name. The price just under the bound: the name above its own line."""
    bars = _bars()
    bars[-1] = dict(bars[-1], close=0.1097, high=0.1102, low=0.1090, open=0.1095)

    def steps(page):
        return page.evaluate("""(() => { const c = document.getElementById('oichart').oiChart, s = c.oiSeries,
          d = s.data(), py = s.priceToCoordinate(d[d.length - 1].close),
          n = [...document.querySelectorAll('#oichart .oiheld')].find(x => x.textContent === 'Idea max buy');
          return {py, top: parseFloat(n.style.top), bottom: parseFloat(n.style.top) + n.offsetHeight}; })()""")
    #: the page's own stylesheet: its legend placed as served, never in the bare page's flow
    from openinterests.app import ui
    got = _open(_payload(bars, IDEA), steps=steps, box=ui.assets()["oi.css"] + "#oichart{height:520px;position:relative}")
    assert not (got["top"] - 1 <= got["py"] <= got["bottom"] + 1), got


@pytest.mark.render
def test_a_name_moves_off_the_price_s_line_as_the_live_price_reaches_it():
    """Independent review of lot 2, second pass: placed at the opening, then the live price climbing onto it — within
    the candle now forming, so that no new candle moves the frame."""
    import time
    bars = _bars(now=int(time.time()) // 14400 * 14400 + 14400)
    bars[-1] = dict(bars[-1], close=0.1040, high=0.1045, low=0.1035, open=0.1040)

    def steps(page):
        page.evaluate("document.dispatchEvent(new CustomEvent('oi-mid', {detail: {net: 'main', mids: {ENA: '0.1097'}}}))")
        page.wait_for_timeout(300)
        return page.evaluate("""(() => { const c = document.getElementById('oichart').oiChart, s = c.oiSeries,
          d = s.data(), py = s.priceToCoordinate(d[d.length - 1].close),
          n = [...document.querySelectorAll('#oichart .oiheld')].find(x => x.textContent === 'Idea max buy');
          return {close: d[d.length - 1].close, py, top: parseFloat(n.style.top), bottom: parseFloat(n.style.top) + n.offsetHeight}; })()""")
    from openinterests.app import ui
    got = _open(_payload(bars, IDEA), steps=steps, box=ui.assets()["oi.css"] + "#oichart{height:520px;position:relative}")
    assert got["close"] == 0.1097 and not (got["top"] - 1 <= got["py"] <= got["bottom"] + 1), got


@pytest.mark.render
@pytest.mark.parametrize("role,colour", (("Stop", "rgb(255, 123, 114)"), ("Target", "rgb(86, 212, 176)"),
                                         ("Entry", "rgb(158, 203, 255)")))
def test_a_price_proposed_by_a_drag_is_named_in_its_role_s_colour(role, colour):
    """The integration of lot 2 with the resting order's drag (independent review of the seam): a name coloured by its
    line's colour (lot 2) and a price proposed by a drag, which carries no colour, coloured by its role (the drag) —
    « New stop » red, « New target » green, « New entry » blue."""
    resting = [{"price": 0.10222, "title": "Entry", "color": "#58a6ff", "role": "placed", "name": "Entry"},
               {"price": 0.09799, "title": "Stop", "color": "#FB7185", "name": "Stop loss"},
               {"price": 0.12501, "title": "Target", "color": "#4ADE80", "name": "Target"}]
    to = {"Stop": 0.0975, "Target": 0.126, "Entry": 0.1015}[role]

    def steps(page):
        page.evaluate(f"window.oiPropose({to}, false, {role!r})")
        page.wait_for_timeout(300)
        return page.evaluate("Object.fromEntries([...document.querySelectorAll('#oichart .oiheld')]"
                             ".filter(n => n.textContent.startsWith('New')).map(n => [n.textContent, getComputedStyle(n).color]))")
    got = _open(_payload(_bars(), resting), steps=steps)
    assert list(got.values()) == [colour], got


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
