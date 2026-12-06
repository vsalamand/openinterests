"""AN ASSET'S PREPARATION LIVES FOR ITS VISIT (Vincent's test, 2026-11-08, HYPE: a Market buy blocked by a stop kept from
an earlier visit — « à chaque fois que je change de page, il faut reset ; on peut garder les valeurs tant que je suis sur
la page »). The independent review of #1223 found the reset at the page's departure missed the back button, a closed
tab, a preparation older than revisions, and a second tab: the reset is at the visit's start, before any change; each
change names the revision it changes."""
from __future__ import annotations

import json
import re

import pytest

from openinterests.orders import manual
from tests.test_asset_page import Served, browser, scene  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _opened(browser, srv, url=None, page=None):
    p = page or browser.new_page(viewport={"width": 1280, "height": 900})
    if page is None:
        p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(url or srv.url())
    p.wait_for_function("() => document.getElementById('oiprep') && !document.getElementById('oiprep').hasAttribute('aria-busy')")
    p.wait_for_timeout(400)
    return p


def _page_draft(s):
    s.desk.prepare("AVAX", {"direction": "long", "kind": "limit", "entry": "10.1", "stop": "9.5", "page": True})


def test_a_reload_keeps_a_new_visit_starts_fresh(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p = _opened(browser, srv)
    _page_draft(s)
    p.reload()
    p.wait_for_selector('#oiprep [data-menu="stop"][data-v]')
    p.wait_for_timeout(500)
    assert manual.draft(s.root, "AVAX")["stop"] == "9.5"                           # a reload keeps it
    _opened(browser, srv, srv.url("btc"), p)                                       # another page
    _opened(browser, srv, srv.url(), p)                                            # a new visit
    p.wait_for_selector('#oiprep [data-menu="stop"]:not([data-v])')
    assert manual.draft(s.root, "AVAX") is None
    srv.server.shutdown()


def test_the_back_button_starts_a_new_visit(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p = _opened(browser, srv)
    _page_draft(s)
    p.reload()
    p.wait_for_selector('#oiprep [data-menu="stop"][data-v]')
    _opened(browser, srv, srv.url("btc"), p)
    p.go_back()
    p.wait_for_selector('#oiprep [data-menu="stop"]:not([data-v])', timeout=8000)
    assert manual.draft(s.root, "AVAX") is None
    srv.server.shutdown()


def test_a_new_tab_starts_a_new_visit(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    _page_draft(s)
    q = _opened(browser, srv)                                                      # a new tab, the first one closed
    q.wait_for_selector('#oiprep [data-menu="stop"]:not([data-v])')
    assert manual.draft(s.root, "AVAX") is None
    srv.server.shutdown()


def test_a_preparation_older_than_revisions_is_dropped_one_written_by_the_desk_kept(tmp_path, sdk_types, browser):
    """IMPORTANT 1: a preparation saved before this change (no revision) was never reset; one the desk wrote for a test
    or a tool (a revision, no page mark) is kept."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"direction": "short", "kind": "limit", "entry": "11", "stop": "11.5"})
    path = manual.draft_path(s.root, "AVAX")
    d = json.loads(path.read_text())
    d.pop("rev")
    path.write_text(json.dumps(d))
    srv = Served(s, tmp_path)
    _opened(browser, srv).wait_for_selector('#oiprep [data-menu="stop"]:not([data-v])')
    assert manual.draft(s.root, "AVAX") is None
    s.desk.prepare("AVAX", {"direction": "short", "kind": "limit", "entry": "11", "stop": "11.5"})
    _opened(browser, srv).wait_for_selector('#oiprep [data-menu="stop"][data-v]')
    assert manual.draft(s.root, "AVAX")["stop"] == "11.5"
    srv.server.shutdown()


def test_a_change_on_a_preparation_reset_elsewhere_is_refused_never_rebuilt(tmp_path, sdk_types, browser):
    """IMPORTANT 2: a second tab's visit reset the preparation the first still showed; a change there rebuilt it on the
    default (a Short limit became « Long · Market buy »). Each change names its revision: refused, the page read again."""
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p = _opened(browser, srv)
    s.desk.prepare("AVAX", {"direction": "short", "kind": "limit", "entry": "11", "stop": "11.5", "page": True})
    p.reload()
    p.wait_for_selector('#oiprep [data-menu="stop"][data-v]')
    s.desk.leave("AVAX", base=manual.revision(s.root, "AVAX"))                    # another tab's new visit
    p.click('#oiprep [data-set="kind"][data-v="market"]')
    p.wait_for_function("() => !document.getElementById('oiprep').hasAttribute('aria-busy')")
    p.wait_for_timeout(500)
    assert manual.draft(s.root, "AVAX") is None                                    # nothing rebuilt
    s.desk.prepare("AVAX", {"direction": "short", "kind": "limit", "page": True})
    rev = manual.draft(s.root, "AVAX")["rev"]
    with pytest.raises(manual.Refused):
        manual.save_draft(s.root, "AVAX", {"stop": "11.5", "base": rev - 1}, now_ms=s.now_ms())
    assert manual.save_draft(s.root, "AVAX", {"stop": "11.5", "base": rev}, now_ms=s.now_ms())["stop"] == "11.5"
    srv.server.shutdown()


def _candles(r):
    """Hyperliquid's candleSnapshot for the interval and window asked: flat candles every step; anything else refused."""
    body = json.loads(r.request.post_data or "{}")
    if body.get("type") != "candleSnapshot":
        return r.abort()
    q = body["req"]
    step = {"15m": 900_000, "1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000, "1w": 604_800_000}[q["interval"]]
    t = q["endTime"] - 60 * step
    bars = [{"t": t + i * step, "T": t + (i + 1) * step - 1, "o": "10.5", "h": "10.6", "l": "10.4", "c": "10.5",
             "v": "100", "i": q["interval"], "s": q["coin"], "n": 1} for i in range(60)]
    r.fulfill(status=200, body=json.dumps(bars), content_type="application/json")


def test_a_fifteen_minute_chart_kept_prices_its_windows_on_one_hour(tmp_path, sdk_types, browser):
    """IMPORTANT 3: a 15m chart kept as the default emptied every window (no proposed prices on 15m, no unit chips on a
    computer). The window prices on 1H — 1w on 1D."""
    from tests.test_levels_ready_and_said import _fib_body
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"direction": "long", "kind": "limit"})
    asked = []
    srv = Served(s, tmp_path, assisted=lambda b: (asked.append(b.get("unit")), _fib_body(b.get("unit") or "4h"))[1])
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    #: THE 15M CANDLES ANSWERED (CI on 94ea41cb, issue #1345): refused, the chart fell back to 4H before or after the
    #: window was opened, as the runner's speed decided — the unit kept is now the unit drawn, whatever the timing
    p.route(re.compile(r"https://api\.hyperliquid(-testnet)?\.xyz/info"), _candles)
    p.add_init_script("try{localStorage.setItem('oi.tf','15m')}catch(e){}")
    p.goto(srv.url())
    p.wait_for_timeout(800)
    p.click('[data-menu="entry"]')
    #: THE PROPOSED LEVELS BEHIND « LEVELS », CLOSED UNTIL ASKED (mock-up 1796555864-7b22, GO and « Ok » of 2026-12-06)
    p.click(".pm.full .plv")
    p.wait_for_selector(".pm.full .lv")
    #: ITS STATE SAID IF IT FAILS (issue #1345, intermittent in the nightly lane): the chart's unit tabs, the unit kept
    assert "1h" in asked and "15m" not in asked, (asked, p.evaluate(STATE))
    srv.server.shutdown()


STATE = """() => ({tabs: [...document.querySelectorAll('#oitf [data-tf]')].map(b => b.dataset.tf + ':' + b.className),
  kept: (() => { try { return localStorage.getItem('oi.tf'); } catch (e) { return 'unreadable'; } })(),
  window: [...document.querySelectorAll('.pm.full [data-lu]')].map(b => b.dataset.lu + ':' + b.className),
  ready: document.readyState, at: performance.now()})"""


def test_a_new_visit_never_shows_the_old_preparation_nor_takes_a_gesture_on_it(tmp_path, sdk_types, browser):
    """Confirmation review of #1223 (IMPORTANT): the reset left after the page's load — the old preparation shown a second
    or more, its gestures open (refused « another page », or erased in silence). The block is hidden until the reset is
    answered and the page read again; a slow reset is held here and released."""
    from tests.inplace_harness import Held
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"direction": "short", "kind": "limit", "entry": "11", "stop": "11.5", "page": True})
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    held = Held(p, re.compile(r".*/api/asset/leave$"))
    p.goto(srv.url())
    held.wait(p, 1)
    assert not p.is_visible('#oiprep [data-menu="stop"]')                       # the old preparation never shown
    held.release(0)
    p.wait_for_selector('#oiprep [data-menu="stop"]:not([data-v])')
    assert p.is_visible("#oiprep [data-set='direction']") and manual.draft(s.root, "AVAX") is None
    srv.server.shutdown()


def test_a_reload_before_the_reset_answers_still_resets(tmp_path, sdk_types, browser):
    """Confirmation review of #1223 (IMPORTANT): the visit was marked before the reset answered — reloading the empty,
    waiting panel (a slow phone) kept the old preparation for the whole visit. The visit is marked once the reset is
    answered: the reload resets again."""
    from tests.inplace_harness import Held
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"direction": "short", "kind": "limit", "entry": "11", "stop": "11.5", "page": True})
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    held = Held(p, re.compile(r".*/api/asset/leave$"))                       # the first reset held, never answered
    p.goto(srv.url())
    held.wait(p, 1)
    p.reload()
    p.wait_for_selector('#oiprep [data-menu="stop"]:not([data-v])', timeout=8000)
    assert manual.draft(s.root, "AVAX") is None
    srv.server.shutdown()
