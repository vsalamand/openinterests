"""MARKETS M2 IN A REAL BROWSER (cadrage `openinterests-reviews/77-trade-like-a-machine/v2/build/M2/`, validated by Vincent
on 2026-12-01): the themes' tabs switch in place and are kept; what the script draws is what the server writes next; a
theme changed says « Edited » and « Reset view » gives it back; on a phone, the column chips — a tap shows a column, the
open one's ▾ opens « Edit this column »; the search passes over the floor, never a column's condition; an Outlook tile's
address opens its theme, its universe and its column; back from an asset, the rows and the scroll as they were; the list
never reorders under the finger; a market without a logo shows its initial."""
from __future__ import annotations

import json
import re
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest

from openinterests.app import columns, ui
from tests.ports import free_port
from tests.test_markets_columns_browser import ICON, SVG, _board, _settled, browser  # noqa: F401
from tests.test_markets_themes import BASES, CAP, FACTS, T, mk

pytestmark = pytest.mark.part_unwaited


class Scene:
    """Markets rendered from the setting kept in `root`, served with the desk's endpoints."""

    def __init__(self, tmp_path, *, cap=CAP, facts=FACTS, bases=BASES):
        from openinterests.app.web_decide import Desk
        self.root, self.site = tmp_path / "root", tmp_path / "site"
        self.root.mkdir()
        self.site.mkdir()
        self.cap, self.facts, self.bases = cap, facts, bases
        self.desk = Desk.__new__(Desk)
        self.desk.service = type("S", (), {"_momentum": self.root})()
        self.desk.clock = lambda: T / 1000
        self.render()

    def render(self) -> str:
        files = ui.pages([], capture=self.cap, now_ms=T, held={}, bases=self.bases, config=columns.load(self.root),
                         extra=self.facts)
        for k, v in files.items():
            (self.site / k).parent.mkdir(parents=True, exist_ok=True)
            (self.site / k).write_text(v)
        return files["markets/index.html"]

    def serve(self):
        scene = self

        class H(SimpleHTTPRequestHandler):
            def __init__(self, *a, **k):
                super().__init__(*a, directory=str(scene.site), **k)

            def log_message(self, *a):
                return

            def do_GET(self):
                if self.path.startswith("/api/markets/columns"):
                    data = json.dumps({"ok": True, **columns.load(scene.root)}).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    return self.wfile.write(data)
                return super().do_GET()

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                code, out = (scene.desk.set_scope(body) if self.path.endswith("/api/markets/scope")
                             else scene.desk.set_columns(body))
                data = json.dumps(out).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        port = free_port()
        self.server = ThreadingHTTPServer(("127.0.0.1", port), H)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{port}/markets/"


def _open(browser, url, width=1280, icons=True):
    p = browser.new_page(viewport={"width": width, "height": 900 if width >= 900 else 844})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    if icons:
        p.route(ICON, lambda r: r.fulfill(status=200, content_type="image/svg+xml", body=SVG))
    p.goto(url)
    return p


def _until(cond, seconds=5):
    end = time.time() + seconds
    while not cond():
        assert time.time() < end, "never true"
        time.sleep(0.05)


def _same_as_the_server(p, scene):
    _settled(p)
    drawn = _board(p)
    server = re.search(r'<div class="board">(.*?)</div><script id="oidata"', scene.render(), re.S).group(1)
    q = p.context.browser.new_page()
    q.route(re.compile(r".*"), lambda r: r.abort())
    q.route(ICON, lambda r: r.fulfill(status=200, content_type="image/svg+xml", body=SVG))
    q.set_content(f'<div class="board">{server}</div>')
    got = _board(q)
    q.close()
    #: THE PHONE'S COLUMN (`ph`) IS THE DEVICE'S CHOICE, the server's its landing: compared apart
    strip = lambda x: x.replace('class="rd ph"', 'class="rd"')                 # noqa: E731
    assert strip(drawn) == strip(got)


def test_each_theme_is_a_tab_drawn_as_the_server_writes_it_and_kept(tmp_path, browser):
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve())
    assert p.locator("#oithemes [data-view]").all_inner_texts() == ["Overview", "Trend", "Positioning", "Flows"]
    _same_as_the_server(p, scene)
    for v in ("trend", "positioning", "flows", "overview"):
        p.click(f'#oithemes [data-view="{v}"]')
        p.wait_for_selector(f'#oithemes .on[data-view="{v}"]')
        _until(lambda: columns.load(scene.root)["view"] == v)
        _same_as_the_server(p, scene)
    #: TREND HAS NO TIMEFRAME CHIP; FLOWS SAYS ITS COVERAGE
    p.click('#oithemes [data-view="trend"]')
    assert p.locator('#oifilters .gfd [data-g="tf"]').count() == 0
    p.click('#oithemes [data-view="flows"]')
    assert p.inner_text(".fcov").startswith("Spot 3 of 5 read")
    assert p.locator('#oifilters .gfd [data-g="tf"]').count() == 1


def test_a_theme_changed_says_edited_and_reset_view_gives_it_back(tmp_path, browser):
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve())
    p.click('#oithemes [data-view="trend"]')
    p.click('[data-col="0"] [data-act="order"]')
    p.wait_for_selector("#oithemes .tc:text('Edited')")
    _settled(p)
    assert columns.load(scene.root)["custom"]["trend"]["columns"][0]["order"] == "lowest"
    _same_as_the_server(p, scene)
    #: ITS LINE IS ITS RULE NOW, NO LONGER THE PRODUCT'S CAPTION
    assert p.inner_text('[data-col="0"] .cdsc') != "ADX 14 · strongest first"
    p.click("#oithemes [data-reset]")
    p.wait_for_selector("#oithemes .tc", state="detached")
    _settled(p)
    assert columns.load(scene.root)["custom"] == {}
    assert p.inner_text('[data-col="0"] .cdsc') == "ADX 14 · strongest first"
    _same_as_the_server(p, scene)


def test_the_phone_selects_a_column_by_its_chip_and_its_open_one_edits_it(tmp_path, browser):
    scene = Scene(tmp_path)
    url = scene.serve()
    p = _open(browser, url, width=390)
    p.click('#oithemes [data-view="trend"]')
    assert [x.replace("\n", " ") for x in p.locator("#oichips button").all_inner_texts()] == [
        "Uptrend · 1D 1", "Downtrend · 1D 2", "Overbought · 4H 1", "Oversold · 4H 1"]
    #: THE FULLEST OPENS, NO CHOICE MADE
    assert p.get_attribute(".rd.ph", "data-col") == "1" and p.get_attribute("#oichips .on", "data-ct") == "1"
    p.click('#oichips [data-ct="3"]')
    assert p.get_attribute(".rd.ph", "data-col") == "3" and p.is_visible('.rd.ph [data-coin="SOL"]')
    #: THE OPEN CHIP'S ▾: « Edit this column », the column's editor, as a sheet
    p.click('#oichips [data-ct="3"]')
    p.wait_for_selector(".cpop.sheet .pmenu")
    #: ONE SEARCH ON A PHONE: the top bar's
    assert not p.is_visible("#oiq")
    #: THE CHOICE KEPT ON THE DEVICE, PER THEME
    p.keyboard.press("Escape")
    _until(lambda: columns.load(scene.root)["view"] == "trend")
    scene.render()
    p.goto(url)
    p.wait_for_selector('#oithemes .on[data-view="trend"]')
    assert p.get_attribute(".rd.ph", "data-col") == "3"


def test_the_search_passes_over_the_floor_never_a_columns_condition(tmp_path, browser):
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve())
    #: TINY, UNDER THE FLOOR, NAMED: in Gainers (+40 %), never under Losers
    p.fill("#oiq", "tiny")
    p.wait_for_selector('[data-col="0"] [data-coin="TINY"]')
    assert p.locator('[data-col="1"] [data-coin]').count() == 0
    #: BTC AT +2 % IS NO LOSER
    p.fill("#oiq", "btc")
    p.wait_for_selector('[data-col="0"] [data-coin="BTC"]')
    assert p.locator('[data-col="1"] [data-coin="BTC"]').count() == 0


def test_an_outlook_tile_opens_its_theme_its_universe_and_its_column(tmp_path, browser):
    scene = Scene(tmp_path)
    url = scene.serve()
    p = _open(browser, url + "?theme=trend&type=Stocks&col=1", width=390)
    p.wait_for_selector('#oithemes .on[data-view="trend"]')
    _settled(p)
    #: THE UNIVERSE FOR THE VISIT, NEVER SAVED (product review of 417617ff)
    assert p.evaluate("oiColumns.config().scope.types") == ["Stocks"] and columns.load(scene.root)["scope"]["types"] == []
    assert columns.load(scene.root)["view"] == "overview"
    assert p.evaluate("localStorage.getItem('oiTab.trend')") is None
    assert p.get_attribute(".rd.ph", "data-col") == "1"
    assert [x for x in p.locator(".rd.ph [data-coin]").evaluate_all("rs=>rs.map(r=>r.dataset.coin)")] == ["xyz:NVDA"]
    #: THE ADDRESS CLEANED: a reload opens as kept
    assert p.evaluate("location.search") == ""
    #: THE UNIVERSE SAID ON THE PHONE TOO
    assert "Stocks" in p.inner_text("#oifilters .gfm")


def test_the_outlook_s_own_address_names_its_column_and_its_class_with_its_indices(tmp_path, browser):
    """The Home's Outlook (`home_page.markets_href`): a column by its name (« downtrend », « most-traded »), a class by
    its types, Stocks with the indices its word counts (`interpretation.CLASS_OF`)."""
    from openinterests.app import home_page
    scene = Scene(tmp_path)
    url = scene.serve()
    href = home_page.markets_href("Downtrend", "Stocks")
    p = _open(browser, url + href.split("/markets/", 1)[1], width=390)
    p.wait_for_selector('#oithemes .on[data-view="trend"]')
    assert p.get_attribute(".rd.ph", "data-col") == "1"
    assert p.evaluate("oiColumns.config().scope.types") == ["Stocks", "Indices"]
    q = _open(browser, url + home_page.markets_href("Broad weakness").split("/markets/", 1)[1], width=390)
    q.wait_for_selector('#oithemes .on[data-view="overview"]')
    assert q.get_attribute(".rd.ph", "data-col") == "2" and q.evaluate("oiColumns.config().scope.types") == []


def _many(n=80):
    """`n` liquid gainers: more rows than a column's first fifty."""
    cap = dict(CAP, ctx=dict(CAP["ctx"], **{f"C{i:02d}": ["1000000", "10", "10", "0.00001", "50000000"] for i in range(n)}))
    facts = dict(FACTS, markets=dict(FACTS["markets"], **{f"C{i:02d}": mk(1 + i / 10) for i in range(n)}))
    return cap, facts


def test_back_from_an_asset_the_rows_and_the_scroll_are_kept(tmp_path, browser):
    cap, facts = _many()
    scene = Scene(tmp_path, cap=cap, facts=facts)
    p = _open(browser, scene.serve(), width=390)
    p.click('#oichips [data-ct="0"]')
    #: THE NEXT FIFTY LOADED AT THE LIST'S END, THEN THE PLACE
    p.evaluate("window.scrollTo(0,document.body.scrollHeight)")
    p.wait_for_function("document.querySelectorAll('.rd.ph [data-coin]').length>50")
    p.evaluate("window.scrollTo(0,3600)")
    p.wait_for_timeout(400)
    y = p.evaluate("window.scrollY")
    assert y > 3000
    p.reload()
    p.wait_for_function("document.querySelectorAll('.rd.ph [data-coin]').length>50")
    _until(lambda: abs(p.evaluate("window.scrollY") - y) < 4)
    assert p.get_attribute(".rd.ph", "data-col") == "0"
    #: THE COLUMN'S LINE STAYS ON TOP AND NAMES IT
    assert p.is_visible(".rd.ph .chd.stuck .mct") and p.inner_text(".rd.ph .chd .mct") == "Gainers"


def test_the_list_never_reorders_under_the_finger(tmp_path, browser):
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve())
    before = p.locator('[data-col="2"] [data-coin]').evaluate_all("rs=>rs.map(r=>r.dataset.coin)")
    assert before == ["BTC", "ETH", "xyz:NVDA", "SOL", "AERO"]
    #: THE NEXT MINUTE: AERO's volume the biggest
    cap = dict(CAP, ctx=dict(CAP["ctx"], AERO=["40000000", "0.55", "0.55", "0.00001", "9000000000"]))
    files = ui.pages([], capture=cap, now_ms=T, held={}, bases=BASES, config=columns.load(scene.root), extra=FACTS)
    nd = json.loads(re.search(r'<script id="oidata" type="application/json">(.*?)</script>', files["markets/index.html"],
                              re.S).group(1).replace("<\\/", "</"))
    p.hover('[data-col="2"] [data-coin="ETH"]')
    p.evaluate("d=>oiColumns.refresh(d)", nd)
    held = p.locator('[data-col="2"] [data-coin]').evaluate_all("rs=>rs.map(r=>r.dataset.coin)")
    assert held == before and "$9.0B" in p.inner_text('[data-col="2"] [data-coin="AERO"]')
    #: THE POINTER GONE, THE NEW ORDER AT THE FIRST CALM INSTANT
    p.mouse.move(5, 5)
    p.wait_for_function("document.querySelector('[data-col=\"2\"] [data-coin]').dataset.coin==='AERO'", timeout=6000)


def test_a_market_without_a_logo_shows_its_initial(tmp_path, browser):
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve(), icons=False)
    p.wait_for_selector('[data-col="2"] [data-coin="BTC"] .logo.lt')
    assert p.inner_text('[data-col="2"] [data-coin="BTC"] .logo.lt') == "B"
    #: A DEX'S MARKET, EVERY NAME REFUSED: its ticker's initial
    p.wait_for_selector('[data-col="2"] [data-coin="xyz:NVDA"] .logo.lt')
    assert p.inner_text('[data-col="2"] [data-coin="xyz:NVDA"] .logo.lt') == "N"


def test_the_editor_shows_a_trend_column_s_condition_and_keeps_or_removes_it(tmp_path, browser):
    """M2 (« il ne sait pas encore les représenter toutes […] La réalisation l'apprend à l'éditeur »): Uptrend · 1D's
    trend is a row of « Combined with », « Trend · 1D », kept on a save, changed or removed there."""
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve())
    p.click('#oithemes [data-view="trend"]')
    p.click('[data-col="0"] [data-act="menu"]')
    assert p.locator(".cpop .cond .ctr").count() == 1 and p.input_value(".cpop .cond .ctr") == "up"
    #: THE ORDER CHANGED, SAVED: its trend kept
    p.select_option(".cpop .cond .ctr", "down")
    p.click(".cpop .pgo")
    _settled(p)
    kept = columns.load(scene.root)["custom"]["trend"]["columns"][0]
    assert kept["trend"] == "down" and kept["metric"] == "adx"
    #: ITS LINE SAYS IT, the product's caption no longer
    assert p.inner_text('[data-col="0"] .cdsc') == "Downtrend 1D"
    _same_as_the_server(p, scene)
    #: REMOVED BY ITS ×
    p.click('[data-col="0"] [data-act="menu"]')
    p.locator(".cpop .cond:has(.ctr) .cx").click()
    p.click(".cpop .pgo")
    _settled(p)
    assert "trend" not in columns.load(scene.root)["custom"]["trend"]["columns"][0]


def test_late_data_is_said_in_the_time_s_line_and_no_column_counts_zero(tmp_path, browser):
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve(), width=390)
    p.evaluate("()=>{const o=Date.now;Date.now=()=>o()+3600e3*24*400;document.dispatchEvent(new Event('visibilitychange'))}")
    p.wait_for_function("document.querySelector('.rhead .cap').textContent.endsWith('Data delayed')")
    assert p.locator(".rfoot span").count() == 0 and p.is_hidden("#oiempty")
    assert [b for b in p.locator("#oichips b").all_inner_texts()] == ["", "", "", ""]


# -- the reviews of 417617ff (code and product, 2026-12-01) ----------------------------------------------------------

def test_an_outlook_tile_s_universe_is_for_the_visit_never_kept(tmp_path, browser):
    """Product review, IMPORTANT 1: the tile's universe applies to this visit — kept through the minute's refresh,
    never saved; a visitor is never asked to connect for it."""
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve() + "?theme=trend&type=Stocks&col=1", width=390)
    p.wait_for_selector('#oithemes .on[data-view="trend"]')
    _settled(p)
    assert p.evaluate("oiColumns.config().scope.types") == ["Stocks"]
    assert columns.load(scene.root)["scope"]["types"] == [] and p.locator(".cpop").count() == 0
    nd = json.loads(re.search(r'<script id="oidata" type="application/json">(.*?)</script>', scene.render(),
                              re.S).group(1).replace("<\\/", "</"))
    p.evaluate("d=>oiColumns.refresh(d)", nd)
    assert p.evaluate("oiColumns.config().scope.types") == ["Stocks"]


def test_back_on_a_theme_the_server_does_not_keep_the_theme_and_scroll_are_the_session_s(tmp_path, browser):
    """Product review, IMPORTANT 2; code review, finding 1: a visitor's theme is not kept on the server — the session
    keeps it, its column and its scroll; the page opens on it at the place left."""
    cap, facts = _many()
    scene = Scene(tmp_path, cap=cap, facts=facts)
    url = scene.serve()
    p = _open(browser, url, width=390)
    p.click('#oithemes [data-view="positioning"]')
    p.click('#oithemes [data-view="overview"]')
    p.click('#oichips [data-ct="0"]')
    p.evaluate("window.scrollTo(0,1800)")
    p.wait_for_timeout(400)
    y = p.evaluate("window.scrollY")
    #: THE SERVER KEEPS ANOTHER THEME (a visitor's: none kept): the page written on it
    columns.save_view(scene.root, "flows")
    scene.render()
    p.goto(url)
    p.wait_for_selector('#oithemes .on[data-view="overview"]')
    _until(lambda: abs(p.evaluate("window.scrollY") - y) < 4)


def test_a_click_on_the_list_never_lets_it_reorder_under_the_pointer(tmp_path, browser):
    """Code review, finding 2b: after a click on the list, the pointer still on it, the minute keeps the order."""
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve())
    p.click('[data-col="2"] [data-act="filter"]')
    p.keyboard.press("Escape")
    p.click('[data-col="2"] .cdsc')
    cap = dict(CAP, ctx=dict(CAP["ctx"], AERO=["40000000", "0.55", "0.55", "0.00001", "9000000000"]))
    files = ui.pages([], capture=cap, now_ms=T, held={}, bases=BASES, config=columns.load(scene.root), extra=FACTS)
    nd = json.loads(re.search(r'<script id="oidata" type="application/json">(.*?)</script>', files["markets/index.html"],
                              re.S).group(1).replace("<\\/", "</"))
    p.evaluate("d=>oiColumns.refresh(d)", nd)
    assert p.locator('[data-col="2"] [data-coin]').evaluate_all("rs=>rs.map(r=>r.dataset.coin)")[0] == "BTC"


def test_the_next_rows_loaded_while_the_order_is_held_keep_it(tmp_path, browser):
    """Code review, finding 2a: the next fifty, loaded as the finger scrolls, never reorder the rows above them."""
    cap, facts = _many()
    scene = Scene(tmp_path, cap=cap, facts=facts)
    p = _open(browser, scene.serve(), width=390)
    p.click('#oichips [data-ct="0"]')
    before = p.locator(".rd.ph [data-coin]").evaluate_all("rs=>rs.map(r=>r.dataset.coin)")
    #: THE NEXT MINUTE: C00 the biggest gainer
    moved = dict(facts, markets=dict(facts["markets"], C00=mk(99)))
    files = ui.pages([], capture=cap, now_ms=T, held={}, bases=BASES, config=columns.load(scene.root), extra=moved)
    nd = json.loads(re.search(r'<script id="oidata" type="application/json">(.*?)</script>', files["markets/index.html"],
                              re.S).group(1).replace("<\\/", "</"))
    p.evaluate("window.scrollTo(0,400)")
    p.evaluate("d=>oiColumns.refresh(d)", nd)
    p.evaluate("window.scrollTo(0,document.body.scrollHeight)")
    p.wait_for_function("document.querySelectorAll('.rd.ph [data-coin]').length>50")
    after = p.locator(".rd.ph [data-coin]").evaluate_all("rs=>rs.map(r=>r.dataset.coin)")
    assert after[:50] == before[:50]


def test_back_from_an_asset_opened_from_a_tile_the_universe_is_still_the_tile_s(tmp_path, browser):
    """Product review of dd902b39: from a tile, a market opened, then back — the tile's universe for the visit kept with
    the theme and the place, never the bar kept on the server."""
    scene = Scene(tmp_path)
    url = scene.serve()
    p = _open(browser, url + "?theme=trend&type=Stocks&col=1", width=390)
    p.wait_for_selector('#oithemes .on[data-view="trend"]')
    p.evaluate("window.dispatchEvent(new Event('pagehide'))")
    p.goto(url)
    p.wait_for_selector('#oithemes .on[data-view="trend"]')
    assert p.evaluate("oiColumns.config().scope.types") == ["Stocks"]
    assert columns.load(scene.root)["scope"]["types"] == []
