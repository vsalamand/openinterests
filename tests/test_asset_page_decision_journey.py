"""THE ASSET PAGE FOR DECIDING A TRADE, AS A TRADER WALKS IT (framing 88, lot 2): the chart bar's intervals each load
their candles or say « Not available »; the page at the three widths of the validated mock-ups — the Market data column
beside the chart and the page opened on Positions, the chart 488 px high at 1 280 × 680, and on a phone a one-line
header, held at the top, over the tabs opened on Market data."""
from __future__ import annotations

import json
import re

import pytest

from openinterests.app import market_page
from tests.test_asset_page import Served, browser, scene  # noqa: F401 — the fixture
from tests.test_asset_page_load_budget import _candles
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

pytestmark = [pytest.mark.render]

#: every interval of the bar's list, in milliseconds
UNIT_MS = {tf: s * 1000 for _g, xs in market_page.INTERVALS for _l, tf, s, _w in xs}
#: the interval Hyperliquid refuses in this scene
REFUSED = "3m"


def _open(browser, srv, end, width, height, init="", coin=None):
    p = browser.new_page(viewport={"width": width, "height": height}, service_workers="block")
    errors, reads = [], []
    p.oi_reads = reads                                          # the tiles' candle reads, Mainnet's (the chart's are Testnet's)
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.add_init_script(init + "window.WebSocket=function(){throw Error('offline')};"
                      "try{localStorage.removeItem('oi.tf');localStorage.removeItem('oi.ct');}catch(e){}")

    def outside(r):
        try:
            body = json.loads(r.request.post_data or "")
        except ValueError:
            body = None
        req = body.get("req") if isinstance(body, dict) and body.get("type") == "candleSnapshot" else None
        if isinstance(req, dict) and r.request.url.startswith("https://api.hyperliquid.xyz"):
            reads.append(req.get("interval"))
        if isinstance(req, dict) and req.get("interval") in UNIT_MS and req["interval"] != REFUSED:
            return r.fulfill(json=_candles(end, UNIT_MS[req["interval"]]))
        return r.fulfill(status=500 if req else 404, body="")
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), outside)
    p.goto(srv.url(coin) if coin else srv.url())
    p.wait_for_function("(()=>{var e=document.querySelector('#oichart');return e&&e.oiChart&&e.oiChart.oiSeries"
                        "&&e.oiChart.oiSeries.data().length})()", timeout=10_000)
    return p, errors


def test_each_interval_of_the_list_loads_its_candles_or_says_not_available(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p, errors = _open(browser, srv, s.now_ms(), 1440, 900)
    for _g, xs in market_page.INTERVALS:
        for label, tf, sec, _w in xs:
            p.click('.tvc[data-sheet="oitfl"]')
            p.click(f'.cpop [data-tfl="{tf}"]')
            if tf == REFUSED:
                p.wait_for_function("(()=>{var n=document.querySelector('#oichart .tfna');return n&&!n.hidden})()",
                                    timeout=5_000)
                assert p.inner_text("#oichart .tfna") == f"{label} · Not available"
                continue
            p.wait_for_function(f"document.querySelector('#oichart').oiChart.oiTfS==={sec}", timeout=5_000)
            assert p.inner_text("#oitf button.on") == label, tf
    assert not errors, errors
    srv.server.shutdown()


def test_the_volume_profile_draws_the_poc_and_value_area_computed_on_the_candles_it_read(tmp_path, sdk_types, browser):
    """Framing 88, lot 3 (R6: « rendu réel » proved nothing): the VRVP on, its POC, VAH and VAL drawn at the prices the
    profile gives on the very candles served for the visible range — the POC's line red on the pane itself."""
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    end = s.now_ms()
    p, errors = _open(browser, srv, end, 1440, 900, init="localStorage.setItem('oi.ind3','{\"vr\":1}');")
    p.wait_for_function("(()=>{var c=document.querySelector('#oichart').oiChart;return c&&c.oiDrawn&&c.oiDrawn.vr})()",
                        timeout=10_000)
    seen = p.evaluate("""() => {var c=document.querySelector('#oichart').oiChart,r=c.timeScale().getVisibleRange(),
      unit=c.oiP.tf_s||14400,now=Date.now()/1000;return {from:+r.from,to:+r.to+unit,now:now,iv:oiFine(+r.from,now,unit)}}""")
    sec = seen["iv"][1]
    cs = [{"t": k["t"] // 1000, "o": float(k["o"]), "h": float(k["h"]), "l": float(k["l"]), "c": float(k["c"]),
           "v": float(k["v"])} for k in _candles(end, sec * 1000)]
    cs = [k for k in cs if seen["from"] - sec <= k["t"] < seen["to"] and k["t"] + sec <= seen["now"]]
    #: ITS ROWS, THE VRVP'S SETTING: 80 BY DEFAULT (framing 88, C6)
    assert p.evaluate("oiI3Rows('vr')") == 80
    got = p.evaluate("""(cs) => {var el=document.querySelector('#oichart'),c=el.oiChart,s=c.oiSeries,w=oiProfile(cs,80),
      y=c.oiDrawn.vr,red=0;
      el.querySelectorAll('canvas').forEach(function(cv){var b=cv.getBoundingClientRect();if(b.width<el.clientWidth/2)return;
        var g=cv.getContext('2d'),k=cv.height/b.height;[.1,.2,.3,.4,.5,.6].forEach(function(f){
          var d=g.getImageData(Math.round(cv.width*f),Math.floor((y.poc-.5)*k),1,Math.ceil(2*k)).data;
          for(var i=0;i<d.length;i+=4)if(d[i]>100&&d[i+1]<30&&d[i+2]<30){red++;break;}});});
      return {drawn:y,want:{poc:s.priceToCoordinate(w.poc),vah:s.priceToCoordinate(w.vah),val:s.priceToCoordinate(w.val)},red:red}}""",
                     cs)
    for k in ("poc", "vah", "val"):
        assert abs(got["drawn"][k] - got["want"][k]) < .5, got
    assert got["red"] >= 4, got   # the red POC line across the pane, not a red candle
    assert not errors, errors
    srv.server.shutdown()


def _layout(p) -> dict:
    return p.evaluate("""() => {var r=e=>{var x=document.querySelector(e);return x&&x.getBoundingClientRect();},
      on=document.querySelector('.btabs [data-tab].on'),md=document.querySelector('.btabs [data-tab="Market data"]');
      return {chart: r('.tri .chartbox').height, head: r('.dh.pf').height, sw: document.documentElement.scrollWidth,
              tab: on && on.dataset.tab, mdTab: !!(md && md.offsetParent), tiles: document.querySelectorAll('.mdin .mdc').length,
              column: !!document.querySelector('#oimd .mdin'), first: document.querySelector('.btabs [data-tab]').dataset.tab}}""")


def test_on_a_desktop_the_column_shows_beside_the_chart_and_the_page_opens_on_positions(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p, errors = _open(browser, srv, s.now_ms(), 1440, 900)
    got = _layout(p)
    #: SIX ROWS SINCE FRAMING 106 (validated 2026-12-21: OB ±5%, Volatility and RSI 14 out of the column)
    assert got["column"] and got["tiles"] == 6 and got["tab"] == "Positions" and not got["mdTab"], got
    assert got["sw"] == 1440 and not errors, (got, errors)
    #: THE NINE TILES WHOLE IN THE FIRST SCREEN, NO PILL CUT (mock-up v7b `1440-arrivee`, its 280 px column), judged in
    #: one face on every machine: offline, the page's Inter (Google Fonts) falls back to the machine's sans, and
    #: the CI runner's DejaVu Sans is wider than the Mac's (Cause: full proof 48001908763 cut « Shorts pay · 8.8% APR »)
    why = p.evaluate("""async () => {var f=new FontFace('Inter','local("Arial"), local("Liberation Sans")');
      document.fonts.add(f);try{await f.load();}catch(e){return String(e);}await document.fonts.ready;return null;}""")
    assert why is None, f"neither Arial nor Liberation Sans (fonts-liberation on Linux) could be loaded: {why}"
    whole = p.evaluate("""() => {var t=[...document.querySelectorAll('#oimd .mdc')],l=t[t.length-1].getBoundingClientRect();
      return {bottom: l.bottom <= innerHeight, cut: [...document.querySelectorAll('#oimd .mdp')].filter(e => e.offsetParent
        && e.scrollWidth > e.clientWidth + 1).map(e => e.textContent)}}""")
    assert whole == {"bottom": True, "cut": []}, whole
    #: ONE READ OF THE 1h CANDLES, THE 24h PERIOD'S VOL PERPS AND THE HEADER'S 24h RANGE ALIKE (framing 106)
    p.wait_for_function("!document.querySelector('[data-range].oi-sk')", timeout=5_000)
    assert p.oi_reads.count("1h") == 1, p.oi_reads
    #: THE 24h RANGE FROM THOSE CANDLES (review of 24f4847d, finding 6): the last 24 hours' low and high, written as the
    #: mark (five significant figures, its dollar sign, finding 4), the dot on the last close
    last = _candles(s.now_ms(), UNIT_MS["1h"])[-24:]
    lo, hi = min(float(k["l"]) for k in last), max(float(k["h"]) for k in last)
    dot = f'{(float(last[-1]["c"]) - lo) / (hi - lo) * 100:.1f}%'
    assert p.evaluate("""() => {var R=document.querySelector('[data-range]');return [R.querySelector('[data-lo]').textContent,
      R.querySelector('[data-hi]').textContent, R.querySelector('.rdot').style.left]}""") == [
        f"${lo:,.4f}", f"${hi:,.3f}", dot]
    #: A COMPUTER UNDER 1 180 PX OPENS ON POSITIONS TOO, MARKET DATA A TAB (A5; review of 3de5a9d7)
    q, _ = _open(browser, srv, s.now_ms(), 1024, 800)
    got = _layout(q)
    assert got["tab"] == "Positions" and got["mdTab"] and got["first"] == "Market data", got
    #: ITS PERIOD SWITCH THERE TOO, IN THE TAB (review of 24f4847d, finding 1): seen and pressed
    q.click('.btabs [data-tab="Market data"]')
    q.click('.bpanel .mdin .mdseg [data-p="7d"]', timeout=5_000)
    assert q.get_attribute(".bpanel .mdin", "data-period") == "7d"
    srv.server.shutdown()


def test_on_mainnet_the_24h_range_widens_to_the_streamed_mark(tmp_path, sdk_types, browser):
    """Review of 24f4847d, finding 5: the range read once, the mark streaming: a mark past the high widens it, the dot
    on it, never past an end shown under the price. BTC, not traded on Testnet, is Mainnet's page."""
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p, errors = _open(browser, srv, s.now_ms(), 1440, 900, coin="btc")
    p.wait_for_function("!document.querySelector('[data-range].oi-sk')", timeout=5_000)
    assert p.get_attribute("[data-net][data-coin]", "data-net") == "main"
    p.evaluate("""document.dispatchEvent(new CustomEvent("oi-mid", {detail: {net: "main", mids: {BTC: "12"}}}))""")
    assert p.evaluate("""() => {var R=document.querySelector('[data-range]');return [R.querySelector('[data-hi]').textContent,
      R.querySelector('.rdot').style.left]}""") == ["$12.000", "100%"]
    #: ANOTHER NETWORK'S PRICE NEVER WIDENS IT
    p.evaluate("""document.dispatchEvent(new CustomEvent("oi-mid", {detail: {net: "test", mids: {BTC: "20"}}}))""")
    assert p.inner_text("[data-range] [data-hi]") == "$12.000"
    assert not errors, errors
    srv.server.shutdown()


def test_at_1280_by_680_the_chart_and_the_tabs_fit_the_window_under_a_one_line_header(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p, errors = _open(browser, srv, s.now_ms(), 1280, 680)
    got = _layout(p)
    #: THE FIXED FRAME (Vincent, 2026-12-22, `106-asset-page/mockup/fit.html`: « oui je valdie »), from 600 px high, in
    #: place of 488 px of chart with the tabs reached by scrolling: the tabs' line in the window, the page still
    foot = p.evaluate("[document.querySelector('.dpos .btabs').getBoundingClientRect().bottom, document.documentElement.scrollHeight]")
    assert max(foot) <= 680, foot
    assert got["chart"] >= 400 and got["head"] < 72 and got["column"] and got["sw"] == 1280, got
    #: THE STAR BESIDE THE LOGO, NEVER ON IT (Vincent, 2026-12-09: « l'étoile, là, à côté du sigle. C'est trop moche »):
    #: its drawn star 8 to 12 px from the logo, centred on it
    gap = p.evaluate("(() => { const s = document.querySelector('.dh.pf .wstar svg').getBoundingClientRect(),"
                     " l = document.querySelector('.dh.pf .hrow .logo').getBoundingClientRect();"
                     " return [l.left - s.right, (s.top + s.bottom - l.top - l.bottom) / 2]; })()")
    assert 8 <= gap[0] <= 12 and abs(gap[1]) <= 1, gap
    #: ITS FIVE FIGURES READ WITHOUT A PRESS, each label over its value
    figures = p.evaluate("[...document.querySelectorAll('.dh.pf .kst > div:not(:first-child)')].map(d =>"
                         " d.querySelector('b').getBoundingClientRect().top - d.querySelector('em').getBoundingClientRect().bottom)")
    assert len(figures) == 5 and all(g >= 0 for g in figures), figures
    assert p.locator(".dh.pf .kst > div").nth(1).is_visible() and not p.locator(".kfold").is_visible()
    #: UNDER 600 PX THE HEADER FOLDED AS BEFORE; UNFOLDED, EACH FIGURE ITS LABEL OVER ITS VALUE, THE CHEVRON KEPT ON THE
    #: ASSET'S LINE (Vincent, 2026-12-09: « si je déplie le haut, les informations au-dessus du market, c'est trop moche »)
    p.set_viewport_size({"width": 1280, "height": 580})
    p.click(".kfold")
    open_ = p.evaluate("(() => { const r = e => e.getBoundingClientRect(), f = r(document.querySelector('.kfold')),"
                       " n = r(document.querySelector('.dh.pf .hrow .logo'));"
                       " return {fold: Math.abs((f.top + f.bottom - n.top - n.bottom) / 2),"
                       " figures: [...document.querySelectorAll('.dh.pf .kst > div:not(:first-child)')].map(d =>"
                       " r(d.querySelector('b')).top - r(d.querySelector('em')).bottom)}; })()")
    assert open_["fold"] <= 2 and len(open_["figures"]) == 5 and all(g >= 0 for g in open_["figures"]), open_
    assert not errors, errors
    srv.server.shutdown()


def test_on_a_phone_the_header_holds_at_the_top_over_the_tabs_opened_on_the_chart(tmp_path, sdk_types, browser):
    """Framing 106 (validated 2026-12-21): the phone's three tabs, Chart first; Market data one tap away."""
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p, errors = _open(browser, srv, s.now_ms(), 390, 844)
    got = _layout(p)
    assert p.get_attribute(".dgrid", "data-pt") == "chart" and got["tiles"] == 6, got
    p.click('.dtabs3 [data-pt="md"]')
    assert p.is_visible("#oimd .mdc") and not p.is_visible(".tri .chartbox")
    assert got["head"] < 72 and got["sw"] == 390, got
    p.evaluate("window.scrollTo(0, 1200)")
    p.wait_for_timeout(100)
    assert p.evaluate("Math.round(document.querySelector('.dh.pf').getBoundingClientRect().top)") == 0
    assert not errors, errors
    srv.server.shutdown()


def test_the_agent_s_market_has_an_empty_star_and_one_tap_keeps_it(browser):
    """Story 8.2, AW-REQ-34: the page's own star and its script: filled for his own only; the tap asks for the star, never
    for a removal, again on a list changed since where the agent still holds the market."""
    from openinterests.app import asset_page
    star = asset_page.SCRIPT[asset_page.SCRIPT.index("var WL=null,WBUSY"):asset_page.SCRIPT.index("function filled()")]
    p = browser.new_page()
    p.set_content(asset_page.head("ENA", None))
    p.evaluate("""js => { window.NOBODY = false; window.toast = () => {}; window.sent = [];
      const kept = {coins: ["BTC", "ENA"], v: 2, agent: {ENA: {criterion: "results"}}};
      window.fetch = (u, o) => { const b = JSON.parse(o.body); sent.push(b);
        const j = b.v === 2 ? {ok: true, coins: ["BTC", "ENA"], v: 3} : {ok: false, stale: true, ...kept};
        return Promise.resolve({status: b.v === 2 ? 200 : 409, json: () => Promise.resolve(j)}); };
      (0, eval)(js); starIn({...kept, v: 1}); }""", star)
    b = p.locator(".wstar")
    assert (b.get_attribute("aria-pressed"), b.get_attribute("aria-label")) == ("false", "Keep on watchlist")
    p.evaluate("document.querySelector('.wstar').click()")
    p.wait_for_function("sent.length === 2 && !WBUSY")
    assert p.evaluate("sent") == [{"coin": "ENA", "on": True, "v": 1}, {"coin": "ENA", "on": True, "v": 2}]
    assert (b.get_attribute("aria-pressed"), b.get_attribute("aria-label")) == ("true", "Remove from watchlist")
