"""THE ASSET PAGE'S CHART AND IDEA CARD, AS A TRADER READS THEM (review 85, Vincent's captures of 2026-12-01, ENA 4H on
the product served):

- « quand j'ouvre la page, je trouve le chart mal dimensionné. Il est entassé » — the axis ran from $0.08 to $0.22, the
  last two weeks' candles in its lower third: the chart opened on one candle per 6 px (#1576) framed its price on every
  candle in view, the month before included, and on the EMA 200. Now the frame it opens on fits the unit's recent window
  and the plan's levels; an indicator never widens it; the user's first zoom or scroll gives the scale back to every
  candle in view, as any chart does.
- « je vois mal où se trouve le entry price sur le chart » — an idea drew its stop, its Target and its level, never its
  entry; a beta account's limit resting drew its stop and Target, never its price (its state carried no `kind`, so the
  chart took the order for no entry at all). Every case now draws its entry, named: the idea alone, the order resting,
  the position held.
- every line on the chart has a name; a tick of the price axis under a line's price label is left blank, never written
  under it.
- the card says its figures exactly — never « ≤ » nor « ≈ » nor a ⓘ before a figure (Vincent, 2026-11-30): the bound
  and the estimate behind a ⓘ beside the row's name."""
from __future__ import annotations

import json
import re
import types
from decimal import Decimal as D

import pytest

from openinterests.app import asset_page, idea_card, ui
from openinterests.app import market_page as market
from openinterests.market import chart
from tests.test_ideas_asset import _idea

H4 = 14400


# -- 1. the idea alone: its entry drawn, every line named ------------------------------------------------------------

@pytest.mark.parametrize("direction", ("long", "short"))
def test_an_idea_draws_its_entry_named_beside_its_stop_and_target(direction):
    i = _idea(direction)
    got = {x["title"]: x for x in idea_card.lines(i)}
    e = got["Idea entry"]
    assert e["price"] == float(i["plan"]["entry"]) and e["name"] == ("Idea max buy" if direction == "long" else "Idea min sell")
    #: a bound — inside it « Copy trade »'s limit fills at once —, never drawn as a limit resting
    assert e["role"] == "bound" and e["idea"] is True
    assert all(x.get("name") for x in got.values())
    #: ITS NAME IN ITS LINE'S COLOUR: `oiHeldNames` compares the colours these lines carry, the entry's blue the rest's — a
    #: palette changed on one side alone read « 20-candle high » blue as an entry (review of the shell lot, 2026-12-22)
    names = chart.library()
    assert all(f'line === "{x["color"]}"' in names for t, x in got.items() if t != "Idea entry")


# -- 2. the order resting: its price drawn and named -----------------------------------------------------------------

def _resting_state():
    """A beta account's limit resting, as `Desk._signed_asset_read` reads it from Hyperliquid (ENA, 2026-12-01 08:39:
    Entry $0.10222, Stop $0.097990, Target $0.12501, 1864 ENA, 10×)."""
    from openinterests.app.web_decide import Desk
    book = [{"coin": "ENA", "cloid": "0xe", "sz": "1864", "limitPx": "0.10222", "orderType": "Limit"},
            {"coin": "ENA", "cloid": "0xs", "isPositionTpsl": True, "orderType": "Stop Market", "triggerPx": "0.09799"},
            {"coin": "ENA", "cloid": "0xt", "orderType": "Take Profit Market", "triggerPx": "0.12501"}]
    rec = {"gtc": True, "cloids": {"entry": "0xe", "target": "0xt"}, "long": True, "leverage": 10,
           "stop": "0.09799", "target": "0.12501"}
    trading = types.SimpleNamespace(_info=lambda q: book, opened=lambda a, c: rec, sending=lambda a, c: None)
    me = types.SimpleNamespace(trading=trading, _signed_position=lambda coin, b, resting=None: None)
    return Desk._signed_asset_read(me, "ENA", "0xabc")


def test_a_limit_resting_draws_its_entry_on_the_book_named():
    st = _resting_state()
    assert st["panel"] == "prepared" and st["on_book"] is True
    p = asset_page.chart_payload("ENA", st, [], now_ms=1_796_100_000_000, net="main")
    held = {x["title"]: x for x in p["held"]}
    assert held["Entry"]["price"] == 0.10222 and held["Entry"]["role"] == "placed" and held["Entry"]["name"] == "Entry"
    assert held["Stop"]["name"] == "Stop loss" and held["Target"]["name"] == "Target"
    assert all(x.get("name") for x in p["held"])


# -- 3. the position held: its fill, its protections, its liquidation, each named ------------------------------------

def test_a_position_s_every_line_is_named():
    pos = {"entry": D("0.10222")}
    orders = [{"intent": "protect", "open": True, "trigger": "0.09799"}, {"intent": "take_profit", "open": True}]
    lines = market.held_lines(pos, orders, {"target": {"price": "0.12501"}}, liq=D("0.09684"))
    st = {"coin": "ENA", "panel": "filled", "trade": {"direction": "long"}, "held": {"lines": lines}}
    p = asset_page.chart_payload("ENA", st, [], now_ms=1_796_100_000_000, net="main")
    assert [(x["title"], x["name"]) for x in p["held"]] == [("Entry", "Entry"), ("Stop", "Stop loss"),
                                                            ("Target", "Target"), ("Liquidation", "Liquidation")]


# -- 4. the card's figures exact ---------------------------------------------------------------------------------------

SIGNS = re.compile(r"[≤≥≈~]")


def _rows(html):
    """Each `.cr` row of the card: (its name's text, whether a ⓘ is beside it, its figure's text)."""
    out = []
    for name, value in re.findall(r'<div class="cr"><span>(.*?)</span><b[^>]*>(.*?)</b></div>', html):
        out.append((re.sub(r"<[^>]+>", "", name).strip(), 'class="oii"' in name, re.sub(r"<[^>]+>", "", value).strip(),
                    'class="oii"' in value))
    return out


@pytest.mark.parametrize("direction,mark", (("long", "104.0"), ("long", "103.0"), ("short", "3955.0")))
def test_the_card_says_every_figure_exactly_its_bound_and_estimate_behind_a_tip_beside_the_name(direction, mark):
    html = idea_card.block("xyz:GOLD", [_idea(direction)], {}, mark=mark, chosen=None, use=True)
    rows = _rows(html)
    assert rows and not any(SIGNS.search(v) for _, _, v, _ in rows), rows
    assert not any(in_value for *_, in_value in rows), rows                   # never a ⓘ in front of a figure
    by = {n: (tip, v) for n, tip, v, _ in rows}
    #: the bound said by its row's name, as the chart names it
    assert by["Max buy" if direction == "long" else "Min sell"] == (False, f"${_idea(direction)['plan']['entry']}"
                                                                    .replace("$3927.6", "$3,927.6"))
    assert "Entry" not in by
    #: the RR at the price now — inside the bound — says so behind its ⓘ; at the bound it is the plan's own, no ⓘ
    rr, inside = idea_card.rr_now(_idea(direction), mark)
    assert by["RR · gross"] == (inside, rr)


def test_an_ended_card_s_result_has_its_tip_beside_its_name_never_before_its_figure():
    i = _idea("long", end={"reason": "target", "at_ms": 1_762_950_000_000})
    rows = _rows(idea_card.ended_card(i))
    assert ("Result", True, "+2.0R", False) in rows and ("Max buy", False, "$104.23", False) in rows
    assert not any(SIGNS.search(v) for _, _, v, _ in rows)


# -- 5. in the browser: the frame the chart opens on, the ticks under a label ------------------------------------------

def _bars(n_old=200, n_new=120, now=1_796_097_600):
    """A month falling from $0.21 to $0.10, then the last weeks flat between $0.095 and $0.12 (ENA, November 2026)."""
    out, t0 = [], now - (n_old + n_new) * H4
    for i in range(n_old + n_new):
        c = (0.21 - 0.11 * max(0, i - n_old + 40) / 40 if i < n_old
             else 0.095 + 0.025 * ((i * 7) % 11) / 10)
        out.append({"time": t0 + i * H4, "open": c, "high": c * 1.01, "low": c * 0.99, "close": c, "volume": 1000.0})
    return out


def _payload(bars, held):
    return {"coin": "ENA", "mode": "pre", "bars": bars, "tf": "4H", "tf_s": H4, "stop": None, "target": None,
            "target_kind": "price", "entry": None, "entry_label": "Entry", "limit": None, "from": bars[-1]["time"],
            "dec": 5, "levels": [], "keys": [], "abc": [], "fills": [], "net": "main", "held": held, "legend": True,
            "indicators": True}


IDEA = [{"price": 0.10495, "title": "Level", "color": "#9299A3", "idea": True, "name": "20-candle high"},
        {"price": 0.11011, "title": "Idea entry", "color": "#58a6ff", "idea": True, "role": "bound", "name": "Idea max buy"},
        {"price": 0.10266, "title": "Idea stop", "color": "#F0616D", "idea": True, "name": "Idea stop"},
        {"price": 0.12501, "title": "Idea target", "color": "#3DD68C", "idea": True, "name": "Idea target"}]


# -- 6. the EMAs' colours (Vincent, 2026-12-01, on the validation page: « couleurs des EMA: 20 rouge, 50 bleu foncé, 200
#: jaune »), one palette for the lines, the legend and the menu ------------------------------------------------------

#: CHANGED BY FRAMING 106 (rule 5 of the axis, Vincent 2026-12-21: « j'adore, bravo. Je valide ! »): no indicator colour
#: reuses a meaning — 20 sky, 50 blue, 200 light grey
def test_the_ema_colours_are_sky_blue_and_light_grey_everywhere_they_are_said():
    assert chart.EMA_COLOURS == {20: "#7FD4FF", 50: "#3B6EF5", 200: "#C9CDD4"}
    js = chart.library()
    assert 'var OI_EMAS = [[20, "#7FD4FF"], [50, "#3B6EF5"], [200, "#C9CDD4"]];' in js
    menu = market.chart_html(_payload(_bars(), []))
    for n, colour in chart.EMA_COLOURS.items():
        assert f'data-ema="{n}" aria-pressed="false"><span style="color:{colour}">EMA {n}</span>' in menu


# -- 7. a zone of two bounds is never read as one (Vincent, 2026-12-01, GO of review 85: « Max buy / Min sell pour les
#: idées à borne unique […] les futures Trade Signals Break/Bounce possèdent une zone d'entrée avec deux bornes. Ne leur
#: applique pas une logique de prix maximal ou minimal uniquement ») ---------------------------------------------------

def _zoned(direction):
    """A Break / Bounce plan as the hypotheses' server control reads it (`hypotheses`: `zone` {near, far}): from the
    event's price to its far edge — the entry its worst, the far edge."""
    long = direction == "long"
    zone = {"near": "104.23", "far": "105.10"} if long else {"near": "3927.6", "far": "3911.0"}
    i = _idea(direction)
    return dict(i, plan=dict(i["plan"], zone=zone, entry=zone["far"]))


@pytest.mark.parametrize("direction", ("long", "short"))
def test_an_entry_zone_keeps_its_two_bounds_never_a_max_buy_or_min_sell(direction):
    i = _zoned(direction)
    lo, hi = sorted((D(i["plan"]["zone"]["near"]), D(i["plan"]["zone"]["far"])))
    for html in (idea_card.block("xyz:GOLD", [i], {}, mark=None, chosen=None, use=False), idea_card.ended_card(i)):
        rows = {n: v for n, _, v, _ in _rows(html)}
        assert rows["Entry zone"] == f"{ui.price_text(lo)} – {ui.price_text(hi)}", rows
        assert "Max buy" not in rows and "Min sell" not in rows
    got = [x for x in idea_card.lines(i) if x["title"].startswith("Idea entry")]
    assert sorted(x["price"] for x in got) == [float(lo), float(hi)]
    assert {x["name"] for x in got} == {"Idea entry zone"} and all(x["role"] == "bound" for x in got)
