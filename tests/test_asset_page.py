"""ONE PAGE PER ASSET (manual trade process mandate, revision 6, §0quinquies.7 and .8, lot 2): rendered on demand by the
desk for any market of the capture — its origin column on the left, its current row marked; the header, the chart, the
tabs, Data's list; the trade panel of its preparation, « — » until its prices are set, Approve disabled until then; its
gestures kept by the desk and the page read again. On the Testnet double; Hyperliquid unreachable in the browser."""
from __future__ import annotations

import json
import os
import re
import threading
from decimal import Decimal as D
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

import pytest

from openinterests.orders import manual
from openinterests.market import capture
from openinterests.market import chart
from openinterests.app import ui
from openinterests.market.chart import H4_MS
from tests.manual_scene import Manual
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam
from tests.ports import free_port


def scene(tmp_path, mark="10.5"):
    s = Manual(tmp_path, mark=mark)
    t = s.now_ms()
    ctx = {"AVAX": ["2000000", mark, mark, "-0.00001", "50000000"], "BTC": ["30000", "100000", "100000", "0.00001", "3e9"]}
    capture.append(s.root, {"t_ms": t - 60_000, "ctx": ctx, "prev_day": {"AVAX": "10", "BTC": "98000"}})
    from openinterests.app.web_decide import Desk, Sessions
    s.desk = Desk(s.tn.sc.service, Sessions(s.root / "sessions.json", clock=lambda: s.tn.sc.t))
    return s


def text(html: str) -> str:
    from html import unescape
    return unescape(" ".join(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<script.*?</script>", "", html)).split()))


def test_any_market_of_the_capture_has_its_page_and_no_other(tmp_path, sdk_types):
    s = scene(tmp_path)
    page = s.desk.asset_page("avax")
    assert page and '<div class="page wide tri">' in page and "AVAX-USD" in page
    assert s.desk.asset_page("nothing") is None


def test_the_origin_column_on_the_left_its_row_marked(tmp_path, sdk_types):
    from openinterests.app import columns
    s = scene(tmp_path)
    #: THE ACTIVE VIEW'S COLUMN (metrics mandate §1.5): a profile that kept nothing opens on Overview, Price % first
    #: (Vincent, 2026-11-21: Explore one gesture away)
    s.desk.asset_pane("avax", "0")                                   # the column ready, with the page
    left = s.desk.asset_page("avax", "0").split('<aside class="lp">')[1].split("</aside>")[0]
    assert '<span class="ctn">Gainers</span>' in left
    #: A THEME KEPT AS THE USER CHANGED IT (M2: « My columns » retired): its first column, the asset's row marked
    columns.save(s.root, {"view": "overview", "custom": {"overview": {"columns": [dict(c) for c in columns.DEFAULT]}}},
                 at_ms=1)
    columns.save_scope(s.root, {"tf": "24h", "types": [], "where": []}, at_ms=1)
    s.desk.asset_pane("avax", "0")
    page = s.desk.asset_page("avax", "0")
    left = page.split('<aside class="lp">')[1].split("</aside>")[0]
    assert '<span class="ctn">Open interest $</span>' in left
    assert re.search(r'<a class="row cr here" href="/asset/avax/\?from=0"[^>]*data-coin="AVAX"', left)


def test_an_empty_preparation_says_dashes_and_approve_waits(tmp_path, sdk_types):
    s = scene(tmp_path)
    page = s.desk.asset_page("avax")
    panel = page.split('id="oiprep"')[1].split("</div></div></div></div>")[0]
    t = text(panel)
    #: a Market: no Entry line; the order network's price at once, the desk's own read (Vincent, 2026-11-15)
    #: THE SIZE FIRST, TYPED IN PLACE, THEN LEVERAGE, STOP, TARGET (framing 74, lot 4), « LIQ. PRICE » LAST
    assert "Long Short Market buy Limit buy Testnet price $10.500 Size AVAX USDC Leverage — Stop Set › Target Set ›" in t
    #: « At the stops after » only when it says something (manual trade mandate §0octies); one press, closed till set
    assert "RR — Risk — Liq. price —" in t and "At the stops after" not in t
    assert 'data-go="place" disabled' in panel


def test_a_prepared_trade_shows_its_figures_and_approve_is_open(tmp_path, sdk_types):
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    page = s.desk.asset_page("avax")
    panel = text(page.split('id="oiprep"')[1].split("</div></div></div></div>")[0])
    assert "Limit buy" in panel and "Entry $10.200" in panel and "Stop $10.000" in panel and "Target $12.000" in panel
    assert "Risk $50.00" in panel and "Size 250 AVAX · $2,550" in panel and "Cancelled if" not in panel
    assert 'data-go="approve" disabled' not in page
    #: THE CHART DRAWS THE PRICES SET: the limit dashed, named « Limit »; the stop; the Target; their box
    p = json.loads(re.search(r'oiTimeframes\(document.getElementById\("oichart"\),document.getElementById\("oitf"\),(\{.*?\})\);',
                             page).group(1))
    assert [(x["title"], x["price"]) for x in p["held"]] == [("Entry", 10.2), ("Stop", 10.0), ("Target", 12.0)]
    assert p["entry"] == 10.2 and p["stop"] == 10.0 and p["target"] == 12.0


def test_data_lists_what_is_read_in_markets_words(tmp_path, sdk_types):
    """DATA ON ITS OWN PERIOD (metrics mandate rev. 3, §1.6), ONE ROW PER TRADER QUESTION (framing 61, §2): a band of the
    four periods opening on Markets' timeframe; each question's measures in its detail, a measure of its rule not read
    said « Not available », never zero; Price % in the header and the band only."""
    import re as _re
    s = scene(tmp_path)

    def panel():
        return s.desk.asset_page("avax").split('data-panel="Data"')[1].split('<div class="adock"')[0]

    def row(html, label, period=None):
        """The text of a measure, at its period when it follows one."""
        got = _re.search(r'<div class="mr"' + (f' data-p="{period}"' if period else "") + r'><span class="mn">'
                         + _re.escape(label) + r'</span><span class="mv">(.*?)</span></div>', html, _re.S)
        return got and text(got.group(1))
    html = panel()
    #: Funding as today, its own unit; the perps' 24h volume Hyperliquid's own
    assert row(html, "Funding") == "−8.8% APR −0.0010%/h" and row(html, "Volume Perps $ · 24h", "24h") == "$50.0M"
    assert row(html, "Open interest $") == "$21.0M"
    #: NO FACTS PASS: the rules' measures said not available, never 0
    assert row(html, "Volume vs usual · 24h", "24h") == "Not available" and row(html, "EMA 20 · 1D") == "Not available"
    assert not any(n.startswith("Price %") for n in _re.findall(r'<span class="mn">([^<]+)</span>', html))
    assert '<div class="clist dlist" data-period="24h">' in html
    #: THE HOURLY FACTS PASS, every period
    (s.root / "markets-facts.json").write_text(json.dumps({"t_ms": s.now_ms() - 600_000, "markets": {"AVAX": {
        "price_change": {"1h": "-0.4", "4h": "0", "24h": "5", "7d": "-5.6"}, "rsi": {"1D": "63.46", "4h": "40"},
        "adx": {"1D": "21.2"}, "volume_x": {"24h": "1.4", "7d": "1.2"}, "volume_usd": {"7d": "20500000"},
        "spot_cvd": {"24h": "1200000"}, "spot_cvd_pct": {"24h": "3.04"},
        "cvd_perps": {"24h": "-332400000"}, "cvd_perps_pct": {"24h": "-2.6"}}}}))
    html = panel()
    band = text(html.split('<div class="dband"')[1].split("</div>")[0])
    assert band.split(">", 1)[1].strip() == "1h −0.4% 4h 0.0% 24h +5.0% 7d −5.6%"
    assert row(html, "Volume vs usual · 24h", "24h") == "1.4×" and row(html, "Volume Perps $ · 7d", "7d") == "$20.5M"
    #: RSI AND ADX ON EACH UNIT READ, in Price's detail
    assert row(html, "RSI 14") == "4H 40.0 1D 63.5" and row(html, "ADX 14") == "1D 21.2"
    #: SPOT AND PERPS ONE UNDER THE OTHER, each its share of its own venue's volume (§1.2)
    assert row(html, "CVD Spot $ · 24h", "24h") == "+3.0% of vol. +$1.2M"
    assert row(html, "CVD Perps $ · 24h", "24h") == "−2.6% of vol. −$332.4M"
    assert html.index("CVD Spot $") < html.index("CVD Perps $")
    #: THE QUESTIONS IN THEIR FIXED ORDER; the ⓘ only for Positioning's warning, with a crypto's common readings
    assert _re.findall(r'<details class="dq" data-q="(\w+)">', html) == [
        "price", "activity", "positioning", "pressure", "volatility", "book"]
    assert html.count('class="dfi"') == 1
    sheet = html.split('<template id="oidat-positioning"')[1].split("</template>")[0]
    assert "who opens or closes" in sheet and "Common readings" in sheet and "Price down, open interest up" in sheet
    assert "hourly data to" in text(html)
    #: A FACTS PASS OLDER THAN ITS TWO HOURS: its values absent, and no hour said for them (independent review)
    (s.root / "markets-facts.json").write_text(json.dumps({"t_ms": s.now_ms() - 3 * 3_600_000, "markets": {"AVAX": {
        "rsi": {"1D": "63.46"}}}}))
    stale = panel()
    assert "63.5" not in text(stale) and "hourly data to" not in text(stale) and "Updated" in text(stale)
    #: MARKETS' TIMEFRAME OPENS IT, never written by it
    from openinterests.app import columns
    columns.save_scope(s.root, {"tf": "4h", "types": [], "where": []}, at_ms=s.now_ms())
    assert '<div class="clist dlist" data-period="4h">' in panel()


# -- in a real browser -----------------------------------------------------------------------------------------------

def _one_swap(text: str, was: str, now: str) -> str:
    """`was` replaced by `now`, found exactly once: a deadline written otherwise fails the test, never runs unscaled."""
    assert text.count(was) == 1, (was, text.count(was))
    return text.replace(was, now)


class Served:
    def __init__(self, s, tmp_path, assisted=None, drip: float = 0, seed_ms: "int | None" = None):
        """`drip`: seconds between an asset page's first bytes and the rest — a slow page's transfer. `seed_ms`: the
        life of a price the desk read (`ui.SEED_MS`, 30 s) shortened in the served page and its script — the same code,
        a test waiting seconds, not half a minute, for a deadline (`tests/test_price_now_and_live.py`)."""
        site = tmp_path / "site"
        site.mkdir()
        for k, v in ui.assets().items():
            if seed_ms is not None and k == ui.SCRIPT_FILE:
                v = _one_swap(v, f"SEED_MS={ui.SEED_MS},", f"SEED_MS={int(seed_ms)},")
            (site / k).write_text(v)
        (site / chart.LIBRARY_FILE).write_text(chart.library())
        desk = s.desk

        class H(SimpleHTTPRequestHandler):
            def __init__(self, *a, **k):
                super().__init__(*a, directory=str(site), **k)

            def log_message(self, *a):
                return

            def _send(self, code, body, kind="application/json"):
                if seed_ms is not None and kind == "text/html" and "window.oiNow=" in body:
                    body = _one_swap(body, f"+{ui.SEED_MS}-(N.now-N.at)", f"+{int(seed_ms)}-(N.now-N.at)")
                data = body.encode() if isinstance(body, str) else json.dumps(body).encode()
                self.send_response(code)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                if drip and kind == "text/html":
                    import time
                    self.wfile.write(data[:512])
                    self.wfile.flush()
                    time.sleep(drip)
                    data = data[512:]
                self.wfile.write(data)

            def do_GET(self):
                u = urlparse(self.path)
                m = re.match(r"^/asset/([a-z0-9-]+)/$", u.path)
                if m:
                    q = dict(x.split("=") for x in u.query.split("&") if x)
                    #: AS THE DESK'S ROUTE SERVES IT (plan A3, lot 3): for nobody, its account's part the view's
                    from openinterests.account import files as _af
                    with _af.common():
                        page = desk.asset_page(m.group(1), q.get("from"), q.get("trade"), q.get("idea"), q.get("closed"))
                    return self._send(200, page, "text/html")
                if u.path == "/api/markets/columns":                 # the setting kept, as the desk's route
                    from openinterests.app import columns as _cl
                    return self._send(200, {"ok": True, **_cl.load(s.root)})
                if u.path == "/api/asset/pane":
                    q = dict(x.split("=") for x in u.query.split("&") if x)
                    return self._send(200, desk.asset_pane(q.get("coin"), q.get("from")))
                if u.path == "/api/markets/facts":
                    return self._send(200, desk.markets_facts())
                if u.path == "/api/account/part":                   # a common page's account part, as the desk's route
                    from openinterests.account import files as _af
                    from openinterests.app import pages as _pg
                    from tests.conftest import SCENE_ACCOUNT
                    with _af.account(_af.configured(s.root) or SCENE_ACCOUNT):
                        return self._send(200, _pg.account_part(s.root, getattr(desk.service, "_approval_dir", None)))
                if u.path == "/api/asset/view":
                    q = dict(x.split("=") for x in u.query.split("&") if x)
                    #: THE PAGE'S IDEAS ASKED WITH ITS VIEW (Strategies › Ideas mandate §5.2), as the desk's route
                    #: THE IDEA THE PAGE WAS OPENED FROM, ITS FIRST VIEW'S TOO (Vincent, 2026-11-21)
                    asked = {"idea": q.get("idea") or None}
                    if "ideas" in q:
                        asked.update(ideas=True, listing="list" in q)
                    return self._send(200, desk.asset_view(q.get("coin"), closed=q.get("closed"), trade=q.get("trade"),
                                                           **asked))
                return super().do_GET()

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if self.path == "/api/strategies/assisted" and assisted is not None:
                    return self._send(200, assisted(body))
                if self.path == "/api/markets/columns":
                    code, out = desk.set_columns(body)
                    return self._send(code, out)
                if self.path == "/api/asset/prepare":
                    return self._send(200, desk.prepare(body.get("coin"), body.get("changes")))
                if self.path == "/api/asset/leave":
                    return self._send(200, desk.leave(body.get("coin"), body.get("base")))
                if self.path == "/api/asset/place":
                    return self._send(200, desk.place(body.get("coin"), body.get("quote")))
                if self.path == "/api/asset/approve":
                    return self._send(200, desk.approve_asset(body.get("coin")))
                if self.path == "/api/asset/cancel":
                    return self._send(200, desk.cancel_asset(body.get("coin")))
                if self.path == "/api/confirm":
                    return self._send(200, desk.press(body.get("plan"), "confirm", quote_at=body.get("quote_at")))
                g = self.path[5:]
                if g in ("cancel", "move_stop", "move_target", "reduce", "move_confirm", "move_keep", "close",
                         "close_confirm", "close_keep"):
                    return self._send(200, desk.press(body.get("plan"), g, value=body.get("value"), shown=body.get("shown")))
                if self.path == "/api/modify_preview":
                    return self._send(200, desk.modify_preview(body.get("plan"), body.get("key"), body.get("value")))
                if self.path == "/api/modify_order":
                    return self._send(200, desk.modify_order(body.get("plan"), body.get("key"), body.get("value")))
                if self.path == "/api/modify_status":
                    return self._send(200, desk.modify_status(body.get("plan"), body.get("request")))
                if self.path == "/api/move_status":
                    return self._send(200, desk.move_status(body.get("plan"), body.get("request")))
                return self._send(404, {})

        self.port = free_port()
        self.server = ThreadingHTTPServer(("127.0.0.1", self.port), H)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def url(self, slug="avax"):
        return f"http://127.0.0.1:{self.port}/asset/{slug}/"


@pytest.fixture
def browser():
    pw_ = pytest.importorskip("playwright.sync_api")
    with pw_.sync_playwright() as pw:
        b = pw.chromium.launch(**({"executable_path": os.environ["OI_CHROMIUM"]} if os.environ.get("OI_CHROMIUM") else {}))
        yield b
        b.close()


def test_the_preparation_s_gestures_are_kept_and_the_page_says_them(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    #: LIMIT, then its price typed in its sheet — Save keeps it, the page says it
    p.click('[data-set="kind"][data-v="limit"]')
    p.wait_for_selector('[data-menu="entry"]')
    assert manual.draft(s.root, "AVAX")["kind"] == "limit"
    p.click('[data-menu="entry"]')
    p.fill(".pin", "10.2")
    p.click(".pgo")
    p.wait_for_selector('[data-menu="entry"].eb')
    for key, v in (("stop", "10"), ("target", "12")):
        p.click(f'[data-menu="{key}"]')
        p.fill(".pin", v)
        p.click(".pgo")
        p.wait_for_selector(f'[data-menu="{key}"].eb')
    assert "Risk $50.00" in text(p.inner_html("#oiprep")) and p.is_enabled('[data-go="place"]')
    #: A PRICE THAT IS NO NUMBER: the sheet says why, nothing written
    p.click('[data-menu="stop"]')
    p.fill(".pin", "ten")
    p.click(".pgo")
    p.wait_for_selector(".psay:not(:empty)")
    assert manual.draft(s.root, "AVAX")["stop"] == "10"
    srv.server.shutdown()


#: WHAT A COLLAPSED QUESTION MAY SAY WITH A DIGIT (framing 61, §2): the averages' and units' names, Activity's exact
#: multiple — never a measured value, a %, a dollar
WORDS_WITH_DIGITS = re.compile(r"20 & 50-day|200-day|\b1D\b|\b4H\b|\b[14]h\b|\d+(?:\.\d)?× the usual"
                               r"|(?:over )?[\d,.]+% APR")


@pytest.mark.journey
@pytest.mark.parametrize("quote, taker, words, quiet", [
    ("1000000", "505000", "No clear pressure", True), ("1000000", "600000", "Spot buying, perps selling", False),
    #: UNDER THE SPOT FLOOR ($600K over the day): said in grey, a reading not made — no neutral line (fourth review)
    ("100000", "60000", "Spot volume too thin to read", False)])
def test_nothing_unusual_waits_for_the_browser_s_reads(tmp_path, sdk_types, browser, quote, taker, words, quiet):
    """FRAMING 61, the neutral line (lot 2, second review): every question read on 24h but the two the browser
    finishes — the line waits hidden; both reads usual, it shows; the spot CVD notable, it leaves. Never on 7d, where
    Activity and Positioning are not read."""
    s = scene(tmp_path)
    end = round(s.now_ms() / H4) * H4
    #: THE OPEN INTEREST 24 HOURS EARLIER (−0.5 %: steady), then the capture of now again, the latest
    capture.append(s.root, {"t_ms": s.now_ms() - 24 * 3_600_000, "ctx": {
        "AVAX": ["2010000", "10.4", "10.4", "-0.00001", "40000000"]}, "prev_day": {}})
    capture.append(s.root, {"t_ms": s.now_ms() - 30_000, "ctx": {
        "AVAX": ["2000000", "10.4", "10.4", "-0.00001", "50000000"]}, "prev_day": {"AVAX": "10"}})
    unit ={"close": "10.4", "di_plus": "30", "di_minus": "10", "adx": "30", "atr": "1"}
    (s.root / "markets-facts.json").write_text(json.dumps({"t_ms": end, "markets": {"AVAX": {
        **{k: {"1D": v, "4h": v} for k, v in unit.items()},
        "levels": {"EMA 20 · 1D": "10.3", "EMA 50 · 1D": "10", "EMA 20 · 4H": "10.3", "EMA 50 · 4H": "10"},
        "price_change": {"24h": "1"}, "volume_x": {"24h": "1.2"}, "cvd_perps": {"24h": "-100000"},
        "cvd_perps_pct": {"24h": "-3"}, "volatility_x": {"90d": "1"}, "rsi": {"1D": "50", "4h": "50"}}}}))
    page = s.desk.asset_page("avax")
    assert '<div class="dquiet" data-p="24h" data-wait="book cvd" hidden>Nothing unusual over 24h</div>' in page
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), _venues(end, taker=taker, quote=quote))
    p.goto(srv.url())
    p.wait_for_function("""() => !document.querySelector('.dq .s .w.oi-sk')""")
    assert p.inner_text('.dq[data-q="price"] .s') == "No confirmed trend · 1D and 4H"
    assert p.inner_text('.dq[data-q="pressure"] .s[data-p="24h"]') == words
    assert (p.locator(".dquiet:visible").all_inner_texts() == ["Nothing unusual over 24h"]) == quiet
    assert p.locator(".dquiet").count() == (1 if quiet else 0)
    p.click('.dband [data-p="7d"]')
    assert p.locator(".dquiet:visible").count() == 0
    srv.server.shutdown()


def _book(bids, asks):
    return json.dumps({"bids": [[str(p), str(q)] for p, q in bids], "asks": [[str(p), str(q)] for p, q in asks]})


H4 = 4 * 3_600_000


def _klines(end_ms: int, quote="1000000", taker_buy="600000"):
    """Eight closed 4h candles of Binance spot ending at `end_ms`: Σ (2 × taker buy − quote) = +20 % of the volume."""
    first = end_ms - 8 * H4
    return json.dumps([[first + i * H4, "1", "1", "1", "1", "1", first + (i + 1) * H4 - 1, quote, 1, "1", taker_buy, "0"]
                       for i in range(8)])


def _data_scene(tmp_path):
    """AVAX with its hourly pass at a 4h close (`end`): the perps' 24h window ends where Binance's six 4h candles do."""
    s = scene(tmp_path)
    end = round(s.now_ms() / H4) * H4
    (s.root / "markets-facts.json").write_text(json.dumps({"t_ms": end, "markets": {"AVAX": {
        "price_change": {"1h": "-0.4", "4h": "0", "24h": "5", "7d": "-5.6"}, "rsi": {"1D": "63.46", "1W": "47.9"},
        "adx": {"1D": "31", "4h": "27"}, "close": {"1D": "10.9", "4h": "10.2"}, "atr": {"1D": "0.6", "4h": "0.2"},
        "di_plus": {"1D": "30", "4h": "12"}, "di_minus": {"1D": "12", "4h": "28"},
        "levels": {"EMA 20 · 1D": "9.8", "EMA 50 · 1D": "9.1", "SMA 200 · 1D": "11", "EMA 20 · 4H": "10.5",
                   "EMA 50 · 4H": "10.6"},
        "volume_x": {"24h": "2.5", "7d": "1.2"}, "volume_usd": {"7d": "20500000"}, "cvd_perps": {"24h": "-3000000"},
        "cvd_perps_pct": {"24h": "-3"}, "volatility": {"1D": "4.2"}, "volatility_x": {"90d": "0.6"}}}}))
    return s, end


def _venues(end, *, book=True, taker="600000", quote="1000000"):
    """The public venues as the browser reads them: the book, Binance's 4h candles ending at `end` (`taker`: each
    candle's taker buys on $1M — 600K, +20 % of the volume; 505K, +1 %)."""
    #: A BOOK REACHING ±5 % (`spot.live.band`): its last levels beyond the band, not counted
    depth = _book([(10.5, 1000), (9.9, 1)], [(10.6, 100), (11.2, 1)])

    def answer(r):
        u = r.request.url
        if ("depth" in u or "/book" in u) and book:
            return r.fulfill(status=200, content_type="application/json", body=depth)
        if "klines" in u:
            return r.fulfill(status=200, content_type="application/json", body=_klines(end, quote=quote, taker_buy=taker))
        return r.abort()
    return answer


@pytest.mark.journey
def test_data_says_each_question_in_words_and_opens_its_measures_with_one_source(tmp_path, sdk_types, browser):
    """FRAMING 61, §2 (direction ratified by Vincent on 2026-11-13: « interprétations repliées, valeurs dans le
    détail »): collapsed, each question says one interpretation in words — no value, no source —; the browser's own
    reads (the book, the spot CVD) blurred while pending (review 2, IMPORTANT 1), then words; a tap opens the measures
    and ONE source line; the band changes the period-bound words alone — never Markets' setting (no request), the
    chart's unit; the ⓘ opens Positioning's warning without opening its row."""
    s, end = _data_scene(tmp_path)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    held, answer, gate = [], _venues(end), {"open": False}
    #: THE VENUES' ANSWERS HELD (the book, Binance's candles), every other outside request refused at once
    venue = re.compile(r"depth|/book|klines")
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: answer(r) if gate["open"] or not venue.search(
        r.request.url) else held.append(r))
    posts = []
    p.on("request", lambda r: posts.append(r.url) if r.method == "POST" and "127.0.0.1" in r.url else None)
    p.goto(srv.url(), wait_until="domcontentloaded")
    said = lambda q: p.inner_text(f'.dq[data-q="{q}"] > summary .s:visible').strip()  # noqa: E731
    #: THE READS PENDING: the blur, never « Not available » nor the funding's words alone
    p.wait_for_function("() => document.querySelector('.dq[data-q=\"book\"] .s .w.oi-sk')")
    for q in ("book", "pressure"):
        line = p.locator(f'.dq[data-q="{q}"] > summary .s:visible')
        assert line.locator(".w.oi-sk").count() == 1 and said(q) == "", q
    gate["open"] = True
    for r in list(held):
        answer(r)
    p.wait_for_function("""() => !document.querySelector('.dq .s .w.oi-sk')""")
    assert said("price") == "Uptrend 1D · 4H downtrend\nstill below its 200-day"
    assert said("activity") == "Heavy volume · 2.5× the usual" and said("positioning") == "Not available"
    assert said("pressure") == "Spot buying, perps selling" and said("volatility") == "Volatility compressed"
    assert said("book") == "More bids than asks · shorts pay · 8.8% APR"
    #: TWO TONES AND NOT AVAILABLE: white where the rule holds, grey usual, dimmer not read
    color = lambda sel: p.evaluate(f"getComputedStyle(document.querySelector('{sel}')).color")  # noqa: E731
    hot, usual, na = (color('.dq[data-q="activity"] .s[data-p="24h"]'), color('.dq[data-q="book"] .s'),
                      color('.dq[data-q="positioning"] .s[data-p="24h"]'))
    assert p.locator('.dq[data-q="book"] .s').get_attribute("class") == "s usual"
    assert len({hot, usual, na}) == 3 and usual == color('.dq[data-q="price"] .s .l2')
    #: NO FIGURE AND NO SOURCE COLLAPSED: every summary visible, every detail closed
    lines = p.locator(".dq > summary").all_inner_texts()
    assert len(lines) == 6 and not p.locator(".dq .mr:visible, .dq .msrc:visible").count()
    for line in lines:
        assert not re.search(r"[\d%$]", WORDS_WITH_DIGITS.sub("", line)) and "Source" not in line, line
    chart_tf = p.evaluate("(document.querySelector('[data-tf].on')||{}).textContent||''")
    p.wait_for_load_state("networkidle")
    posts.clear()
    #: THE BAND: the period-bound words change, nothing written
    p.click('.dband [data-p="7d"]')
    assert said("activity") == "Usual volume" and said("pressure") == "Not available"
    assert posts == [] and columns_kept(s) and p.evaluate(
        "(document.querySelector('[data-tf].on')||{}).textContent||''") == chart_tf
    #: A TAP OPENS ITS MEASURES, the period's, then ONE source line
    p.click('.dq[data-q="activity"] > summary')
    shown = p.locator('.dq[data-q="activity"] .mr:visible').all_inner_texts()
    assert [" ".join(x.split()) for x in shown] == ["Volume Perps $ · 7d $20.5M", "Volume vs usual · 7d 1.2×"]
    assert p.locator('.dq[data-q="activity"] .msrc:visible').all_inner_texts() == ["Source"]
    assert p.get_attribute('.dq[data-q="activity"] .msrc .oii', "data-tip") == "Hyperliquid"   # its venue behind its ⓘ
    assert p.locator(".dq .msrc").count() == 6
    p.click('.dq[data-q="book"] > summary')
    assert p.get_attribute('.dq[data-q="book"] .msrc .oii', "data-tip") == "depth Binance spot, Coinbase · funding Hyperliquid"
    #: THE ⓘ: Positioning's warning, its row left closed
    p.click('.dfi[data-sheet="oidat-positioning"]')
    p.wait_for_selector(".cpop")
    assert "who opens or closes" in p.inner_text(".cpop") and "Common readings" in p.inner_text(".cpop")
    assert p.evaluate("""document.querySelector('.dq[data-q="positioning"]').open""") is False
    srv.server.shutdown()


@pytest.mark.journey
def test_data_says_not_available_when_a_read_fails_or_its_windows_differ(tmp_path, sdk_types, browser):
    """REVIEW 2, IMPORTANTS 1 AND 5: the book unreadable — the funding's words alone; Binance's six closed 4h candles
    ending 4 hours before the pass's hour — the two shares not crossed, « Not available », the spot value still in the
    detail over its own window."""
    s, end = _data_scene(tmp_path)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), _venues(end - H4, book=False))
    p.goto(srv.url())
    p.wait_for_function("""() => !document.querySelector('.dq .s .w.oi-sk')""")
    said = lambda q: p.inner_text(f'.dq[data-q="{q}"] > summary .s:visible').strip()  # noqa: E731
    assert said("book") == "Shorts pay · 8.8% APR" and said("pressure") == "Not available"
    assert p.locator('.dq[data-q="pressure"] .s[data-p="24h"]').get_attribute("class") == "s na"
    p.click('.dq[data-q="pressure"] > summary')
    spot = p.locator('.dq .mr[data-p="24h"]:has-text("CVD Spot $") .mv').inner_text()
    assert " ".join(spot.split()) == "+20.0% of vol. +$1.2M"                             # one decimal, as the server
    #: THE VOLUME THAT SHARE IS OF, THE BROWSER'S OWN, in its row (sixth review): $1.2M is 20.0 % of $6.0M
    assert p.locator('.dq .mr[data-p="24h"]:has-text("Volume Spot $") .mv').inner_text() == "$6.0M"
    p.click('.dq[data-q="book"] > summary')
    assert p.inner_text('.dq[data-q="book"] .mr:has-text("OB depth") .mv') == "Not available"
    srv.server.shutdown()


def columns_kept(s) -> bool:
    """Markets' setting as a profile that never saved one has it: the band wrote nothing."""
    from openinterests.app import columns
    return "scope_v" not in columns.load(s.root) and "views_v" not in columns.load(s.root)


@pytest.mark.render
@pytest.mark.journey
def test_one_press_places_the_order_from_the_page_no_message(tmp_path, sdk_types, browser):
    """Manual trade mandate §0septies.2 (ratified 2026-11-05): « Place order » sends the figures the block shows, at
    once — no review screen, no message."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    before = len(s.tn.sc.double.envoyes)
    assert "Cancelled if" not in text(p.inner_html("#oiprep"))
    p.click('[data-go="place"]')
    p.wait_for_selector('[data-go="place"]', state="detached")
    s.tn.cycle(dt=2)
    [o] = s.entries()
    assert str(o["px"]) in ("10.2", "10.20") and len(s.tn.sc.double.envoyes) == before
    srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_new_figures_then_cancel_gives_the_preparation_back(tmp_path, sdk_types, browser):
    """The price moved past the Market's ceiling before the press: nothing sent, the new figures shown — what changed
    marked — and Cancel gives the preparation back (§0septies.2)."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "market", "stop": "10", "target": "12"})
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    s.tn.book.marks["AVAX"] = D("10.6")
    s.tn.main.mids["AVAX"] = "10.6"
    p.click('[data-go="place"]')
    p.wait_for_selector('[data-go="confirm"]')
    assert s.entries() == []
    assert p.inner_text("#oiprep .why") == "New figures — confirm again." and p.query_selector("#oiprep .hr.chg")
    p.click('[data-go="cancel"]')
    p.wait_for_selector('[data-go="place"]:not([disabled])')
    assert manual.live(s.root, "AVAX", s.tn.sc.approval) is None and manual.draft(s.root, "AVAX")["kind"] == "market"
    srv.server.shutdown()


def _confirmed(s):
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    st = s.desk.approve_asset("AVAX")["state"]
    assert s.desk.press(st["plan_id"], "confirm", quote_at=st["quote"]["id"])["ok"]
    s.tn.cycle(dt=2)
    s.tn.cycle()
    return st["plan_id"]


@pytest.mark.render
@pytest.mark.journey
def test_a_limit_on_the_book_its_block_whole_and_cancel_order(tmp_path, sdk_types, browser):
    """The trade block keeps its plan on the book (§0septies.3, §0octies): Entry, Stop and Target at fill, RR, Risk,
    Size, Leverage, what ends it; the header says « Order »; the Orders tab beside it, open."""
    s = scene(tmp_path)
    _confirmed(s)
    page = s.desk.asset_page("avax")
    panel = text(page.split('id="oiprep"')[1].split(">", 1)[1].split('<div class="dpos">')[0])
    #: NO « at fill » (Vincent, 2026-11-08: « ça ne sert à rien »)
    assert panel.startswith("Long · Limit Entry $10.200 Stop $10.000 Target $12.000 RR 9.0 "
                            "Risk $50.00 Size 250 AVAX · $2,550 Leverage 10× isolated "
                            "Cancel order"), panel
    assert '<button type="button" data-tab="Orders" class="on">Orders<span class="tc">1</span>' in page
    assert 'opill">On the book' not in page                       # no word for an order resting (2026-11-21)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.click('[data-go="cancel-order"]')
    p.wait_for_selector('[data-go="cancel-order"]', state="detached")
    srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_a_position_its_block_and_a_stop_moved_in_place(tmp_path, sdk_types, browser):
    """The position keeps the plan's lines (§0septies.3): P&L and To the stop on top, then Entry, Stop and Target — their
    prices the gestures —, RR, Risk, Size, Leverage; Reduce and Close below. A stop chosen shows what follows in the
    block, marked, above « Move stop » and the way back; one press asks it (§0octies, C)."""
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    page = s.desk.asset_page("avax")
    panel = text(page.split('id="oiprep"')[1].split(">", 1)[1].split('<div class="dpos">')[0])
    #: NO MARK BESIDE A PRICE THAT HOLDS (Vincent, 2026-11-08: « je ne veux pas la petite checkbox »)
    assert panel.startswith("Long P&L") and "Entry $10.200 Stop $10.000 Target $12.000 RR 9.0 Risk $50.00" in panel
    assert "Reduce › Close position" in panel and '<button type="button" data-tab="Positions" class="on">' in page
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.click('#oiprep [data-menu="stop"]')
    p.fill(".pm .pin", "10.1")
    #: ONE PRESS (§0decies, M7): Confirm loads, the request is written — no old → new step
    p.click(".pm .pgo")
    p.wait_for_selector(".pm .pgo .oisp")
    assert _moves_written(s)[-1]["stop"] == "10.1"
    assert not p.query_selector('#oiprep [data-go="move_confirm"]')
    #: the trader's cycles: the new stop held, the toast says it; the stop $10.000 → $10.100: RR (12 − 10.2) ÷ 0.1 =
    #: 18.0, Risk 250 × 0.1 = $25.00
    s.tn.cycle()
    s.tn.cycle()
    p.wait_for_selector(".oitoast", timeout=20000)
    assert text(p.inner_html(".oitoast")) == "Stop updated Stop $10.100", p.inner_html(".oitoast")
    p.wait_for_selector(".pm", state="detached")
    p.wait_for_function("() => /Stop \\$10\\.100/.test(document.getElementById('oiprep').innerText.replace(/\\s+/g, ' '))")
    block = text(p.inner_html("#oiprep"))
    assert "RR 18.0" in block and "Risk $25.00" in block, block
    srv.server.shutdown()


def _moves_written(s, more_than=0, wait_s=5.0):
    """The position's requests, once the page's press has written more than `more_than`."""
    import time
    from openinterests.execution.l4 import registry
    lines = []
    for _ in range(max(1, int(wait_s * 20))):
        lines = registry.read(s.desk._moves_path()).get("lines") or []
        if len(lines) > more_than:
            return lines
        time.sleep(0.05)
    return lines


@pytest.mark.render
@pytest.mark.journey
def test_the_close_review_estimates_its_net_after_fees_at_the_panel_s_mark(tmp_path, sdk_types, browser):
    """Independent review of UX-M2, objection 5: « Est. net » is the P&L at the mark the panel shows, the round trip's
    taker fees deducted (« Est. fees »), the funding not read said so — one instant, one position."""
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    s.fill_at("10.6", cycles=1)                                     # the mark moves; neither stop nor Target reached
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    assert text(p.inner_html("#oiprep")).split("P&L ")[1].startswith("+$100.00")
    p.click('[data-go="close"]')
    p.click(".wz .go")                                              # its part: 100%, the whole position
    p.wait_for_selector(".wz .cl")
    review = text(p.inner_html(".wz .wzc"))
    #: 250 × (10.6 − 10.2) = 100.00; fees 250 × 10.2 × 0.045 % + 250 × 10.6 × 0.045 % = 1.1475 + 1.1925 = 2.34
    assert review.startswith("Close 250 AVAX · Long · limit 1")
    assert "Est. net +$97.66 · excl. funding" in review and "Est. fees $2.34" in review
    srv.server.shutdown()


def test_a_part_filled_shows_its_position_and_its_rest_on_the_book(tmp_path, sdk_types):
    """Objection 3: a part filled is a position AND an order — the trade block holds the rest (manual trade mandate
    §0octies), its quantity, its price and its risk, and Cancel
    the rest, until the rest is gone; the risk is the risk engaged."""
    s = scene(tmp_path)
    _confirmed(s)
    [entry] = [o for o in s.tn.book.resting.values() if not o["reduce_only"] and o.get("coin") == "AVAX"]
    s.tn.book.fill_part(entry["cloid"], D(str(entry["sz"])) / 2)
    for _ in range(2):
        s.tn.cycle()
    page = s.desk.asset_page("avax")
    block = text(page.split('id="oiprep"')[1].split('<div class="dpos">')[0])
    assert block.split(">", 1)[1].strip().startswith("Long · partly filled P&L"), block
    #: 125 held at $10.200, stop $10.000: $25.00 engaged; the rest, 125 at $10.200, $25.00 more if it fills
    assert "Risk $25.00 Size 125 of 250 AVAX · $1,275" in block, block
    assert "Order 125 at $10.200 · +$25.00 risk" in block, block
    assert 'data-wz="cancel-rest"' in page
    assert '<button type="button" data-tab="Positions" class="on">' in page


@pytest.mark.journey
def test_from_the_journal_a_phone_shows_history_before_a_new_preparation(tmp_path, sdk_types, browser):
    """Objection 4 (UX-M1 t8c): opened on a closed trade, the phone shows History and the trade chosen before the trade
    panel; a preparation's bar fixed at the bottom only when its act is possible."""
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    s.fill_at("12.1")
    at = kept_closed(s)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 400, "height": 860})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url() + f"?closed={at}")
    hist, prep = p.locator('.btabs [data-tab="History"]').bounding_box(), p.locator("#oiprep").bounding_box()
    assert hist["y"] < prep["y"]
    assert not p.is_visible(".adock")                                # nothing to review yet: no bar over the history
    #: THE TRADE CHOSEN AS A CARD, each figure's name on the left and its value on the right (UX-M1 t8c)
    k, v = p.locator(".ptabm .hcard.sel .hr").first.locator("span"), p.locator(".ptabm .hcard.sel .hr").first.locator("b")
    assert v.bounding_box()["x"] - (k.bounding_box()["x"] + k.bounding_box()["width"]) > 40
    p.goto(srv.url())
    hist, prep = p.locator('.btabs [data-tab="History"]').bounding_box(), p.locator("#oiprep").bounding_box()
    assert prep["y"] < hist["y"]                                     # from Markets: the panel first (UX-M1 a6)
    srv.server.shutdown()


def test_a_closed_trade_in_history_the_one_chosen_first_and_marked(tmp_path, sdk_types):
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    s.fill_at("12.1")
    assert s.log("closed"), "the Target should have closed it"
    #: BEFORE PORTFOLIO KEEPS THE ACCOUNT'S FILLS: no closed trade said — never another reconstruction (D2)
    assert 'data-tab="History" class="on"' not in s.desk.asset_page("avax", None, "1")
    at = kept_closed(s)
    page = s.desk.asset_page("avax", None, "1")
    assert '<button type="button" data-tab="History" class="on">History<span class="tc">1</span>' in page
    hist = text(page.split('data-panel="History"')[1].split("</div></div>")[0])
    #: ITS FIGURES ARE THE JOURNAL'S (D2, Vincent, 2026-11-13): the account's fills, net Σ closedPnl − Σ fee = 447.5 −
    #: 2.50; its R on the initial risk its record keeps, $250 → +1.8R; a free manual trade says no origin
    assert "Closed Side Size Entry Exit Net R Held" in hist and "Long 250 AVAX $10.200 $11.990 +$445.00 +1.8R 1 min" in hist
    assert '<span class="td sel s0">' in page
    #: THE JOURNAL'S OWN ADDRESS OPENS IT TOO, and without a recorded risk, no R
    kept_closed(s, risk=None)
    hist = text(s.desk.asset_page("avax", None, None, None, str(at)).split('data-panel="History"')[1].split("</div></div>")[0])
    assert "+$445.00 — 1 min" in hist


def test_a_manual_trade_s_address_leads_to_its_asset_s_page(tmp_path, sdk_types):
    from openinterests.app import pages
    s = scene(tmp_path)
    _confirmed(s)
    #: THE MINUTE'S RENDER HOLDS A MANUAL TRADE AT EVERY STAGE (it failed on its plan page before, lot 2): resting,
    #: filled, closed — its address leads to its asset's page each time
    for step in (lambda: None, lambda: s.fill_at("10.2"), lambda: s.fill_at("12.1")):
        step()
        files = pages.render_live(s.root, pages.load_fiches(s.root), rendered_ms=s.now_ms(),
                                  approval_dir=s.tn.sc.approval)
        assert "url=/asset/avax/?trade=1" in files["trade/1/index.html"]


def test_the_minute_s_render_holds_a_manual_trade_cancelled_before_its_fill(tmp_path, sdk_types):
    from openinterests.app import pages
    s = scene(tmp_path)
    plan = _confirmed(s)
    assert s.desk.press(plan, "cancel")["ok"]
    for _ in range(3):
        s.tn.cycle()
    files = pages.render_live(s.root, pages.load_fiches(s.root), rendered_ms=s.now_ms(), approval_dir=s.tn.sc.approval)
    assert "markets/index.html" in files and s.desk.asset("AVAX")["panel"] == "prepare"



def test_a_strategy_s_proposal_is_not_presented_on_its_asset_s_page(tmp_path, sdk_types):
    """ONLY THE MANUAL TRADES ARE PRESENTED (Vincent, 2026-11-03: « arrêter de présenter les trades de stratégies, on
    affiche que les trades manuels »): a market a strategy proposes on shows the manual preparation, and Review order
    there writes the manual trade — never the strategy's."""
    from openinterests.market import capture as cap_
    from tests.test_parcours_common import Path_
    s = Path_(tmp_path)
    r = s.recs["other"]
    s.propose()
    s.site()
    d = s.desk()
    coin = r["instrument"]
    t = s.tn.sc.t * 1000
    cap_.append(s.tn.sc.root, {"t_ms": t - 60_000, "ctx": {coin: ["1000", "3.45", "3.45", "0", "1000000"]}})
    page = d.asset_page(ui.slug(coin))
    assert '<div class="sigl">' not in page and 'data-set="kind"' in page
    assert d.asset(coin)["panel"] == "prepare" and not d.asset(coin).get("is_strategy")
    assert not d.approve_asset(coin)["ok"]                     # nothing prepared yet: the manual's own refusal
    #: AND NOTHING OF IT IS READ (a page waited on its quote's Testnet reads to drop it, 2026-11-03)
    def read(*_a, **_k):
        raise AssertionError("a proposal's follow was computed")
    d._follow = read
    assert d.asset(coin)["panel"] == "prepare"


def test_a_strategy_s_trade_once_engaged_stays_on_its_asset_s_page(tmp_path, sdk_types):
    """Never a hidden exposure: a strategy's trade approved elsewhere (its card, its trade page) is shown on its
    asset's page, its follow and its gestures, as before."""
    from openinterests.market import capture as cap_
    from tests.test_parcours_common import Path_
    s = Path_(tmp_path)
    r = s.recs["other"]
    s.propose()
    s.site()
    d = s.desk()
    coin = r["instrument"]
    t = s.tn.sc.t * 1000
    cap_.append(s.tn.sc.root, {"t_ms": t - 60_000, "ctx": {coin: ["1000", "3.45", "3.45", "0", "1000000"]}})
    assert d.press(r["id"], "approve")["ok"]
    st = d.asset(coin)
    assert st.get("is_strategy") and st["plan_id"] == r["id"] and st["panel"] == "confirming"
    assert '<div class="sigl">' in d.asset_page(ui.slug(coin))


def test_the_assisted_prices_on_the_chart_s_unit_from_the_order_s_network(tmp_path, sdk_types):
    """LOT 2b: the strategy editor's process (`manual_assist`, never the order path) reads the candles of the network
    the order goes to; a level chosen sets its price and keeps its origin for the menu; Entry and Target stay where
    they were."""
    from openinterests.ideas.strategies import manual_assist
    s = scene(tmp_path)
    H4 = 14_400_000
    t0 = s.now_ms() // H4 * H4 - 300 * H4
    def bars(interval, n, step):
        out = []
        for i in range(n):
            c = 12 - 3 * i / (n * 0.75) if i <= n * 0.75 else 9 + 2 * (i - n * 0.75) / (n * 0.25)
            t = s.now_ms() // step * step - (n - i) * step
            out.append({"t": t, "T": t + step - 1, "o": str(c), "h": str(c + 0.05),
                        "l": str(c - 0.05), "c": str(c), "v": "1", "n": 1, "s": "AVAX", "i": interval})
        return out
    real = s.desk.service._testnet_info
    def info(body):
        if body.get("type") == "candleSnapshot":
            iv = body["req"]["interval"]
            return bars(iv, 320 if iv == "4h" else 60, {"4h": H4, "1d": 6 * H4}[iv])
        return real(body)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "target": "12"})
    levels = manual_assist.assisted(s.root, post=info, clock=lambda: s.now_ms() / 1000)
    got = levels({"coin": "AVAX", "unit": "4h"})
    assert got["entry"] and got["stop"] and {"unknown"} & set(got) <= {"unknown"}
    swing = next(o for o in got["stop"] if o["name"].startswith("Swing low"))
    s.desk.prepare("AVAX", {"stop": swing["price"], "stop_from": swing["words"]})
    d = manual.draft(s.root, "AVAX")
    assert d["stop"] == swing["price"] and d["stop_from"] == swing["words"] and d["entry"] == "10.2" and d["target"] == "12"
    assert levels({"coin": "AVAX", "unit": "4h"})["chosen"] == {"stop": swing["words"]}
    assert levels({"coin": "AVAX", "unit": "15m"})["unknown"] == {"*": "not available on this unit"}
    assert levels({"coin": "NOPE", "unit": "4h"})["unknown"] == {"*": "NOPE is not listed"}


def test_on_a_phone_the_block_stays_in_reach_once_it_leaves_the_screen(tmp_path, sdk_types, browser):
    """Mandate §7, criterion 3, and §0octies, A (ratified 2026-11-05): once the block's button is out of view, a button
    at the bottom brings the block back — a navigation, never the send: the send is the block's own, under its
    figures."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 400, "height": 760})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.evaluate("window.scrollTo(0, 0)")
    p.wait_for_selector(".adock:not([hidden])")
    assert p.inner_text(".adock .go") == "Go to order ↑"
    p.click(".adock .go")
    p.wait_for_selector(".adock", state="hidden")                    # the block's own button on screen
    assert p.inner_text('#oiprep [data-go="place"]') == "Place order"
    assert s.entries() == [] and manual.live(s.root, "AVAX", s.tn.sc.approval) is None   # nothing sent
    p.set_viewport_size({"width": 1280, "height": 900})
    assert not p.is_visible(".adock")
    srv.server.shutdown()


def test_the_chart_says_the_candle_s_ohlc_its_change_and_its_volume(tmp_path, sdk_types, browser):
    """UX-M1 a6 (pump.fun's chart): the last closed candle's O H L C, its change from the close before and its volume
    in the market's units, bars under the candles; the candle under the cursor once one points at it."""
    s = scene(tmp_path)
    t = s.now_ms() // H4_MS * H4_MS
    rows = [{"t": t - (40 - i) * H4_MS, "o": D("10") + D(i) / 100, "h": D("10.6") + D(i) / 100, "l": D("9.8") + D(i) / 100,
             "c": D("10.1") + D(i) / 100, "v": D(1000 + i)} for i in range(40)]
    chart.save_candles(s.root, {"AVAX": rows}, close_ms=t)
    assert chart.load_candles(s.root, "AVAX")[-1]["v"] == D("1039")
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.wait_for_selector(".ohlc:not([hidden])")
    last, before = rows[-1], rows[-2]
    ch, n = (last["c"] / before["c"] - 1) * 100, chart.price_decimals(D("10.5"))       # the market's own precision
    #: AS EVERY PRICE (manual trade mandate §0septies.1): $, the thousands' separator, the market's precision
    assert p.inner_text(".ohlc").split("\n") == [
        f"O ${last['o']:,.{n}f} H ${last['h']:,.{n}f} L ${last['l']:,.{n}f} C ${last['c']:,.{n}f} +{ch:.2f}%",
        "Volume 1.04K AVAX"]
    #: THE CANDLE UNDER THE CURSOR
    box = p.locator("#oichart").bounding_box()
    p.mouse.move(box["x"] + box["width"] * 0.3, box["y"] + box["height"] * 0.5)
    p.wait_for_function("!document.querySelector('.ohlc').textContent.startsWith('O $%s')" % f"{last['o']:,.{n}f}")
    assert re.match(r"O \$\d+\.\d+ H .* Volume 1\.0[0-3]K AVAX$", p.inner_text(".ohlc").replace("\n", " "))
    srv.server.shutdown()


def test_a_kept_file_without_volume_still_loads(tmp_path):
    import gzip
    path = chart._kept(tmp_path, "AVAX", "4h")
    path.parent.mkdir(parents=True)
    path.write_bytes(gzip.compress(json.dumps({"coin": "AVAX", "close_ms": 1, "candles": [[0, "1", "2", "0.5", "1.5"]]})
                                   .encode()))
    assert chart.load_candles(tmp_path, "AVAX") == [{"t": 0, "o": D(1), "h": D(2), "l": D("0.5"), "c": D("1.5")}]


def test_a_preparation_or_a_manual_trade_awaiting_confirm_is_never_tagged(tmp_path, sdk_types):
    """Vincent, 2026-11-03: « pourquoi c'est marqué Manual […] Je ne veux pas qu'on marque ce genre de choses qui ne
    servent à rien » — no « Manual » on Markets nor on the asset page's list, prepared or approved."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    left = s.desk.asset_page("avax", "0").split('<aside class="lp">')[1].split("</aside>")[0]
    assert ">Manual<" not in left
    assert s.desk.approve_asset("AVAX")["ok"]
    left = s.desk.asset_page("avax", "0").split('<aside class="lp">')[1].split("</aside>")[0]
    assert ">Manual<" not in left
    from openinterests.app import pages
    files = pages.render_live(s.root, [], rendered_ms=s.now_ms(), approval_dir=s.tn.sc.approval)
    assert ">Manual<" not in files["markets/index.html"]


def kept_closed(s, *, risk="250", net_usd=None, r_net=None) -> int:
    """THE SCENE'S CLOSED TRADE AS PORTFOLIO KEEPS IT (D2, 2026-11-13): the account's fills — 250 AVAX bought at
    10.2, sold at 11.99 — and the minute's render's match of the app's record; its close instant."""
    from openinterests.execution.l4 import registry
    from openinterests.account import history as account_history
    from openinterests.execution import network, trader
    from openinterests.app import trades
    line = next(l for l in registry.read(trader.paths(s.root)["trades"])["lines"] if l.get("event") == "closed")
    at = int(line["at_ms"])
    folder = account_history.folder(s.root, network.current())
    folder.mkdir(parents=True, exist_ok=True)
    fills = [{"coin": "AVAX", "time": at - 60_000, "side": "B", "sz": "250", "startPosition": "0", "px": "10.2",
              "closedPnl": "0", "fee": "1.15", "dir": "Open Long", "tid": 1, "oid": 1},
             {"coin": "AVAX", "time": at, "side": "A", "sz": "250", "startPosition": "250", "px": "11.99",
              "closedPnl": "447.5", "fee": "1.35", "dir": "Close Long", "tid": 2, "oid": 2}]
    (folder / account_history.FILLS_FILE).write_text(json.dumps({"rows": fills, "read_at_ms": at}))
    n = {"coin": "AVAX", "exit_ms": str(at), "number": "1", **({"risk_usd": risk} if risk else {}),
         **({"net_usd": net_usd} if net_usd else {}), **({"r_net": r_net} if r_net else {})}
    (s.root / trades.NETS_FILE).write_text(json.dumps({line["intention_id"]: n}))
    return at


def registry_ident(s) -> str:
    from openinterests.execution.l4 import registry
    from openinterests.execution import trader
    return next(l["intention_id"] for l in registry.read(trader.paths(s.root)["trades"])["lines"] if l.get("event") == "closed")


def test_a_market_order_is_placed_by_place_order_too(tmp_path, sdk_types):
    """Vincent, 2026-11-02: « Place order » at Confirm, a market order as a limit (Hyperliquid's own word)."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "market", "stop": "10", "target": "12"})
    #: ONE PRESS (manual trade mandate §0septies.2): « Place order » sends the quote the block shows
    assert re.search(r'data-go="place" data-quote="[0-9a-f]{32}">Place order</button>', s.desk.asset_page("avax"))
    assert s.desk.approve_asset("AVAX")["ok"]
    page = s.desk.asset_page("avax")
    assert re.search(r'data-go="confirm"[^>]*>Place order</button>', page) and "Confirm trade" not in page


def _venue(s, low=9, moving=False):
    """The scene's venue with candles: a fall to a swing low near `low`, then a rise to 11 (the assisted prices' scene);
    `moving`, each candle also by its own time — a new close moves the levels."""
    H4 = 14_400_000

    def bars(interval, n, step):
        out = []
        for i in range(n):
            c = 12 - (12 - low) * i / (n * 0.75) if i <= n * 0.75 else low + (11 - low) * (i - n * 0.75) / (n * 0.25)
            t = s.now_ms() // step * step - (n - i) * step
            c += 0.013 * ((t // step) % 17) if moving else 0
            out.append({"t": t, "T": t + step - 1, "o": str(c), "h": str(c + 0.05),
                        "l": str(c - 0.05), "c": str(c), "v": "1", "n": 1, "s": "AVAX", "i": interval})
        return out
    real = s.desk.service._testnet_info

    def info(body):
        if body.get("type") == "candleSnapshot":
            iv = body["req"]["interval"]
            return bars(iv, 320 if iv in ("4h", "1h") else 60, {"4h": H4, "1h": H4 // 4, "1d": 6 * H4}[iv])
        return real(body)
    return info


def _moves(s):
    from openinterests.execution.l4 import registry
    return registry.read(s.desk._moves_path())["lines"]


@pytest.mark.render
@pytest.mark.journey
def test_close_chooses_its_part_first_and_a_part_is_the_existing_reduce(tmp_path, sdk_types, browser):
    """Independent review of UX-M2, objection 6 (UX-M1 t7; mandate §0quinquies.9): Close's first step is its part, 25 ·
    50 · 75 · 100%; 100% is the product's close, a part its existing Reduce — with the same estimates."""
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    s.fill_at("10.6", cycles=1)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.click('[data-go="close"]')
    p.wait_for_selector(".wz .wzp")
    assert p.inner_text(".wz .wzs .on") == "1 · Part" and p.inner_text(".wz .wzp").split() == ["25%", "50%", "75%", "100%"]
    assert p.inner_text(".wz .wzp .on") == "100%"
    p.click('.wz .wzp [data-v="0.5"]')
    p.click(".wz .go")
    p.wait_for_selector('.wz .wzs .on:text("2 · Review")')
    review = text(p.inner_html(".wz .wzc"))
    #: 125 × (10.6 − 10.2) = 50.00; fees 125 × (10.2 + 10.6) × 0.045 % = 1.17
    assert "Reduce 125 AVAX · 50%" in review and "Est. net +$48.83 · excl. funding" in review, review
    p.click(".wz .cl")
    p.wait_for_selector(".wz", state="detached")
    assert any(str(v) == "0.5" for v in _moves(s)[-1].values()), _moves(s)[-1]
    srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_move_stop_offers_a_typed_price_or_an_assisted_level_with_its_at_the_stop(tmp_path, sdk_types, browser):
    """Objection 6 (UX-M1 t6): Move stop's first step — a price typed, or a level of the chart's unit from the price
    now, at its level (R7), each with its At the stop for this position; the wrong side folded under its reason."""
    from openinterests.ideas.strategies import manual_assist
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    info = _venue(s, low=10.1)                                      # a swing low inside the trade's risk
    levels = manual_assist.assisted(s.root, post=info, clock=lambda: s.now_ms() / 1000)
    srv = Served(s, tmp_path, assisted=levels)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    #: THE STOP'S PRICE IS THE GESTURE (§0octies): the same menu as at the preparation, from the price now
    p.click('#oiprep [data-menu="stop"]')
    p.click(".pm.full .plv")                                            # the proposed levels, asked (2026-12-06)
    p.wait_for_selector(".pm .o[data-pr]")
    got = levels({"coin": "AVAX", "unit": "4h", "direction": "long", "reference": "price"})
    #: THE NEAREST LEVEL WITHIN THE TRADE'S RISK (a wider one is refused at its press: over the risk per trade)
    first = next(o for o in got["stop"] if not o.get("why") and (D("10.2") - D(o["price"])) * 250 <= 50)
    row = p.locator(f'.pm .o[data-pr="{first["price"]}"]').first
    at = (D(first["price"]) - D("10.2")) * 250
    assert f"At the stop {'−' if at < 0 else '+'}${abs(at):,.2f}" in row.inner_text()
    #: one row per price (D2, 2026-11-07): the options greyed at the same price and for the same reason, one row —
    #: folded under their reason, one fold per reason (reviews/47, Vincent's comment 2026-11-07), opened on demand
    whys = {o["why"] for o in got["stop"] if o.get("why")}
    assert p.locator(".pm .o.off").count() == 0 and p.locator(".pm .os[data-why]").count() == len(whys)
    for w in whys:
        p.click(f'.pm .os[data-why="{w}"]')
    assert p.locator(".pm .o.off").count() == len({(o["price"], o["why"]) for o in got["stop"] if o.get("why")})
    #: A LEVEL TOUCHED GOES IN THE FIELD (as at the preparation); Confirm sends it (§0decies, M7)
    row.click()
    assert D(p.input_value(".pm .pin").replace(",", "")) == D(first["price"])
    p.click(".pm .pgo")
    p.wait_for_selector(".pm .pgo .oisp")
    assert D(_moves_written(s)[-1]["stop"]) == D(first["price"])
    srv.server.shutdown()


def test_an_assisted_price_taken_never_moves_and_its_side_is_checked_at_each_close(tmp_path, sdk_types):
    """R2 (reviews/47, ratified by Vincent 2026-11-07: « un prix pris ne bouge jamais tout seul »): an option applied
    keeps its origin and ITS PRICE — never recomputed at its unit's closes, though its level moved —; at each close of
    its unit its side is checked (Approve and Confirm wait for that check, as before); the order carries the price
    taken."""
    from openinterests.orders import manual
    from openinterests.ideas.strategies import manual_assist
    H4 = 14_400_000
    s = scene(tmp_path, mark="11.2")                                 # the price above its EMAs: they are admissible
    s.desk.service._testnet_info = info = _venue(s, low=10.1, moving=True)
    levels = manual_assist.assisted(s.root, post=info, clock=lambda: s.now_ms() / 1000)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.3", "stop": "10", "target": "12"})
    got = levels({"coin": "AVAX", "unit": "4h"})
    ema = next(o for o in got["entry"] if o["name"] == "EMA 50 · 4H" and not o.get("why"))
    s.desk.prepare("AVAX", {"entry": ema["price"], "entry_from": ema["words"],
                            "entry_opt": {"name": ema["name"], "unit": "4h", "close_ms": ema["close_ms"]}})
    #: THE NEXT 4H CLOSE: its side not yet checked — Approve waits, said so
    s.tn.cycle(dt=H4 // 1000)
    out = s.desk.approve_asset("AVAX")
    assert not out["ok"] and out["say"] == "Updated at the 4H close"
    #: CHECKED ON ITS OWN UNIT, the chart on 1H: the same price, though the EMA moved at this close
    fresh = levels({"coin": "AVAX", "unit": "1h", "refresh": True})["refresh"]
    now = next(o for o in levels({"coin": "AVAX", "unit": "4h"})["entry"] if o["name"] == "EMA 50 · 4H")
    assert fresh["entry"]["unit"] == "4h" and fresh["entry"]["price"] == ema["price"] != now["price"]
    assert "stop" not in fresh                                       # a typed stop stays as typed
    s.desk.prepare("AVAX", {"entry": fresh["entry"]["price"], "entry_from": fresh["entry"]["words"],
                            "entry_opt": {k: fresh["entry"][k] for k in ("name", "unit", "close_ms")}})
    st = s.desk.approve_asset("AVAX")
    assert st["ok"], st.get("say")
    assert s.desk.press(st["state"]["plan_id"], "confirm", quote_at=st["state"]["quote"]["id"])["ok"]
    s.tn.cycle(dt=2)
    [order] = [o for o in s.tn.book.resting.values() if not o["reduce_only"] and o.get("coin") == "AVAX"]
    assert D(str(order["limit"])) == D(ema["price"])


@pytest.mark.render
@pytest.mark.journey
def test_the_page_checks_an_assisted_price_older_than_its_close_and_keeps_it(tmp_path, sdk_types, browser):
    """R2 in the browser: the Entry taken in its window (a level touched, then Confirm, R5, R10) keeps its option; the
    page read after its unit's next close checks it on that unit — its price kept, its check's close written."""
    from openinterests.orders import manual
    from openinterests.ideas.strategies import manual_assist
    H4 = 14_400_000
    s = scene(tmp_path, mark="11.2")
    s.desk.service._testnet_info = info = _venue(s, low=10.1, moving=True)
    levels = manual_assist.assisted(s.root, post=info, clock=lambda: s.now_ms() / 1000)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.3", "stop": "10", "target": "12"})
    srv = Served(s, tmp_path, assisted=levels)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    from datetime import datetime, timezone
    at = lambda: datetime.fromtimestamp(s.now_ms() / 1000, timezone.utc)      # noqa: E731 — the browser at the scene's time
    p.clock.set_fixed_time(at())
    p.goto(srv.url())
    p.click('[data-menu="entry"]')
    p.click(".pm.full .plv")                                            # the proposed levels, asked (2026-12-06)
    p.click('.em.pm [data-n="EMA 50 · 4H"]')
    p.click(".em.pm .pgo")
    p.wait_for_function("document.querySelector('#oiprep') && document.querySelector('#oiprep').dataset.opts")
    d = manual.draft(s.root, "AVAX")
    assert d["entry_opt"]["name"] == "EMA 50 · 4H" and d["entry_from"].startswith("EMA 50 · 4H")
    old = d["entry"]
    s.tn.cycle(dt=H4 // 1000)                                       # the next 4H close
    p.clock.set_fixed_time(at())
    p.goto(srv.url())
    p.wait_for_function("() => true")
    for _ in range(40):
        if manual.draft(s.root, "AVAX")["entry_opt"]["close_ms"] == s.now_ms() // H4 * H4:
            break
        p.wait_for_timeout(100)
    d = manual.draft(s.root, "AVAX")
    assert d["entry"] == old and d["entry_opt"]["close_ms"] == s.now_ms() // H4 * H4
    assert p.get_attribute('[data-menu="entry"]', "data-v") == old
    assert (d["stop"], d["target"]) == ("10", "12")
    srv.server.shutdown()



def test_an_assisted_price_on_the_wrong_side_at_the_next_close_keeps_its_choice_and_waits(tmp_path, sdk_types):
    """Independent review of UX-M2, point 1, under R2: an Entry chosen in its window that sits on the wrong side of the
    price at its unit's next close keeps its choice and its price, and says why — never turned into a typed price:
    Approve waits until it serves again, or the trader types a price or chooses another level."""
    from openinterests.orders import manual
    from openinterests.ideas.strategies import manual_assist
    H4 = 14_400_000
    s = scene(tmp_path, mark="11.2")
    s.desk.service._testnet_info = info = _venue(s, low=10.1, moving=True)
    levels = manual_assist.assisted(s.root, post=info, clock=lambda: s.now_ms() / 1000)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.9", "stop": "10", "target": "12"})
    e = next(o for o in levels({"coin": "AVAX", "unit": "4h"})["entry"] if o["name"] == "EMA 50 · 4H" and not o.get("why"))
    s.desk.prepare("AVAX", {"entry": e["price"], "entry_from": e["words"],
                            "entry_opt": {"name": e["name"], "unit": "4h", "close_ms": e["close_ms"]}})
    #: THE NEXT 4H CLOSE, THE PRICE UNDER THE ENTRY: the choice kept, why said, Approve refused until resolved
    s.tn.cycle(dt=H4 // 1000)
    s.tn.book.marks["AVAX"] = D(e["price"]) - D("0.2")
    fresh = levels({"coin": "AVAX", "refresh": True})["refresh"]
    assert set(fresh) == {"entry"} and fresh["entry"]["why"] == "above the price" and "price" not in fresh["entry"]
    d = manual.draft(s.root, "AVAX")
    s.desk.prepare("AVAX", {"entry": d["entry"], "entry_from": d["entry_from"],
                            "entry_opt": dict(d["entry_opt"], close_ms=fresh["entry"]["close_ms"]), "entry_why": fresh["entry"]["why"]})
    d = manual.draft(s.root, "AVAX")
    assert d["entry_opt"]["name"] == "EMA 50 · 4H" and d["entry_from"] == e["words"] and d["entry"] == e["price"]
    out = s.desk.approve_asset("AVAX")
    assert not out["ok"] and out["say"] == "EMA 50 · 4H: above the price"
    #: THE PRICE BACK OVER IT, THE NEXT CLOSE: it serves again, the same price
    s.tn.cycle(dt=H4 // 1000)
    s.tn.book.marks["AVAX"] = D("11.2")
    fresh = levels({"coin": "AVAX", "refresh": True})["refresh"]
    assert fresh["entry"]["price"] == e["price"]
    s.desk.prepare("AVAX", {"entry": fresh["entry"]["price"], "entry_from": fresh["entry"]["words"],
                            "entry_opt": {x: fresh["entry"][x] for x in ("name", "unit", "close_ms")}})
    assert manual.unusable(manual.draft(s.root, "AVAX")) is None
    assert s.desk.approve_asset("AVAX")["ok"]


def test_a_price_typed_over_an_unusable_choice_is_the_trader_s_explicit_choice(tmp_path, sdk_types):
    """Point 1: the typed price stays possible — chosen explicitly, it replaces the option and its why."""
    from openinterests.orders import manual
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12",
                            "entry_from": "EMA 50 · 4H", "entry_opt": {"name": "EMA 50 · 4H", "unit": "4h",
                                                                       "close_ms": s.now_ms() // 14_400_000 * 14_400_000},
                            "entry_why": "4h candles not read (OSError)"})
    assert not s.desk.approve_asset("AVAX")["ok"]
    s.desk.prepare("AVAX", {"entry": "10.25"})                        # typed: no origin
    d = manual.draft(s.root, "AVAX")
    assert "entry_opt" not in d and "entry_why" not in d and d["entry"] == "10.25"
    assert s.desk.approve_asset("AVAX")["ok"]


@pytest.mark.render
@pytest.mark.journey
def test_the_page_says_why_an_assisted_price_is_unusable_and_does_not_type_it(tmp_path, sdk_types, browser):
    """Point 1 in the browser, under R2: read after a close where the price fell under the Entry taken, the page keeps
    the choice, says why, keeps Place order closed — and does not write again and again."""
    from datetime import datetime, timezone
    from openinterests.orders import manual
    from openinterests.ideas.strategies import manual_assist
    H4 = 14_400_000
    s = scene(tmp_path, mark="11.2")
    s.desk.service._testnet_info = info = _venue(s, low=10.1, moving=True)
    levels = manual_assist.assisted(s.root, post=info, clock=lambda: s.now_ms() / 1000)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.9", "stop": "10", "target": "12"})
    e = next(o for o in levels({"coin": "AVAX", "unit": "4h"})["entry"] if o["name"] == "EMA 50 · 4H" and not o.get("why"))
    s.desk.prepare("AVAX", {"entry": e["price"], "entry_from": e["words"],
                            "entry_opt": {"name": e["name"], "unit": "4h", "close_ms": e["close_ms"]}})
    s.tn.cycle(dt=H4 // 1000)
    s.tn.book.marks["AVAX"] = D(e["price"]) - D("0.2")
    srv = Served(s, tmp_path, assisted=levels)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.clock.set_fixed_time(datetime.fromtimestamp(s.now_ms() / 1000, timezone.utc))
    p.goto(srv.url())
    p.wait_for_selector('#oiprep .why:text-matches("EMA 50 · 4H: above the price")')
    assert p.is_disabled('[data-go="place"]')
    at = manual.draft(s.root, "AVAX")["at_ms"]
    p.wait_for_timeout(1500)
    assert manual.draft(s.root, "AVAX")["at_ms"] == at                 # written once, no loop
    d = manual.draft(s.root, "AVAX")
    assert d["entry_opt"]["name"] == "EMA 50 · 4H" and d["entry"] == e["price"]
    srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_cancelling_a_whole_close_s_review_withdraws_it_and_frees_the_gestures(tmp_path, sdk_types, browser):
    """Point 2: × or the scrim on a whole close's review withdraw ITS confirmation (`close_keep`), never a move's —
    Move stop and Reduce open at once after it; a part's review is a Reduce's and withdraws a move's."""
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    for leave in (".wz .x", ".wz .scrim"):
        p.click('[data-go="close"]')
        p.click(".wz .go")                                              # 100%: the whole position
        p.wait_for_selector(".wz .cl")
        p.click(leave, position={"x": 5, "y": 5}) if leave.endswith("scrim") else p.click(leave)
        p.wait_for_selector(".wz", state="detached")
        sent = len(_moves_written(s, wait_s=0))
        p.click('#oiprep [data-menu="stop"]')
        p.fill(".pm .pin", "10.1")
        #: Move stop sends at once (§0decies, M7), never « Not now »: the close's confirmation is withdrawn
        p.click(".pm .pgo")
        p.wait_for_selector(".pm .pgo .oisp")
        assert len(_moves_written(s, more_than=sent)) == sent + 1 and not p.query_selector(".oitoast.no")
        s.tn.cycle()
        s.tn.cycle()
        p.wait_for_selector(".pm", state="detached", timeout=20000)
        p.evaluate("() => document.querySelectorAll('.oitoast').forEach(t => t.remove())")
    #: A PART'S REVIEW (a Reduce): × withdraws it as a move's; Reduce opens again at once
    p.click('[data-go="close"]')
    p.click('.wz .wzp [data-v="0.5"]')
    p.click(".wz .go")
    p.wait_for_selector('.wz .wzs .on:text("2 · Review")')
    p.click(".wz .x")
    p.wait_for_selector(".wz", state="detached")
    p.click('[data-wz="reduce"]')
    p.click(".wz .go")                                              # its part (50 %), then the block
    p.wait_for_selector('#oiprep [data-go="move_confirm"]')
    assert "Not now" not in text(p.inner_html("#oiprep")) and "Reduce 50%" in p.inner_text('#oiprep [data-go="move_confirm"]')
    srv.server.shutdown()



def test_on_a_phone_a_data_row_keeps_its_value_whole_its_share_under_it(tmp_path, sdk_types, browser):
    """Found by the UX-M2 pass: « CVD Spot $ · 24h » broke its value at the minus sign on a phone (« − » alone on its
    line). The value stays whole on the name's line, its question opened (framing 61, §2)."""
    s = scene(tmp_path)
    (s.root / "markets-facts.json").write_text(json.dumps({"t_ms": s.now_ms() - 600_000, "markets": {"AVAX": {
        "spot_cvd": {"24h": "-537800"}, "spot_cvd_pct": {"24h": "-8.4"}}}}))
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 400, "height": 860})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.click('.dq[data-q="pressure"] > summary')
    row = p.locator('.dq .mr[data-p="24h"]:has-text("CVD Spot $")')
    b, name = row.locator(".mv b"), row.locator(".mn")
    assert b.inner_text() == "−$537.8K" and b.bounding_box()["height"] < 30          # one line
    assert abs(b.bounding_box()["y"] - name.bounding_box()["y"]) < 12                 # on the name's line
    srv.server.shutdown()


def test_a_review_order_refused_leaves_nothing_and_gives_the_preparation_back(tmp_path, sdk_types):
    """Seen on Vincent's phone (2026-11-03 09:54 UTC, HYPE): Review order refused — « the Testnet bid 79.474 is under
    the sell limit 83.52 » — left a manual trade written and the preparation gone: the Stop then listed a long's
    levels, Save said « Nothing to prepare ». A refusal now leaves nothing written and the preparation as it was."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"direction": "short", "kind": "market", "stop": "11", "target": "9"})
    before = {k: manual.draft(s.root, "AVAX")[k] for k in ("direction", "kind", "stop", "target")}
    say = "the Testnet bid 79.474 is under the sell limit 83.52"
    s.desk.press = lambda plan, gesture, **_k: {"ok": False, "say": say}
    got = s.desk.approve_asset("AVAX")
    assert not got["ok"] and got["say"] == say
    assert manual.live(s.root, "AVAX", s.tn.sc.approval) is None
    assert {k: manual.draft(s.root, "AVAX")[k] for k in before} == before
    assert got["state"]["panel"] == "prepare"


def test_the_block_says_what_the_exchange_holds_for_each_protection(tmp_path, sdk_types):
    """§0septies.3: the block shows the protections really present — the Target's sale not resting is said in amber,
    never a ✓ left over; a stop covering part of the position says how much; R rounded as the product's."""
    from openinterests.app import asset_page
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    st = s.desk.asset("AVAX")
    st["held"]["block"]["sale"] = False
    t = text(asset_page.panel(st))
    assert "Target $12.000 not resting" in t, t
    st["held"]["block"]["stop_sizes"] = ["100"]
    assert "Stop $10.000 100 of 250 " in text(asset_page.panel(st)) and "✓" not in text(asset_page.panel(st))
    #: covered whole by two orders (the entry's attached stop beside the trader's own): nothing said — the field's
    #: value is what holds (Vincent, 2026-11-08: no orange message, no checkbox)
    st["held"]["block"]["stop_sizes"], st["held"]["block"]["attached_sizes"] = ["250"], ["100"]
    assert "Stop $10.000 Target" in text(asset_page.panel(st)), text(asset_page.panel(st))
    st["held"]["block"]["stop_sizes"], st["held"]["block"]["attached_sizes"] = ["100"], []
    st["held"]["block"]["mark"] = "10.5"
    st["pending"] = {"kind": "reduce", "value": "0.5", "refused": None, "estimates": []}
    #: 125 × (10 − 10.5) = −62.50, ÷ the initial risk 50 = −1.25 → −1.3R (half up, as everywhere)
    assert "−$62.50 · −1.3R" in text(asset_page.panel(st))


def test_no_loss_figure_the_exchange_does_not_hold(tmp_path, sdk_types):
    """Independent review of C2 (BLOCKER, IMPORTANT): without a stop resting, or with one covering a part, the block
    computed To the stop and Risk for the whole size — a bounded loss that did not exist; a price not read was said
    « no stop resting ». Now: no stop, said; a part covered, said; a price not read, the placeholder."""
    from openinterests.app import asset_page
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    st = s.desk.asset("AVAX")
    st["held"]["block"]["stop_sizes"] = []
    t = text(asset_page.panel(st))
    assert "To the stop" not in t and "Risk no stop resting" in t and "−$" not in t.split("Entry")[0], t
    st["held"]["block"]["stop_sizes"] = ["100"]
    t = text(asset_page.panel(st))
    assert "To the stop" not in t and "Risk covers 100 of 250" in t, t
    st["held"]["block"]["stop_sizes"] = ["250"]
    st["held"]["block"]["mark"] = None
    panel = asset_page.panel(st)
    assert "no stop resting" not in text(panel) and "To the stop" not in panel


def test_an_anomaly_shows_while_it_holds_in_its_own_words(tmp_path, sdk_types, monkeypatch):
    """Independent review of C2 (IMPORTANT): the last alert stayed beside a ✓ for ever. It shows until the exchange
    accepts a protection of the trade after it (the executor's acknowledgement, on the service's one clock) — the
    page naming the trade and the network already, the alert's own words."""
    import json as _json
    from openinterests.app import market_page as market
    from openinterests.execution import trader
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    plan_id = s.desk.asset("AVAX")["plan_id"]
    ident = s.desk._proposal(s.desk._plan(plan_id))["intention_id"]
    journal = trader.paths(s.root)["journal"]
    last = max(float(e["t"]) for e in market.read_lines(journal) if e.get("event") == "ack")
    at = int(last * 1000) + 60_000                                   # after every acknowledgement so far
    monkeypatch.setattr(trader, "anomalies", lambda root, net=None: {ident: [(at, "#1 AVAX · Target sale not resting · "
                                                                              "NOT placed again (refused) · Testnet")]})
    page = s.desk.asset_page("avax")
    words = text(page.split('class="cif anom"')[1].split("</div>")[0])
    assert "Target sale not resting · NOT placed again (refused)" in words and "#1" not in words and "Testnet" not in words
    stop = next(e for e in market.read_lines(journal) if e.get("event") == "target" and e.get("intent") == "protect")
    with open(journal, "a") as f:                                    # the exchange accepts a protection since
        f.write(_json.dumps({"event": "ack", "cloid": stop["cloid"], "coin": "AVAX", "t": at / 1000 + 5}) + "\n")
    assert 'class="cif anom"' not in s.desk.asset_page("avax")


def test_a_market_has_no_entry_line(tmp_path, sdk_types):
    """Vincent on the C2 page (2026-11-05): a Market buys at the price now, its fill the book's — not a figure to show.
    Market buy · Market sell carry no Entry line; RR at the price now (≈), as ratified; Risk its amount alone (Vincent,
    2026-11-18: « possible de supprimer le ≤ dans le montant ici ? ça ne sert à rien »)."""
    from openinterests.app import asset_page
    s = scene(tmp_path)
    for side in ("long", "short"):
        s.desk.prepare("AVAX", {"kind": "market", "direction": side, "stop": "10" if side == "long" else "11",
                                "target": "12" if side == "long" else "9"})
        html = asset_page.panel(s.desk.asset("AVAX"))
        t = text(html)
        #: AT THE PRICE NOW, SAID BESIDE ITS NAME (review 85's next lot), never « ≈ » before the figure
        assert "Entry" not in t and "max $" not in t and "RR 3" in t and "Risk $" in t and "≤" not in t and "≈" not in t, t
        assert re.search(r'<span>RR<button[^>]*data-tip="Estimated at the price now"', html)
    s.desk.prepare("AVAX", {"kind": "limit", "direction": "long", "entry": "10.2", "stop": "10", "target": "12"})
    assert "Entry $10.200" in text(asset_page.panel(s.desk.asset("AVAX")))


def test_the_position_and_orders_tabs_stay(tmp_path, sdk_types):
    """Vincent, 2026-11-05: « je n'ai jamais validé ou demandé d'enlever les onglets Position et Orders ». The tabs stay
    as validated at UX-M2 — Positions · Orders · History · Data since framing 74 (lot 1), a count beside a tab that holds something, the trade's
    tab open — beside the trade block."""
    s = scene(tmp_path)
    page = s.desk.asset_page("avax")
    #: POSITIONS FIRST, DATA LAST (framing 74, lot 1)
    assert re.findall(r'<button type="button" data-tab="(\w+)"', page) == ["Positions", "Orders", "History", "Data"]
    _confirmed(s)
    page = s.desk.asset_page("avax")
    orders = text(page.split('data-panel="Orders"')[1].split('data-panel="History"')[0])
    #: THE ORDER HISTORY (§0decies, M5): Time, Type, Entry, Stop, Target, Size, Status
    assert "Time Type Entry Stop Target Size Status" in orders and "Limit buy $10.200 $10.000 $12.000 250 AVAX" in orders and "On the book" not in orders
    assert '<button type="button" data-tab="Orders" class="on">Orders<span class="tc">1</span>' in page
    [entry] = [o for o in s.tn.book.resting.values() if not o["reduce_only"] and o.get("coin") == "AVAX"]
    s.tn.book.fill_part(entry["cloid"], D("125"), D("10.2"))
    for _ in range(2):
        s.tn.cycle()
    page = s.desk.asset_page("avax")
    orders = text(page.split('data-panel="Orders"')[1].split('data-panel="History"')[0])
    assert "Limit buy $10.200 $10.000 $12.000 250 AVAX 125 filled" in orders, orders
    assert '<button type="button" data-tab="Positions" class="on">' in page
    s.fill_at("10.2")
    page = s.desk.asset_page("avax")
    assert '<button type="button" data-tab="Positions" class="on">' in page
    assert text(page.split('data-panel="Positions"')[1].split('data-panel="Orders"')[0]).strip()


@pytest.mark.journey
def test_the_browser_rounds_a_share_as_the_server_does(browser):
    """CODEX ON 2e1727df: the browser read a spot share of −1.95 % as −1.9 % (Math.round), the server as −2.0 %
    (Decimal.quantize, half to even) — one share, two answers at the 2 % threshold. Both now round alike."""
    from decimal import Decimal
    import re
    #: the script's own functions, as served — q1 rounds by `qn`, half to even (Codex review of a2a2fef9)
    q1 = (re.search(r"function qn\(x,n\)\{.*?\}\n", ui.LIVE_JS).group(0)
          + re.search(r"function q1\(x\)\{.*?\}\n", ui.LIVE_JS).group(0))
    page = browser.new_page()
    xs = [-1.95, 1.95, -1.85, 1.85, 2.04, -0.05, 0.05, 1.96, -1.94, 0.25, -0.35]
    got = page.evaluate("([src, xs]) => { const q1 = new Function(src + 'return q1;')(); return xs.map(q1); }", [q1, xs])
    assert got == [float(Decimal(str(x)).quantize(Decimal("0.1"))) for x in xs]
    page.close()



@pytest.mark.journey
def test_the_browser_judges_the_spot_floor_on_the_volume_as_it_shows_it(tmp_path, sdk_types, browser):
    """Seventh review: the spot floor is judged on the volume as shown — $999,949 shows « $999.9K », under the floor;
    $999,950 shows « $1.0M », at it (never « $1000.0K »: the unit chosen after rounding) —, in the browser as on the
    server."""
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    got = p.evaluate("[oiSpot.money(999949), oiSpot.money(999950), oiSpot.money(2412345), oiSpot.msig(999950)]")
    assert got == [999900, 1000000, 2400000, "+$1.0M"]
    from openinterests.market import readings as rd
    assert got[0] < rd.spot_floor() <= got[1]
    srv.server.shutdown()
