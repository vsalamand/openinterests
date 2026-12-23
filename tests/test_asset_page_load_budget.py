"""THE ASSET PAGE STAYS FAST (Vincent, 2026-12-07: « le temps de chargement de la page. Je veux que ça reste ultra
rapide »; framing 88, the asset page for deciding a trade, §9, « Contrainte de Vincent »): before the Market data column
and the chart's indicators arrive, a guard on what the page costs to open, measured on a fixed scene.

Two figures, deterministic on that scene, each held to its budget:
- the page's weight: the HTML and the scripts the browser receives (bytes of their bodies);
- the requests made before the chart is drawn (the document included).

A change that raises the weight past its margin (`MARGIN`), or the requests at all, fails here until the budget below is
raised in its pull request, with its reason beside the figure. Time itself is measured in each pull request's proof
(median of ten loads), not here: a time on a shared machine is never deterministic."""
from __future__ import annotations

import json
import math
import re

import pytest

from tests.test_asset_page import Served, browser, scene  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

#: AN INVENTORY TEST: every byte the page sends counts, whatever file a change touches, so every local control plays it
#: (framing 91, lot 3)
PLAYED_BY_EVERY_CONTROL = True
#: THE WEIGHT'S MARGIN ABOVE THE FIGURE WRITTEN (framing 91, lot 3): 1 %, 7,168 bytes on 716,778. Held byte for byte, the
#: budget made three of the twelve red full proofs since 2026-12-06 (+285, +12 and +1,287 over it: runs 48086996113,
#: 48357072833, 48419345860). Of the nineteen raises written below, fourteen are of 12 to 2,479 bytes, which the margin
#: lets through two or three at a time; the five others, 7.3 k to 23.6 k (three features, two batches of fixes), and any
#: library more, it still stops at once. Past it, the figure is measured again and written with its reason
MARGIN = 0.01
#: NEVER MORE BYTES THAN THAT, the page heavier or not: past 725,600 bytes 1 % would let a small feature through
MARGIN_MOST = 7_168


def ceiling(figure: int) -> int:
    """The most the page may weigh: the figure written and its margin."""
    return figure + min(math.ceil(figure * MARGIN), MARGIN_MOST)

#: THE BUDGET, measured on main at c71d0254 (2026-12-07) on this scene. Raise a figure only in the pull request that
#: raises it, with its reason on the line.
BUDGET = {
    #: main c71d0254: 534,581 bytes — the page 115,025, `oi.js` 131,285, `lwc.js` 288,271 (three loads, the same);
    #: main 200c1add with the page's own fetches counted (the pane's HTML, the view; review of #1654): 641,899
    #: LOWERED BY FRAMING 88, LOT 2: 554,694 (three loads, the same) — the page 121,266 (the Market data column, +6.2 k),
    #: `oi.js` 130,316, `lwc.js` 295,122 (the TradingView bar, the chart's types, the folded legend, +6.9 k), and the
    #: pane's HTML gone (its open interest series, 36 bytes, read after the chart)
    #: RAISED BY FRAMING 88, LOT 3: 578,303 — `lwc.js` 318,022 (the five indicators' code, +22.9 k, run only when one is
    #: on), the page 122,284 (the Indicators menu's five rows and the legend lines' style, +1.0 k); no request added
    #: RAISED BY FRAMING 88, LOT 4: 595,487 — `lwc.js` 333,499 (the Long / Short Position tool's code, its comments not
    #: sent, +14.8 k, run only once chosen), the page 123,991 (its two menu rows, its style and its host, +1.7 k); no
    #: request added
    #: RAISED BY FRAMING 88'S CORRECTIFS (C1 to C16): 606,670 — the page 129,643 (the ticket's size gauge and its risk
    #: beside the Stop, C15 and C16; the bar's Long and Short buttons, C1; the combined line and the OI quadrant's style,
    #: C9 and C11; +5.7 k), `lwc.js` 339,170 (Volume candles and the types, C4; the rows' settings, C6 and C7; Key
    #: levels' rule, C10; the RSI's scale, C8; +5.7 k, run only once chosen); no request added
    #: RAISED BY THE MOCK-UPS V8C, BUILT AS VALIDATED: 613,927 — the page 130,839 (the RSI tile in each period, its
    #: settings dialog's style; +1.2 k), `lwc.js` 345,231 (the TPO's weekly sessions and Row size Auto, the settings
    #: dialog; +6.1 k, run only once chosen); no request added, the RSI tile's curve reading the chart's own candles
    #: RAISED BY THE REVIEWS OF 9661B0DF: 614,844 — the gauge's Profile mark and the Limit's tip beside the Stop, C14's
    #: names in their own column, the RSI ticks at their width, the TPO's 60-minute balance (+0.9 k); no request added
    #: RAISED BY FRAMING 88, LOT 5: 629,142 (from 614,844) — `lwc.js` 359,847 (the four panes of Market data's tiles,
    #: +21.8 k, run only once one is opened, less 8.2 k of the indicators' whole-line comments no longer sent: +13.6 k),
    #: the page 131,438 (the menu's group « Market data », four rows, and the panes' style, +0.7 k); no request added,
    #: nothing read before a pane is opened
    #: RAISED BY #1667: 629,485 (+343) — a replaced chart's size observer stops with it (the proof's « Value is
    #: undefined »); no request added
    #: RAISED BY FRAMING 88, C17 TO C23: 630,684 (+1.5 k) — the ticket's gauge always drawn and its rows the same in
    #: every state, the position's P&L beside its Stop and Target (C17), the tab's title following the price (C20), the
    #: menu's checks read as it opens (C22); less the account banner, the amber words, Risk and the dated alert (C18) and
    #: Key levels' five-day profile read (C23); no request added
    #: RAISED BY FRAMING 88, C21: +650 (measured on 8b6d6c81's base) — `oi.js` (the top bar's list redrawn with its
    #: orders, their marks at once, the sheet's name without a title); no request added (a signed account's view reads
    #: its orders on Hyperliquid's dex and xyz in the round it already makes, `relay.account_read`)
    #: RAISED BY THE REVIEW OF 590B804D: 631,509 (+59) — a gesture's end not drawn in time blurs its surfaces again (the
    #: state before it never shown sharp); an account not read outside a gesture stays as it stood (C18); no request added
    #: RAISED BY FRAMING 90, C24 TO C26: 631,880 (+371) — `lwc.js` 360,363 (a pane the market has not, never drawn
    #: whatever was kept on; the candles' height kept with panes open); the page the same (the right column's tabs are
    #: style only); no request added (9), the chart drawn in 49 ms against 48 (median of ten loads, this scene)
    #: RAISED BY THE REVIEW OF BD317F9C: 632,151 (+271) — the page 132,871 (the right column's wrapper, the empty tabs'
    #: words, +113), `lwc.js` 360,521 (the panes filling the frame, +158); no request added (9)
    #: RAISED BY THE REVIEW OF 7F424033: 632,372 (+221) — the page 133,092 (the tabs' counts in the column's width, the
    #: closed trade's row shown brought into view, +221); no request added (9)
    #: RAISED BY FRAMING 90, C26, THE ROWS' GESTURES (Vincent, 2026-12-09): 633,201 (+829) — `oi.js` 130,176 (a row of the
    #: right column read as a line, its menu's levels and style, +444), `lwc.js` 360,906 (a failed chart's frame removed
    #: before the next, +385); no request added (9)
    #: RAISED BY MAIN a8b1d4ff (#1677, « Sign out » never reloads the page it leaves): 633,417 (+216) — `oi.js`, the
    #: session channel's own word ignored; no request added (9)
    #: RAISED BY FRAMING 90, LOT 2, THE WATCHLIST'S STAR (Vincent, 2026-12-09): 635,847 (+2,430) — the page 135,444 (the
    #: star left of the logo, its style and its tap written to the account's list; on a phone « -USD » yielding first,
    #: then the ticker cut); no request added (9: the list is read with the account's view the page already makes)
    #: RAISED BY FRAMING 90, LOT 4, THE NEW HOME (#1683, full proof 48357072833): 635,859 (+12) — `oi.js`, the Home's
    #: watchlist key dropped at session end with the others; no request added (9)
    #: RAISED BY THE LONG / SHORT TOOL AS TRADINGVIEW'S (Vincent, 2026-12-09: « copier exactement les comportements de
    #: TradingView »): 638,338 (+2,479) — `lwc.js`, the tool anchored in time, its coloured labels and its Open PnL
    #: following the price, the zoom kept across a change of unit, a kept unit drawn at once then read again; the page,
    #: the dex's badge after « -USD », the star's spacing and the unfolded header; no request added (9)
    #: RAISED BY THE PRICE SCALE THAT NEVER NARROWS (#1689, full proof 48419345860; Vincent, 2026-12-09: « cet écran qui
    #: saute là, de gauche à droite »): 639,625 (+1,287), `lwc.js`, the scale's width held while the chart lives and
    #: carried to the next unit's chart; no request added (9)
    #: RAISED BY THE HISTORY REPORT, S5 (#1745, full proof 50071258025: 647,424 and the dot's read among the 11 before
    #: the chart): 647,249 (+7,624) — `oi.js` and `oi.css`, the green dot on « Portfolio » (`ui.DOT_JS`, its
    #: placement), with the raises the margin let through since 639,625 (the history report's S3 and S4, the value
    #: measure); the dot's read now a second after the page's load, none added before the chart (10)
    #: RAISED BY FRAMING 106, LOTS 1 AND 2 (#1815, #1818; full proof 51017591640: 680,837): 680,837 (+33.6 k) — the page
    #: 144,454 (the three-column frame, the header strip and its 24h range, the phone tabs), `lwc.js` 389,391
    #: (Lightweight Charts 5.2.0 to 5.4.0, +3.8 k; the validated chart bar: interval favourites and menu, chart types,
    #: Hollow and Heikin Ashi, camera, fullscreen, the bottom range bar, the countdown, the versioned store, +19.4 k),
    #: `oi.js` 137,462 and `oi.css` (the new tokens and the bar's style); less the RSI and order-book tiles; no request
    #: added (10)
    #: RAISED BY FRAMING 106, LOT 6 (#1826; full proof 51074844935: 688,040): 688,040 (+7.2 k) — the page's ticket and
    #: its script (the figures group, the five-stop gauge, the position and order blocks' heads, the account foot, the
    #: phone bar and its sheet with the double-tap guard, the side kept for a queued change); no request added (10)
    #: RAISED BY FRAMING 107 (Portfolio's page, then Settings, Notifications, the account menu and Search): 696,420 (+8.4 k) —
    #: `oi.js` 143,033, common to every page (Search's whole list with its late and unread states, the shared windows of a
    #: stop and a Target), and the account menu's icons in the page; no request added (10)
    #: RAISED BY FRAMING 106, LOT 6b (#1837): 716,778 (+20.4 k over main's 696,420) — `lwc.js` 400,814 (+11.4 k: the order
    #: tags, `market/chart_tags.py`: their layout, their axis views, their P&L to the cent as the server rounds it), the
    #: page 162,797 (+8.9 k: the ticket's tagged lines and their P&L in the chart's data, the Limit's handle, a dragged
    #: stop proposed in the block with « Move stop » and « Keep », judged by the mark, Escape during a drag); no request
    #: added (10)
    #: RAISED BY FRAMING 106, LOTS 3 AND 7 (#1846, #1847; full proof 51250985277: 728,205): 728,205 — 684,524 once the
    #: fixed frame was in (#1845), then lot 3 +30.5 k (`lwc.js` 391,926: the Indicators dialog, the legend's rows, each
    #: indicator's settings, six new indicators) and lot 7 +13.2 k (`lwc.js` 401,715: the open interest by price, the
    #: liquidations and their tags, run only once shown; the page 169,255: Positioning); no request added before the
    #: chart (10)
    #: RAISED BY FRAMING 106, LOTS 4 AND 5: 740,727 — `lwc.js` 411,563 (+9.8 k: the chart's settings as kept, applied at
    #: the first draw, the axis in local time, the loader of the tools), the page 171,958 (+2.7 k: the drawing bar); the
    #: tools and the settings' dialog themselves (36.8 k, `oi-chart.js`) read on their first use, never before the chart;
    #: no request added (10)
    "bytes": 740_727,
    #: main c71d0254: 14 — the document, `oi.css`, `oi.js`, `lwc.js`, the font's sheet, the coin's icon, the view, the
    #: pane, the warm read, the columns' setting, Hyperliquid's candles, Binance's depth and 4h klines, Coinbase's book
    #: LOWERED BY FRAMING 88, LOT 2: 11 — the pane, the columns' setting, the books and the klines now read after the
    #: chart (the tiles' curves); the page's ideas read and the assisted prices before it
    "requests": 11,
}

#: THE INSTANT THE CHART IS DRAWN: the first frame whose series holds candles (`chart.py`, `oiChart.oiSeries`)
DRAWN = """(function t(){var e=document.querySelector('#oichart'),c=e&&e.oiChart;
  if(c&&c.oiSeries&&c.oiSeries.data().length){window.oiDrawnAt=performance.now();return;}requestAnimationFrame(t);})();"""


def _candles(end_ms: int, interval_ms: int) -> list:
    """Hyperliquid's candles as `candleSnapshot` serves them: 300 of the interval asked, a fixed walk."""
    out = []
    for i in range(300):
        x = 10 + (i % 11) * 0.05
        t = end_ms - (300 - i) * interval_ms
        out.append({"t": t, "T": t + interval_ms - 1, "o": f"{x:.3f}", "c": f"{x + 0.02:.3f}", "h": f"{x + 0.06:.3f}",
                    "l": f"{x - 0.05:.3f}", "v": "1200", "n": 1, "s": "AVAX", "i": "4h"})
    return out


UNIT_MS = {"15m": 900_000, "1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000, "1w": 604_800_000}


def measure(browser, s, tmp_path) -> dict:
    """The page opened once on the scene: its HTML and scripts' bytes, its requests before the chart is drawn. Every
    request outside the desk answered at once and the same way (candles fixed, the rest an empty 404), none left to
    the network."""
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 800}, service_workers="block")
    p.add_init_script("window.WebSocket=function(){throw Error('offline')};" + DRAWN)
    end = s.now_ms()

    def outside(r):
        try:
            body = json.loads(r.request.post_data or "")
        except ValueError:
            body = None
        req = body.get("req") if isinstance(body, dict) and body.get("type") == "candleSnapshot" else None
        if isinstance(req, dict) and req.get("interval") in UNIT_MS:
            return r.fulfill(json=_candles(end, UNIT_MS[req["interval"]]))
        return r.fulfill(status=404, body="")
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), outside)
    sizes = {}

    def got(resp):
        kind = resp.request.resource_type
        #: the page's own fetches too (the pane's HTML, the view): the Market data column arrives by them
        if kind in ("document", "script") or kind in ("fetch", "xhr") and resp.url.startswith("http://127.0.0.1"):
            try:
                sizes[resp.url] = len(resp.body())
            except Exception:                                       # a body the browser dropped: counted as none
                sizes.setdefault(resp.url, 0)
    p.on("response", got)
    p.goto(srv.url())
    p.wait_for_function("window.oiDrawnAt", timeout=10_000)
    p.wait_for_load_state("networkidle")
    before = p.evaluate("""() => performance.getEntriesByType('resource')
        .filter(e => e.startTime <= window.oiDrawnAt).map(e => e.name)""")
    p.close()
    srv.server.shutdown()
    return {"bytes": sum(sizes.values()), "requests": 1 + len(before), "seen": sorted(before),
            "files": {re.sub(r"^https?://[^/]+", "", u): n for u, n in sizes.items()}}


def test_the_margin_lets_a_fix_through_and_stops_a_feature_sized_addition():
    """No browser: the rule alone. The largest small raise written below (+2,479) and the price scale's +1,287 pass
    together; the smallest of the five large ones (the mock-ups v8c, +7,257) fails."""
    figure = BUDGET["bytes"]
    assert ceiling(figure) - figure == 7_168
    assert figure + 2_479 + 1_287 <= ceiling(figure) < figure + 7_257


@pytest.mark.render
def test_the_asset_page_s_weight_and_requests_before_the_chart_stay_within_their_budget(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    got = measure(browser, s, tmp_path)
    said = json.dumps(got, indent=1)
    assert got["bytes"] <= ceiling(BUDGET["bytes"]), (
        f"the page weighs {got['bytes']} bytes, its budget {BUDGET['bytes']} and its margin "
        f"{ceiling(BUDGET['bytes']) - BUDGET['bytes']}: raise the figure with its reason\n{said}")
    assert got["requests"] <= BUDGET["requests"], (f"{got['requests']} requests before the chart is drawn, its budget "
                                                   f"{BUDGET['requests']}\n{said}")
