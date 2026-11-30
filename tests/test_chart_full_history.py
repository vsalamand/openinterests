"""THE CHART SHOWS ALL THE HISTORY HYPERLIQUID SERVES (Vincent, 2026-11-25: « oui le chart doit afficher un max
d'historique possible »). On Mainnet's fresh server no candle is kept: the browser read 160 candles of the unit drawn,
and the 15m chart held about 40 hours — half of its surface empty.

Hyperliquid serves the 5 000 most recent candles of a unit (probed 2026-11-25 on the public info: asked 10 000 15m
candles, it answered 5 000, the last one the candle now; a negative start is refused, 422). The unit drawn now reads
from 5 000 candles before now, never before 0: the chart opens framed on its recent candles as before, the history
behind them by scrolling or zooming out.

THE BROWSER'S MINUTE (Hyperliquid: 1 200 per minute per address; `candleSnapshot` weighs 20 plus 1 per 60 candles):
the other units are read ahead at 400 candles (a desktop chart opens on one candle per 6 px), and a unit read ahead reads its whole history once it is
chosen — drawn at once, then widened with the same candles in view. The chart keeps its own count of what it spent
over the last minute, shared by the browser's pages: past its share, nothing is read ahead and a unit drawn reads 400
candles, never its whole history."""
from __future__ import annotations

import json
import time

import pytest

from openinterests.market import chart
from openinterests.app import market_page as market

pytestmark = pytest.mark.render
MAIN = "https://api.hyperliquid.xyz/info"
SEC = {tf: s for _, tf, s in chart.TIMEFRAMES}
SERVED = 5000                                       # Hyperliquid's most recent candles of a unit, at most
AHEAD = 400                                         # a unit read ahead (`OI_CANDLES_AHEAD`)


def payload(kept=3, stale=0, open_tf="4h"):
    """A Mainnet market whose candles are not kept (`bars` too short): every unit is read from Hyperliquid. `kept`
    candles, the last `stale` 4h candles before now: kept, completed from Hyperliquid."""
    now = int(time.time()) // 14400 * 14400 - stale * 14400
    bars = [{"time": now - (kept - i) * 14400, "open": 10.0, "high": 10.5, "low": 9.5, "close": 10.2}
            for i in range(kept)]
    return {"coin": "BTC", "mode": "pre", "bars": bars, "tf": "4H", "tf_s": 14400, "stop": 9.0, "target": 12.0,
            "target_kind": "level", "entry": 10.0, "entry_label": "Plan price", "limit": 10.5, "from": now,
            "dec": 1, "levels": [], "keys": [], "abc": [], "open_tf": open_tf, "net": "main"}


def served(req):
    """Hyperliquid's answer: the candles from the start to the end, the 5 000 most recent of them; 422 below 0."""
    if req["startTime"] < 0:
        return None
    sec = SEC[req["interval"]]
    first = -(-req["startTime"] // 1000 // sec) * sec
    ts = range(max(first, (req["endTime"] // 1000 // sec - SERVED + 1) * sec), req["endTime"] // 1000 + 1, sec)
    return [{"t": t * 1000, "o": "10", "h": "10.6", "l": "9.4", "c": "10.1", "v": "5"} for t in ts]


def run(steps=None, spent=0, hold=None, page_of=None, width=1280):
    """The page opened, `steps(page, release)` played; every candle read, as `(interval, candles asked, candles served,
    start)`. `hold`: the unit whose whole history's read waits until `release()`."""
    playwright = pytest.importorskip("playwright.sync_api")
    asked, held = [], []

    def release():
        for _ in range(100):
            if held:
                route, rows = held.pop(0)
                return route.fulfill(status=200, content_type="application/json", body=json.dumps(rows))
            page.wait_for_timeout(50)
        raise AssertionError(f"never sent; sent {asked}")

    def serve(route):
        body = json.loads(route.request.post_data)
        if body.get("type") != "candleSnapshot":
            return route.abort()
        req = body["req"]
        rows = served(req)
        asked.append((req["interval"], (req["endTime"] - req["startTime"]) // 1000 // SEC[req["interval"]],
                      None if rows is None else len(rows), req["startTime"]))
        if rows is None:
            return route.fulfill(status=422, body="")
        if req["interval"] == hold and asked[-1][1] == SERVED:
            return held.append((route, rows))
        route.fulfill(status=200, content_type="application/json", body=json.dumps(rows))
    with playwright.sync_playwright() as pw:
        b = pw.chromium.launch()
        try:
            page = b.new_page(viewport={"width": width, "height": 900})
            page.route(MAIN, serve)
            page.route("**/data-api.binance.vision/**", lambda r: r.abort())
            page.route("**/lwc.js", lambda r: r.fulfill(status=200, content_type="application/javascript",
                                                        body=chart.library()))
            if spent:
                page.add_init_script(f"try{{localStorage.setItem('oi.candleW', JSON.stringify([[Date.now(), {spent}]]))}}"
                                     "catch(e){}")
            #: A PAGE OF ITS OWN ORIGIN, so that its storage is the browser's, as on the site
            html = f'<!doctype html><html><body>{market.chart_html(page_of or payload())}</body></html>'
            page.route("http://localhost/asset", lambda r: r.fulfill(status=200, content_type="text/html", body=html))
            page.goto("http://localhost/asset")
            page.wait_for_function("(document.getElementById('oichart').oiChart || {oiSeries: {data: () => []}})"
                                   ".oiSeries.data().length > 0", timeout=10000)
            got = steps(page, release) if steps else None
        finally:
            b.close()
    return got, asked


SHOWN = """(() => { const c = document.getElementById('oichart').oiChart, d = c.oiSeries.data(),
  r = c.timeScale().getVisibleLogicalRange();
  return {n: d.length, tf: c.oiTfS, from: d[Math.max(0, Math.round(r.from))].time, to: d[Math.min(d.length - 1,
          Math.floor(r.to))].time, rfrom: r.from, rto: r.to, w: document.getElementById('oichart').clientWidth}; })()"""


def test_the_unit_drawn_reads_all_the_history_and_opens_on_its_recent_candles():
    def steps(page, release):
        page.wait_for_timeout(2500)                         # the units read ahead, one after the other
        return page.evaluate(SHOWN)
    got, asked = run(steps)
    four = [a for a in asked if a[0] == "4h"]
    assert four[0][1] == SERVED and four[0][2] == SERVED, asked       # the whole history asked, all of it drawn
    assert got["n"] == SERVED and got["tf"] == 14400
    #: framed on its recent candles as before — the unit's own window, the history behind them
    assert got["rfrom"] == pytest.approx(SERVED - chart.opened_on(14400, got["w"]), abs=1)
    #: the other units read ahead at 400 candles, each once; never the unit drawn again
    ahead = [a for a in asked if a[0] != "4h"]
    assert sorted(a[0] for a in ahead) == ["15m", "1d", "1h", "1w"] and all(a[1] == AHEAD for a in ahead), asked
    assert len(four) == 1, asked


def test_a_unit_read_ahead_is_drawn_at_once_then_widened_on_the_same_candles():
    def steps(page, release):
        page.wait_for_timeout(2500)
        page.click("#oitf button[data-tf='1h']")
        #: AS THE USER SEES IT, ITS FIRST PAINT (2026-11-25, the test alone: read before it, the library still answered
        #: an unsettled range, −40.7 → 169, for the frame it was about to paint, 40 → 170): its candles held meanwhile
        page.evaluate("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => r(1))))")
        at_once = page.evaluate(SHOWN)
        release()
        page.wait_for_function(f"document.getElementById('oichart').oiChart.oiSeries.data().length === {SERVED}",
                               timeout=10000)
        page.wait_for_timeout(200)
        return at_once, page.evaluate(SHOWN)
    (at_once, widened), asked = run(steps, hold="1h")
    one_h = [a for a in asked if a[0] == "1h"]
    assert [a[1] for a in one_h] == [AHEAD, SERVED], asked              # read ahead, then its whole history
    assert at_once["tf"] == 3600 and at_once["n"] in (AHEAD, AHEAD + 1)       # drawn at once from what was read ahead
    #: framed on its unit's own window, as any unit drawn
    assert at_once["rfrom"] == pytest.approx(max(0, at_once["n"] - chart.opened_on(3600, at_once["w"])), abs=1), at_once
    assert widened["tf"] == 3600 and widened["n"] == SERVED
    #: the same candles in view, the older ones added behind them
    assert (widened["from"], widened["to"]) == (at_once["from"], at_once["to"])


def test_a_week_s_history_starts_at_zero_never_before():
    """5 000 weeks before now is before 1970: Hyperliquid refuses a negative start (422) — the read starts at 0."""
    def steps(page, release):
        page.wait_for_timeout(2500)
        page.click("#oitf button[data-tf='1w']")
        page.wait_for_function("document.getElementById('oichart').oiChart.oiTfS === 604800", timeout=10000)
        page.wait_for_timeout(600)
        return page.evaluate(SHOWN)
    got, asked = run(steps)
    weeks = [a for a in asked if a[0] == "1w"]
    assert weeks[-1][3] == 0 and weeks[-1][2] is not None, asked
    assert got["n"] == weeks[-1][2]


def test_past_the_chart_s_share_of_the_minute_nothing_is_read_ahead_and_the_unit_drawn_reads_400():
    """Another page of this browser spent 700 of the minute on candles: this one reads its unit at 400 candles, as
    before the change, and nothing ahead."""
    def steps(page, release):
        page.wait_for_timeout(2500)
        return page.evaluate(SHOWN)
    got, asked = run(steps, spent=700)
    assert [a[:2] for a in asked] == [("4h", AHEAD)], asked
    assert got["n"] in (AHEAD, AHEAD + 1)


def test_kept_candles_completed_with_all_the_history_open_on_the_candle_now():
    """Kept 4h candles ending three days before now (Codex's review of f7d5f5d4): completed with all the 4h history,
    the chart opens on its recent candles — the candle now in view, never the kept ones' old window."""
    def steps(page, release):
        page.wait_for_function(f"document.getElementById('oichart').oiChart.oiSeries.data().length === {SERVED}",
                               timeout=10000)
        page.wait_for_timeout(300)
        return page.evaluate("""(() => { const c = document.getElementById('oichart').oiChart, d = c.oiSeries.data(),
          r = c.timeScale().getVisibleLogicalRange(); return {n: d.length, last: d.length - 1, to: r.to}; })()""")
    got, asked = run(steps, page_of=payload(kept=120, stale=18))
    assert [a[1] for a in asked if a[0] == "4h"] == [SERVED], asked
    assert got["to"] >= got["last"], got                               # the candle now in view


def test_kept_candles_completed_when_4h_is_chosen_after_another_unit():
    """The page opens on 1H, its 4h candles kept (Codex's review of f7d5f5d4): 4H chosen draws them at once, then all
    the 4h history."""
    def steps(page, release):
        page.wait_for_timeout(2500)
        page.click("#oitf button[data-tf='4h']")
        page.wait_for_function(f"document.getElementById('oichart').oiChart.oiSeries.data().length === {SERVED}",
                               timeout=10000)
        return page.evaluate(SHOWN)
    got, asked = run(steps, page_of=payload(kept=120, open_tf="1h"))
    assert [a[1] for a in asked if a[0] == "4h"] == [SERVED], asked
    assert got["tf"] == 14400 and got["n"] == SERVED


#: THE REFERENCES' DENSITY, MEASURED (2026-11-30, their public pages at 1 440 px): Hyperliquid's 1h 6.0 px a candle (a
#: day 144 px), Binance Futures' 1D 6.7 px (a month about 205 px) — each fills its width at TradingView's 6 px
REFERENCE_PX = 6


@pytest.mark.parametrize("width", [400, 1920])
def test_the_chart_opens_on_more_history_the_wider_it_is_never_less_than_its_unit_s_window(width):
    """« Le chart ne montre pas assez d'historique par défaut » (Vincent, 2026-11-29), « en regardant ce qui est fait par
    les concurrents pour faire de même » (2026-11-30): a page's chart opens on one candle every 6 px of its width, as
    Hyperliquid and Binance do — a wide desktop's 1D chart on more than its four months; a phone's on its unit's
    window, as before."""
    def steps(page, release):
        page.click("#oitf button[data-tf='1d']")
        page.wait_for_timeout(1500)
        return page.evaluate(SHOWN)
    got, _ = run(steps, width=width)
    shown = got["n"] - got["rfrom"]
    assert got["tf"] == 86400 and shown == pytest.approx(chart.opened_on(86400, got["w"]), abs=1), got
    if got["w"] // REFERENCE_PX > chart.FRAMES[86400]:
        assert shown == pytest.approx(got["w"] // REFERENCE_PX, abs=1), got
    else:
        assert shown == pytest.approx(chart.FRAMES[86400], abs=1), got
    assert width < 1920 or shown > chart.FRAMES[86400], got
