"""AN ASSET'S PRICE AT ONCE, THEN LIVE (Vincent, 2026-11-15: « GO pour le prix immédiat et vivant, le préchargement
borné et la priorité basse du rendu […] Le prix initial doit être récent, horodaté, issu du bon réseau et conserver sa
définition actuelle. Aucun repli silencieux vers Mainnet. »):
- the page carries the order network's price the desk has just read for it — its mid, `allMids`' definition, the one
  the stream then shows —, dated by its read, never older than one cycle of the display (15 s, Vincent, 2026-11-21); no
  such read, the skeleton as before, never Mainnet's price in its place;
- the stream confirms it (`activeAssetCtx`, `allMids`, the same mid); a price never confirmed is withdrawn (« — »)
  `ui.SEED_MS` after its read — two cycles;
the asset's own ticks, the row read ahead and the render's priority: `test_price_live_ticks.py`."""
from __future__ import annotations

import re
from decimal import Decimal as D

import pytest

from tests.test_asset_page import Served, browser, scene  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam
from openinterests.app.ui import SEED_MS as W

#: THE PRICE'S LIFE, SHORTENED FOR THE TESTS THAT WAIT IN REAL TIME (a slow page's transfer, the page's own timings: no
#: fake clock): `Served(seed_ms=…)` writes it in the page and its script in place of `ui.SEED_MS`, the same code; every
#: bound below is measured against it — 8 s, never half a minute of waiting per test
SHORT = 8_000

def _kst(page: str) -> str:
    return page.split('<div class="kst">')[1].split("</div>")[0]


def test_the_header_carries_the_testnet_mid_the_desk_just_read_dated(tmp_path, sdk_types):
    s = scene(tmp_path)
    s.tn.book.mid_px["AVAX"] = D("10.47")                       # its mid, not its mark (10.5): `allMids`' definition
    head = _kst(s.desk.asset_page("avax"))
    assert "<em>Testnet mark</em>" in head and "oi-sk" not in head
    assert re.search(rf'<span data-px data-seed data-at="{s.now_ms()}">\$10\.470</span>', head), head


def test_no_testnet_mid_the_skeleton_never_mainnet_s_price(tmp_path, sdk_types):
    s = scene(tmp_path)
    s.tn.book.mid_px["AVAX"] = None                             # an empty book: no mid
    head = _kst(s.desk.asset_page("avax"))
    assert 'oi-sk" aria-busy="true" data-px' in head and "$10.500" not in head      # 10.5: the capture's, Mainnet's


def test_a_read_older_than_one_cycle_of_the_display_is_never_served():
    from openinterests.execution.l4 import service
    assert service.TESTNET_FRESH_MS == service.DISPLAY_EVERY_MS == 15_000


def test_the_desk_serves_only_a_fresh_read_from_its_cache_never_a_new_one(tmp_path, sdk_types):
    s = scene(tmp_path)
    svc = s.tn.sc.service
    assert svc.display_mids() is None                           # nothing read yet: none, and no read made for it
    s.desk.asset_page("avax")
    reads = len(s.tn.book.calls) if hasattr(s.tn.book, "calls") else None
    mids, at = svc.display_mids()
    assert mids["AVAX"] == "10.5" and at == s.now_ms()
    s.tn.sc.t += 15                                             # one cycle on: still served
    assert svc.display_mids() is not None
    s.tn.sc.t += 1                                              # past it: too old for the page
    assert svc.display_mids() is None
    assert reads is None or len(s.tn.book.calls) == reads


def test_the_ticket_s_testnet_price_too_at_the_page_and_drawn_again_in_place(tmp_path, sdk_types):
    s = scene(tmp_path)
    s.tn.book.mid_px["AVAX"] = D("10.47")
    page = s.desk.asset_page("avax")
    row = page.split("<span>Testnet price</span>")[1][:200]
    assert re.search(r'<span data-px data-seed data-at="\d+">\$10\.470</span>', row), row
    panel = s.desk.asset_view("AVAX")["panel"]
    assert re.search(r'Testnet price</span>.{0,40}<span data-px data-seed data-at="\d+">\$10\.470</span>', panel), panel


def test_the_page_seeds_its_network_s_mids_for_its_other_rows(tmp_path, sdk_types):
    s = scene(tmp_path)
    page = s.desk.asset_page("avax")
    seed = re.search(r"window\.oiNow=(\{.*?\});", page)
    assert seed, "no seed"
    import json
    got = json.loads(seed.group(1))
    assert got["net"] == "test" and got["at"] == s.now_ms() and got["now"] == s.now_ms() and got["mids"]["AVAX"] == "10.5"


def test_the_price_reads_as_the_stream_writes_it():
    from openinterests.app import ui
    #: `ui.price_text`, the stream's `money` (LIVE_JS): five significant figures, six decimals at most
    for x, said in (("62994.5", "$62,995"), ("10.47", "$10.470"), ("0.058587", "$0.058587"), ("1.2345678", "$1.2346")):
        assert ui.price_text(D(x)) == said, x


FAKE_WS = """
window.__ws = [];
window.WebSocket = function (url) { var me = this; this.url = url; this.sent = []; __ws.push(this);
  setTimeout(function () { me.onopen && me.onopen(); }, 0); };
WebSocket.prototype.send = function (x) { this.sent.push(JSON.parse(x)); };
WebSocket.prototype.close = function () {};
window.__push = function (net, msg) { __ws.forEach(function (w) {
  if (w.url.indexOf(net === "test" ? "testnet" : "api.hyperliquid.xyz") >= 0 && w.onmessage) w.onmessage({data: JSON.stringify(msg)}); }); };
"""
HEADER = "document.querySelector('.kst [data-px]')"


def _open(browser, srv, s, width=1280):
    p = browser.new_page(viewport={"width": width, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.add_init_script(FAKE_WS)
    p.clock.install(time=s.now_ms() / 1000)                     # the browser's clock, the desk's
    p.goto(srv.url())
    return p


@pytest.mark.render
@pytest.mark.journey
def test_the_price_is_there_at_once_then_follows_the_asset_s_own_ticks(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    s.tn.book.mid_px["AVAX"] = D("10.47")
    srv = Served(s, tmp_path)
    try:
        p = _open(browser, srv, s)
        assert p.evaluate(f"{HEADER}.textContent") == "$10.470"
        assert p.evaluate(f"{HEADER}.hasAttribute('data-seed')")
        #: ITS OWN CONTEXT, on its own network, beside allMids
        p.wait_for_function("__ws.some(function (w) { return /testnet/.test(w.url) && w.sent.length >= 2; })")
        subs = p.evaluate("__ws.filter(function (w) { return /testnet/.test(w.url); })[0].sent.map(function (x) { return x.subscription; })")
        assert {"type": "activeAssetCtx", "coin": "AVAX"} in subs and {"type": "allMids"} in subs
        p.evaluate("window.__mid = []; document.addEventListener('oi-mid', function (e) { __mid.push(e.detail); })")
        p.evaluate("__push('test', {channel: 'activeAssetCtx', data: {coin: 'AVAX', ctx: {midPx: '10.61', markPx: '10.6'}}})")
        assert p.evaluate(f"{HEADER}.textContent") == "$10.610"
        assert not p.evaluate(f"{HEADER}.hasAttribute('data-seed')")
        #: an allMids snapshot right after never takes a fresher tick back
        p.evaluate("__push('test', {channel: 'allMids', data: {mids: {AVAX: '10.40'}}})")
        assert p.evaluate(f"{HEADER}.textContent") == "$10.610"
        #: the page's price event carries it, the chart's last candle follows it there (`chart.py`, « oi-mid »)
        assert {"net": "test", "mids": {"AVAX": "10.61"}} in p.evaluate("__mid")
        p.close()
    finally:
        srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_a_price_the_stream_never_confirmed_is_withdrawn_at_its_deadline_after_its_read(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    s.tn.book.mid_px["AVAX"] = D("10.47")
    srv = Served(s, tmp_path)
    try:
        p = _open(browser, srv, s)
        assert p.evaluate(f"{HEADER}.textContent") == "$10.470"
        p.clock.fast_forward(W - 2_000)
        assert p.evaluate(f"{HEADER}.textContent") == "$10.470"        # 2 s before its deadline: still recent
        p.clock.fast_forward(3_000)
        assert p.evaluate(f"{HEADER}.textContent") == "—"          # 1 s past it, never confirmed: withdrawn
        #: the ticket's, the same price, the same fate
        assert p.evaluate("[].map.call(document.querySelectorAll('#oiprep [data-px]'), function (e) { return e.textContent; })") == ["—"]
        p.close()
    finally:
        srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_a_slow_page_never_lengthens_its_price_s_life(tmp_path, sdk_types, browser):
    """The desk's time is the page's first byte, not the script's run: a page arriving over seconds starts its price's
    life at its first byte."""
    life = 12_000                                               # the page's transfer (≈ 5 s) and 3 s to spare within it
    s = scene(tmp_path)
    s.tn.book.mid_px["AVAX"] = D("10.47")
    srv = Served(s, tmp_path, seed_ms=life)
    try:
        p = browser.new_page(viewport={"width": 1280, "height": 900})
        p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
        p.add_init_script(FAKE_WS)
        cdp = p.context.new_cdp_session(p)
        cdp.send("Network.enable")
        cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 0, "downloadThroughput": 150_000,
                                                       "uploadThroughput": -1})
        p.goto(srv.url(), wait_until="domcontentloaded")          # the real clock: the page's own timings
        took = p.evaluate("(function () { var n = performance.getEntriesByType('navigation')[0]; return performance.now() - n.responseStart; })()")
        assert 4000 < took < life - 3_000, took                     # seconds between the first byte and the script
        assert p.evaluate(f"{HEADER}.textContent") == "$10.470"
        p.wait_for_timeout(max(0, life - 3_000 - took))           # 3 s before its deadline: still recent
        assert p.evaluate(f"{HEADER}.textContent") == "$10.470"
        p.wait_for_timeout(4_500)                                   # 1.5 s past it, never confirmed: withdrawn
        assert p.evaluate(f"{HEADER}.textContent") == "\u2014"
        p.close()
    finally:
        srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_a_page_whose_script_runs_past_its_price_s_deadline_never_paints_it(tmp_path, sdk_types, browser):
    """Codex's adversarial review of 2fbbbf11: a script running past the price's deadline after the page's first byte painted the
    price already expired. Expired, it is never painted: « — »."""
    s = scene(tmp_path)
    s.tn.book.mid_px["AVAX"] = D("10.47")
    srv = Served(s, tmp_path, drip=SHORT // 1000 + 1, seed_ms=SHORT)   # the rest of the page past its deadline
    try:
        p = browser.new_page(viewport={"width": 1280, "height": 900})
        p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
        p.add_init_script(FAKE_WS)
        p.goto(srv.url(), wait_until="domcontentloaded", timeout=60_000)
        took = p.evaluate("(function () { var n = performance.getEntriesByType('navigation')[0]; return performance.now() - n.responseStart; })()")
        assert took > SHORT + 500, took
        assert p.evaluate(f"{HEADER}.textContent") == "\u2014"
        assert p.evaluate("[].map.call(document.querySelectorAll('#oiprep [data-px]'), function (e) { return e.textContent; })") == ["\u2014"]
        p.close()
    finally:
        srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_the_desk_s_time_is_taken_as_the_page_leaves_it_never_before_its_work(tmp_path, sdk_types, browser):
    """Codex's adversarial review of 8f47c491: the desk's « now » was taken before the page's work — seconds of it made
    the browser's clock run behind, a price living past its deadline. It is taken as the page leaves the desk."""
    import time as _time
    s = scene(tmp_path)
    s.tn.book.mid_px["AVAX"] = D("10.47")
    kept = s.desk._left_table

    def slow(root, now_ms, **k):
        _time.sleep(4)
        s.tn.sc.t += 4                                              # four seconds of the page's work, after its read
        return kept(root, now_ms, **k)
    s.desk._left_table = slow
    srv = Served(s, tmp_path, seed_ms=SHORT)
    try:
        p = browser.new_page(viewport={"width": 1280, "height": 900})
        p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
        p.add_init_script(FAKE_WS)
        p.goto(srv.url(), wait_until="domcontentloaded")
        assert p.evaluate(f"{HEADER}.textContent") == "$10.470"
        took = p.evaluate("(function () { var n = performance.getEntriesByType('navigation')[0]; return performance.now() - n.responseStart; })()")
        p.wait_for_timeout(max(0, SHORT - 2_500 - took))          # 1.5 s past its deadline, 4 s of work before the byte
        assert p.evaluate(f"{HEADER}.textContent") == "\u2014"
        p.close()
    finally:
        srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_a_served_price_is_withdrawn_at_its_deadline_even_without_the_page_s_script(tmp_path, sdk_types, browser):
    """Codex's adversarial review of 9a3fcfd1: the withdrawal lived in `oi.js`, loaded last — late or failed, the price
    stayed. The page itself withdraws it at its deadline."""
    s = scene(tmp_path)
    s.tn.book.mid_px["AVAX"] = D("10.47")
    srv = Served(s, tmp_path, seed_ms=SHORT)
    try:
        p = browser.new_page(viewport={"width": 1280, "height": 900})
        p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
        p.route(re.compile(r".*/oi\.js$"), lambda r: r.abort())                 # the page's script never comes
        p.goto(srv.url(), wait_until="domcontentloaded")
        assert p.evaluate(f"{HEADER}.textContent") == "$10.470"
        p.wait_for_timeout(SHORT + 800)
        assert p.evaluate(f"{HEADER}.textContent") == "—"
        p.close()
    finally:
        srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_without_the_page_s_script_a_slow_page_s_price_is_withdrawn_at_its_deadline_after_its_read(tmp_path, sdk_types, browser):
    """Codex's adversarial review of 4294b4a6: the page's own withdrawal timed itself from its script's run — a page
    arriving 8 s late kept its price 23 s; prices parsed after it were never seen. Timed from the first byte, kept."""
    s = scene(tmp_path)
    s.tn.book.mid_px["AVAX"] = D("10.47")
    srv = Served(s, tmp_path, drip=4, seed_ms=SHORT)              # the page half its price's life late
    try:
        p = browser.new_page(viewport={"width": 1280, "height": 900})
        p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
        p.route(re.compile(r".*/oi\.js$"), lambda r: r.abort())
        p.goto(srv.url(), wait_until="domcontentloaded", timeout=60_000)
        took = p.evaluate("(function () { var n = performance.getEntriesByType('navigation')[0]; return performance.now() - n.responseStart; })()")
        assert 3_500 < took < SHORT - 1_500, took
        assert p.evaluate(f"{HEADER}.textContent") == "$10.470"
        p.wait_for_timeout(max(0, SHORT + 1_200 - took))
        assert p.evaluate(f"{HEADER}.textContent") == "—"
        p.close()
    finally:
        srv.server.shutdown()


def test_on_testnet_the_page_always_carries_the_desk_s_time_its_mids_or_none(tmp_path, sdk_types):
    """Codex's adversarial review of 5da09c8d: no mid read at the opening, the page carried no desk's time — a price a
    redraw brought later was judged on the browser's own clock, a minute off kept it 75 s. The time is always there."""
    import json
    s = scene(tmp_path)
    s.tn.sc.service._testnet_seen.clear()
    s.desk.service.display_mids = lambda dex=None: None                    # no read young enough
    page = s.desk.asset_page("avax")
    got = json.loads(re.search(r"window\.oiNow=(\{.*?\});", page).group(1))
    assert got["net"] == "test" and got["mids"] == {} and got["now"] == s.now_ms()
    assert 'oi-sk" aria-busy="true" data-px' in _kst(page)                  # the skeleton, as before
