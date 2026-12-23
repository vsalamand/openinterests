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
from openinterests.market import chart, chart_tools
from openinterests.app import ui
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
    assert page and '<div class="page wide tri">' in page and '<span class="tk">AVAX</span><span class="usd">-USD</span>' in page
    assert s.desk.asset_page("nothing") is None

def test_an_empty_preparation_says_dashes_and_approve_waits(tmp_path, sdk_types):
    s = scene(tmp_path)
    page = s.desk.asset_page("avax")
    panel = page.split('id="oiprep"')[1].split("</div></div></div></div>")[0]
    t = text(panel)
    #: a Market: no Entry line; the order network's price at once, the desk's own read (Vincent, 2026-11-15)
    #: THE LEVERAGE FIRST, THEN THE SIZE TYPED IN PLACE, STOP, TARGET (framing 88 §6), « LIQ. PRICE » LAST; NO RISK ROW
    #: THE GAUGE UNDER THE SIZE AND FUNDING ALWAYS THERE (framing 88, C17: the same lines in every state)
    #: THE KINDS « MARKET » AND « LIMIT » (framing 106, lot 6); THE FIGURES GROUP « N/A » UNTIL VALUED, MARGIN AND FEES
    assert ("Long Short Market Limit Testnet price $10.500 Leverage — Size AVAX USDC 0 % Stop Set › Target Set ›"
            in t)
    #: « At the stops after » never on the ticket (Vincent, 2026-12-08); one press, closed till set
    assert ("RR N/A Funding N/A Liq. price N/A Margin N/A Fees 0.045% / 0.015%" in t and "Risk" not in t
            and "At the stops after" not in t)
    #: « SET A SIZE » WHILE THERE IS NONE, WHATEVER THE ACCOUNT (framing 88, C17)
    assert 'class="go" disabled>Set a size</button>' in panel


def test_a_prepared_trade_shows_its_figures_and_approve_is_open(tmp_path, sdk_types):
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    page = s.desk.asset_page("avax")
    panel = text(page.split('id="oiprep"')[1].split("</div></div></div></div>")[0])
    assert '"limit" aria-pressed="true">Limit<' in page and "Price $10.200" in panel and "Confirm $10.000 Target" in panel
    assert "Target +$450.00 $12.000" in panel
    assert "Stop −$50.00" in panel and "Size 250 AVAX · $2,550" in panel and "Cancelled if" not in panel
    assert 'data-go="approve" disabled' not in page
    #: THE CHART DRAWS THE PRICES SET: the limit dashed, named « Limit »; the stop; the Target; their box; the ticket's
    #: Liq. price (framing 106, lot 6b)
    p = json.loads(re.search(r'oiTimeframes\(document.getElementById\("oichart"\),document.getElementById\("oitf"\),(\{.*?\})\);',
                             page).group(1))
    assert [(x["title"], x["price"]) for x in p["held"]] == [("Entry", 10.2), ("Stop", 10.0), ("Target", 12.0),
                                                              ("Liquidation", 9.6739)]
    assert p["entry"] == 10.2 and p["stop"] == 10.0 and p["target"] == 12.0

# -- in a real browser -----------------------------------------------------------------------------------------------

def _one_swap(text: str, was: str, now: str) -> str:
    """`was` replaced by `now`, found exactly once: a deadline written otherwise fails the test, never runs unscaled."""
    assert text.count(was) == 1, (was, text.count(was))
    return text.replace(was, now)


class Served:
    def __init__(self, s, tmp_path, assisted=None, drip: float = 0, seed_ms: "int | None" = None, review=None):
        """`drip`: seconds between an asset page's first bytes and the rest — a slow page's transfer. `seed_ms`: the
        life of a price the desk read (`ui.SEED_MS`, 30 s) shortened in the served page and its script — the same code,
        a test waiting seconds, not half a minute, for a deadline (`tests/test_price_now_and_live.py`). `review`: what
        answers the pre-order review (`/api/asset/review`, `(status, answer)` of its body); none, not found."""
        site = tmp_path / "site"
        site.mkdir()
        for k, v in ui.assets().items():
            if seed_ms is not None and k == ui.SCRIPT_FILE:
                v = _one_swap(v, f"SEED_MS={ui.SEED_MS},", f"SEED_MS={int(seed_ms)},")
            (site / k).write_text(v)
        (site / chart.LIBRARY_FILE).write_text(chart.library())
        (site / chart_tools.TOOLS_FILE).write_text(chart_tools.tools())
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
                if u.path == "/api/asset/levels":
                    return self._send(200, desk.asset_levels(dict(x.split("=") for x in u.query.split("&") if x).get("coin")))
                if u.path == "/api/asset/pane":
                    q = dict(x.split("=") for x in u.query.split("&") if x)
                    return self._send(200, desk.asset_pane(q.get("coin"), q.get("p")))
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
                if self.path == "/api/watchlist":                   # the star (framing 90, lot 2)
                    return self._send(*desk.set_watchlist(body))
                if self.path == "/api/asset/prepare":
                    return self._send(200, desk.prepare(body.get("coin"), body.get("changes")))
                if self.path == "/api/asset/leave":
                    return self._send(200, desk.leave(body.get("coin"), body.get("base")))
                if self.path == "/api/asset/review" and review is not None:
                    return self._send(*review(body))
                if self.path == "/api/asset/tool":                  # the Long / Short Position tool's size (lot 4)
                    return self._send(200, desk.tool_size(body.get("coin"), body))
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
    assert p.inner_text("#oiprep [data-rv]") == "−$50.00" and p.is_enabled('[data-go="place"]')
    #: A PRICE THAT IS NO NUMBER: the sheet says why, nothing written
    p.click('[data-menu="stop"]')
    p.fill(".pin", "ten")
    p.click(".pgo")
    p.wait_for_selector(".psay:not(:empty)")
    assert manual.draft(s.root, "AVAX")["stop"] == "10"
    srv.server.shutdown()


def _book(bids, asks):
    return json.dumps({"bids": [[str(p), str(q)] for p, q in bids], "asks": [[str(p), str(q)] for p, q in asks]})


H4 = 4 * 3_600_000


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
    #: ITS HEAD THE PAIR AND « LONG · LIMIT », ITS RISK A LOSS, ITS SIZE AND VALUE SET APART (framing 106, lot 6)
    assert panel.startswith("AVAX-USD Long · Limit Entry $10.200 Stop $10.000 Target $12.000 RR 9.0 "
                            "Risk −$50.00 Size 250 AVAX $2,550 Leverage 10× isolated "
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
    prices the gestures, each its P&L beside it —, RR, Size, Leverage (no Risk row, framing 88); Reduce and Close below.
    A stop chosen shows what follows in the block, marked, above « Move stop » and the way back; one press asks it
    (§0octies, C)."""
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    page = s.desk.asset_page("avax")
    panel = text(page.split('id="oiprep"')[1].split(">", 1)[1].split('<div class="dpos">')[0])
    #: NO MARK BESIDE A PRICE THAT HOLDS (Vincent, 2026-11-08: « je ne veux pas la petite checkbox »)
    #: ITS HEAD THE PAIR, THE SIDE AND THE LEVERAGE HELD (framing 106, lot 6)
    assert panel.startswith("AVAX-USD Long 10× isolated P&L") and "Entry $10.200 Stop −$50.00 $10.000 Target +$450.00 $12.000 RR 9.0 Size" in panel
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
    #: 18.0, the Stop's P&L beside it 250 × 0.1 = −$25.00 (no Risk row, framing 88)
    s.tn.cycle()
    s.tn.cycle()
    p.wait_for_selector(".oitoast", timeout=20000)
    assert text(p.inner_html(".oitoast")) == "Stop updated Stop $10.100", p.inner_html(".oitoast")
    p.wait_for_selector(".pm", state="detached")
    p.wait_for_function("() => /Stop −\\$25\\.00 \\$10\\.100/.test(document.getElementById('oiprep').innerText.replace(/\\s+/g, ' '))")
    block = text(p.inner_html("#oiprep"))
    assert "RR 18.0" in block and "Stop −$25.00 $10.100" in block and "Risk" not in block, block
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
    #: ITS HEAD (framing 106, lot 6): the pair, the title, the leverage held
    assert block.split(">", 1)[1].strip().startswith("AVAX-USD Long · partly filled 10× isolated P&L"), block
    #: 125 held at $10.200, stop $10.000: −$25.00 at the stop, beside it (no Risk row, framing 88); the rest, 125 at
    #: $10.200, $25.00 more if it fills
    assert "Stop −$25.00 $10.000" in block and "Size 125 of 250 AVAX $1,275" in block and "Risk $" not in block, block
    assert "Order 125 at $10.200 · +$25.00 risk" in block, block
    assert 'data-wz="cancel-rest"' in page
    assert '<button type="button" data-tab="Positions" class="on">' in page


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


def test_a_kept_file_without_volume_still_loads(tmp_path):
    import gzip
    path = chart._kept(tmp_path, "AVAX", "4h")
    path.parent.mkdir(parents=True)
    path.write_bytes(gzip.compress(json.dumps({"coin": "AVAX", "close_ms": 1, "candles": [[0, "1", "2", "0.5", "1.5"]]})
                                   .encode()))
    assert chart.load_candles(tmp_path, "AVAX") == [{"t": 0, "o": D(1), "h": D(2), "l": D("0.5"), "c": D("1.5")}]


def test_a_preparation_or_a_manual_trade_awaiting_confirm_is_never_tagged(tmp_path, sdk_types):
    """Vincent, 2026-11-03: « pourquoi c'est marqué Manual […] Je ne veux pas qu'on marque ce genre de choses qui ne
    servent à rien » — no « Manual » on Markets, prepared or approved (the asset page's list retired, framing 88)."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    assert s.desk.approve_asset("AVAX")["ok"]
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
    #: AND ITS FUNDING, NONE PAID, AS PORTFOLIO KEEPS IT (history report S4: the net after fees and funding)
    (folder / "portfolio").mkdir(exist_ok=True)
    (folder / "portfolio" / trades.FUNDING_FILE).write_text(json.dumps({"rows": [], "next_ms": at, "read_at_ms": at}))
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
    #: ITS P&L AT THE TARGET BEFORE ITS PRICE (framing 88, C17): 250 × (12 − 10.2)
    #: NO ORANGE WORD (framing 88, C18, Vincent 2026-12-08: « ces messages orange-là […] tu les enlèves »)
    assert "Target +$450.00 $12.000 RR" in t and "not resting" not in t, t
    st["held"]["block"]["stop_sizes"] = ["100"]
    assert "Stop −$50.00 $10.000 Target" in text(asset_page.panel(st)) and "✓" not in text(asset_page.panel(st))
    #: covered whole by two orders (the entry's attached stop beside the trader's own): nothing said — the field's
    #: value is what holds (Vincent, 2026-11-08: no orange message, no checkbox)
    st["held"]["block"]["stop_sizes"], st["held"]["block"]["attached_sizes"] = ["250"], ["100"]
    assert "Stop −$50.00 $10.000 Target +$450.00" in text(asset_page.panel(st)), text(asset_page.panel(st))
    st["held"]["block"]["stop_sizes"], st["held"]["block"]["attached_sizes"] = ["100"], []
    st["held"]["block"]["mark"] = "10.5"
    st["pending"] = {"kind": "reduce", "value": "0.5", "refused": None, "estimates": []}
    #: EVERY STOP FIGURE FROM THE ENTRY, NO « TO THE STOP » (framing 106, round 3): 250 × (10 − 10.2) = −$50.00 struck,
    #: 125 × (10 − 10.2) = −$25.00 after the reduce
    t = text(asset_page.panel(st))
    assert "Stop −$50.00 −$25.00 $10.000" in t and "To the stop" not in t, t


def test_the_loss_at_the_stop_is_its_plain_amount_whatever_covers_the_position(tmp_path, sdk_types):
    """Framing 88, C18 (Vincent, 2026-12-08: « ces messages orange-là à propos de mon stop […] tu les enlèves »),
    replacing the independent review of C2's « no stop resting » / « covers N of M »: the Stop's P&L its amount, size ×
    distance to the stop, whatever rests — no Risk row, no amber word; a price not read, the placeholder."""
    from openinterests.app import asset_page
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    st = s.desk.asset("AVAX")
    st["held"]["block"]["stop_sizes"] = []
    t = text(asset_page.panel(st))
    assert "To the stop" not in t and "Stop −$50.00 $10.000" in t and "resting" not in t and "Risk" not in t, t
    st["held"]["block"]["stop_sizes"] = ["100"]
    t = text(asset_page.panel(st))
    assert "To the stop" not in t and "Stop −$50.00 $10.000" in t and "covers" not in t, t
    st["held"]["block"]["stop_sizes"] = ["250"]
    st["held"]["block"]["mark"] = None
    panel = asset_page.panel(st)
    assert "no stop resting" not in text(panel) and "To the stop" not in panel


def test_no_dated_orange_alert_in_the_position_s_block(tmp_path, sdk_types, monkeypatch):
    """Framing 88, C18 (Vincent, 2026-12-08: « ces messages orange-là […] et tout ce genre de messages, tu les
    enlèves »), replacing the independent review of C2's dated alert: an anomaly held shows nowhere in the block."""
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
    assert 'class="cif anom"' not in page and "NOT placed again" not in page.split('id="oiprep"')[1].split("<script")[0]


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
        assert "Entry" not in t and "max $" not in t and "RR 3" in t and "Stop −$" in t and "≤" not in t and "≈" not in t, t
        assert "<span>RR</span>" in html and 'class="oii"' not in html     # no ⓘ in the ticket (framing 88, C17)
    s.desk.prepare("AVAX", {"kind": "limit", "direction": "long", "entry": "10.2", "stop": "10", "target": "12"})
    assert "Price $10.200" in text(asset_page.panel(s.desk.asset("AVAX")))


def test_the_position_and_orders_tabs_stay(tmp_path, sdk_types):
    """Vincent, 2026-11-05: « je n'ai jamais validé ou demandé d'enlever les onglets Position et Orders ». The tabs stay
    as validated at UX-M2 — Positions · Orders · History since framing 74 (lot 1), Market data first on a narrow screen
    since framing 88 (lot 2), a count beside a tab that holds something, the trade's
    tab open — beside the trade block."""
    s = scene(tmp_path)
    page = s.desk.asset_page("avax")
    #: POSITIONS FIRST (framing 74, lot 1); MARKET DATA'S TAB, SHOWN ON A NARROW SCREEN ONLY (framing 88, lot 2)
    assert re.findall(r'<button type="button" data-tab="([\w ]+)"', page) == ["Market data", "Positions", "Orders", "History"]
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


@pytest.mark.parametrize("entry,stop,target,want", [
    ("10.2", "10", "12", "9.0"), ("10.2", "10.4", "9.2", "5.0"),       # a long, a short
    ("10.2", "10.2", "12", "—"), ("10.2", "10.5", "12", "—"),          # a long's stop at its entry, then past it
    ("10.2", "9.9", "9.2", "—"), (None, "10", "12", "—")])             # a short's past it; nothing to measure from
def test_an_rr_only_while_the_entry_lies_between_the_stop_and_the_target(entry, stop, target, want):
    """A stop at or past the entry risks nothing any more: a ratio there read « RR 6.6 » on a locked gain (2026-12-22).
    One rule: the position's block, the proposed levels, the price window (its own test in a browser)."""
    from openinterests.app import asset_page
    from openinterests.ideas.strategies import entry_options
    assert asset_page._rr_text(entry, stop, target) == want
    levels = [None if x is None else D(x) for x in (entry, stop, target)]
    assert entry_options._rr(*levels) == (None if want == "—" else want)
