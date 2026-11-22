"""THE CONDITIONS BLOCK ON A PHONE, AND THE PRICE LINE APART FROM THE STOP (Vincent, 2026-10-15, iPhone screenshot on
production 13356c9a): a version with roles — the « Pullback in a trend · Long » configuration's own rules (EMA 21/50
and 50/200 Daily in Context, ADX D and both Δ 24h bounds in « Abstains when ») — on the ZRO scene, rendered by a
headless browser from 320 to 430 px, the trade page to decide and the position's page:

- the page never scrolls sideways, the Conditions box holds every cell;
- a label never overlaps its values: each cell holds its own text, a label wraps by words, in three lines at most;
- the chart's live price line is its own colour, never the stop's red nor the Target's green.

`SHOTS=<dir>` also writes each page at 400 and 1280 px."""
from __future__ import annotations

import copy
import gzip
import json
import os
import random
import re
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.ideas import recommendations as recs
from openinterests.market import capture as cap
from openinterests.market import chart
from openinterests.app import trade_view
from openinterests.execution import trader
from openinterests.app import market_page as market, ui
from openinterests.ideas.strategies import trade_top
from tests import test_trade_page_conditions_reference as ref
from tests.test_recommendations_surfaces import rec
from tests.test_trade_page_signal import H4, NOW

pytestmark = pytest.mark.render
ROOT = Path(__file__).resolve().parents[1]
PULLBACK = json.loads((ROOT / "docs/strategies/configs/3-long-pullback-in-a-trend.json").read_text(encoding="utf-8"))
SITE = "http://oi.test/"
D1, C4, LAST = ref.D1, ref.C4, ref.LAST
#: EACH VERDICT WITH ITS CRITERION'S PLACE, as the engine records it since #981 (2026-10-15): the version's criteria
#: in order — A-B-C (0), EMA 21/50 (1), EMA 50/200 (2), ADX (3), Δ 24h ≤ (4), Δ 24h ≥ (5); a verdict without its place
#: whose type the version holds twice is attributed to no row (`trade_top.by_criterion`)
DETECTED = [
    {"at_ms": C4, "element": "m.structure_abc", "label": "Pullback in an uptrend (A–B–C)",
     "value": "A 1.9641 · B 2.49 · C 1.9728", "criterion": 0},
    {"at_ms": D1, "element": "m.ema_vs_ema", "label": "EMA", "value": "EMA 50 0.00391 vs EMA 200 0.00368",
     "criterion": 2},
    {"at_ms": D1, "element": "m.adx", "label": "ADX", "value": "31.207", "criterion": 3},
    {"at_ms": C4, "element": "m.change", "label": "Δ 24h", "value": "-0.0412", "criterion": 4}]
AGAIN = [
    {"at_ms": D1, "element": "m.ema_vs_ema", "state": "pass", "value": "EMA 50 0.00392 vs EMA 200 0.00367",
     "criterion": 2},
    {"at_ms": D1, "element": "m.adx", "state": "pass", "value": "29.85", "criterion": 3},
    {"at_ms": LAST, "element": "m.change", "state": "pass", "value": "-0.0638", "criterion": 4}]
#: the desk's answer to a position held: Close position
OPEN = {"panel": "filled", "close": "open"}
HELD = {"size": D("40"), "entry": D("2.031"), "pnl": D("-1.24"), "value": D("80"), "liq": D("1.62"),
        "leverage": 5, "cross": False, "funding": D("0"), "margin": D("16")}


def bars():
    """130 kept 4h candles around 2.0, the last one down (its colour the default price line's: red)."""
    rnd, c, out = random.Random(7), 2.0, []
    for i in range(130):
        o = c
        c = max(1.9, min(2.15, o + rnd.uniform(-0.03, 0.03)))
        if i == 129:
            c = o - 0.02
        out.append({"t": LAST - (130 - i) * H4, "o": f"{o:.4f}", "h": f"{max(o, c) + 0.01:.4f}",
                    "l": f"{min(o, c) - 0.01:.4f}", "c": f"{c:.4f}"})
    return out


def scene(root, *, open_=False, closed=False) -> str:
    """The trade page to decide (or, `open_`, the position's page; `closed`, a closed trade's Conditions) of a
    « Pullback in a trend · Long » recommendation on ZRO, its Conditions read again at the last close."""
    doc = copy.deepcopy(PULLBACK)
    (root / "strategies" / doc["id"]).mkdir(parents=True)
    (root / "strategies" / doc["id"] / "v1.json").write_text(json.dumps(doc))
    chart.save_candles(root, {"ZRO": bars()}, close_ms=LAST)
    f = recs.as_fiche(rec("ZRO", close="2026-10-13T12:00:00.000Z", stop="1.9727",
                          target={"price": "2.575", "kind": "weekly swing high"}, valid_until="2026-10-15T12:00:00.000Z",
                          valid_until_ms=1792065600000, verdicts=DETECTED), now_ms=NOW)
    f["strategy"] = {"id": doc["id"], "name": doc["name"], "version": 1}
    #: a card number (Vincent, 2026-10-16: NO MARKET PAGE) — the content `plan_view` builds does not read it
    f["approval"] = {"intention_id": "z", "number": 1}
    if open_:
        f["execution"] = dict(f["execution"], state="declared",
                              declared={"entry_price": "2.031", "size": "40", "at": "2026-10-13T12:40:00.000Z"})
        f["approval"] = {"intention_id": "x", "number": 81}
        f["status"] = "active"
        #: the stop and the Target sale resting on Testnet: the position's chart draws both lines
        journal = trader.paths(root)["journal"]
        journal.parent.mkdir(parents=True, exist_ok=True)
        t = NOW // 1000 - 3000
        journal.write_text("".join(json.dumps(e) + "\n" for e in (
            {"event": "target", "coin": "ZRO", "cloid": "s", "boundary": 81001, "intent": "protect", "qty": "40", "t": t},
            {"event": "ack", "coin": "ZRO", "cloid": "s", "oid": 1, "t": t},
            {"event": "stop", "coin": "ZRO", "cloid": "s", "trigger_px": "1.9727", "t": t},
            {"event": "target", "coin": "ZRO", "cloid": "p", "boundary": 81500, "intent": "take_profit", "qty": "40",
             "t": t},
            {"event": "ack", "coin": "ZRO", "cloid": "p", "oid": 2, "t": t})))
    (root / "recommendations").mkdir(exist_ok=True)
    (root / "recommendations" / "now.json").write_text(json.dumps({"close_ms": LAST, "recs": {f["plan_id"]: AGAIN}}))
    for at, oi in ((NOW - cap.D_MINUS_3_MS, "38342693"), (NOW - cap.D_MINUS_1_MS, "38800000")):
        path = root / f"{cap.PREFIX}{cap._day(at)}{cap.SUFFIX}"
        with gzip.open(path, "at") as out:
            out.write(json.dumps({"t_ms": at, "ctx": {"ZRO": [oi] + ref.CTX[1:]}}) + "\n")
    capture = {"t_ms": NOW, "ctx": {"ZRO": ref.CTX}, "prev_day": {"ZRO": "2.33"}}
    tops = trade_top.tops(root, [f], now_ms=NOW, capture=capture)
    if closed:
        #: a closed trade's Conditions: Detection alone, the same block in its two-column form
        return ui.shell("ZRO trade", "Journal", '<div class="v6">' + trade_view.conditions(
            tops[f["plan_id"]]["check"], closed=True) + "</div>", tabs=False)
    return market.pages([f], root=root, capture=capture, marks={"ZRO": D("2.0462")}, scan=None, now_ms=NOW,
                        tops=tops, held={"ZRO": HELD} if open_ else None)[ui.file_of(ui.page_href(f))]


def test_the_scene_carries_the_rows_that_broke_on_a_phone(tmp_path):
    page = scene(tmp_path)
    #: the EMA row named once, its value one figure since the designer review (2026-10-18): 0.00391 / 0.00368 − 1
    assert "EMA D · 50 &gt; 200" in page and "+6.3%" in page and "ADX D · ≤ 20" in page
    assert page.count("Δ 24h · ") == 2 and ">Abstains when<" in page and ">Context<" in page


class Browser:
    def __init__(self, pw, page_html, state=None):
        self.b = pw.chromium.launch()
        self.state = state or {"panel": "to_decide", "lev": "5", "quote": {"id": "q1"}}
        files = {"market/zro/": page_html, "oi.js": ui.LIVE_JS, "oi.css": ui.assets()[ui.STYLE_FILE],
                 "lwc.js": chart.library()}
        self.files = files

    def open(self, width, height=1400):
        p = self.b.new_page(viewport={"width": width, "height": height})
        kinds = {"oi.js": "application/javascript", "lwc.js": "application/javascript", "oi.css": "text/css"}

        def site(route):
            path = route.request.url[len(SITE):]
            if path.startswith("api/state"):
                return route.fulfill(status=200, content_type="application/json",
                                     body=json.dumps(self.state))
            body = self.files.get(path)
            if body is None:
                return route.fulfill(status=404, body="")
            route.fulfill(status=200, content_type=kinds.get(path, "text/html"), body=body)
        p.route(SITE + "**", site)
        p.route(re.compile(r"https://.*"), lambda r: r.abort())
        p.route_web_socket(re.compile(r"wss://.*"), lambda ws: None)
        p.goto(SITE + "market/zro/")
        if chart.LIBRARY_FILE in self.files["market/zro/"]:
            p.wait_for_function("(window.oiCharts || []).length > 0")
        p.wait_for_timeout(400)
        return p

    def close(self):
        self.b.close()


#: every cell of the Conditions: its box, the box of its own text, its line count, the block's box
MEASURE = """() => {
  const box = document.querySelector('.v6 .cond').getBoundingClientRect();
  const cells = [...document.querySelectorAll('.v6 .cond .ch, .v6 .cond .lb, .v6 .cond .v')].map(el => {
    const r = el.getBoundingClientRect(), range = document.createRange();
    range.selectNodeContents(el);
    const t = range.getBoundingClientRect();
    const tops = new Set([...range.getClientRects()].map(x => Math.round(x.top)));
    return {cls: el.className, text: el.textContent, left: r.left, right: r.right, top: r.top, bottom: r.bottom,
            tleft: t.left, tright: t.right, lines: tops.size, over: el.scrollWidth - el.clientWidth};
  });
  return {cells, left: box.left, right: box.right, inner: window.innerWidth,
          scroll: document.documentElement.scrollWidth};
}"""


def _shoot(p, name, width):
    out = os.environ.get("SHOTS")
    if out:
        Path(out).mkdir(parents=True, exist_ok=True)
        p.screenshot(path=str(Path(out) / f"{name}-{width}.png"), full_page=True)


@pytest.mark.parametrize("name", ["trade", "position", "closed"])
def test_the_conditions_hold_on_a_phone(tmp_path, name):
    playwright = pytest.importorskip("playwright.sync_api")
    page_html = scene(tmp_path, open_=name == "position", closed=name == "closed")
    with playwright.sync_playwright() as pw:
        br = Browser(pw, page_html, OPEN if name == "position" else None)
        got = {}
        for width in (320, 375, 400, 430, 1280):
            p = br.open(width)
            if width in (400, 1280):
                _shoot(p, name, width)
            got[width] = p.evaluate(MEASURE)
            p.close()
        br.close()
    for width in (320, 375, 400, 430):
        m = got[width]
        assert m["inner"] == width and m["scroll"] <= width, (width, m["scroll"])          # no sideways scroll
        cells = m["cells"]
        assert sum(c["cls"] == "lb" for c in cells) == 5
        for c in cells:
            #: each cell inside the block, its own text inside its own box: nothing overlaps, nothing is cut
            assert m["left"] <= c["left"] and c["right"] <= m["right"], (width, c)
            #: the labels' column head is empty since the block's title left it (Vincent, 2026-10-16): no text to place
            assert c["over"] <= 0 and (not c["text"] or c["left"] - 0.5 <= c["tleft"] and c["tright"] <= c["right"] + 0.5), (width, c)
            if c["cls"] == "lb":
                assert c["lines"] <= 3, (width, c)
        #: on one row, the label left of its values, never under them
        for i, c in enumerate(cells):
            if c["cls"] == "lb":
                for v in cells[i + 1:]:
                    if not v["cls"].startswith("v"):
                        break
                    assert c["right"] <= v["left"] + 0.5, (width, c, v)


@pytest.mark.parametrize("open_", [False, True], ids=["trade", "position"])
def test_the_live_price_line_is_never_a_plan_line_s_colour(tmp_path, open_):
    playwright = pytest.importorskip("playwright.sync_api")
    page_html = scene(tmp_path, open_=open_)
    with playwright.sync_playwright() as pw:
        br = Browser(pw, page_html, OPEN if open_ else None)
        p = br.open(400)
        got = p.evaluate("""() => { const c = window.oiCharts[window.oiCharts.length - 1], s = c.oiSeries.options();
            return {visible: s.priceLineVisible, colour: s.priceLineColor, style: s.priceLineStyle,
                    candles: [s.upColor, s.downColor],
                    plan: Object.entries(c.oiHeld).map(([k, l]) => [k, l.options().color, l.options().lineStyle])}; }""")
        br.close()
    #: the stop, the Target and the entry drawn, each its colour; the price line none of theirs nor a candle's
    assert sorted(k for k, _c, _s in got["plan"]) == ["Entry", "Stop", "Target"]
    taken = {c.lower() for _k, c, _s in got["plan"]} | {c.lower() for c in got["candles"]} | {"#6b7280", "#4b5563"}
    assert got["visible"] and got["colour"] and got["colour"].lower() not in taken
    assert got["colour"] == chart.PRICE_LINE_COLOUR and got["style"] == chart.PRICE_LINE_STYLE
    assert got["style"] not in {st for _k, _c, st in got["plan"]}
