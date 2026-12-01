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


FRAME = """(() => { const c = document.getElementById('oichart').oiChart, s = c.oiSeries,
  h = c.paneSize().height, top = s.coordinateToPrice(0), bot = s.coordinateToPrice(h);
  return {top, bot, h}; })()"""


def _open(page_html, width=1440, steps=None, ema="[20, 50, 200]", wrap="{}", box="#oichart{height:520px;position:relative}"):
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as pw:
        b = pw.chromium.launch()
        try:
            page = b.new_page(viewport={"width": width, "height": 900})
            page.route("https://api.hyperliquid.xyz/info", lambda r: r.abort())
            page.route("**/data-api.binance.vision/**", lambda r: r.abort())
            page.route("**/lwc.js", lambda r: r.fulfill(status=200, content_type="application/javascript",
                                                        body=chart.library()))
            page.add_init_script(f"try{{localStorage.setItem('oi.ind', '{ema}')}}catch(e){{}}")
            html = (f'<!doctype html><html><head><style>{box}</style></head>'
                    f'<body style="margin:0;background:#000"><div style="width:{width - 400}px">'
                    f'{wrap.format(market.chart_html(page_html))}</div></body></html>')
            page.route("http://localhost/asset", lambda r: r.fulfill(status=200, content_type="text/html", body=html))
            page.goto("http://localhost/asset")
            page.wait_for_function("(document.getElementById('oichart').oiChart || {oiSeries: {data: () => []}})"
                                   ".oiSeries.data().length > 0", timeout=10000)
            page.wait_for_timeout(600)
            return steps(page)
        finally:
            b.close()


IDEA = [{"price": 0.10495, "title": "Level", "color": "#8B8B93", "idea": True, "name": "20-candle high"},
        {"price": 0.11011, "title": "Idea entry", "color": "#58a6ff", "idea": True, "role": "bound", "name": "Idea max buy"},
        {"price": 0.10266, "title": "Idea stop", "color": "#FB7185", "idea": True, "name": "Idea stop"},
        {"price": 0.12501, "title": "Idea target", "color": "#4ADE80", "idea": True, "name": "Idea target"}]


SHOWN = """(() => { const c = document.getElementById('oichart').oiChart, s = c.oiSeries, d = s.data(),
  r = c.timeScale().getVisibleLogicalRange(), h = c.paneSize().height, top = s.coordinateToPrice(0),
  bot = s.coordinateToPrice(h), seen = d.slice(Math.max(0, Math.ceil(r.from)), Math.floor(r.to) + 1);
  return {from: r.from, n: d.length, top, bot, out: seen.filter(b => b.low > top || b.high < bot).length,
          w: document.getElementById('oichart').clientWidth}; })()"""


@pytest.mark.render
@pytest.mark.parametrize("width", (1440, 2000))
def test_the_chart_opens_on_as_much_history_as_keeps_its_recent_candles_readable_none_cut(width):
    bars = _bars()

    def steps(page):
        opened = page.evaluate(SHOWN)
        #: the user's own zoom out: every candle in view framed, the month before included
        box = page.locator("#oichart").bounding_box()
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        page.mouse.wheel(0, 600)
        page.wait_for_timeout(400)
        return opened, page.evaluate(SHOWN)
    opened, zoomed = _open(_payload(bars, IDEA), width=width, steps=steps)
    k = chart.FRAMES[H4]
    #: more than the unit's window — the flat weeks and the end of the fall, one candle per 6 px at most (#1576) …
    assert k + 5 < opened["n"] - opened["from"] <= chart.opened_on(H4, opened["w"]) + 11, opened
    #: … never the month at $0.21: the frame the last weeks' and the plan's, the target in, no candle cut
    #: (the bare page leaves the legend in the flow: the frame's top margin its largest, .45 — the page's own is .18)
    assert 0.12501 < opened["top"] < 0.18 and opened["bot"] < 0.0941 and opened["out"] == 0, opened
    assert zoomed["top"] > 0.2 and zoomed["out"] == 0, zoomed


@pytest.mark.render
def test_a_market_in_a_range_opens_on_its_whole_density():
    """No fall to leave out: one candle per 6 px, as #1576 decided."""
    flat = [dict(b, high=0.105, low=0.095) for b in _bars()]
    got = _open(_payload(flat, IDEA), steps=lambda page: page.evaluate(SHOWN))
    assert got["n"] - got["from"] == pytest.approx(chart.opened_on(H4, got["w"]), abs=1), got


@pytest.mark.render
def test_a_phone_s_chart_opens_on_its_unit_s_window_as_before():
    got = _open(_payload(_bars(), IDEA), width=800, steps=lambda page: page.evaluate(SHOWN))
    assert got["w"] == 400 and got["n"] - got["from"] == pytest.approx(chart.FRAMES[H4], abs=1), got


@pytest.mark.render
def test_no_tick_of_the_price_axis_is_written_under_a_line_s_price_label():
    bars = _bars()
    held = [{"price": 0.10001, "title": "Stop", "color": "#FB7185", "name": "Stop loss"},
            {"price": 0.12501, "title": "Target", "color": "#4ADE80", "name": "Target"}]

    def steps(page):
        return page.evaluate("""(() => { const c = document.getElementById('oichart').oiChart, s = c.oiSeries,
          f = c.options().localization.tickmarksPriceFormatter;
          const ys = [0.10001, 0.12501].map(p => s.priceToCoordinate(p));
          const ticks = [0.09, 0.1, 0.105, 0.11, 0.115, 0.12, 0.125, 0.13];
          return ticks.map((p, i) => [p, Math.min(...ys.map(y => Math.abs(y - s.priceToCoordinate(p)))), f(ticks)[i]]); })()""")
    got = _open(_payload(bars, held), steps=steps)
    for price, dist, text in got:
        assert (text == "") == (dist < 16), (price, dist, text)


@pytest.mark.render
def test_every_held_line_on_the_chart_has_its_name_on_the_chart():
    #: each named by the payload the asset page sends (`market_page.held_lines`: « Liquidation »)
    held = [dict(x) for x in IDEA] + [{"price": 0.0968, "title": "Liquidation", "color": "#F0A93B", "name": "Liquidation"}]

    def steps(page):
        return page.evaluate("[...document.querySelectorAll('#oichart .oiheld')].map(n => n.textContent)")
    names = _open(_payload(_bars(), held), steps=steps)
    assert sorted(names) == sorted(["20-candle high", "Idea max buy", "Idea stop", "Idea target", "Liquidation"]), names


@pytest.mark.render
def test_a_far_liquidation_never_widens_the_history_a_position_opens_on():
    """Independent review of review 85: the frame ignores the liquidation once a stop is set — so does the history the
    chart opens on, or a low leverage's far liquidation would squeeze the candles again."""
    pos = [{"price": 0.10222, "title": "Entry", "color": "#58a6ff", "name": "Filled"},
           {"price": 0.09799, "title": "Stop", "color": "#FB7185", "name": "Stop loss"},
           {"price": 0.12501, "title": "Target", "color": "#4ADE80", "name": "Target"}]
    liq = pos + [{"price": 0.03, "title": "Liquidation", "color": "#F0A93B", "name": "Liquidation"}]
    #: a rise from $0.03: the liquidation, below, would meet the month before
    def low(i, b):
        c = 0.03 + 0.065 * max(0, i - 160) / 40
        return dict(b, open=c, close=c, high=c * 1.01, low=c * 0.99)
    rise = [low(i, b) if i < 200 else b for i, b in enumerate(_bars())]
    held = dict(_payload(rise, pos), stop=0.09799, target=0.12501, entry=0.10222)
    count = lambda page: page.evaluate(SHOWN)
    a, b = _open(held, steps=count), _open(dict(held, held=liq), steps=count)
    assert b["n"] - b["from"] == a["n"] - a["from"] < chart.opened_on(H4, a["w"]), (a, b)


# -- 6. the EMAs' colours (Vincent, 2026-12-01, on the validation page: « couleurs des EMA: 20 rouge, 50 bleu foncé, 200
#: jaune »), one palette for the lines, the legend and the menu ------------------------------------------------------

def test_the_ema_colours_are_red_dark_blue_and_yellow_everywhere_they_are_said():
    assert chart.EMA_COLOURS == {20: "#EF5350", 50: "#2196F3", 200: "#F0C541"}
    js = chart.library()
    assert 'var OI_EMAS = [[20, "#EF5350"], [50, "#2196F3"], [200, "#F0C541"]];' in js
    menu = market.chart_html(_payload(_bars(), []))
    for n, colour in chart.EMA_COLOURS.items():
        assert f'data-ema="{n}" aria-pressed="false"><span style="color:{colour}">EMA {n}</span>' in menu


@pytest.mark.render
def test_the_legend_says_each_ema_in_its_line_s_colour():
    def steps(page):
        return page.evaluate("""(() => { const c = document.getElementById('oichart').oiChart;
          return {legend: [...document.querySelectorAll('#oiindl span')].map(s => [s.textContent.split(' $')[0], s.style.color]),
                  lines: Object.entries(c.oiIndN).map(([n, s]) => [n, s.options().color, s.options().lineStyle])}; })()""")
    got = _open(_payload(_bars(), IDEA), steps=steps)
    assert got["legend"] == [["EMA 20", "rgb(239, 83, 80)"], ["EMA 50", "rgb(33, 150, 243)"], ["EMA 200", "rgb(240, 197, 65)"]]
    #: solid, never taken for the stop's dashes
    assert sorted(got["lines"]) == [["20", "#EF5350", 0], ["200", "#F0C541", 0], ["50", "#2196F3", 0]]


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
