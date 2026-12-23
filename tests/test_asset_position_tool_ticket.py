"""THE LONG / SHORT POSITION TOOL NEVER PREPARES NOR SENDS AN ORDER BEHIND THE TICKET'S BACK (framing 88, lot 4,
`openinterests-reviews/88-page-actif-decision/CADRAGE.md` §9, §9 bis A2, A3, B1, B2, B5): the tool launched from
« Indicators », drawn on the chart, sized by the ticket's own rule, « Prepare » writing a Limit preparation at its three
prices — the order is « Place order »'s alone.

The lot's criteria, one test each:
- the tool selected, a press on the real stop of a position moves nothing and opens nothing;
- « Prepare » with no position and no order writes a Limit preparation at the tool's three prices, in its direction;
- with a position or an order resting, « Prepare » is not offered, and the desk refuses it if sent all the same;
- no order call without the ticket's gesture;
- the size: the Profile's risk over the distance to the stop, the leverage the ticket's (its cap), rounded down to the
  contract's step — the ticket's own figures."""
from __future__ import annotations

import json
from decimal import ROUND_DOWN, Decimal as D

import pytest

from openinterests.app import web_decide as W
from openinterests.execution import margin as mg
from openinterests.orders import manual
from openinterests.orders import relay as RL
from tests.test_asset_page import browser, scene  # noqa: F401
from tests.test_drag_position_stop import (IN_FORCE, NAMES, PROPOSED, UNDER_ENTRY, _candles, _drag, _position, _shot,
                                           _y)
from tests.test_orders_enable_journey import B, GO, PLACE, _head, _trading, stack  # noqa: F401
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

TOOL = "(window.oiToolState && window.oiToolState())"
PREP = '#oichart .oiptb [data-tb="prep"]'
#: EVERY CALL THAT PREPARES OR SENDS AN ORDER: the relay's, the trader's ticket's
ORDER_CALLS = {RL.PREPARE_PATH, RL.RELAY_PATH, W.PLACE_ASSET_PATH, W.APPROVE_ASSET_PATH}


def signed_scene(f):
    """A browser journey of a signed account at Hyperliquid's double (`tests/test_orders_enable_journey.stack`)."""
    return pytest.mark.render(pytest.mark.journey(pytest.mark.real_account(f)))


# -- the size: the ticket's own -----------------------------------------------------------------------------------------

def _ticket(s, given):
    """The ticket's figures once « Prepare » has written the tool's preparation (B2: nothing typed kept)."""
    s.desk.prepare("AVAX", {"direction": given["direction"], "kind": "limit", "entry": given["entry"],
                            "stop": given["stop"], "target": given["target"], "size": "", "risk": "", "lev": "",
                            "origin": "", "bound": "", "tool": True})
    return s.desk.asset("AVAX")["figures"]


@pytest.mark.parametrize("given", (
    {"direction": "long", "entry": "10.2", "stop": "10.07", "target": "12"},
    {"direction": "short", "entry": "10.9", "stop": "11.03", "target": "10.1"}))
def test_the_tool_s_size_is_the_ticket_s_risk_over_the_stop_rounded_down_to_the_step(tmp_path, sdk_types, given):
    s = scene(tmp_path)
    got = s.desk.tool_size("AVAX", given)
    fig = _ticket(s, given)
    assert got["ok"] and got["why"] is None
    assert (got["qty"], got["risk"]) == (fig["qty"], fig["risk"])
    #: THE PROFILE'S RISK, $50 in the scene (« Risk $50.00 » for 250 AVAX at 0.2), over 0.13: 384.615…, DOWN to the step
    step = D(1).scaleb(-int(fig["szd"]))
    assert D(got["qty"]) == (D(50) / D("0.13")).quantize(step, rounding=ROUND_DOWN) == D("384.61")
    assert got["risk"] == "$50.00"                                  # 384.61 × 0.13 = 49.9993


def test_the_tool_s_leverage_is_the_ticket_s_capped_by_the_stop_and_the_market_s_maximum(tmp_path, sdk_types):
    s = scene(tmp_path)
    given = {"direction": "long", "entry": "10.2", "stop": "10.07", "target": "12"}
    got, fig = s.desk.tool_size("AVAX", given), _ticket(s, given)
    top = s.desk._max_leverage("AVAX")
    assert top and got["lev"] == fig["lev"] == min(mg.leverage(D("10.2"), D("10.07"), top, short=False), top)
    #: A STOP SO CLOSE THAT THE MARKET'S MAXIMUM CAPS THE LEVERAGE: the cap the ticket's
    near = {"direction": "long", "entry": "10.2", "stop": "10.19", "target": "12"}
    assert s.desk.tool_size("AVAX", near)["lev"] == top


def test_a_size_the_ticket_refuses_is_said_in_its_words_and_prepare_writes_nothing(tmp_path, sdk_types):
    """B1 (reviews of b577f428): a stop so close that the position passes the free margin — the ticket's own refusal,
    never a size; « Prepare » sent all the same writes nothing (the desk judges the tool's size again)."""
    near = {"direction": "long", "kind": "limit", "entry": "10.2", "stop": "10.19", "target": "12"}
    #: THE TICKET'S VERDICT ON THAT PREPARATION, WRITTEN AS THE TRADER WOULD TYPE IT
    t = scene(tmp_path / "ticket")
    t.desk.prepare("AVAX", near)
    said = t.desk.asset("AVAX")["why"]
    assert said and "does not cover" in said
    s = scene(tmp_path / "tool")
    got = s.desk.tool_size("AVAX", near)
    assert got["ok"] and got["qty"] is None and got["risk"] is None and got["why"] == said[:1].upper() + said[1:]
    out = s.desk.prepare("AVAX", dict(near, size="", risk="", lev="", origin="", bound="", tool=True))
    assert out["ok"] is False and out["say"] == got["why"]
    assert manual.draft(s.root, "AVAX") is None


def test_prepare_with_its_stop_on_the_wrong_side_writes_nothing(tmp_path, sdk_types):
    s = scene(tmp_path)
    out = s.desk.prepare("AVAX", {"direction": "long", "kind": "limit", "entry": "10.2", "stop": "10.3", "target": "12",
                                  "tool": True})
    assert out["ok"] is False and out["say"] == "The stop 10.3 is not under the entry 10.2"
    assert manual.draft(s.root, "AVAX") is None


def test_the_tool_s_size_refused_says_the_ticket_s_reason_and_writes_nothing(tmp_path, sdk_types):
    s = scene(tmp_path)
    rev = manual.revision(s.root, "AVAX")
    got = s.desk.tool_size("AVAX", {"direction": "long", "entry": "10.2", "stop": "10.3", "target": "12"})
    assert got["ok"] is False and got["say"]
    assert manual.revision(s.root, "AVAX") == rev and manual.draft(s.root, "AVAX") is None


# -- in the browser, a signed account at Hyperliquid's double -------------------------------------------------------------

def _tool(p, direction):
    """The tool chosen in « Indicators », drawn and selected."""
    p.click(".indb")
    p.click(f'.ilw [data-tool="{direction}"]')
    p.wait_for_function(f"{TOOL} && {TOOL}.sel && document.querySelector('#oichart .oipt .oiptl')", timeout=10000)


def _set(p, entry, stop, target, sized=True):
    """The tool's three prices typed in its settings, then its size asked of the desk (`sized` False: its refusal)."""
    if p.evaluate("document.querySelector('#oichart .oipts').hidden"):
        p.click('#oichart .oiptb [data-tb="set"]')
    for k, v in (("e", entry), ("s", stop), ("t", target)):
        sel = f'#oichart .oipts [data-ts="{k}"]'
        p.fill(sel, str(v))
        p.dispatch_event(sel, "change")
    p.wait_for_function(f"{TOOL}.entry === {entry} && {TOOL}.stop === {stop} && {TOOL}.sized && "
                        f"{TOOL}.q.{'qty' if sized else 'why'}", timeout=15000)


def _calls(p, stack):
    """Every request the page sends to the desk from now on: its paths."""
    seen = []
    p.on("request", lambda r: seen.append(r.url[len(stack.origin):].split("?")[0])
         if r.url.startswith(stack.origin + "/api/") else None)
    return seen


def _offered(p) -> bool:
    return p.evaluate(f"(() => {{ const b = document.querySelector('{PREP}'); return !!b && !b.hidden"
                      " && b.offsetParent !== null; })()")


def _forced(p, entry="10.2", stop="10.1", target="10.6"):
    """« Prepare »'s change sent by the page itself, as a stale tab would: the desk's answer."""
    return p.evaluate("""([e, s, t]) => { const P = document.getElementById('oiprep');
      return fetch('/api/asset/prepare', {method: 'POST', headers: {'Content-Type': 'application/json', 'X-OI-Decide': '1'},
        body: JSON.stringify({coin: 'AVAX', changes: {direction: 'long', kind: 'limit', entry: e, stop: s,
          target: t, tool: true, base: P.dataset.rev || '0', page: true}})}).then(r => r.json()); }""",
                      [entry, stop, target])


def _draft(stack):
    from openinterests.account import files as af
    with af.account(B):
        return manual.revision(stack.root, "AVAX"), manual.draft(stack.root, "AVAX")


@signed_scene
def test_the_tool_selected_a_press_on_the_real_stop_moves_nothing_and_opens_nothing(stack, browser):
    """A2: a position held (AVAX long, its stop 10), the tool selected; the real stop pressed, dragged under the entry and
    released — no « Move stop » window, the stop in force at 10, no price proposed, nothing sent; its lines dimmed, its
    handle hidden. « Prepare » is not offered there (A3), and the desk refuses it if sent all the same (B5)."""
    p = _position(stack, browser)
    calls = _calls(p, stack)
    _tool(p, "long")
    assert p.evaluate("document.getElementById('oichart').classList.contains('oiptdim')")
    assert p.evaluate("document.getElementById('oichart').oiChart.oiHeld.Stop.options().color").startswith("rgba(")
    _drag(p, to=_y(p, UNDER_ENTRY))
    p.wait_for_timeout(800)
    assert p.query_selector(".pm") is None
    assert p.evaluate(IN_FORCE) == 10 and p.evaluate(PROPOSED) is None and "Stop" in p.evaluate(NAMES)
    assert not _offered(p)
    _shot(p, "tool-position-1440.png")
    rev = _draft(stack)
    #: THE DOUBLE'S MINUTE IS NOT HYPERLIQUID'S (as the stack's own `budget.minute`): the scene's views spent the pages'
    #: share, and the desk's fresh read of the account must be made
    stack.desk.trading.budget.pages.share = 10 ** 9
    said = _forced(p)
    #: REFUSED FOR THE POSITION READ AT HYPERLIQUID NOW, NOTHING WRITTEN
    assert said["ok"] is False and said["say"] == W.OPEN_ON_ASSET, said
    assert _draft(stack) == rev
    assert stack.hl.sent == [] and not ORDER_CALLS & set(calls), calls
    #: UNSELECTED (Escape), THE REAL STOP IS ITS OWN AGAIN, its colour back
    p.keyboard.press("Escape")
    p.wait_for_function(f"!{TOOL}.sel")
    assert p.evaluate("document.getElementById('oichart').oiChart.oiHeld.Stop.options().color") == "#F0616D"   # lot 6b: the page's red


@signed_scene
def test_with_an_order_resting_prepare_is_not_offered(stack, browser):
    """A3: a Limit resting on the book (« Long · Limit »): the tool selected offers settings, lock and bin, never
    « Prepare »; sent all the same, the desk refuses it (B5) and the order rests as it was."""
    from tests.test_drag_position_stop import _candles as candles
    candles(stack)
    p = _trading(stack, browser, 1280, {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    p.click(GO)
    _head(p, "Long · Limit")
    stack.hl.sent.clear()
    _tool(p, "short")
    p.wait_for_timeout(500)
    assert not _offered(p)
    stack.desk.trading.budget.pages.share = 10 ** 9                # the double's minute, as in the test above
    said = _forced(p)
    assert said["ok"] is False and said["say"] == W.OPEN_ON_ASSET
    assert stack.hl.sent == [] and len(stack.hl.resting) >= 1


def _blank(stack, browser, width):
    """A signed account trading, nothing held nor resting, AVAX's chart drawn: the ticket a blank preparation."""
    _candles(stack)
    p = _trading(stack, browser, width, {"kind": "market"})
    p.wait_for_function("(() => { const c = document.getElementById('oichart').oiChart;"
                        " return c && c.oiSeries.data().length > 20; })()", timeout=20000)
    p.evaluate("document.getElementById('oichart').scrollIntoView({block: 'center'})")
    return p


@signed_scene
@pytest.mark.parametrize("direction,prices,width", (("long", ("10.2", "10.1", "10.6"), 1280),
                                                    ("short", ("10.8", "10.9", "10.4"), 400)))
def test_prepare_with_nothing_open_writes_a_limit_at_the_tool_s_three_prices_in_its_direction(stack, browser, direction,
                                                                                               prices, width):
    """A3, B2: « Prepare » offered; pressed, the ticket a Limit in the tool's direction at its Entry, its Stop and its
    Target, nothing typed kept (size, risk, leverage, origin); the ticket's size the tool's (B1); the tool removed; no
    order called."""
    p = _blank(stack, browser, width)
    _tool(p, direction)
    _set(p, *prices)
    qty = p.evaluate(f"{TOOL}.q.qty")
    p.wait_for_function(f"(() => {{ const b = document.querySelector('{PREP}'); return b && !b.hidden; }})()", timeout=10000)
    _shot(p, f"tool-{direction}-{width}.png")
    calls = _calls(p, stack)
    p.click(PREP)
    p.wait_for_function(f"!{TOOL} && !document.querySelector('#oichart .oipt')", timeout=15000)
    p.wait_for_function("(() => { const k = document.querySelector('#oiprep [data-set=\"kind\"][aria-pressed=\"true\"]');"
                        " return k && k.dataset.v === 'limit'; })()", timeout=15000)
    from openinterests.account import files as af
    with af.account(B):
        d = manual.draft(stack.root, "AVAX")
    assert (d["direction"], d["kind"], D(d["entry"]), D(d["stop"]), D(d["target"])) == (
        direction, "limit", *map(D, prices))
    assert not {"size", "risk", "lev", "origin", "bound"} & set(d)
    #: THE TICKET'S SIZE THE TOOL'S (B1)
    p.wait_for_function(PLACE + "()", timeout=15000)
    assert f"${(D(qty) * D(prices[0])).quantize(D(1)):,}" in p.inner_text("#oiprep")      # its Size, in USDC
    _shot(p, f"tool-after-prepare-{width}.png")
    assert W.PREPARE_PATH in calls and not ORDER_CALLS & set(calls) and stack.hl.sent == [], calls


@signed_scene
@pytest.mark.parametrize("width", (1280, 400))
def test_the_bar_s_long_and_short_tools_draw_it_with_tradingview_s_small_labels(stack, browser, width):
    """Framing 88, C1 (Vincent, 2026-12-08: Long / Short « en raccourci dans la barre, au niveau des timeframes, du menu
    indicateur ») and C2 (« Open P&L: 0, Qty: n » and « Risk/Reward Ratio: x », TradingView's, small, one line each; on
    a phone « Qty n · RR x »): the bar's two buttons draw the tool, pressed while it is theirs. Since
    framing 106, lot 5, they are the drawing bar's Position group, the pencil's list on a phone."""
    p = _blank(stack, browser, width)

    def pick(k):
        p.click('#oidb [data-dt="pos"] > i' if width >= 900 else '.tvb [data-dt="pen"]')
        p.click(f'.dfy [data-go="{k}"]')
    pick("long")
    p.wait_for_function(f"{TOOL} && {TOOL}.dir === 'long' && {TOOL}.sel", timeout=10000)
    if width >= 900:
        assert p.get_attribute('#oidb [data-dt="pos"]', "aria-pressed") == "true"
    _set(p, "10.2", "10.1", "10.6")
    qty, mid = p.evaluate(f"{TOOL}.q.qty"), p.locator('#oichart .oiptl[data-l="m"]')
    #: TRADINGVIEW'S WORDS AND ITS OPEN PNL (Vincent, 2026-12-09: « recopie le même style, le même design »): the last
    #: price against the Entry for the Qty
    pnl = p.evaluate(f"(function(){{var d=document.getElementById('oichart').oiChart.oiSeries.data();"
                     f"return ((d[d.length-1].close-10.2)*{qty}).toFixed(2);}})()")
    assert mid.inner_text() == (f"Open PnL: {pnl}, Qty: {qty}\nRisk/reward ratio: 4.00" if width >= 600
                                else f"Qty {qty} · RR 4.00")
    assert mid.bounding_box()["height"] <= (40 if width >= 600 else 22)
    if width >= 600:
        #: AND IT FOLLOWS THE PRICE (review of 6f83443b): under the Entry, red and negative
        p.evaluate("['test', 'main'].forEach(n => document.dispatchEvent(new CustomEvent('oi-mid',"
                   " {detail: {net: n, mids: {AVAX: '10.0'}}})))")
        assert mid.inner_text().startswith(f"Open PnL: {(10.0 - 10.2) * float(qty):.2f},"), mid.inner_text()
        assert p.evaluate("getComputedStyle(document.querySelector('#oichart .oiptl[data-l=\"m\"]')).backgroundColor") \
            == "rgb(242, 54, 69)"
    bg ="(function(k){return getComputedStyle(document.querySelector('#oichart .oiptl[data-l=\"'+k+'\"]')).backgroundColor;})"
    assert (p.evaluate(bg + "('t')"), p.evaluate(bg + "('s')")) == ("rgb(8, 153, 129)", "rgb(242, 54, 69)")
    #: THE ENTRY LINE NEVER UNDER THE MIDDLE LABEL (Vincent, 2026-12-09: « je ne vois même pas le prix d'entrée parce
    #: qu'il est recouvert par la box »): on its Target's side — above the line on a long, under it on a short
    clear = ("(function(){var c=document.getElementById('oichart').oiChart,G=c.oiTG,"
             "m=document.querySelector('#oichart .oiptl[data-l=\"m\"]'),t=parseFloat(m.style.top);"
             "return (" + TOOL + ".dir==='long')?G.ye-(t+m.offsetHeight):t-G.ye;})()")
    assert p.evaluate(clear) > 0
    pick("short")
    p.wait_for_function(f"{TOOL} && {TOOL}.dir === 'short'", timeout=10000)
    p.wait_for_function(f"!isNaN({clear})", timeout=10000)
    assert p.evaluate(clear) > 0


@signed_scene
def test_the_tool_dragged_by_its_body_moves_left_in_time_its_prices_kept(stack, browser):
    """Vincent, 2026-12-09: « je peux même pas le bouger depuis le côté gauche. J'ai à aller à droite : c'est très pénible
    à utiliser » — the tool stayed fixed after the last candle. As TradingView's, its body dragged moves it in time
    too: 150 px to the left, it follows, on the past candles; a straight horizontal drag keeps its three prices."""
    p = _blank(stack, browser, 1280)
    _tool(p, "long")
    _set(p, "10.2", "10.1", "10.6")
    geo = "(function(){var G=document.getElementById('oichart').oiChart.oiTG;return [G.x0,G.x1];})()"
    x0, x1 = p.evaluate(geo)
    r = p.locator("#oichart").bounding_box()
    y = r["y"] + p.evaluate("document.getElementById('oichart').oiChart.oiTG.ye") - 12
    start = r["x"] + (x0 + x1) / 2
    p.mouse.move(start, y)
    p.mouse.down()
    p.mouse.move(start - 150, y, steps=6)
    p.mouse.up()
    p.wait_for_timeout(300)
    nx0, nx1 = p.evaluate(geo)
    assert x0 - nx0 > 120 and abs((nx1 - nx0) - (x1 - x0)) < 2, (x0, x1, nx0, nx1)
    _shot(p, "tool-moved-left-1280.png")
    assert (p.evaluate(f"{TOOL}.entry"), p.evaluate(f"{TOOL}.stop"), p.evaluate(f"{TOOL}.target")) == (10.2, 10.1, 10.6)


@signed_scene
def test_a_change_of_timeframe_keeps_the_chart_s_zoom_and_the_tool_at_its_time(stack, browser):
    """Vincent, 2026-12-09, his two recordings: « à chaque fois que je passe d'une time frame à une autre, ça saute
    complètement […] tous les boxes passent par-dessus ». As TradingView: the new unit drawn at the same zoom, its last
    candle where the last one was; the tool at the same time, never re-placed by bars, the chart's frame never moved
    for it."""
    import re
    import time
    from tests.test_asset_page_load_budget import UNIT_MS, _candles as _hl
    p = _blank(stack, browser, 1280)
    now = int(time.time() * 1000)

    def outside(r):
        try:
            req = json.loads(r.request.post_data or "").get("req")
        except (ValueError, AttributeError):
            req = None
        if isinstance(req, dict) and req.get("interval") in UNIT_MS:
            step = UNIT_MS[req["interval"]]
            return r.fulfill(json=_hl(now // step * step + step, step))
        return r.fulfill(status=404, body="")
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), outside)
    _tool(p, "long")
    C = "document.getElementById('oichart').oiChart"
    view = (f"(function(){{var c={C},d=c.oiSeries.data(),ts=c.timeScale();return [ts.options().barSpacing,"
            f"ts.logicalToCoordinate(d.length-1),c.oiTG?c.oiTG.x0:null,c.oiTfS];}})()")
    #: THE TOOL'S ONE SCROLL APPLIED BEFORE THE FRAME IS READ (full proof 48421668580, 4 bars off on Linux): near the
    #: right edge the tool scrolls the chart (`oiToolStart`), which the library applies at its next frame; Linux's
    #: narrower labels cross that edge, the Mac's do not
    p.evaluate("new Promise(function (r) { requestAnimationFrame(function () { requestAnimationFrame(r); }); })")
    bs, last, _x0, _tf = p.evaluate(view)
    t0 = p.evaluate(f"{TOOL}.t0")
    p.click('#oitf [data-tf="1h"]')
    p.wait_for_function(f"(function(){{var c={C};return c&&c.oiTfS===3600&&c.oiTG&&c.oiSeries.data().length>20;}})()",
                        timeout=10000)
    p.wait_for_timeout(400)
    bs1, last1, x0, _ = p.evaluate(view)
    assert abs(bs1 - bs) < .01 and abs(last1 - last) <= 2, (bs, bs1, last, last1)
    at = p.evaluate(f"(function(){{var c={C},d=c.oiSeries.data();for(var i=0;i<d.length;i++)"
                    f"if(d[i].time==={t0})return c.timeScale().logicalToCoordinate(i);return null;}})()")
    assert at is not None and abs(x0 - at) <= 1, (x0, at)
    #: NOR AS A PANE'S MARKS CHANGE (Vincent, 2026-12-09, his third recording, 6 s without a gesture: « cet écran qui
    #: saute là, de gauche à droite »): the library sizes the price scale on the marks in view, by steps of 2 px, every
    #: pane under the chart sharing it; a CVD counted from the first candle in view changed its marks as the frame moved
    #: one candle, the scale narrowed, the frame moved again, each time the CVD was read. Here a pane whose marks are
    #: wide, then gone: as TradingView, the scale keeps the width it took, the candles never pushed sideways
    axis = f"{C}.priceScale('right').width()"
    p.evaluate(f"(function(){{var c={C};c.oiProbe=c.addSeries(LightweightCharts.LineSeries,{{}},1);"
               f"var d=c.oiSeries.data();c.oiProbe.setData(d.map(function(k,i){{return {{time:k.time,value:1e6+i}};}}));}})()")
    p.wait_for_timeout(300)
    wide, at = p.evaluate(axis), p.evaluate(view)[1]
    p.evaluate(f"(function(){{var c={C};c.removeSeries(c.oiProbe);c.removePane(1);}})()")
    p.wait_for_timeout(300)
    assert (p.evaluate(axis), round(p.evaluate(view)[1], 1)) == (wide, round(at, 1)), (wide, at, p.evaluate(axis))
    #: AND THE NEXT UNIT'S CHART KEEPS IT (independent review of fb376559: the units' marks alike here, the carry unproven)
    p.click('#oitf [data-tf="4h"]')
    p.wait_for_function(f"(function(){{var c={C};return c&&c.oiTfS===14400&&c.oiSeries.data().length>20;}})()",
                        timeout=10000)
    p.wait_for_timeout(400)
    assert p.evaluate(axis) == wide, (wide, p.evaluate(axis))


@signed_scene
def test_a_drawing_begun_or_moved_inside_the_tool_never_moves_the_tool(stack, browser):
    """Review of framing 106, lots 4 and 5: a line drawn from inside the position moved its three prices with it."""
    p = _blank(stack, browser, 1280)
    _tool(p, "long")
    _set(p, "10.2", "10.1", "10.6")
    p.evaluate("oiTSel(false)")
    was = p.evaluate(f"[{TOOL}.entry, {TOOL}.stop, {TOOL}.target, {TOOL}.t0]")
    x, y, w, h = p.evaluate("(() => { const c = document.getElementById('oichart').oiChart, G = c.oiTG,"
                            " r = c.chartElement().getBoundingClientRect();"
                            " return [r.left + G.x0, r.top + G.yt, G.x1 - G.x0, G.ye - G.yt]; })()")

    def drag(a, b):
        p.mouse.move(*a)
        p.mouse.down()
        p.mouse.move(*b, steps=4)
        p.mouse.up()
    p.click('#oidb [data-dt="lines"]')
    p.wait_for_function("window.oiDt && oiDrState().tool === 'trend'")
    drag((x + w * .2, y + h * .3), (x + w * .8, y + h * .7))
    assert p.evaluate("oiDrState().d.length") == 1
    assert p.evaluate(f"[{TOOL}.entry, {TOOL}.stop, {TOOL}.target, {TOOL}.t0]") == was
    #: THE LINE SELECTED, dragged by its middle: it moves, the tool under it does not
    at = p.evaluate("oiDrState().d[0].p[0].v")
    drag((x + w * .5, y + h * .5), (x + w * .5, y + h * .5 - 30))
    assert p.evaluate("oiDrState().d[0].p[0].v") > at
    assert p.evaluate(f"[{TOOL}.entry, {TOOL}.stop, {TOOL}.target, {TOOL}.t0]") == was


@signed_scene
def test_no_order_call_without_the_ticket_s_gesture(stack, browser):
    """Every gesture of the tool — chosen, its handles dragged, locked, its settings, « Prepare » — calls no order and
    sends nothing to the exchange; the ticket's « Place order » alone does."""
    p = _blank(stack, browser, 1280)
    calls = _calls(p, stack)
    _tool(p, "long")
    _set(p, "10.2", "10.1", "10.6")
    box = p.locator('#oichart .oipth[data-k="t"]').bounding_box()
    p.mouse.move(box["x"] + 6, box["y"] + 6)
    p.mouse.down()
    p.mouse.move(box["x"] + 6, box["y"] - 20, steps=4)
    p.mouse.up()
    p.click('#oichart .oiptb [data-tb="lock"]')
    p.click('#oichart .oiptb [data-tb="lock"]')
    _set(p, "10.2", "10.1", "10.6")
    p.wait_for_function(f"(() => {{ const b = document.querySelector('{PREP}'); return b && !b.hidden; }})()", timeout=10000)
    p.click(PREP)
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    p.wait_for_timeout(500)
    assert not ORDER_CALLS & set(calls) and stack.hl.sent == [], calls
    p.click(GO)
    _head(p, "Long · Limit", timeout=45000)
    assert RL.PREPARE_PATH in calls and stack.hl.sent, calls
    assert json.dumps(stack.hl.sent)                               # the order the gesture sent, at the exchange


@signed_scene
def test_a_size_the_ticket_refuses_is_said_on_the_tool_and_prepare_is_not_offered(stack, browser):
    """B1 (reviews of b577f428): a stop so close that the position passes the account's free margin — the tool's label
    says the ticket's own reason, never a size; « Prepare » is not offered, and the desk refuses it if sent all the same,
    nothing written."""
    p = _blank(stack, browser, 1280)
    _tool(p, "long")
    _set(p, "10.2", "10.199", "10.6", sized=False)                 # $1 of risk: 1,000 AVAX, $10,200
    why = p.evaluate(f"{TOOL}.q.why")
    assert "does not cover" in why and p.evaluate(f"{TOOL}.q.qty") is None
    #: NEVER ON THE CHART (framing 88, C2, Vincent 2026-12-08: « beaucoup trop gros. Je ne vois même pas la ligne
    #: d'entrée »): TradingView's two small lines, no Qty; the refusal is the ticket's, said after Prepare
    assert why not in p.inner_text("#oichart .oipt")
    assert p.inner_text('#oichart .oiptl[data-l="m"]') == "Risk/reward ratio: 400.00"
    p.wait_for_timeout(300)
    assert not _offered(p)
    before = _draft(stack)
    stack.desk.trading.budget.pages.share = 10 ** 9
    said = _forced(p, "10.2", "10.199", "10.6")
    assert said["ok"] is False and said["say"] == why, said
    assert _draft(stack) == before and stack.hl.sent == []


@signed_scene
def test_a_position_opened_elsewhere_since_the_page_s_reads_refuses_prepare(stack, browser):
    """B5 (adverse review of b577f428, 1): a position opened on Hyperliquid's own interface after the page last read the
    account — its reads still kept by the desk, flat — refuses « Prepare »: the desk reads the account at Hyperliquid at
    the press, never the page's reads kept."""
    p = _blank(stack, browser, 1280)
    _tool(p, "long")
    _set(p, "10.2", "10.1", "10.6")
    assert _offered(p)
    assert any(stack.desk.trading._given.values())                 # the page's flat reads, kept
    before = _draft(stack)
    stack.hl.position, stack.hl.entry = D("5"), D("10.5")
    stack.desk.trading.budget.pages.share = 10 ** 9
    said = _forced(p)
    assert said["ok"] is False and said["say"] == W.OPEN_ON_ASSET, said
    assert _draft(stack) == before and stack.hl.sent == []
