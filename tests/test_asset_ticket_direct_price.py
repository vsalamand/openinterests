"""THE ASSET PAGE'S PRICES TYPED IN THE TICKET, THE CHART KEPT STILL, THE ROWS' MENUS WHOLE (Vincent, 2026-12-06:
« saisie directe Entry/Stop/Target dans ticket avec chart visible, grand champ décimal […] validation/annulation
explicites, suggestions weekly/Fib derrière option », « focus et brouillon stables même si lecture compte échoue »,
« le P&L estimé au prix saisi, avec signe et devise […] Valeur absente ou invalide : pas de chiffre trompeur »,
« préserver plage et échelle lors de saisie/aperçu/tick », « fit initial sur bougies visibles sans écrasement par cible
distante », « poignées de drag ordre à gauche sans conflit axe droit », « menus de chaque ligne Positions entièrement
visibles », « Trade ID replié à arrivée », « retirer ligne date/tendance au-dessus des timeframes »).

Cause: the audit of 071404ba (`/tmp/openinterests-audit-assets-071404ba/rapport.md`, reproduced on b72e35bd): the
Target's field left 0 px to its digits under its own « +111.6% · RR 20.4 »; a failed account read closed the window and
took the price typed (`view.catch → oiAccountUnread → grey → lines → close`); the preview framed the chart on the move
and on the price aimed at, never given back; a drag on the right axis at the stop's height opened the Stop's window; a
Target at .19067 left 16 px to candles between .0884 and .0951; the second row's « Close » under its panel's edge; the
signal's card open at the arrival.

One scene, the audit's: ENA held long (entry .084228, stop .079, Target .19067, liquidation .073904, 3 909 ENA), a
second position (xyz:CL), a Watching signal, synthetic 4h candles — the real page, script and CSS, every write refused."""
from __future__ import annotations

import copy
import json
import time
from decimal import Decimal as D
from pathlib import Path
from urllib.parse import urlparse

import pytest

from tests.test_asset_page import browser  # noqa: F401

pytestmark = [pytest.mark.render]

FIXTURES = Path(__file__).parent / "fixtures" / "manual" / "web"
HOST = "ticket.test"

#: THE CHART AS SHOWN: its time range, its pane, the price at its top and bottom, the candles in view and their height
VIEW = """() => {const e=document.querySelector('#oichart'),c=e.oiChart,s=c.oiSeries,r=c.timeScale().getVisibleLogicalRange(),
  h=c.paneSize().height,rows=s.data().slice(Math.max(0,Math.ceil(r.from)),Math.floor(r.to)+1),
  hi=Math.max(...rows.map(b=>b.high)),lo=Math.min(...rows.map(b=>b.low));
  return {from:r.from,to:r.to,h:h,axis:[s.coordinateToPrice(0),s.coordinateToPrice(h)],
    candlesPx:Math.round(s.priceToCoordinate(lo)-s.priceToCoordinate(hi)),auto:s.priceScale().options().autoScale};}"""
#: THE PRICE'S WINDOW: its field's value, focus and room for its digits; its figures; its hold; Confirm's state
ED = """() => {const m=document.querySelector('.pm.full');if(!m)return null;const e=m.querySelector('.pin'),s=getComputedStyle(e),
  c=document.createElement('canvas').getContext('2d');c.font=s.fontWeight+' '+s.fontSize+' '+s.fontFamily;
  const go=m.querySelector('.pgo'),r=m.getBoundingClientRect(),h=m.querySelector('.phold');
  return {value:e.value,active:document.activeElement===e,sel:[e.selectionStart,e.selectionEnd],
    fit:Math.round(e.clientWidth-parseFloat(s.paddingRight)-parseFloat(s.paddingLeft)),digits:Math.round(c.measureText(e.value).width),
    tz:m.querySelector('.tz').textContent,pat:(m.querySelector('.pat')||{}).textContent||'',
    hold:!h||h.hidden?null:h.querySelector('span').textContent,go:go.disabled,levels:!!m.querySelector('.plb:not([hidden])'),box:[r.left,r.top,r.right,r.bottom],vw:innerWidth,vh:innerHeight};}"""
NAMES = "[...document.querySelectorAll('#oichart .oiheld')].filter(t=>!t.hidden).map(t=>t.textContent)"


def _fixture(name):
    return json.loads((FIXTURES / f"asset-{name}.part.json").read_text())["/api/asset/view"]["state"]


def _candles(now):
    from openinterests.market import chart
    end = now // chart.H4_MS * chart.H4_MS
    out = []
    for i in range(320):
        x = D(".089") + D(i % 13) * D(".00045") + max(0, 170 - i) * D(".00055")
        out.append({"t": end - (320 - i) * chart.H4_MS, "o": str(x), "c": str(x + D(".0002")),
                    "h": str(x + D(".0007")), "l": str(x - D(".0006")), "v": "15000"})
    return out, end


#: THE POSITION OF FRAMING 88'S FIRST LOT, THE FLATTENED CHART (framing 88, the asset page for deciding a trade, §6, lot
#: 0: ENA long on Mainnet, its stop moved over its entry), its chart on 1h
ENA_1H = (".084228", ".08645", ".19067", ".073935")


def _hourly(now, wick=True, jump=False, dip=False):
    """ENA's 1h candles as Hyperliquid serves them: a flat market between .087 and .093, one candle in view whose high
    reaches .12 (framing 88, §6, lot 0: « une bougie en vue au haut 0,12 ») — none without `wick`; with `jump`, one
    candle in view closing 11 % over the one before, inside that range (its legend one word longer); with `dip`, one
    candle in view whose low reaches .077593, ENA's real wick of 2026-12-05 (the liquidation then low in the frame)."""
    end = now // 3_600_000 * 3_600_000
    out = []
    for i in range(400):
        x = D(".0885") + D(i % 7) * D(".0006")
        hi = D(".12") if wick and i == 394 else x + D(".0007")
        c = D(".0985") if jump and i == 380 else x + D(".0002")
        hi = max(hi, c)
        out.append({"t": end - (399 - i) * 3_600_000, "T": end - (398 - i) * 3_600_000 - 1, "o": str(x),
                    "c": str(c), "h": str(hi), "l": str(D(".077593") if dip and i == 360 else x - D(".0015")),
                    "v": "250000", "n": 1,
                    "s": "ENA", "i": "1h"})
    return out


def _scene(short=False, plan=None, rest=None):
    """The audit's ENA position (long, or its mirror short), the page and the view the page reads — or `plan`'s prices
    (entry, stop, Target, liquidation); `rest`, the price of a part still resting (« Limit »)."""
    from openinterests.app import account_bar, asset_page, signal_card
    now = int(time.time() * 1000)
    bars, end = _candles(now)
    entry, stop, tgt, liq = plan or ((".084228", ".0885", ".06", ".0945") if short else (".084228", ".079", ".19067", ".073904"))
    trade = _fixture("position")
    trade.update(coin="ENA", signed=True, plan_id="ticket", may={"move_stop": True, "remove_target": True})
    held = trade["held"]
    held["held"].update(entry=entry, liq=liq, size="3909", value="352.27", risk="20.44")
    held["block"].update(initial_stop=stop, stop=stop, mark=".090118", target=tgt, leverage=6, stop_sizes=["3909"])
    for level, price in zip(held["lines"], (entry, stop, tgt, liq)):
        level["price"] = float(price)
    if rest:
        held["lines"].insert(1, {"price": float(rest), "title": "Limit", "color": "#58a6ff", "role": "placed", "name": "Limit"})
    trade["trade"].update(limit=entry, stop=stop, target=tgt, direction="short" if short else "long")
    signal = dict(coin="ENA", side="short", scenario="bounce", state="watching", level=D(".10872"),
                  invalidation=D(".11119"), objective=D(".089735"), configuration="Range",
                  trigger={"kind": "close", "price": D(".088")}, identity="ticket-ena-watching", close_ms=end)
    values = dict(coin="ENA", long=not short, size=D("3909"), entry=D(entry), mark=D(".090118"), lev=6, stop=D(stop),
                  target=D(tgt), liq=D(liq), value=D("352.27"), pnl=D("23.02"), roe=D(".42"), may=trade["may"])
    rows = [values, dict(values, coin="xyz:CL", long=True, size=D("7.256"), entry=D("83.197"), mark=D("83.152"),
                         stop=D("82.085"), target=D("86.584"), liq=D("81.086"), value=D("603.35"), pnl=D("-.33"),
                         roe=D("-.011"))]
    trade["close_rows"] = account_bar._close_review(values)
    account = account_bar.payload(dict(positions=rows, available=D("33.03"), net="test"))
    html = asset_page.page(
        "ENA", capture={"t_ms": now - 1000, "ctx": {"ENA": ["21200000", ".090118", ".090118", ".0000125", "12900000"]}},
        bases={}, config=None, origin=None, states={}, hrefs={}, state=trade, candles=bars, now_ms=now, net="test",
        signal=signal, context='<div class="sigl sctx">Sun 6 Dec 08:00 UTC close · Downtrend 1D</div>',
        now_px=({"ENA": ".090118"}, now), common=True)
    cp = asset_page.chart_payload("ENA", trade, bars, now_ms=now, net="test")
    card = signal_card.card(signal, price=D(".090118"), current=True, use=False)
    view = dict(panel=asset_page.panel(trade), state=dict(panel=trade["panel"], signed=True), chart=cp,
                panes={"Positions": account["tab"]}, counts={"Positions": 2}, active="Positions", account=account,
                ideas={"sig": "ticket-ena-watching/watching", "html": card})
    return html, view, bars


LEVEL = dict(price=".29", words="Far weekly open", name="Far weekly open")


def _open(browser, width, height, short=False, plan=None, hourly=False, rest=None, init=""):
    """The page served by the test alone — its assets, its view (or a failed read when `data["fail"]`), the assisted
    levels; every write and every other host refused. `hourly`: Hyperliquid's 1h candles served (`_hourly`, or its
    options as a dict, or the candles themselves as a list), the chart switched to 1H; `init`, a script run before the
    page's own."""
    from openinterests.app import ui
    from openinterests.market import chart
    html, view, bars = _scene(short, plan, rest)
    now = int(time.time() * 1000)
    candles = (hourly if isinstance(hourly, list) else _hourly(now, **hourly) if isinstance(hourly, dict)
               else _hourly(now) if hourly else None)
    assets = ui.assets()
    assets["lwc.js"] = chart.library()
    move = dict(t_low=bars[-45]["t"], t_high=bars[-8]["t"], low=".09", high=".095", unit="4h", levels=[])
    levels = dict(price=".090118", ref=".090118", set={"entry": ".084228", "stop": ".079", "target": ".19067"},
                  moves=[move], entry=[dict(LEVEL, price=".082")], stop=[dict(LEVEL, price=".078")], target=[LEVEL])
    data = {"fail": False, "writes": [], "view": view}
    p = browser.new_page(viewport={"width": width, "height": height}, service_workers="block")
    p.add_init_script("localStorage.setItem('oi.ind','[20,50,200]');window.WebSocket=function(){throw Error('offline')};" + init)

    def asked(r):
        """The interval a read of Hyperliquid's info asks — None for any body that is not a JSON object."""
        try:
            body = json.loads(r.request.post_data or "")
        except ValueError:
            return None
        req = body.get("req") if isinstance(body, dict) else None
        return req.get("interval") if isinstance(req, dict) else None

    def route(r):
        u = urlparse(r.request.url)
        if candles and u.netloc.startswith("api.hyperliquid") and asked(r) == "1h":
            return r.fulfill(json=candles)
        if u.netloc != HOST:
            return r.abort()
        if u.path == "/asset/ena/":
            return r.fulfill(body=html, content_type="text/html")
        key = u.path.rsplit("/", 1)[-1]
        if key in assets:
            return r.fulfill(body=assets[key], content_type="text/css" if key.endswith(".css") else "application/javascript")
        if u.path == "/api/asset/view":
            return r.fulfill(status=500, json={"error": "unread"}) if data["fail"] else r.fulfill(json=data["view"])
        if u.path == "/api/strategies/assisted":
            return r.fulfill(json=levels)
        if r.request.method != "GET":
            data["writes"].append(u.path)
            return r.abort()
        return r.fulfill(status=404, body="")
    p.route("**/*", route)
    p.goto(f"http://{HOST}/asset/ena/")
    p.wait_for_function("document.querySelector('#oichart')?.oiChart?.oiSeries.data().length"
                        " && !document.querySelector('.dside[inert]')", timeout=8000)
    p.wait_for_timeout(300)
    if hourly:
        p.locator('#oitf [data-tf="1h"]').click()
        p.wait_for_function("document.querySelector('#oichart')?.oiChart?.oiTfS === 3600", timeout=8000)
        p.wait_for_timeout(600)
    return p, data


def _read(p, fail, data):
    data["fail"] = fail
    p.evaluate("window.oiViewRead()")
    p.wait_for_timeout(400)


@pytest.mark.parametrize("width,height", [(1440, 900), (1280, 680), (390, 640)])
def test_the_price_typed_is_seen_whole_its_draft_kept_through_a_tick_and_a_failed_read(browser, width, height):
    p, data = _open(browser, width, height)
    v0 = p.evaluate(VIEW)
    p.locator('#oiprep [data-menu=target]').click()
    p.wait_for_timeout(300)
    e = p.evaluate(ED)
    #: FOCUSED AT ONCE, ITS PRICE SELECTED: the first key replaces it
    assert e["active"] and e["sel"] == [0, len(e["value"])]
    p.keyboard.type("0.190671")
    p.wait_for_timeout(400)
    e = p.evaluate(ED)
    #: ITS DIGITS WHOLE IN THE FIELD (the audit: 0 px for 69 px of digits), ITS DISTANCE AND RR UNDER IT
    assert e["value"] == "0.190671" and e["fit"] >= e["digits"] + 8, e
    #: « At the Target +$x »: the ticket's own words, the exact figure, no phrase nor sign before it (brief C7)
    assert "RR" in e["tz"] and e["pat"].startswith("At the Target +$") and "fees" not in e["pat"], e
    assert p.evaluate("getComputedStyle(document.querySelector('.pm .pat')).fontSize") == "13px"
    #: « LEVELS » SAYS ITS STATE IN WORDS, NO CHEVRON (Vincent on the mock-up, 2026-12-06)
    assert p.evaluate("document.querySelector('.pm .plv').textContent") == "LevelsShow"
    #: THE WINDOW WITHIN THE SCREEN, CONFIRM IN REACH
    assert e["box"][0] >= 0 and e["box"][2] <= e["vw"] + 1 and e["box"][3] <= e["vh"] + 1, e
    #: THE CHART NEVER MOVED BY THE WINDOW NOR BY THE PRICE AIMED AT
    assert p.evaluate(VIEW) == v0
    p.evaluate("document.dispatchEvent(new CustomEvent('oi-mid',{detail:{net:document.querySelector('#oichart')"
               ".oiChart.oiNet,mids:{ENA:'.0902'}}}))")
    _read(p, False, data)
    e = p.evaluate(ED)
    assert e and e["value"] == "0.190671" and e["active"] and e["hold"] is None and not e["go"]
    #: A READ FAILED: THE WINDOW, ITS DRAFT AND ITS FOCUS STAY; CONFIRM HELD, GREYED AT ITS PLACE, NO « NOT READ »
    #: (rule 9; brief of 2026-12-06, §7.4: the page's loading blur says the state)
    _read(p, True, data)
    e = p.evaluate(ED)
    assert e and e["value"] == "0.190671" and e["active"] and e["hold"] is None and e["go"]
    assert "not read" not in p.evaluate("document.querySelector('.pm.full').innerText").lower()
    _read(p, False, data)
    e = p.evaluate(ED)
    assert e["hold"] is None and not e["go"] and e["value"] == "0.190671"
    #: THE PROPOSED LEVELS BEHIND « LEVELS », CLOSED UNTIL ASKED; ASKED, THE CHART STILL UNMOVED IN TIME AND PRICE
    assert not e["levels"]
    p.locator('.pm .plv').click()
    p.wait_for_timeout(400)
    assert p.evaluate(ED)["levels"] and p.evaluate("document.querySelector('.pm .plv i').textContent") == "Hide"
    v1 = p.evaluate(VIEW)
    assert v1["axis"] == v0["axis"] or width < 900, (v0, v1)
    assert data["writes"] == []
    p.close()


def test_cancel_and_escape_give_the_price_in_force_back_the_focus_on_its_row_nothing_sent(browser):
    p, data = _open(browser, 1440, 900)
    v0 = p.evaluate(VIEW)
    #: NO × IN THE TICKET (mock-up 1796555864-7b22): Cancel and Escape the two ways out
    for how in ("cancel", "escape"):
        p.locator('#oiprep [data-menu=stop]').click()
        p.wait_for_timeout(200)
        p.keyboard.type("0.0801")
        #: A TAP ON THE CHART, OR ELSEWHERE ON THE PAGE, NEVER TAKES A DRAFT AWAY
        p.mouse.click(300, 300)
        p.locator(".dh").first.click()
        p.wait_for_timeout(150)
        assert p.evaluate(ED)["value"] == "0.0801"
        if how == "cancel":
            p.locator(".pm .pno").click()
        else:
            p.keyboard.press("Escape")
        p.wait_for_timeout(200)
        assert p.evaluate(ED) is None
        assert p.evaluate("document.activeElement && document.activeElement.getAttribute('data-menu')") == "stop", how
        assert p.evaluate("document.getElementById('oichart').oiChart.oiHeld.Stop.options().price") == 0.079
    #: THE CHART'S TIME RANGE AND SCALE AS BEFORE
    v1 = p.evaluate(VIEW)
    assert (v1["from"], v1["to"], v1["axis"]) == (v0["from"], v0["to"], v0["axis"])
    assert data["writes"] == []
    p.close()


@pytest.mark.parametrize("short", [False, True])
def test_the_estimated_p_and_l_at_the_price_typed_by_side_and_size_none_on_an_invalid_draft(browser, short):
    p, _ = _open(browser, 1280, 900, short=short)
    size, entry = 3909, 0.084228
    cases = ((".075", "stop"), (".0875", "stop"), (".1", "target")) if not short else \
        ((".09", "stop"), (".08", "stop"), (".06", "target"))
    for px, key in cases:
        p.locator(f'#oiprep [data-menu={key}]').click()
        p.wait_for_timeout(200)
        p.locator(".pin").fill(px)
        p.wait_for_timeout(100)
        got = p.evaluate(ED)["pat"]
        x = (-1 if short else 1) * size * (float(px) - entry)
        want = f"At the {'Target' if key == 'target' else 'stop'} {'+' if x >= 0 else '−'}${abs(x):,.2f}"
        assert got == want, (px, key, got, want)
        p.locator(".pm .pno").click()
    #: NOTHING TO SAY ON A FIELD EMPTY, NOT A PRICE, OR ZERO — AND CONFIRM SENDS NOTHING
    for bad in ("abc", "", "0", "1.2.3"):
        p.locator('#oiprep [data-menu=stop]').click()
        p.wait_for_timeout(150)
        p.locator(".pin").fill(bad)
        p.wait_for_timeout(100)
        e = p.evaluate(ED)
        assert e["pat"] == "" and e["tz"] == "", (bad, e)
        p.locator(".pm .pno").click()
    p.close()


def test_a_far_target_never_crushes_the_candles_it_is_named_at_the_frame_s_edge(browser):
    p, _ = _open(browser, 1440, 900)
    v = p.evaluate(VIEW)
    #: THE CANDLES KEEP A QUARTER OF THE FRAME (the audit: 16 px of 402 with the Target at .19067)
    assert v["candlesPx"] >= v["h"] * 0.25, v
    up = p.evaluate("[...document.querySelectorAll('#oichart .oiheld[data-edge=up]')].filter(t=>!t.hidden)"
                    ".map(t=>[t.textContent,getComputedStyle(t,'::before').content])")
    assert ["Target $0.19067", '"\u2191\u00a0"'] in up, up
    #: IN ITS NAME'S COLOUR, AS THE CHART'S OTHER NAMES OF THAT LINE (mock-up 1796555864-7b22: « ↑ Target » in the
    #: Target's label green), A NAME AND NEVER A CONTROL (brief of 2026-12-06: no new function): pressed, nothing moves
    col = p.evaluate("getComputedStyle([...document.querySelectorAll('#oichart .oiheld[data-edge=up]')]"
                     ".filter(t=>!t.hidden)[0]).color")
    assert col == "rgb(86, 212, 176)", col
    v0 = p.evaluate(VIEW)
    p.locator("#oichart .oiheld[data-edge=up]").first.click(force=True)
    p.wait_for_timeout(300)
    assert p.evaluate(VIEW)["axis"] == v0["axis"]
    p.close()


#: THE NAMES AT THE FRAME'S EDGES, shown: [edge, text]
EDGES = "[...document.querySelectorAll('#oichart [data-edge]')].filter(t=>!t.hidden).map(t=>[t.dataset.edge,t.textContent])"
#: EVERY REAL LINE OF THE PLAN (the position's, the proposed price) OUT OF THE PANE WITHOUT ITS NAME AND PRICE AT THE EDGE
#: — and every line in the pane still named at an edge: [title, price, y]
UNNAMED = """() => {const c=document.getElementById('oichart').oiChart,s=c.oiSeries,h=c.paneSize().height,
  edges=[...document.querySelectorAll('#oichart [data-edge]')].filter(t=>!t.hidden).map(t=>t.textContent),bad=[];
  const lines=Object.keys(c.oiHeld).map(k=>[k,c.oiHeld[k].options().price]);
  if(c.oiProp)lines.push(['Proposed',c.oiProp.options().price]);
  lines.forEach(([k,px])=>{const y=s.priceToCoordinate(px),out=y===null||y<0||y>h,at=edges.some(t=>t.endsWith(' '+oiPrice(px)));
    if(out!==at)bad.push([k,px,y]);});
  return bad;}"""
#: THE LEGEND'S LINES, as laid out
LEGEND_LINES = """() => {const b=document.querySelector('#oichart .ohlc'),r=document.createRange();r.selectNodeContents(b);
  return new Set([...r.getClientRects()].filter(x=>x.height>0).map(x=>Math.round(x.top))).size;}"""


@pytest.mark.parametrize("width,height", [(1440, 900), (1280, 680)])
def test_ena_on_1h_one_candle_at_0_12_the_candles_keep_a_quarter_of_the_pane_margins_included(browser, width, height):
    """Framing 88, lot 0 (cause established on ENA's real 1h candles, 2026-12-07): `oiFitLevels` kept the Target at .19067
    while the candles made 25 % of the price range — the scale's margins (.18 and .14) brought them to about 17 % of the
    pane: 77 px of 402. The quarter is the pane's, margins included; the Target left out is named at the edge."""
    p, _ = _open(browser, width, height, plan=ENA_1H, hourly=True)
    v = p.evaluate(VIEW)
    assert v["candlesPx"] >= v["h"] * 0.25, v
    assert ["up", "Target $0.19067"] in p.evaluate(EDGES)
    p.close()


def test_ena_on_1h_on_a_phone_the_legend_on_three_lines_the_candles_keep_a_quarter_of_the_pane(browser):
    """Framing 88, B6 (the adverse review's finding « the phone's legend margin »): on a phone `under()` raises the top margin up to .45 under the legend (`chart.py`, `oiLegend`);
    25 % of the price range then made about 10 % of the pane. The quarter is measured on the pane as it is, its margins
    raised by the legend included."""
    p, _ = _open(browser, 400, 760, plan=ENA_1H, hourly=True)
    #: THE LEGEND ON THREE LINES, as a long close and its volume wrap on a narrow phone
    p.add_style_tag(content="#oichart .ohlc{max-width:96px!important}")
    p.evaluate("document.getElementById('oichart').oiChart.oiLegend()")
    p.wait_for_timeout(400)
    assert p.evaluate(LEGEND_LINES) >= 3
    top = p.evaluate("document.getElementById('oichart').oiChart.oiSeries.priceScale().options().scaleMargins.top")
    assert top > 0.18, top
    v = p.evaluate(VIEW)
    assert v["candlesPx"] >= v["h"] * 0.25, (v, top)
    assert p.evaluate(UNNAMED) == []
    p.close()


def test_ena_on_1h_the_target_and_the_liquidation_out_of_the_frame_together_each_named_at_its_edge(browser):
    """Framing 88, A1 (the adverse review's finding « every line of the plan out of the frame named »): the candles kept to a quarter of the pane take the liquidation out of the frame with the Target;
    every real line out of the frame is named at the edge with its price — the entry and the stop, in the frame, are not."""
    p, _ = _open(browser, 1280, 680, plan=ENA_1H, hourly=True)
    edges = p.evaluate(EDGES)
    assert ["up", "Target $0.19067"] in edges and ["down", "Liquidation $0.073935"] in edges, edges
    assert not [e for e in edges if e[1].startswith(("Entry", "Stop"))], edges
    assert p.evaluate(UNNAMED) == []
    #: READ OVER THE CANDLES (the ergonomics review of 0735e332): each name at an edge on a nearly opaque chip
    chips = p.evaluate("[...document.querySelectorAll('#oichart [data-edge]')].filter(t=>!t.hidden)"
                       ".map(t=>getComputedStyle(t).backgroundColor)")
    assert chips and set(chips) == {"rgba(11, 14, 19, 0.92)"}, chips
    p.close()


#: THE FRAME'S PRICES: those at the pane's top and bottom margins (what the frame takes, whatever the margins) and the
#: legend's lines
FRAME = """() => {const c=document.getElementById('oichart').oiChart,s=c.oiSeries,h=c.paneSize().height,
  m=s.priceScale().options().scaleMargins;return [s.coordinateToPrice(h*m.top),s.coordinateToPrice(h*(1-m.bottom)),m.top];}"""


#: A TARGET JUST INSIDE THE PHONE'S THRESHOLD (400 × 760, the `jump` scene): the candles .087–.12 down to the entry
#: .084228, the pane 332 px, the top kept for the legend's three lines .238 (`oiReserve`) and the bottom margin .14 —
#: the frame takes a Target up to .16856. It was .1713 while the share was the legend's two lines as drawn (.196): the
#: frame now counts on the legend's third line before it comes, so the threshold moves down
PHONE_THRESHOLD = (".084228", ".08645", ".168", ".073935")


@pytest.mark.parametrize("width,height", [(1280, 680), (400, 760)])
def test_ena_on_1h_without_the_wick_the_candles_keep_a_quarter_of_the_pane(browser, width, height):
    """The ergonomics review of 3e839bc3: the quarter was met through the single wick at .12. The same plan over the flat
    candles alone (.087–.093), measured on their bodies and wicks."""
    p, _ = _open(browser, width, height, plan=ENA_1H, hourly={"wick": False})
    v = p.evaluate(VIEW)
    assert v["candlesPx"] >= v["h"] * 0.25, v
    assert ["up", "Target $0.19067"] in p.evaluate(EDGES)
    assert p.evaluate(UNNAMED) == []
    p.close()


def test_on_a_phone_a_crosshair_move_that_wraps_the_legend_leaves_the_frame_as_it_was(browser):
    """The code review of 3e839bc3 (`chart.py`, `oiRoom`): the frame read the scale's margins as they were, and the legend
    raises its top margin on each crosshair move whose candle wraps it (`oiLegend`, `under`) — a level near the threshold
    went in and out of the frame under the finger. The share of the pane is the one kept for the legend (`oiReserve`)."""
    p, _ = _open(browser, 400, 760, plan=PHONE_THRESHOLD, hourly={"jump": True})
    w = p.evaluate("""() => {const d=document.querySelector('#oichart .ohlc div'),r=document.createRange();r.selectNodeContents(d);
      return r.getBoundingClientRect().width;}""")
    #: THE LEGEND AS WIDE AS THE LAST CANDLE'S LINE: the candle closing 11 % higher, one word longer, wraps it
    p.add_style_tag(content="#oichart .ohlc{max-width:%dpx!important}" % (w + 3))
    p.evaluate("document.getElementById('oichart').oiChart.oiLegend()")
    p.wait_for_timeout(300)
    assert p.evaluate(LEGEND_LINES) == 2
    before, edges = p.evaluate(FRAME), p.evaluate(EDGES)
    pt = p.evaluate("""() => {const c=document.getElementById('oichart').oiChart,d=c.oiSeries.data(),r=c.chartElement().getBoundingClientRect();
      return {x:r.left+c.timeScale().timeToCoordinate(d[d.length-20].time),y:r.top+c.paneSize().height/2};}""")
    p.mouse.move(pt["x"], pt["y"])
    p.wait_for_timeout(400)
    assert p.evaluate(LEGEND_LINES) == 3
    after = p.evaluate(FRAME)
    assert after[2] > before[2], (before, after)
    #: within a pixel's rounding (a pixel is about .00026 here)
    assert after[0] == pytest.approx(before[0], rel=1e-3) and after[1] == pytest.approx(before[1], rel=1e-3), (before, after)
    assert p.evaluate(EDGES) == edges
    p.close()


#: THE CANDLES' HEIGHT, THE PANE'S, AND THE PLAN'S LINES IN THE FRAME
STEP = """() => {const c=document.getElementById('oichart').oiChart,s=c.oiSeries,r=c.timeScale().getVisibleLogicalRange(),
  h=c.paneSize().height,rows=s.data().slice(Math.max(0,Math.ceil(r.from)),Math.floor(r.to)+1),
  hi=Math.max(...rows.map(b=>b.high)),lo=Math.min(...rows.map(b=>b.low));
  return [Math.round(s.priceToCoordinate(lo)-s.priceToCoordinate(hi)),h,Object.keys(c.oiHeld).filter(k=>{
    const y=s.priceToCoordinate(c.oiHeld[k].options().price);return y!==null&&y>=0&&y<=h;}).sort()];}"""


def test_on_a_phone_each_candle_hovered_then_a_tick_that_wraps_the_legend_keep_the_frame_s_lines_and_a_quarter(browser):
    """The code review of 893f0b3b (`chart.py`, `oiLegend`, `under`): the share of the pane the frame counted on was a copy
    (`c.oiFit`) taken at the draw and again with no candle under the crosshair — a candle hovered that wrapped the legend
    raised its margin while the copy stayed, and the candles fell under a quarter of the pane (framing 88, B6). The
    frame now counts on the top kept for the legend's three lines (`oiReserve`), which the legend's margin never
    exceeds: whatever the legend says, the lines in the frame stay the same and the candles keep a quarter."""
    p, _ = _open(browser, 400, 760, plan=PHONE_THRESHOLD, hourly={"jump": True})
    w = p.evaluate("""() => {const d=document.querySelector('#oichart .ohlc div'),r=document.createRange();r.selectNodeContents(d);
      return r.getBoundingClientRect().width;}""")
    #: THE LEGEND AS WIDE AS THE LAST CANDLE'S LINE: the candle closing 11 % higher, one word longer, wraps it
    p.add_style_tag(content="#oichart .ohlc{max-width:%dpx!important}" % (w + 3))
    p.evaluate("document.getElementById('oichart').oiChart.oiLegend()")
    p.wait_for_timeout(300)
    px, h, lines = p.evaluate(STEP)
    #: AT THE THRESHOLD, THE TARGET IN THE FRAME
    assert "Target" in lines and px >= h * 0.25, (px, h, lines)
    xs = p.evaluate("""() => {const c=document.getElementById('oichart').oiChart,s=c.oiSeries,t=c.timeScale(),r=t.getVisibleLogicalRange(),
      b=c.chartElement().getBoundingClientRect();return {y:b.top+c.paneSize().height/2,xs:s.data()
      .slice(Math.max(0,Math.ceil(r.from)),Math.floor(r.to)+1).map(k=>b.left+t.timeToCoordinate(k.time))};}""")
    wrapped = 0
    for x in xs["xs"]:
        p.mouse.move(x, xs["y"])
        p.wait_for_timeout(40)
        wrapped = max(wrapped, p.evaluate(LEGEND_LINES))
        got = p.evaluate(STEP)
        assert got[2] == lines and got[0] >= got[1] * 0.25, (x, got, lines)
    assert wrapped == 3
    #: A TICK THAT WRAPS THE LEGEND, the cursor off the candles: the legend narrower, the live price read again
    p.mouse.move(2, 2)
    #: 60 % of the last candle's line, not 30 px less: the runner's font is narrower than the Mac's, and 30 px left
    #: its legend on two lines (full proof of 6b6ff5bc, run 47905057916)
    p.add_style_tag(content="#oichart .ohlc{max-width:%dpx!important}" % int(w * 0.6))
    p.evaluate("document.dispatchEvent(new CustomEvent('oi-mid',{detail:{net:document.getElementById('oichart')"
               ".oiChart.oiNet,mids:{ENA:'.0905'}}}))")
    p.wait_for_timeout(400)
    assert p.evaluate(LEGEND_LINES) >= 3
    got = p.evaluate(STEP)
    assert got[2] == lines and got[0] >= got[1] * 0.25, (got, lines)
    p.close()


#: THE PRICE SCALE SET SO THAT THE STOP'S LINE (.08645) RUNS BY THE LIBRARY'S MARK, its top at .0928 (`setVisibleRange`
#: maps the range inside the scale's margins)
STOP_BY_LOGO = """() => {const c=document.getElementById('oichart').oiChart,s=c.oiSeries,h=c.paneSize().height,
  g=document.querySelector('#oichart #tv-attr-logo').getBoundingClientRect(),r=c.chartElement().getBoundingClientRect(),
  m=s.priceScale().options().scaleMargins,ly=(g.top+g.bottom)/2-r.top,top=.0928,
  bottom=top-(top-.08645)*h*(1-m.top-m.bottom)/(ly-m.top*h);
  s.priceScale().setVisibleRange({from:bottom,to:top});}"""
#: A CONFIGURATION'S LEVEL NAMED ON THE CHART (`oiNamed`, as the page draws a configuration's B and C): « Weekly open »
#: at `px`, on a unit longer than the chart's
NAME_LEVEL = """(px) => {const e=document.getElementById('oichart'),c=e.oiChart;
  oiNamed(e,c,c.oiSeries,{named:[{kind:'level',title:'Weekly open',price:px,tf_s:1e9}]},c.oiTfS);}"""
#: EVERY TWO BOXES SHOWN OVER THE CHART LAID OVER EACH OTHER — the names, the handles, the library's mark (kept 2 px
#: apart: the delta ergonomics review of df1dc054, « Entry » edge to edge on top of it): [one, the other]
OVERLAPS = """() => {const boxes=[...document.querySelectorAll('#oichart .oiheld,#oichart .oiaim,#oichart .oinamed,#oichart .oigrip')]
    .filter(t=>!t.hidden).map(t=>[t.textContent||'handle '+t.dataset.k,t.getBoundingClientRect(),0]),
  g=document.querySelector('#oichart #tv-attr-logo'),b=g&&g.getBoundingClientRect(),bad=[];
  if(b&&b.width)boxes.push(['mark',b,2]);
  boxes.forEach(([n,r,m],i)=>boxes.slice(i+1).forEach(([k,q,e])=>{const x=Math.max(m,e);
    if(r.left<q.right+x&&r.right>q.left-x&&r.top<q.bottom+x&&r.bottom>q.top-x)bad.push([n,k]);}));
  return bad;}"""
#: THE LAYOUT RUN TWICE IN A ROW GIVES THE SAME PLACES
TWICE = """() => {const c=document.getElementById('oichart').oiChart,
  snap=()=>JSON.stringify(c.oiItems.map(i=>[i.kind,i.el.hidden,i.el.style.top,i.el.style.left,i.el.textContent]));
  c.oiLayout();const a=snap();c.oiLayout();return a===snap()||[a,snap()];}"""
#: EVERY BOX SHOWN OUT OF THE PANE'S WIDTH, UNDER THE PRICE AXIS (the code review of 40cabe16): [box, left, right, width]
OUTSIDE = """() => {const c=document.getElementById('oichart').oiChart,w=c.paneSize().width;
  return [...document.querySelectorAll('#oichart .oiheld,#oichart .oiaim,#oichart .oinamed,#oichart .oigrip')].filter(t=>!t.hidden)
    .map(t=>[t.textContent||'handle '+t.dataset.k,t.offsetLeft,t.offsetLeft+t.offsetWidth,w]).filter(([,l,r])=>l<0||r>w);}"""
#: THE SCENES: Hyperliquid's 1h candles (`_hourly`), the stop's line by the library's mark, a level's price
#: (`oiNamed`), the price a part of the order still rests at (« Limit »), what the page does before the gestures
#: — THE ROW CROWDED (the code review of 40cabe16): the stop's line by the mark, named as a limit chosen at the trade
#: (`oiHeldName`), the entry and the liquidation named at the lower edge: the mark, the handle, « Limit · Fib 61.8% »
#: and « ↓ Entry $0.084228 » on one row, 12 px more than a 400 px phone's pane (« Limit · Fib 50% » fits it to 1 px)
PLACEMENT = {"wick": (True, False, .0905, None, None), "flat": ({"wick": False}, False, .0905, None, None),
             "dip": ({"dip": True}, False, .0905, None, None), "stop-by-mark": ({"wick": False}, True, .0905, None, None),
             "level-by-stop": ({"wick": False}, False, .0863, None, None),
             "partial": ({"wick": False}, False, .0905, ".0866", None),
             "crowded-row": ({"wick": False}, True, .0905, None, "oiHeldName('Stop', 'Limit · Fib 61.8%', 'limit')")}


@pytest.mark.parametrize("order", ["levels-last", "orders-last"])
@pytest.mark.parametrize("scene", list(PLACEMENT))
@pytest.mark.parametrize("width,height", [(1280, 680), (400, 760)])
def test_no_name_handle_or_mark_lies_over_another_whatever_the_gesture(browser, width, height, scene, order):
    """The code reviews of df1dc054, e7465b05 and 893f0b3b, and the ergonomics review of 0735e332: a name over the library's
    mark, a handle over it, a name under its own handle once the levels' names were placed after the orders', a name
    over another line's handle. Every fix had added one rule per pair of boxes; the chart's one layout (`oiLayout`)
    places each box after every box already placed that its row meets. After each gesture — the draw, a scroll of the
    time axis, a drag of the price axis, a candle hovered, the stop's handle hidden and shown again, the levels and the
    orders registered again in either order —: no two boxes over each other, every one within the pane's width (the code
    review of 40cabe16: pushed right without a bound, a name ran under the price axis on a phone) and its band, shrunk
    rather than moved (the code review of d91c7d04), and the layout run twice gives the same; the levels' lines drawn
    again, never added (`c.oiNamedLines`)."""
    hourly, by_mark, level, rest, extra = PLACEMENT[scene]
    p, _ = _open(browser, width, height, plan=ENA_1H, hourly=hourly, rest=rest)
    again = ["document.getElementById('oichart').oiChart.oiReplan(document.getElementById('oichart').oiChart.oiP)"]
    named = ["(%s)(%s)" % (NAME_LEVEL, level)]

    def register():
        for js in (again + named if order == "levels-last" else named + again):
            p.evaluate(js)

    def check(step):
        p.wait_for_timeout(450)
        assert p.evaluate(OVERLAPS) == [], step
        assert p.evaluate(OUTSIDE) == [], step
        assert p.evaluate(BANDS) == [], step
        assert p.evaluate(TWICE) is True, step

    register()
    if by_mark:
        p.evaluate(STOP_BY_LOGO)
    if extra:
        p.evaluate(extra)
    check("draw")
    assert p.evaluate("[...document.querySelectorAll('#oichart .oinamed')].some(t=>!t.hidden)")
    p.evaluate("(() => { const t = document.getElementById('oichart').oiChart.timeScale(); t.scrollToPosition(t.scrollPosition() - 3, false); })()")
    check("time scroll")
    pt = p.evaluate("""() => {const c=document.getElementById('oichart').oiChart,r=c.chartElement().getBoundingClientRect(),
      w=c.priceScale('right').width();return {x:r.right-w/2,y:r.top+c.paneSize().height/2,l:r.left+c.paneSize().width/2};}""")
    p.mouse.move(pt["x"], pt["y"])
    p.mouse.down()
    p.mouse.move(pt["x"], pt["y"] + 60, steps=6)
    p.mouse.up()
    check("price-axis drag")
    p.mouse.move(pt["l"], pt["y"])
    check("hover")
    shown = "(() => { const g = document.querySelector('#oichart .oigrip[data-k=Stop]'); return !!g && !g.hidden; })()"
    was = p.evaluate(shown)
    p.locator('#oiprep [data-menu=stop]').click()
    check("handle hidden")
    assert not p.evaluate(shown)
    p.keyboard.press("Escape")
    check("handle shown")
    assert p.evaluate(shown) == was
    register()
    check("registered again")
    #: ONE LINE PER LEVEL NAMED, however often the levels are registered again (the code review of 40cabe16)
    assert p.evaluate("document.getElementById('oichart').oiChart.oiNamedLines.length") == 1
    p.close()


#: EVERY NAME SHOWN OUT OF ITS BAND, PAST THE PANE'S WIDTH, NOT WHOLE, AND EVERY REAL LINE WITHOUT ITS NAME (the code
#: review of d91c7d04, Fable's rule): the bands — under the legend one row per name at the top edge, over the time axis
#: one per name at the bottom edge and 3 px clear of it, the frame's names between —; a box whose content runs past it,
#: a price cut; an order's line, or a level's in the pane, whose name is hidden
BANDS = """() => {const e=document.getElementById('oichart'),c=e.oiChart,s=c.oiSeries,pane=c.paneSize().height,wide=c.paneSize().width,
    lg=e.querySelector('.ohlc'),floor=lg.offsetTop+lg.offsetHeight+2,
    shown=[...e.querySelectorAll('.oiheld,.oiaim,.oinamed')].filter(t=>!t.hidden),
    nu=shown.filter(t=>t.dataset.edge==='up').length,nd=shown.filter(t=>t.dataset.edge==='down').length,
    band={up:[floor,floor+16*nu],mid:[floor+16*nu,pane-3-16*nd],down:[pane-3-16*nd,pane]},bad=[];
  shown.forEach(t=>{const b=band[t.dataset.edge||'mid'],top=t.offsetTop,bot=top+t.offsetHeight,l=t.offsetLeft,
      r=l+t.offsetWidth,p=t.querySelector('.oip');
    if(top<b[0]||bot>b[1])bad.push(['band',t.textContent,top,bot,b]);
    if(l<0||r>wide)bad.push(['width',t.textContent,l,r,wide]);
    if(t.scrollWidth>t.clientWidth)bad.push(['box cut',t.textContent,t.scrollWidth,t.clientWidth]);
    if(!p||p.scrollWidth>p.clientWidth)bad.push(['price cut',t.textContent]);});
  c.oiItems.forEach(i=>{if(!i.el.hidden||(i.kind!=='held'&&i.kind!=='named'))return;
    const y=s.priceToCoordinate(i.kind==='held'&&(window.oiHeldOverride||{})[i.key]?window.oiHeldOverride[i.key].price:i.price);
    if(i.kind==='held'||(y!==null&&y>=0&&y<=pane))bad.push(['hidden',i.key||i.text,y]);});
  return bad;}"""
#: THE PRICE SCALE SET SO THAT `px` LIES AT `y` IN THE PANE, `top` THE PRICE AT ITS TOP (as `STOP_BY_LOGO`)
AT_Y = """([px, y, top]) => {const c=document.getElementById('oichart').oiChart,s=c.oiSeries,h=c.paneSize().height,
  m=s.priceScale().options().scaleMargins,bottom=top-(top-px)*h*(1-m.top-m.bottom)/(y-m.top*h);
  s.priceScale().setVisibleRange({from:bottom,to:top});}"""
#: TWO LEVELS NAMED IN THE CHART (`oiNamed`), on a unit longer than the chart's
TWO_LEVELS = """() => {const e=document.getElementById('oichart'),c=e.oiChart;
  oiNamed(e,c,c.oiSeries,{named:[{kind:'level',title:'Weekly open',price:.0895,tf_s:1e9},
                                 {kind:'level',title:'Previous week low · Fib 61.8%',price:.0905,tf_s:1e9}]},c.oiTfS);}"""
#: THE CROWDED SCENES (the code review of d91c7d04): « New stop · pending » and the stop named « Limit · Fib 61.8% »
#: out of the frame, under it with the entry and the liquidation, the Target over it; the stop's line by the library's
#: mark; the stop's line 10 px over the time axis; eight names — five orders' lines, the stop proposed, two levels
CROWDED = {
    "off-frame": ["oiPropose(.0855, true, 'Stop')", "oiHeldName('Stop', 'Limit · Fib 61.8%', 'limit')",
                  """(() => {const h=document.getElementById('oichart').oiChart.paneSize().height;
                     (%s)([.0875, h, .0935]);})()""" % AT_Y],
    "stop-by-mark": [STOP_BY_LOGO],
    "ten-over-the-axis": ["""(() => {const h=document.getElementById('oichart').oiChart.paneSize().height;
                            (%s)([.08645, h - 10, .0935]);})()""" % AT_Y],
    "eight-names": ["oiPropose(.0872, true, 'Stop')", TWO_LEVELS],
}


def _crowd(p, scene):
    """The scene's gestures, in order, the layout settled."""
    for step in CROWDED[scene]:
        p.evaluate(step)
        p.wait_for_timeout(150)
    p.wait_for_timeout(500)


@pytest.mark.parametrize("scene", list(CROWDED))
@pytest.mark.parametrize("width,height", [(320, 760), (360, 760), (400, 760), (1280, 680)])
def test_a_name_never_changes_row_for_its_width_it_shrinks_its_price_whole_each_in_its_band(browser, width, height, scene):
    """The code review of d91c7d04: a name too wide for its row took the next one — on a small phone none was left and an
    order's name was hidden; a name in the frame pushed down ran over the time axis. Fable's rule: three bands set
    before any name is placed (the top edge's names under the legend, the bottom edge's over the time axis, the frame's
    between), a name never changes row because of its width, it shrinks — its title cut with « … », its price whole.
    On a 320, 360 and 400 px phone and on a computer, in every crowded scene: no real line's name hidden, every name in
    its band and within the pane's width, whole, no two boxes over each other (the mark and the handles included)."""
    p, _ = _open(browser, width, height, plan=ENA_1H, hourly={"wick": False}, rest=".0866")
    _crowd(p, scene)
    assert p.evaluate(BANDS) == []
    assert p.evaluate(OVERLAPS) == []
    if scene == "off-frame":
        assert {"New stop · pending $0.085500", "Limit · Fib 61.8% $0.086450"} <= {t for e, t in p.evaluate(EDGES) if e == "down"}
    p.close()


#: EVERY NAME'S PLACE AND WIDTH LIMIT: [text, top, left, max-width]
PLACES = """() => [...document.querySelectorAll('#oichart .oiheld,#oichart .oiaim,#oichart .oinamed,#oichart .oigrip')]
  .filter(t=>!t.hidden).map(t=>[t.className+':'+(t.dataset.k||t.textContent),t.style.top,t.style.left,t.style.maxWidth])"""
#: THE NAMES' WIDTHS, IN THE FONT DRAWN
WIDTHS = "[...document.querySelectorAll('#oichart .oiheld,#oichart .oinamed')].filter(t=>!t.hidden).map(t=>t.offsetWidth)"
#: THE LAYOUT RUN ONCE, EVERY READ OF A NAME'S WIDTH OR BOX IT MAKES: [the property read]
LAID_WITHOUT_WIDTHS = """() => {const c=document.getElementById('oichart').oiChart,reads=[],kept=[],
    named=x=>!!(x&&x.closest&&x.closest('.oiheld,.oinamed,.oiaim'));
  const spy=(proto,k)=>{const d=Object.getOwnPropertyDescriptor(proto,k);kept.push([proto,k,d]);
    Object.defineProperty(proto,k,d.get?{configurable:true,get(){if(named(this))reads.push(k);return d.get.call(this);}}
      :{configurable:true,writable:true,value:function(...a){if(named(this))reads.push(k);return d.value.apply(this,a);}});};
  spy(HTMLElement.prototype,'offsetWidth');spy(Element.prototype,'clientWidth');spy(Element.prototype,'scrollWidth');
  spy(Element.prototype,'getBoundingClientRect');spy(Element.prototype,'getClientRects');
  try{c.oiLayout();}finally{kept.forEach(([proto,k,d])=>Object.defineProperty(proto,k,d));}
  return reads;}"""
#: THE FACES A FONT IS LOADED FROM, the first one found on the machine: Courier New and Courier on this Mac; Liberation
#: Mono on the CI runner, from `fonts-liberation`, which Playwright's `install --with-deps` puts there; DejaVu Sans Mono
#: on most Linux (the full proof of #1645: Courier alone, `load()` rejected on ubuntu-24.04 with a `NetworkError`)
FONT_SOURCES = 'local("Courier New"), local("Courier"), local("Liberation Mono"), local("DejaVu Sans Mono")'
#: A FONT LOADED UNDER THE PAGE'S FAMILY (another face, wider, so that the change shows): null once loaded, else why not
#: — added to the page's fonts before it loads, as a web font arrives, so that the page hears `loadingdone`
FONT_LOADED = """async (src) => {const f=new FontFace('IBM Plex Sans',src);document.fonts.add(f);
  try{await f.load();}catch(e){document.fonts.delete(f);return String(e&&e.name)+': '+String(e&&e.message);}
  await document.fonts.ready;return f.status==='loaded'?null:'status '+f.status;}"""


def _load_font(p):
    """A font loaded under the page's family from `FONT_SOURCES` — failing, with what to install, when none of its faces
    exists on this machine."""
    why = p.evaluate(FONT_LOADED, FONT_SOURCES)
    assert why is None, (f"no face of FONT_SOURCES ({FONT_SOURCES}) could be loaded on this machine ({why}): install one "
                         "(fonts-liberation on Linux, which `playwright install --with-deps` brings) or add one it has")


@pytest.mark.parametrize("width,height", [(400, 760), (1280, 680)])
def test_a_name_s_place_is_the_same_with_the_web_font_blocked_then_loaded(browser, width, height):
    """The code review of 40cabe16, then of d91c7d04 and f7b81693: the names were laid out on their widths, measured in
    the fallback font while IBM Plex was blocked, again when it arrived — a name could change row with the font. The
    names opened with the web font blocked (the test's own routing), then a font loaded under its family and the layout
    run: it reads no name's width, and every name and handle is where it was, its width limit the same, each one whole."""
    p, _ = _open(browser, width, height, plan=ENA_1H, hourly={"wick": False}, rest=".0866")
    _crowd(p, "off-frame")
    before, wide = p.evaluate(PLACES), p.evaluate(WIDTHS)
    _load_font(p)
    p.wait_for_timeout(600)
    assert p.evaluate(WIDTHS) != wide, "the font loaded draws the names at the widths of the fallback: no change to test"
    assert p.evaluate(LAID_WITHOUT_WIDTHS) == []
    assert p.evaluate(PLACES) == before
    assert p.evaluate(BANDS) == [] and p.evaluate(OVERLAPS) == []
    p.close()


#: THE FONTS' `loadingdone` LISTENERS IN PLACE (`window.oiFontListeners`), counted before the page's script runs
FONT_LISTENERS = """(() => {const f=document.fonts,add=f.addEventListener.bind(f),rm=f.removeEventListener.bind(f),on=new Set();
  window.oiFontListeners=on;
  f.addEventListener=function(t,h,o){if(t==='loadingdone')on.add(h);return add(t,h,o);};
  f.removeEventListener=function(t,h,o){if(t==='loadingdone')on.delete(h);return rm(t,h,o);};})();"""


def test_the_legend_s_top_and_the_names_are_taken_again_when_the_web_font_arrives_nothing_called_by_hand(browser):
    """The code review of f7b81693 (`chart.py`, `oiReserve`): on every first visit the top kept for the legend and the
    names under it stayed measured in the fallback font, the fonts' trigger gone with the widths. A font loaded, nothing
    called by hand: the top kept for the legend measured again (a value set before the font is gone), the names laid out
    again; the chart drawn again at another unit, then back, one listener left per chart with a legend — none kept for
    a chart the page has drawn again (the leak of d91c7d04's listener)."""
    p, _ = _open(browser, 1280, 680, plan=ENA_1H, hourly={"wick": False}, rest=".0866", init=FONT_LISTENERS)
    p.evaluate("""() => {const c=document.getElementById('oichart').oiChart,z=c.paneSize(),f=c.oiLayout;window.oiLaid=0;
      c.oiLayout=function(){window.oiLaid++;return f.apply(this,arguments);};
      c.oiReserveAt={key:z.width+'|'+z.height,top:.3};}""")
    _load_font(p)
    p.wait_for_timeout(600)
    assert p.evaluate("document.getElementById('oichart').oiChart.oiReserveAt.top") != .3
    assert p.evaluate("window.oiLaid") >= 1
    for tf, s in (("4h", 14400), ("1h", 3600)):
        p.locator(f'#oitf [data-tf="{tf}"]').click()
        p.wait_for_function(f"document.querySelector('#oichart')?.oiChart?.oiTfS === {s}", timeout=8000)
        p.wait_for_timeout(600)
    assert p.evaluate("window.oiFontListeners.size") == p.evaluate("(window.oiCharts||[]).filter(c=>c.oiLegend).length") == 1
    p.close()


def test_a_chart_with_a_legend_and_no_named_line_measures_its_legend_again_when_the_web_font_arrives(browser):
    """The code review of dfe358b1 (`chart.py`, the fonts' listener in `oiLayoutOn`): only a chart with a named line had
    it — an asset page without a position or an idea, the common case, kept its legend's top in the fallback font. A
    chart drawn with the legend and no line (no order, no level), then a font loaded, nothing called by hand: its top
    kept for the legend measured again (a value set before the font is gone); one listener per chart with a legend."""
    p, _ = _open(browser, 1280, 680, plan=ENA_1H, hourly={"wick": False}, init=FONT_LISTENERS)
    p.evaluate("""() => {const e=document.createElement('div');e.style.cssText='width:600px;height:400px';document.body.appendChild(e);
      const c=document.getElementById('oichart').oiChart;
      window.oiBare=oiDrawChart(e,Object.assign({},c.oiP,{held:[],trigger:null}),{web:true,bg:'#0b0e13'});}""")
    p.wait_for_timeout(500)
    assert p.evaluate("!window.oiBare.oiLayout && !!window.oiBare.oiLegend")
    p.evaluate("() => {const z=window.oiBare.paneSize();window.oiBare.oiReserveAt={key:z.width+'|'+z.height,top:.3};}")
    _load_font(p)
    p.wait_for_timeout(600)
    assert p.evaluate("window.oiBare.oiReserveAt.top") != .3
    assert p.evaluate("window.oiFontListeners.size") == p.evaluate("(window.oiCharts||[]).filter(c=>c.oiLegend).length") == 2
    p.close()


#: EVERY NAME DRAWN PAST THE PANE'S WIDTH, UNDER THE PRICE AXIS — its children included, unless its box cuts them:
#: [name, the right of what is drawn]
PAINTED = """() => {const e=document.getElementById('oichart'),c=e.oiChart,wide=c.paneSize().width,x=e.getBoundingClientRect().left;
  return [...e.querySelectorAll('.oiheld,.oiaim,.oinamed')].filter(t=>!t.hidden).map(t=>{const b=t.getBoundingClientRect(),
      cut=getComputedStyle(t).overflowX!=='visible';let r=b.right;
    [...t.children].forEach(k=>{const q=k.getBoundingClientRect().right;r=Math.max(r,cut?Math.min(q,b.right):q);});
    return [t.textContent,Math.round(r-x)];}).filter(([,r])=>r>wide);}"""


def test_three_handles_by_the_mark_on_a_320_px_phone_no_name_is_drawn_under_the_price_axis(browser):
    """The code review of f7b81693 (`chart.py`, the name's box): a name's width is bounded, but a price and its arrow
    wider than the room its row leaves ran out of the box, under the price axis. The stop's, the entry's and the Target's
    handles on one row by the library's mark on a 320 px phone, the entry and the liquidation named at the lower edge
    on that row: nothing drawn past the pane's width (the box cuts it; the price itself is cut in this extreme case only,
    a limit written in the PR)."""
    p, _ = _open(browser, 320, 760, plan=ENA_1H, hourly={"wick": False})
    p.evaluate(STOP_BY_LOGO)
    p.wait_for_timeout(300)
    p.evaluate("""() => {const c=document.getElementById('oichart').oiChart,at=c.oiHeld.Stop.options().price;window.oiGrip=()=>true;
      c.oiHeld.Entry.applyOptions({price:at});c.oiHeld.Target.applyOptions({price:at});c.oiLayout();}""")
    p.wait_for_timeout(300)
    lefts = p.evaluate("[...document.querySelectorAll('#oichart .oigrip')].filter(g=>!g.hidden).map(g=>g.offsetLeft).sort((a,b)=>a-b)")
    assert lefts == [52, 84, 116]
    assert p.evaluate(PAINTED) == []
    p.close()


@pytest.mark.parametrize("under", [10, 16.7], ids=["in-the-band", "lifted-to-the-band-s-end"])
def test_a_name_lifted_off_the_price_s_line_never_straddles_its_own_line_under_the_top_edge_s_names(browser, under):
    """The code review of f7b81693 (`chart.py`, the lift): a name the live price's line would cross goes above its own
    line only while there is room under the legend — tested against the legend, not against the top edge's names under
    it; lifted into their band, it was pushed down again over its own line. The resting « Limit » at the last close,
    its line `under` px under the band of « ↑ Target »: 10 px, its name under its line; 16.7 px, its name lifted to the
    band's first row, the room exact (the code review of dfe358b1: `>` refused a lift that fits) — never across."""
    p, _ = _open(browser, 1280, 680, plan=ENA_1H, hourly={"wick": False}, rest=".0887")
    #: the price at the scale's top margin over the line's when the line is under that margin, else under it
    p.evaluate("""() => {const e=document.getElementById('oichart'),c=e.oiChart,lg=e.querySelector('.ohlc'),
        floor=lg.offsetTop+lg.offsetHeight+2,y=floor+16+%s,m=c.oiSeries.priceScale().options().scaleMargins;
      (%s)([.0887, y, y > m.top * c.paneSize().height ? .0895 : .088]);}""" % (under, AT_Y))
    p.wait_for_timeout(500)
    box = p.evaluate("""() => {const c=document.getElementById('oichart').oiChart,
      t=[...document.querySelectorAll('#oichart .oiheld')].find(t=>!t.hidden&&t.textContent==='Limit');
      return {y:c.oiSeries.priceToCoordinate(.0887),top:t.offsetTop,bottom:t.offsetTop+t.offsetHeight,
        edges:[...document.querySelectorAll('#oichart [data-edge=up]')].filter(t=>!t.hidden).length};}""")
    assert box["edges"] == 1
    assert (box["top"] >= box["y"] if under == 10 else box["bottom"] <= box["y"]), box
    p.close()


def test_a_chart_laid_out_while_hidden_is_laid_out_again_when_shown(browser):
    """The code review of d91c7d04: the names laid out while the chart was hidden (no legend, no mark to read) stayed
    there once it was shown, until the page laid them out again by hand. The orders' names registered again while the
    chart is hidden, past their replay at 400 ms, then the chart shown — and nothing called by hand: every name in its
    band, none over another."""
    p, _ = _open(browser, 400, 760, plan=ENA_1H, hourly={"wick": False}, rest=".0866")
    _crowd(p, "eight-names")
    p.evaluate("""(() => { const e = document.getElementById('oichart'), c = e.oiChart; e.style.display = 'none';
      c.oiReplan(c.oiP); })()""")
    p.wait_for_timeout(700)
    p.evaluate("document.getElementById('oichart').style.display = ''")
    p.wait_for_timeout(300)
    assert p.evaluate(BANDS) == []
    assert p.evaluate(OVERLAPS) == []
    p.close()


@pytest.mark.parametrize("short", [False, True], ids=["long", "short"])
def test_a_losing_position_s_entry_never_pushes_its_stop_out_of_the_frame(browser, short):
    """The code review of df1dc054 (`chart.py`, the frame's levels kept nearest first): on a losing position the entry,
    nearer to the candles than the stop, was kept first, and the stop then failed the quarter — the stop out of the
    frame, the entry in. The stop first: the entry joins only while the stop stays with it. Over the flat candles
    (.087–.0928): the stop alone keeps 45 % of the range, the entry alone 61 %, both 35 % (under 25 / .68)."""
    plan = (".0833", ".0998", ".03", ".13") if short else (".0965", ".08", ".19067", ".06")
    p, _ = _open(browser, 1280, 680, short=short, plan=plan, hourly={"wick": False})
    y, h = p.evaluate("""(x) => {const c=document.getElementById('oichart').oiChart;
      return [c.oiSeries.priceToCoordinate(x),c.paneSize().height];}""", float(plan[1]))
    assert 0 <= y <= h, (y, h)
    edges = p.evaluate(EDGES)
    assert not [e for e in edges if e[1].startswith("Stop")], edges
    #: THE ENTRY OUT OF THE FRAME, NAMED AT ITS EDGE WITH ITS PRICE: under the candles on a short, over them on a long
    assert ["down" if short else "up", "Entry " + p.evaluate(f"oiPrice({plan[0]})")] in edges, edges
    assert p.evaluate(UNNAMED) == []
    v = p.evaluate(VIEW)
    assert v["candlesPx"] >= v["h"] * 0.25, v
    p.close()


@pytest.mark.parametrize("width,height", [(1280, 680), (400, 760)])
def test_on_a_flat_market_the_open_position_s_entry_is_in_the_frame_beside_its_stop(browser, width, height):
    """The ergonomics review of 0735e332, its cause read in `chart.py` (`autoscaleInfoProvider`: `xs = [tg, pp.stop]`): the
    frame weighed the stop and the Target, never the entry — on main as here. Over flat candles (.087–.0928) the entry at
    .084228 stayed out of the frame, « ↓ Entry » at its edge, while the candles would keep 60 % of the pane with it. The
    entry is a level of the frame as the stop is."""
    p, _ = _open(browser, width, height, plan=ENA_1H, hourly={"wick": False})
    y, h = p.evaluate("""() => {const c=document.getElementById('oichart').oiChart;
      return [c.oiSeries.priceToCoordinate(.084228),c.paneSize().height];}""")
    assert 0 <= y <= h, (y, h)
    assert not [e for e in p.evaluate(EDGES) if e[1].startswith("Entry")]
    v = p.evaluate(VIEW)
    assert v["candlesPx"] >= v["h"] * 0.25, v
    p.close()


def test_a_scale_without_value_names_no_line_at_an_edge(browser):
    """The code review of 3e839bc3 (`chart.py`, `oiHeldNames`): when the scale gives no value at all (a place before it
    is ready), every line has no coordinate and each was sent to an edge by the last close, the entry and the stop with
    them. A line is named on its side only when the scale says which price is at its middle; otherwise no name. The time
    axis scrolled into the empty future still gives a value (the library frames the last price, .0851–.0945 on this
    scene): each line is judged against that frame, a name at the edge for a line out of it only."""
    p, _ = _open(browser, 1280, 680, plan=ENA_1H, hourly=True)
    p.evaluate("""() => {const c=document.getElementById('oichart').oiChart,n=c.oiSeries.data().length;
      c.timeScale().setVisibleLogicalRange({from:n+60,to:n+200});}""")
    p.wait_for_timeout(500)
    assert p.evaluate(UNNAMED) == []
    p.evaluate("""() => {const c=document.getElementById('oichart').oiChart,s=c.oiSeries;
      s.priceToCoordinate=()=>null;s.coordinateToPrice=()=>null;c.oiPlaceNames();}""")
    assert p.evaluate(EDGES) == []
    p.close()


def test_the_price_proposed_out_of_the_frame_is_named_at_its_edge(browser):
    """Framing 88, B7 (the adverse review's finding « every real line has its edge name »): the stop proposed (`oiPropose`, typed in its window or dragged) out of the frame, named at the
    edge with its price, as the stop in force's own lines."""
    p, _ = _open(browser, 1280, 680, plan=ENA_1H, hourly=True)
    p.evaluate("oiPropose(.05, false, 'Stop')")
    p.wait_for_timeout(400)
    assert ["down", "New stop $0.050000"] in p.evaluate(EDGES)
    assert p.evaluate(UNNAMED) == []
    p.close()


def test_the_rest_of_a_partial_order_out_of_the_frame_is_named_at_its_edge(browser):
    """Framing 88, B7: a part filled, its rest still on the book (« Limit ») under the frame, named at the edge with its
    price."""
    p, _ = _open(browser, 1280, 680, plan=ENA_1H, hourly=True, rest=".07")
    assert ["down", "Limit $0.070000"] in p.evaluate(EDGES)
    assert p.evaluate(UNNAMED) == []
    p.close()


def test_a_line_whose_coordinate_is_null_is_named_at_the_edge_on_its_side(browser):
    """Framing 88, B7 (`chart.py`, `oiHeldNames`): a line the price scale gives no coordinate was hidden without a name at
    any edge. Named on its side of the frame, with its price."""
    p, _ = _open(browser, 1280, 680, plan=ENA_1H, hourly=True)
    p.evaluate("""() => {const c=document.getElementById('oichart').oiChart,s=c.oiSeries,f=s.priceToCoordinate.bind(s);
      s.priceToCoordinate=x=>x===.19067||x===.073935?null:f(x);c.oiPlaceNames();}""")
    edges = p.evaluate(EDGES)
    assert ["up", "Target $0.19067"] in edges and ["down", "Liquidation $0.073935"] in edges, edges
    p.close()


def test_a_line_whose_coordinate_is_null_inside_the_frame_is_named_at_no_edge(browser):
    """The code review of df1dc054 (`chart.py`, `side`): a line without coordinate was sent to an edge by the price at the
    frame's middle, its price inside the frame or not. Named at an edge only when its price is over the frame's top or
    under its bottom."""
    p, _ = _open(browser, 1280, 680, plan=ENA_1H, hourly=True)
    p.evaluate("""() => {const c=document.getElementById('oichart').oiChart,s=c.oiSeries,f=s.priceToCoordinate.bind(s);
      s.priceToCoordinate=x=>x===.084228||x===.08645?null:f(x);c.oiPlaceNames();}""")
    edges = p.evaluate(EDGES)
    assert not [e for e in edges if e[1].startswith(("Entry", "Stop"))], edges
    assert ["up", "Target $0.19067"] in edges, edges
    p.close()


def test_the_entry_the_frame_weighs_is_the_one_the_chart_draws(browser):
    """The code review of df1dc054: the frame weighed the payload's entry, the plan's box the entry applied on the page
    (`window.oiPlanEntryAt`, kept across a timeframe switch). One entry on both: the one drawn."""
    p, _ = _open(browser, 1280, 680, plan=ENA_1H, hourly={"wick": False})
    p.evaluate("""() => {window.oiPlanEntryAt=.0815;const c=document.getElementById('oichart').oiChart;
      c.oiSeries.priceScale().applyOptions({autoScale:true});c.oiReplan(c.oiP);}""")
    p.wait_for_timeout(300)
    y, h = p.evaluate("""() => {const c=document.getElementById('oichart').oiChart;
      return [c.oiSeries.priceToCoordinate(.0815),c.paneSize().height];}""")
    assert 0 <= y <= h, (y, h)
    p.close()


def test_after_a_vertical_drag_of_the_price_axis_each_line_out_of_the_frame_is_named_at_its_edge(browser):
    """Framing 88, B7: the names were placed again on a change of the time range only; a drag of the price axis took a
    line out of the frame (or brought it back) and its name at the edge did not follow."""
    p, _ = _open(browser, 1280, 680, plan=ENA_1H, hourly=True)
    for dy in (-140, 260):
        before = p.evaluate(VIEW)["axis"]
        pt = p.evaluate("""() => {const c=document.getElementById('oichart').oiChart,r=c.chartElement().getBoundingClientRect(),
          w=c.priceScale('right').width();return {x:r.right-w/2,y:r.top+c.paneSize().height/2};}""")
        p.mouse.move(pt["x"], pt["y"])
        p.mouse.down()
        p.mouse.move(pt["x"], pt["y"] + dy, steps=8)
        p.mouse.up()
        p.wait_for_timeout(300)
        after = p.evaluate(VIEW)["axis"]
        assert after != before, (before, after)
        assert p.evaluate(UNNAMED) == [], (dy, after, p.evaluate(EDGES))
    p.close()


def test_a_drag_of_the_price_axis_takes_the_levels_names_with_their_lines(browser):
    """The code review of e7465b05 (`chart.py`, the scale watcher, pre-existing): a drag of the price axis placed the
    orders' names again, never the levels' (`oiNamed`) — « Weekly open » stayed where its line had been."""
    p, _ = _open(browser, 1280, 680, plan=ENA_1H, hourly={"wick": False})
    p.evaluate(NAME_LEVEL, 0.0905)
    p.wait_for_timeout(600)
    at = """() => {const c=document.getElementById('oichart').oiChart,t=document.querySelector('#oichart .oinamed');
      return [t.hidden,t.offsetTop,Math.round(c.oiSeries.priceToCoordinate(.0905)-17)];}"""
    hidden, top, want = p.evaluate(at)
    assert not hidden and abs(top - want) <= 1, (top, want)
    pt = p.evaluate("""() => {const c=document.getElementById('oichart').oiChart,r=c.chartElement().getBoundingClientRect(),
      w=c.priceScale('right').width();return {x:r.right-w/2,y:r.top+c.paneSize().height/2};}""")
    p.mouse.move(pt["x"], pt["y"])
    p.mouse.down()
    p.mouse.move(pt["x"], pt["y"] + 120, steps=8)
    p.mouse.up()
    p.wait_for_timeout(400)
    hidden, top2, want2 = p.evaluate(at)
    assert abs(want2 - want) > 8, (want, want2)
    assert not hidden and abs(top2 - want2) <= 1, (top2, want2)
    p.close()


def test_a_drag_on_the_price_axis_scales_the_chart_one_in_the_pane_takes_the_stop(browser):
    for where in ("axis", "pane"):
        p, data = _open(browser, 1440, 900)
        pt = p.evaluate("""() => {const c=document.getElementById('oichart').oiChart,r=c.chartElement().getBoundingClientRect(),
          w=c.priceScale('right').width();return {axis:r.right-w/2,pane:r.left+400,y:r.top+c.oiSeries.priceToCoordinate(.079)};}""")
        x = pt[where]
        p.mouse.move(x, pt["y"])
        p.mouse.down()
        p.mouse.move(x, pt["y"] - 24, steps=6)
        p.mouse.up()
        p.wait_for_timeout(300)
        e = p.evaluate(ED)
        if where == "axis":
            assert e is None
        else:
            #: THE WINDOW ON THE PRICE DRAGGED, NO KEYBOARD RAISED BY A RELEASE, NOTHING SENT
            assert e and 0.079 < float(e["value"]) < 0.0815 and not e["active"], e
            p.keyboard.press("Escape")
            p.wait_for_timeout(200)
        assert p.evaluate("document.getElementById('oichart').oiChart.oiHeld.Stop.options().price") == 0.079
        assert data["writes"] == []
        #: ITS HANDLE ON THE LEFT, NEVER BY THE PRICE AXIS
        g = p.evaluate("(() => { const g = document.querySelector('#oichart .oigrip:not([hidden])'); return g ? g.offsetLeft : null; })()")
        assert g is not None and g < 200, g
        p.close()


def test_each_row_s_menu_whole_its_close_pressed_on_its_own_row(browser):
    p, _ = _open(browser, 1280, 800)
    for i, coin in ((0, "ENA"), (1, "xyz:CL")):
        p.locator('.bpanel[data-panel=Positions] .lgm summary').nth(i).click()
        p.wait_for_timeout(200)
        got = p.evaluate("""() => {const out={};for (const g of ['reduce','close']) {const m=document.querySelector('.lgm[open] [data-lg='+g+']'),
          r=m.getBoundingClientRect();out[g]=r.bottom<=innerHeight&&r.top>=0&&document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)===m;}
          out.coin=document.querySelector('.lgm[open]').closest('[data-coin]').dataset.coin;return out;}""")
        assert got == {"reduce": True, "close": True, "coin": coin}, (i, got)
        p.locator('.lgm[open] [data-lg=close]').click()
        p.wait_for_timeout(200)
        assert p.evaluate("document.querySelector('.wz[data-line]').getAttribute('data-line')") == coin
        p.locator('.wz .no').click()
        p.wait_for_timeout(100)
    p.close()


@pytest.mark.parametrize("width", [1280, 390])
def test_the_signal_s_card_arrives_folded_no_date_and_trend_line_over_the_units_the_fold_kept(browser, width):
    p, data = _open(browser, width, 800)
    assert p.evaluate("document.querySelector('#oiideas .ih').getAttribute('aria-expanded')") == "false"
    assert p.evaluate("document.querySelectorAll('.sctx').length") == 0
    #: OPENED BY A PRESS, IT STAYS OPEN WHEN WHAT IT SAYS CHANGES
    p.locator("#oiideas .ih").click()
    p.wait_for_timeout(200)
    assert p.evaluate("document.querySelector('#oiideas .ih').getAttribute('aria-expanded')") == "true"
    v = copy.deepcopy(data["view"])
    v["ideas"]["sig"] = "ticket-ena-watching/watching-2"
    v["ideas"]["html"] = v["ideas"]["html"].replace('data-sig="ticket-ena-watching/watching"',
                                                    'data-sig="ticket-ena-watching/watching-2"')
    data["view"] = v
    _read(p, False, data)
    assert p.evaluate("document.querySelector('#oiideas').dataset.sig") == "ticket-ena-watching/watching-2"
    assert p.evaluate("document.querySelector('#oiideas .ih').getAttribute('aria-expanded')") == "true"
    p.close()


# -- the corrected mock-up, 1796555864-7b22 (GO of Vincent, 2026-12-06) ---------------------------------------------

#: THE EDITOR AS DRAWN: in the ticket, right under its row; its title and × hidden; the row under it below it (pushed,
#: never covered); its field, Cancel and Confirm each the element under their own centre
INL = """() => {const m=document.querySelector('.pm.full');if(!m)return null;const prev=m.previousElementSibling,next=m.nextElementSibling,
  top=(e)=>{const r=e.getBoundingClientRect();return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);},
  head=m.querySelector('.pmh');
  return {inl:m.classList.contains('inl'),ticket:!!m.closest('#oiprep'),row:prev&&prev.dataset.row,
    head:!!head&&getComputedStyle(head).display!=='none',
    pushed:!next||next.getBoundingClientRect().top>=m.getBoundingClientRect().bottom-1,
    hit:['.pin','.pno','.pgo'].map(s=>{const e=m.querySelector(s),r=e.getBoundingClientRect();
      return r.top>=0&&r.bottom<=innerHeight&&top(e)===e;})};}"""


@pytest.mark.parametrize("width,height", [(1440, 900), (1280, 680), (390, 640)])
def test_the_editor_sits_in_the_ticket_under_its_row_and_stays_there_through_a_redraw(browser, width, height):
    """C6 as drawn (mock-up 1796555864-7b22): « La ligne active s'ouvre dans le ticket, à sa place » — on a computer and a
    phone alike, no popup over the ticket, no title nor ×; the block drawn again by a read keeps it under the same row,
    its draft, its focus and its selection."""
    p, data = _open(browser, width, height)
    v0 = p.evaluate(VIEW)
    SCROLLS = "[window.scrollY, (document.querySelector('.dside') || {}).scrollTop || 0]"
    if width >= 900:                                    # a trade column taller than its window: it scrolls in itself
        p.evaluate("document.querySelector('.dside').style.maxHeight = '300px'")
    p.locator('#oiprep [data-menu=target]').scroll_into_view_if_needed()
    s0 = p.evaluate(SCROLLS)
    p.locator('#oiprep [data-menu=target]').click()
    p.wait_for_timeout(400)
    s1 = p.evaluate(SCROLLS)
    got = p.evaluate(INL)
    assert got == {"inl": True, "ticket": True, "row": "target", "head": False, "pushed": True,
                   "hit": [True, True, True]}, got
    #: IN THE TICKET'S OWN COLOUR (W2, 2026-12-06: on a phone the ticket is a card, its editor showed the page's darker
    #: colour): the editor's held top as the ticket under it, at every width
    bg = p.evaluate("""() => { const c = e => getComputedStyle(e).backgroundColor, t = document.querySelector('#oiprep');
      let e = t, b = c(e); while (b === 'rgba(0, 0, 0, 0)' && e.parentElement) { e = e.parentElement; b = c(e); }
      return [c(document.querySelector('.pm.inl .pmtop')), b]; }""")
    assert bg[0] == bg[1], bg
    p.keyboard.type("0.1123")
    p.keyboard.press("Shift+ArrowLeft")
    #: THE FIELD BEING TYPED NEVER LEAVES THE DOCUMENT (independent review of 4f918bff: iOS closes the keyboard of a
    #: focused field taken out of the page, and a `focus()` given back by a script does not open it again): the read
    #: draws the ticket around the editor, never through it
    p.evaluate("""() => { const ed = document.querySelector('.pm.inl'); window.__oiOut = 0;
      new MutationObserver(ms => ms.forEach(m => m.removedNodes.forEach(n => { if (n === ed || n.contains(ed)) window.__oiOut++; })))
        .observe(document.body, {childList: true, subtree: true});
      window.__oiRow = document.querySelector('#oiprep [data-menu=target]').closest('.hr'); }""")
    _read(p, False, data)
    #: THE BLOCK DRAWN AGAIN FOR REAL (second review pass): its old row gone, a new one in its place, the editor under it
    assert p.evaluate("window.__oiOut") == 0
    assert p.evaluate("!window.__oiRow.isConnected && document.querySelector('.pm.inl').previousElementSibling"
                      ".querySelector('[data-menu=target]') !== null")
    got, e = p.evaluate(INL), p.evaluate(ED)
    assert got["row"] == "target" and got["ticket"] and e["value"] == "0.1123" and e["active"] and e["sel"] == [5, 6], (got, e)
    #: THE CHART UNMOVED (C1); CANCEL GIVES THE ROW BACK ITS FOCUS AND LEAVES THE TICKET AS IT WAS
    assert p.evaluate(VIEW)["axis"] == v0["axis"] or width < 900
    p.locator(".pm .pno").click()
    p.wait_for_timeout(200)
    assert p.evaluate("document.querySelectorAll('#oiprep .pm').length") == 0
    assert p.evaluate("document.activeElement.getAttribute('data-menu')") == "target"
    #: AND EVERYTHING BACK WHERE IT WAS (the audit of 071404ba; review of 2d7723ff, finding 1: on a computer the trade
    #: column scrolls in itself, the page never): the page's scroll and the column's, moved to bring the editor in view
    assert p.evaluate(SCROLLS) == s0, (s0, s1)
    assert data["writes"] == []
    p.close()


@pytest.mark.parametrize("width", [1280, 390])
def test_a_position_s_stop_from_its_positions_row_opens_the_ticket_s_editor_another_asset_its_own_window(browser, width):
    """The mock-up's Positions tab: the asset's own position's Stop opens the same editor as the ticket's row; another
    asset's line keeps its window (its title names that asset)."""
    p, _ = _open(browser, width, 800)
    if width < 900:
        p.locator('.btabs [data-tab="Positions"]').first.click()
        p.wait_for_timeout(200)
    p.locator('.bpanel[data-panel=Positions] [data-coin="ENA"] [data-lg=move_stop]').first.click()
    p.wait_for_timeout(400)
    got = p.evaluate(INL)
    assert got and got["inl"] and got["ticket"] and got["row"] == "stop", got
    p.locator(".pm .pno").click()
    p.wait_for_timeout(200)
    if width >= 900:
        p.locator('.bpanel[data-panel=Positions] [data-coin="xyz:CL"] [data-lg=move_stop]').first.click()
        p.wait_for_timeout(400)
        got = p.evaluate(INL)
        assert got and not got["inl"] and not got["ticket"] and got["head"], got
        assert "CL" in p.inner_text(".pm.full h3")
    p.close()


def test_the_account_not_read_is_said_by_the_alert_banner_gone_at_the_next_read(browser):
    """Arbitration 4 as drawn: the account not read is a state that lasts — the amber banner under the top bar, in the
    product's words (`ACCOUNT_UNREAD`), no action; a price being typed keeps its draft, its Confirm greyed without a
    word (rule 9); the first account drawn takes the banner away."""
    from openinterests.app import asset_page
    p, data = _open(browser, 1280, 800)
    assert p.evaluate("document.getElementById('oiunread')") is None
    p.locator('#oiprep [data-menu=stop]').click()
    p.keyboard.type("0.0802")
    _read(p, True, data)
    got = p.evaluate("""() => {const b=document.getElementById('oiunread');return b&&{text:b.innerText,after:b.previousElementSibling.classList.contains('top'),
      buttons:b.querySelectorAll('button').length,colour:getComputedStyle(b).color};}""")
    assert got == {"text": asset_page.ACCOUNT_UNREAD, "after": True, "buttons": 0, "colour": "rgb(240, 169, 59)"}, got
    e = p.evaluate(ED)
    assert e["value"] == "0.0802" and e["go"] and e["hold"] is None
    _read(p, False, data)
    assert p.evaluate("document.getElementById('oiunread')") is None and not p.evaluate(ED)["go"]
    p.close()


def test_no_fold_sign_on_the_asset_page_its_folds_say_show_or_hide(browser):
    """Vincent on the mock-up, 2026-12-06: « Je ne veux jamais voir ce petit signe-là de déplier/plier ». The signal's
    card, Levels, the folds by reason, the moves and Data's questions say their state in words or by their row alone;
    the menus' own chevrons (a ticket's Leverage, the account chip, the pane's column) stay: they open a menu."""
    from openinterests.app import price_window
    assert "⌃" not in price_window.SCRIPT and "⌄" not in price_window.SCRIPT
    p, _ = _open(browser, 1280, 800)
    card = "() => [document.querySelector('#oiideas .ih .shw').textContent, document.querySelectorAll('#oiideas .chev, #oiideas svg.chev').length]"
    assert p.evaluate(card) == ["Show", 0]
    p.locator("#oiideas .ih").click()
    p.wait_for_timeout(200)
    assert p.evaluate(card) == ["Hide", 0]
    p.locator('.btabs [data-tab="Data"]').first.click()
    p.wait_for_timeout(300)
    assert p.evaluate("document.querySelectorAll('.dq .dqc').length") == 0
    p.close()


def test_a_price_in_the_frame_is_never_also_named_at_its_edge_a_lower_name_clear_of_the_library_s_mark(browser):
    """Found on the captures of 6fecc5a0: a Target typed at .099468, drawn in the pane under the legend, was also named
    « ↑ Target $0.099468 » at the frame's edge; « ↓ Liquidation » lay over the library's mark, bottom left. A name at the
    edge is for a price out of the frame only, the lower ones clear of the mark (the mock-up's 56 px)."""
    p, _ = _open(browser, 1280, 680)
    top = p.evaluate("document.getElementById('oichart').oiChart.oiSeries.coordinateToPrice(8)")
    p.locator('#oiprep [data-menu=target]').click()
    p.keyboard.type(f"{top:.6f}")
    p.wait_for_timeout(400)
    aim = "(() => { const a = document.querySelector('#oichart .oiaim'); return !!a && !a.hidden; })()"
    assert not p.evaluate(aim)
    p.fill(".pm .pin", "0.2")
    p.wait_for_timeout(400)
    assert p.evaluate(aim)
    low = p.evaluate("[...document.querySelectorAll('#oichart [data-edge=down]')].filter(t=>!t.hidden).map(t=>t.offsetLeft)")
    assert low and min(low) >= 48, low
    p.close()
