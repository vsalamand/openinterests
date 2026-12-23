"""THE PANES OF MARKET DATA'S TILES, AS A TRADER WALKS THEM (framing 88, lot 5, validated by Vincent on 2026-12-08: « j'ai
dit ok pour le lot 5 »; mock-ups `openinterests-reviews/88-page-actif-decision/maquettes/v9b-volets*`): a tile opens its
pane under the chart at the chart's unit and a second tap closes it; the pane follows a change of unit; the CVD legend
says the candle's delta before the cumulative and its origin; an Open Interest series shorter than the chart says from
when; on a phone one pane at a time, the last opened replacing the other, the asset's header kept in view."""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from tests.test_asset_page import Served, browser, scene  # noqa: F401 — the fixture
from tests.test_asset_page_load_budget import UNIT_MS, _candles
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

pytestmark = [pytest.mark.render, pytest.mark.journey]

#: BINANCE'S KLINES OF THE SCENE: every candle 1,000 dollars traded, 600 of them taken by buyers on spot (delta +200),
#: 450 on perps (delta −100)
TAKER = {"data-api.binance.vision": 600, "fapi.binance.com": 450}
#: THE OPEN INTEREST KEPT: the chart's last 40 candles only, so that the pane says from when
KEPT = 40


def _klines(url: str, now_ms: int) -> list:
    q = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
    step = {"15m": 900_000, "1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000}[q["interval"]]
    #: the tiles' curves read the last `limit` candles, no start
    t = -(-int(q.get("startTime") or now_ms - int(q["limit"]) * step) // step) * step
    out = []
    while t <= now_ms and len(out) < int(q["limit"]):
        out.append([t, "1", "1", "1", "1", "1", t + step - 1, "1000", 1, "1", str(TAKER[urlparse(url).hostname]), "0"])
        t += step
    return out


def _series(url: str, now_ms: int, asked: list) -> dict:
    q = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
    asked.append((q["u"], int(q["start"])))
    step = UNIT_MS[q["u"]]
    last = now_ms // step * step
    oi = [[last - (KEPT - 1 - i) * step, 1e6 + i * 1e4, 1e6 + i * 1e4 + 5e3, 1e6 + i * 1e4 - 5e3, 1e6 + (i + 1) * 1e4]
          for i in range(KEPT)]
    return {"unit": q["u"], "oi": oi, "oi_from": oi[0][0]}


def _open(browser, srv, now_ms, width, height, init="", refuse=None):
    p = browser.new_page(viewport={"width": width, "height": height}, service_workers="block")
    #: A CPU AS SLOW AS THE PROOF'S RUNNER (run 48082334483: a removed chart's observer fired after a change of unit,
    #: red on Linux, green on this Mac until slowed six times): the race met on every run
    p.context.new_cdp_session(p).send("Emulation.setCPUThrottlingRate", {"rate": 6})
    errors, asked = [], []
    p.oi_asked = asked
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.add_init_script("window.WebSocket=function(){throw Error('offline')};"
                      "try{['oi.tf','oi.ct','oi.ind3','oi.ind3h'].forEach(function(k){localStorage.removeItem(k)})}catch(e){}" + init)

    def outside(r):
        url = r.request.url
        if refuse and refuse in url:                    # a venue that refuses (Binance's 451, a region)
            return r.fulfill(status=451, body="")
        if "binance" in url and "/klines" in url:
            return r.fulfill(json=_klines(url, now_ms))
        try:
            body = json.loads(r.request.post_data or "")
        except ValueError:
            body = None
        req = body.get("req") if isinstance(body, dict) and body.get("type") == "candleSnapshot" else None
        if isinstance(req, dict) and req.get("interval") in UNIT_MS:
            #: Hyperliquid's candles open on their unit, the last one forming now
            step = UNIT_MS[req["interval"]]
            return r.fulfill(json=_candles(now_ms // step * step + step, step))
        return r.fulfill(status=404, body="")
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), outside)
    p.route(re.compile(r".*/api/asset/series\?.*"), lambda r: r.fulfill(json=_series(r.request.url, now_ms, asked)))
    p.goto(srv.url())
    p.wait_for_function("(()=>{var e=document.querySelector('#oichart');return e&&e.oiChart&&e.oiChart.oiSeries"
                        "&&e.oiChart.oiSeries.data().length})()", timeout=10_000)
    return p, errors


C = "document.getElementById('oichart').oiChart"


def _legend(p, k) -> str:
    return re.sub(r"\s+", " ", p.inner_text(f'#oichart .p5lg[data-pk="{k}"]')).strip()


def _drawn(p, k):
    p.wait_for_function(f"() => {{var c={C};return c && c.oiPD && c.oiPD['{k}'] && c.oiPS['{k}'].data().length > 0}}",
                        timeout=10_000)


def test_a_tile_opens_its_pane_at_the_chart_s_unit_which_follows_a_change_of_unit(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p, errors = _open(browser, srv, s.now_ms(), 1280, 900)
    #: NOTHING READ BEFORE A PANE IS OPENED
    assert p.oi_asked == []
    price = p.evaluate(f"{C}.panes()[0].getHeight()")
    p.click('.mdin .mdc[data-t="pos"]')
    _drawn(p, "oi")
    #: ON A COMPUTER'S TERMINAL THE FRAME KEEPS ITS HEIGHT (framing 90, C26, mock-ups `asset-nvda-*-after.png`, in place
    #: of v9b's « the page grows »): the pane takes its room from the price, never an empty band nor a longer page
    p.wait_for_function(f"() => {C}.panes().length === 2 && {C}.panes()[1].getHeight() >= 80", timeout=5_000)
    both = p.evaluate(f"{C}.panes().map(x => x.getHeight())")
    assert abs(sum(both) - price) <= 2 and both[0] < price, (price, both)
    first = p.evaluate(f"{C}.oiSeries.data()[0].time")
    assert p.oi_asked[-1] == ("4h", first * 1000)
    assert p.get_attribute('.mdin .mdc[data-t="pos"]', "aria-pressed") == "true"
    p.click(".indb")
    assert p.get_attribute('.ilw [data-ib="oi"]', "aria-pressed") == "true"
    p.keyboard.press("Escape")
    #: ITS OWN PANE UNDER THE PRICE, ITS SCALE IN DOLLARS; THE SERIES SHORTER THAN THE CHART SAYS FROM WHEN
    assert p.evaluate(f"{C}.panes().length") == 2
    leg = _legend(p, "oi")
    assert leg.startswith("Open interest $1.40M +0.7%") and re.search(r"From \d+ \w{3} \d\d:\d\d", leg), leg
    assert p.evaluate(f"{C}.options().localization.priceFormatter(1e13 + 1.4e6)") == "$1.40M"
    #: THE CVD: THE CANDLE'S DELTA FIRST, THEN THE CUMULATIVE SINCE THE FIRST CANDLE IN VIEW, ITS ORIGIN DATED
    p.click('.mdin .mdc[data-t="cvs"]')
    _drawn(p, "cvds")
    leg = _legend(p, "cvds")
    n = p.evaluate(f"{C}.oiPS.cvds.data().length")
    first = p.evaluate(f"new Date({C}.oiPS.cvds.data()[0].time * 1000).getUTCDate()")
    assert n > 10 and re.match(rf"CVD spot 4h \+\$200 \${int(n * 200 / 1000 + .5)}K since {first} \w{{3}}$", leg), (n, leg)
    #: ANOTHER UNIT: THE PANES FOLLOW IT, READ AT IT
    p.click('#oitf [data-tf="1h"]')
    p.wait_for_function(f"() => {C}.oiTfS === 3600 && {C}.oiPS && {C}.oiPS.oi && {C}.oiPS.oi.data().length > 0",
                        timeout=10_000)
    _drawn(p, "cvds")
    assert p.oi_asked[-1] == ("1h", p.evaluate(f"{C}.oiSeries.data()[0].time") * 1000)
    assert p.evaluate(f"{C}.panes().length") == 3
    assert re.match(r"CVD spot 1h \+\$200 ", _legend(p, "cvds")), _legend(p, "cvds")
    #: A SECOND TAP CLOSES IT
    p.click('.mdin .mdc[data-t="pos"]')
    p.wait_for_function(f"() => {C}.panes().length === 2")
    assert p.get_attribute('.mdin .mdc[data-t="pos"]', "aria-pressed") == "false"
    assert p.locator('#oichart .p5lg[data-pk="oi"]').count() == 0
    assert not errors, errors
    srv.server.shutdown()


def test_a_row_whose_curve_is_refused_says_not_available_alone(tmp_path, sdk_types, browser):
    """Review of 24f4847d, finding 2: Binance's spot refused, CVD spot's pane says « Not available », and its row says it
    once, its figure hidden (`oiP5TileNa`, `.p5no`), never both."""
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p, errors = _open(browser, srv, s.now_ms(), 1280, 900, refuse="data-api.binance.vision")
    p.click('.mdin .mdc[data-t="cvs"]')
    p.wait_for_selector('.mdin .mdc[data-t="cvs"].p5no', timeout=10_000)
    shown = p.evaluate("""() => [...document.querySelectorAll('.mdin .mdc[data-t="cvs"] .mdw, .mdin .mdc[data-t="cvs"] .p5na')]
      .filter(e => e.offsetParent).map(e => e.textContent)""")
    assert shown == ["Not available"], shown
    srv.server.shutdown()


def test_on_a_phone_one_pane_at_a_time_the_last_opened_replacing_it_the_header_in_view(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p, errors = _open(browser, srv, s.now_ms(), 390, 844)
    #: FROM THE MARKET DATA TAB (framing 106), EACH ROW'S CURVE OPENED BRINGS THE CHART FORWARD
    p.click('.dtabs3 [data-pt="md"]')
    p.click('.mdin .mdc[data-t="pos"]')
    _drawn(p, "oi")
    assert p.get_attribute(".dgrid", "data-pt") == "chart"
    p.click('.dtabs3 [data-pt="md"]')
    p.click('.mdin .mdc[data-t="cvs"]')
    _drawn(p, "cvds")
    assert p.evaluate(f"{C}.panes().length") == 2
    assert p.evaluate(f"{C}.oiPK") == ["cvds"]
    assert p.get_attribute('.mdin .mdc[data-t="pos"]', "aria-pressed") == "false"
    assert p.get_attribute('.mdin .mdc[data-t="cvs"]', "aria-pressed") == "true"
    #: THE HEADER IN VIEW, THE CHART'S TIME AXIS ABOVE THE BOTTOM OF THE SCREEN
    got = p.evaluate("""() => {var h=document.querySelector('.dh.pf').getBoundingClientRect(),
        c=document.querySelector('#oichart').getBoundingClientRect();return [h.top, c.bottom, innerHeight]}""")
    assert 0 <= got[0] < 120 and got[1] <= got[2], got
    assert not errors, errors
    srv.server.shutdown()


#: THE CHART'S ROWS, TOP TO BOTTOM AS DRAWN: the price pane, the time axis, the RSI's pane — each [top, bottom]
ROWS = """() => {var c=document.getElementById('oichart').oiChart, t=document.querySelector('#oichart table'),
    r=function(e){var b=e.getBoundingClientRect();return [Math.round(b.top), Math.round(b.bottom)]};
    return [r(c.panes()[0].getHTMLElement()), r(t.lastElementChild), r(c.panes()[1].getHTMLElement())]}"""


def test_with_a_pane_open_the_dates_sit_right_under_the_price(tmp_path, sdk_types, browser):
    """Framing 92's open defect, asked again by Vincent on 2026-12-14 (« quand je suis tout en haut de la page […] je ne
    vois plus les dates qu'il faudrait coller sous le chart de prix »): with an RSI pane open, the chart's one time axis
    is drawn right under the price pane, above the pane, at 1,280 px and on a phone; nothing under the last pane."""
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    for width, height in ((1280, 900), (400, 844)):
        p, errors = _open(browser, srv, s.now_ms(), width, height, init="localStorage.setItem('oi.ind3','{\"rsi\":1}');")
        p.wait_for_function(f"() => {C}.panes().length === 2 && {C}.panes()[1].getHeight() >= 80", timeout=5_000)
        p.wait_for_timeout(300)
        price, axis, rsi = p.evaluate(ROWS)
        assert axis[1] - axis[0] >= 20 and price[1] <= axis[0] + 1 and axis[1] <= rsi[0] + 1, (width, price, axis, rsi)
        assert not errors, errors
        p.close()
    srv.server.shutdown()


def _checked(p) -> list:
    """What the Indicators menu checks, as it opens."""
    p.click(".indb")
    p.wait_for_selector(".ilw")
    got = p.evaluate("[].map.call(document.querySelectorAll('.ilw .ib[aria-pressed=true]'),"
                     "function(b){return b.dataset.ib}).concat(oiInds().map(function(x){return x.id})).sort()")
    assert p.inner_text('.ilw .ib[data-ib="ema"] em') == str(sum(k.startswith("ema") for k in got))
    p.keyboard.press("Escape")
    return got


def test_the_indicators_menu_checks_exactly_what_the_chart_shows(tmp_path, sdk_types, browser):
    """Framing 88, C22 (Vincent on Mainnet, BTC 15m: the menu checked EMA 20/50/200 only while Volume profile visible
    range, Key levels, CVD Perps and Open Interest were drawn; checking one brought every check back): the menu checks,
    as it opens, what is shown — after a reload, a change of unit, a pane opened from its tile."""
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    kept = "localStorage.setItem('oi.ind','[20,50,200]');localStorage.setItem('oi.ind3','{\"vr\":1,\"kl\":1,\"cvdp\":1}');"
    p, errors = _open(browser, srv, s.now_ms(), 1280, 900, init=kept)
    shown = ["cvdp", "ema20", "ema200", "ema50", "kl", "vol", "vr"]
    assert _checked(p) == shown
    p.click('#oitf [data-tf="1h"]')
    p.wait_for_function(f"() => {C}.oiTfS === 3600")
    assert _checked(p) == shown
    p.click('.mdin .mdc[data-t="pos"]')
    _drawn(p, "oi")
    assert _checked(p) == sorted(shown + ["oi"])
    assert not errors, errors
    srv.server.shutdown()


def _levels(s, *, age_ms=60_000, liq=True):
    """AVAX's positions as the pull keeps them: a wall each side of its $10.50 mark, liquidations under it."""
    from openinterests.market import oi_levels as L
    now = s.now_ms() - age_ms
    held = [(4000.0, 10.0, 9.7 if liq else None, now), (-3000.0, 10.8, None, now), (1700.0, 10.8, None, now)]
    doc = L.aggregate("AVAX", held, mark=10.5, oi=9000.0, now_ms=now)
    doc["levels"] = L.levels(doc)
    doc["groups"] = {"top": [370, 630, 40, 60, 90, 200], "whales": [500, 500, 1, 2, 500, 400], "retail": [690_000, 310_000, 3681, 1, 900, 800],
                     "known": 0.95}
    out = Path(s.desk.service._momentum) / "oi-levels"
    out.mkdir(parents=True, exist_ok=True)
    (out / "AVAX.json").write_text(json.dumps(doc))


def _positioning(p) -> list:
    p.wait_for_selector(".ldb:not([aria-busy])")
    return [re.sub(r"\s+", " ", x) for x in p.locator(".ldb > div").all_inner_texts()]


def test_the_open_interest_by_price_and_the_liquidations_are_read_beside_and_behind_the_candles(tmp_path, sdk_types, browser):
    """FRAMING 106, LOT 7 (`default-1280`, `indicator-settings-1280`): Positioning around the mark; OI profile and
    Liquidations added in Indicators, each with its row, its prices on the axis and its settings."""
    s = scene(tmp_path)
    _levels(s)
    srv = Served(s, tmp_path)
    p, errors = _open(browser, srv, s.now_ms(), 1280, 900)
    rows = _positioning(p)
    assert rows == ["10.800 +2.9% $49.4K Shorts 64%", "10.500 Mark", "10.000 \u22124.8% $42.0K Longs",
                    "9.700 \u22127.6% $42.0K Liquidations",
                    "Top traders Shorts 63% Whales N/A Retail Longs 69%"], rows
    #: WHO HOLDS EACH SIDE (framing 110): behind a row its dollars and its accounts; behind the ⓘ, who is who
    assert p.get_attribute(".ldw >> nth=2", "title") == "Longs $690.0K, 3,681 accounts\nShorts $310.0K, 1 account"
    tip = p.get_attribute(".ldp .oii", "data-tip")
    assert tip.startswith("Top traders: $100K+ all-time closed PnL\n") and tip.split("\n")[-1] == "From 3 accounts holding 97% of Hyperliquid's AVAX open interest."
    p.click(".indb")
    for k in ("oip", "liq"):
        p.click(f'.ilw [data-ib="{k}"]')
    p.keyboard.press("Escape")
    p.wait_for_function(f"() => {C}.oiLvYs && {C}.oiLvYs.length")
    legend = lambda k: re.sub(r"\s+", " ", p.inner_text(f'.ilg[data-lk="{k}"]')).strip()        # noqa: E731
    p.mouse.move(400, 700)
    assert legend("oip") == "OI profile Heat $49.4K $42.0K" and legend("liq") == "Liquidations $42.0K"
    #: ITS SETTINGS: Heat or Bars, drawn at once; Cancel gives the former back
    p.hover('.ilg[data-lk="oip"]')
    p.click('.ilg[data-lk="oip"] [data-i3="set"]')
    assert p.locator(".sd [data-tab]").all_inner_texts() == ["Style", "Visibility"]
    p.click('.sd [data-sg="bars"]')
    p.uncheck('.sd [data-s="sc"]')
    p.mouse.move(400, 860)
    assert legend("oip").startswith("OI profile Bars")
    p.wait_for_function(f"() => {C}.oiLvYs.length === 0")
    p.click(".sd .sf0 [data-sx=cancel]")
    assert legend("oip").startswith("OI profile Heat")
    p.wait_for_function(f"() => {C}.oiLvYs.length > 0")
    assert errors == []


def test_levels_not_collected_have_no_place_and_old_ones_say_their_age(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    kept = "localStorage.setItem('oi.ind3','{\"oip\":1,\"liq\":1}');"
    p, errors = _open(browser, srv, s.now_ms(), 1280, 900, init=kept)
    #: NOT COLLECTED (`not-collected-1280`): the block says so; neither the rows in Indicators, nor the legend's, whatever he kept on
    p.click(".indb")
    assert _positioning(p) == ["Not available"] and p.locator('.ilw [data-ib="oip"], .ilw [data-ib="liq"]').count() == 0
    assert p.locator('.ilg[data-lk="oip"], .ilg[data-lk="liq"]').count() == 0
    #: 50 MINUTES OLD: shown, dimmed, its age behind the mark's ⓘ; no liquidation level: no row for it
    _levels(s, age_ms=50 * 60_000, liq=False)
    p.reload()
    assert len(_positioning(p)) == 4 and p.locator(".ldp.old").count() == 1
    assert p.get_attribute(".ldp .oii", "data-tip").endswith("Read 50 min ago.")
    p.wait_for_selector('.ilg[data-lk="oip"]')
    p.wait_for_function("() => !document.querySelector('.ilg[data-lk=\"liq\"]')")
    #: THE DESK NO LONGER ANSWERS: what is drawn goes on ageing, then goes
    p.route("**/api/asset/levels*", lambda r: r.abort())
    p.evaluate(f"(()=>{{var c={C};c.oiLv.got-=400*60000;Object.keys(OI_LVC).forEach(k=>delete OI_LVC[k]);oiLvOn(c)}})()")
    p.wait_for_function("() => /Not available/.test((document.querySelector('.ilg[data-lk=\"oip\"]')||{}).innerText||'')")
    p.unroute("**/api/asset/levels*")
    #: SEVEN HOURS OLD: « Not available », never an old level
    _levels(s, age_ms=7 * 3_600_000)
    p.reload()
    assert _positioning(p) == ["Not available"]
    p.wait_for_function("() => /Not available/.test((document.querySelector('.ilg[data-lk=\"oip\"]')||{}).innerText||'')")
    assert errors == []
