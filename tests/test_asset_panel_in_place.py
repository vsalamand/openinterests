"""THE PREPARATION ANSWERS IN PLACE (Vincent's screen recording, 2026-11-03: « quand je clique sur short, limite ou
market, ça recharge la page. Ça devrait être interactif » — and no feedback on most taps). A tap shows its choice at
once; the desk's answer replaces the panel and redraws the chart's prices — the page is never reloaded."""
from __future__ import annotations

import re

from openinterests.research import manual
from tests.inplace_harness import Held
from tests.test_asset_page import Served, browser, scene  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _open(s, tmp_path, browser):
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 400, "height": 760}, has_touch=True, is_mobile=True)
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.evaluate("window.oiSamePage = 1")
    return srv, p


def test_short_limit_and_a_stop_answer_without_reloading(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    srv, p = _open(s, tmp_path, browser)
    p.tap('[data-set="direction"][data-v="short"]')
    p.wait_for_selector('[data-set="direction"][data-v="short"].s')
    p.wait_for_function("() => !document.getElementById('oiprep').hasAttribute('aria-busy')")
    assert manual.draft(s.root, "AVAX")["direction"] == "short"
    p.tap('[data-set="kind"][data-v="limit"]')
    p.wait_for_selector('[data-menu="entry"]')
    p.tap('[data-menu="stop"]')
    p.fill(".pm.full .pin", "11")
    p.tap(".pm.full .pgo")
    p.wait_for_selector(".pm.full", state="detached")
    p.wait_for_selector('[data-menu="stop"].eb')
    assert manual.draft(s.root, "AVAX")["stop"] == "11"
    assert p.evaluate("window.oiSamePage") == 1                 # never reloaded
    assert p.evaluate("(window.oiCharts || []).length") >= 1
    srv.server.shutdown()


def test_a_tap_shows_its_choice_before_the_desk_answers(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    srv, p = _open(s, tmp_path, browser)
    held = []
    p.route("**/api/asset/prepare", lambda r: held.append(r))  # the desk slow to answer: held
    p.tap('[data-set="direction"][data-v="short"]')
    assert p.evaluate("""() => [document.querySelector('[data-set="direction"][data-v="short"]').classList.contains('s'),
        document.getElementById('oiprep').getAttribute('aria-busy')]""") == [True, "true"]
    assert manual.draft(s.root, "AVAX") is None or manual.draft(s.root, "AVAX").get("direction") != "short"
    srv.server.shutdown()


def test_review_order_place_order_and_the_order_on_the_book_without_reloading(tmp_path, sdk_types, browser):
    """Vincent, 2026-11-03: « il faut que ça se fasse directement dans la page » — Review order, Place order, then the
    order resting: the panel, the chart and the tabs follow in place."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    srv, p = _open(s, tmp_path, browser)
    p.click('[data-go="approve"]')
    p.wait_for_selector('#oiprep [data-go="confirm"]')
    assert p.evaluate("window.oiSamePage") == 1
    p.click('#oiprep [data-go="confirm"]')
    p.wait_for_selector('#oiprep [data-go="confirm"]', state="detached")
    s.tn.cycle(dt=2)
    #: the page follows by itself: the order resting shows in Orders, its count beside the tab
    p.wait_for_selector('.btabs [data-tab="Orders"] .tc', timeout=20000)
    assert p.evaluate("window.oiSamePage") == 1
    srv.server.shutdown()


def test_quick_changes_with_a_slow_answer_end_on_the_last_choice(tmp_path, sdk_types, browser):
    """Review of #1185 (IMPORTANT): an older answer could replace the panel of the last choice. One change in flight;
    the taps meanwhile merged, the last winning, sent next — the desk's preparation ends on the last choice, and Review
    order waits."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"stop": "10", "target": "12"})
    srv, p = _open(s, tmp_path, browser)
    held, sent = [], []
    def hold_first(route):
        sent.append(route.request.post_data)
        if len(sent) == 1:
            held.append(route)
        else:
            route.continue_()
    p.route("**/api/asset/prepare", hold_first)
    p.tap('[data-set="direction"][data-v="short"]')
    p.tap('[data-set="kind"][data-v="limit"]')
    p.tap('[data-set="kind"][data-v="market"]')
    p.tap('[data-set="kind"][data-v="limit"]')
    assert p.is_disabled("#oiprep .go")                          # Review order waits while changes are under way
    while not held:
        p.wait_for_timeout(50)
    held[0].continue_()
    p.wait_for_function("() => !document.getElementById('oiprep').hasAttribute('aria-busy')")
    assert len(sent) == 2 and '"kind": "limit"' in sent[1].replace('":"', '": "')
    d = manual.draft(s.root, "AVAX")
    assert (d["direction"], d["kind"]) == ("short", "limit")
    assert p.get_attribute('[data-set="kind"][data-v="limit"]', "aria-pressed") == "true"
    assert p.get_attribute('[data-set="direction"][data-v="short"]', "class") == "s"
    srv.server.shutdown()


def test_a_network_failure_reads_the_desk_s_state_back(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"stop": "10", "target": "12"})
    srv, p = _open(s, tmp_path, browser)
    p.route("**/api/asset/prepare", lambda r: r.abort())
    p.tap('[data-set="direction"][data-v="short"]')
    p.wait_for_selector('[data-set="direction"][data-v="long"].l')    # the desk's preparation, still long, read back
    assert manual.draft(s.root, "AVAX")["direction"] == "long"
    srv.server.shutdown()


def test_the_unit_read_is_kept_when_a_price_is_set(tmp_path, sdk_types, browser):
    """Review of #1185 (IMPORTANT): the chart went back to 4H at each answer."""
    import json as _json
    import time as _time
    s = scene(tmp_path)
    srv, p = _open(s, tmp_path, browser)
    now = int(_time.time() * 1000) // 3_600_000 * 3_600_000
    bars = [{"t": now - (60 - i) * 3_600_000, "T": now - (59 - i) * 3_600_000 - 1, "o": "10.4", "h": "10.6", "l": "10.3",
             "c": "10.5", "v": "100", "n": 1, "s": "AVAX", "i": "1h"} for i in range(60)]
    p.route("https://api.hyperliquid*.xyz/info", lambda r: r.fulfill(status=200, content_type="application/json",
                                                                       headers={"Access-Control-Allow-Origin": "*"},
                                                                       body=_json.dumps(bars)))
    p.tap('#oitf [data-tf="1h"]')
    p.wait_for_function("() => document.querySelector('#oitf button.on').dataset.tf === '1h'")
    p.tap('[data-menu="stop"]')
    p.fill(".pm.full .pin", "10")
    p.tap(".pm.full .pgo")
    p.wait_for_selector('[data-menu="stop"].eb')
    p.wait_for_function("() => !document.getElementById('oiprep').hasAttribute('aria-busy')")
    assert p.get_attribute('#oitf button.on', "data-tf") == "1h"
    srv.server.shutdown()


def test_an_older_view_never_replaces_a_newer_one(tmp_path, sdk_types, browser):
    """Review of 5001f57e (IMPORTANT): an older answer of `view()` could replace the newer state. Every read is numbered;
    only the latest asked is drawn — here an act's read held, a follow-up's newer one drawn, then the older arriving
    last with the state before the act: it is not drawn."""
    import json as _json
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    before = _json.dumps(s.desk.asset_view("AVAX"))           # the state before Review order: an older answer
    srv, p = _open(s, tmp_path, browser)
    held = Held(p, "**/api/asset/view*")
    p.click('[data-go="approve"]')                              # its read held; its follow-ups go on
    p.wait_for_selector('#oiprep [data-go="confirm"]', timeout=20000)
    newer = p.inner_html("#oiprep")
    held.answer(0, before)
    p.wait_for_timeout(600)
    assert p.inner_html("#oiprep") == newer and p.locator('#oiprep [data-go="confirm"]').count() == 1
    srv.server.shutdown()


def test_on_a_phone_the_bottom_button_follows_the_trade_from_review_to_a_new_preparation(tmp_path, sdk_types, browser):
    """Review of 5001f57e (IMPORTANT): once the panel held no act, « Place order » stayed at the bottom and its press
    failed. From the bottom button, each state offers its own act only, never a button left over, never an error."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 400, "height": 760}, has_touch=True, is_mobile=True)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.evaluate("window.oiSamePage = 1; window.scrollTo(0, 0)")
    dock = ".adock:not([hidden]) .go"

    def dock_shows(word):
        p.evaluate("window.scrollTo(0, 0)")
        p.wait_for_function("w => { const b = document.querySelector('.adock:not([hidden]) .go'); return b && b.textContent === w; }",
                            arg=word, timeout=20000)

    def no_dock():
        p.evaluate("window.scrollTo(0, 0)")
        p.wait_for_function("() => !document.querySelector('.adock:not([hidden]) .go')", timeout=20000)

    dock_shows("Review order")
    p.click(dock)
    dock_shows("Place order")
    p.click(dock)
    p.wait_for_selector('#oiprep [data-go="confirm"]', state="detached")
    s.tn.cycle(dt=2)
    s.tn.cycle()
    p.wait_for_selector('.btabs [data-tab="Orders"] .tc', timeout=20000)    # the order resting: no act at the bottom
    no_dock()
    s.fill_at("10.2")
    p.wait_for_selector('[data-wz="close"], [data-go="close"]', timeout=20000)    # the position
    no_dock()
    p.click('[data-go="close"], [data-wz="close"]')
    p.click(".wz .go")
    p.wait_for_selector(".wz .cl")
    p.click(".wz .cl")
    p.wait_for_selector(".wz", state="detached")
    for _ in range(3):
        s.tn.cycle()
    p.wait_for_selector('[data-set="direction"]', timeout=30000)               # a new preparation
    p.evaluate("window.scrollTo(0, 0)")
    no_dock()                                                                    # nothing to review yet
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    p.tap('[data-set="kind"][data-v="limit"]')                                  # the page reads its preparation
    dock_shows("Review order")
    assert p.evaluate("window.oiSamePage") == 1 and errors == []
    srv.server.shutdown()


def test_a_follow_up_during_a_save_ends_on_the_saved_preparation(tmp_path, sdk_types, browser):
    """Review of 53a90d31 (IMPORTANT): a follow-up read started while a price was being saved took a later number — its
    answer ignored while saving, the save's answer then ignored as outnumbered, Review order given back on the old
    figures. A read never starts during a save: it waits, the save's answer is drawn, then the read."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    srv, p = _open(s, tmp_path, browser)
    p.click('[data-go="approve"]')
    p.wait_for_selector('#oiprep [data-go="confirm"]')
    p.click('#oiprep [data-go="cancel"]')                       # back to the preparation; its follow-ups at 2, 6, 15 s
    p.wait_for_selector('[data-menu="stop"]')
    held = Held(p, "**/api/asset/prepare")
    p.tap('[data-menu="stop"]')
    p.fill(".pm.full .pin", "9.9")
    p.tap(".pm.full .pgo")
    held.wait(p)
    p.wait_for_timeout(2600)                                     # a follow-up comes due while the price is saved
    assert p.is_disabled("#oiprep .go")
    held.release()
    #: the saved preparation drawn at once — not by a later follow-up (the next is 6 s after the act)
    p.wait_for_selector('[data-menu="stop"][data-v="9.9"]', timeout=1500)
    p.wait_for_function("() => !document.getElementById('oiprep').hasAttribute('aria-busy')", timeout=1500)
    assert manual.draft(s.root, "AVAX")["stop"] == "9.9"
    assert p.is_enabled("#oiprep .go")
    srv.server.shutdown()


def _phone(s, tmp_path, browser, clock=False):
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 400, "height": 760}, has_touch=True, is_mobile=True)
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    if clock:
        p.clock.install()
    p.goto(srv.url())
    p.evaluate("window.oiSamePage = 1")
    return srv, p


def test_the_asset_page_never_reloads_itself_with_the_minute(tmp_path, sdk_types, browser):
    """Independent review of 1616b18b (BLOCKER, demonstrated): the lists' minute refresh reloaded the asset page once its
    HTML had changed in place — the unit, an open menu and a typed price lost. The page refreshes itself in place."""
    s = scene(tmp_path)
    srv, p = _phone(s, tmp_path, browser, clock=True)
    p.tap('[data-set="direction"][data-v="short"]')
    p.wait_for_function("() => !document.getElementById('oiprep').hasAttribute('aria-busy')")
    p.tap('[data-menu="stop"]')
    p.fill(".pm.full .pin", "12")
    p.clock.run_for(62_000)
    p.wait_for_timeout(500)
    assert p.evaluate("window.oiSamePage") == 1
    assert p.input_value(".pm.full .pin") == "12"
    srv.server.shutdown()


def test_the_bottom_button_is_not_left_busy_after_review_order(tmp_path, sdk_types, browser):
    """Independent review of 1616b18b (IMPORTANT, demonstrated): after Review order from the bottom button, « Place
    order » there stayed busy (pulsing) — the act awaiting the trader looked under way."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    srv, p = _phone(s, tmp_path, browser)
    p.evaluate("window.scrollTo(0, 0)")
    p.wait_for_selector(".adock:not([hidden]) .go")
    p.click(".adock .go")
    p.wait_for_function("() => document.querySelector('.adock .go').textContent === 'Place order'")
    p.wait_for_timeout(300)
    assert p.get_attribute(".adock .go", "aria-busy") is None
    srv.server.shutdown()


def test_place_order_in_flight_is_never_offered_again_by_an_older_read(tmp_path, sdk_types, browser):
    """Independent review of 1616b18b (IMPORTANT, demonstrated in the harness): Review order's follow-up read could
    draw an enabled Place order while Place order was being sent. No read while an act is in flight; older ones ignored."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    srv, p = _phone(s, tmp_path, browser, clock=True)
    p.click('#oiprep [data-go="approve"]')
    p.wait_for_selector('#oiprep [data-go="confirm"]')
    held = Held(p, "**/api/confirm")
    p.click('#oiprep [data-go="confirm"]')
    held.wait(p)
    p.clock.run_for(3_000)                                       # Review order's follow-up comes due
    p.wait_for_timeout(500)
    assert p.locator('#oiprep [data-go="confirm"]:not([disabled])').count() == 0
    held.release()
    p.wait_for_selector('#oiprep [data-go="confirm"]', state="detached")
    srv.server.shutdown()


def test_a_refusal_in_merged_taps_is_said_where_the_trader_looks(tmp_path, sdk_types, browser):
    """Independent review of 1616b18b (MINOR): a refusal of merged taps went to a detached element. It is said in the
    sheet still open, else in the panel."""
    s = scene(tmp_path)
    srv, p = _phone(s, tmp_path, browser)
    held = Held(p, "**/api/asset/prepare")
    p.tap('[data-set="direction"][data-v="short"]')
    held.wait(p)
    p.tap('[data-menu="stop"]')
    p.fill(".pm.full .pin", "ten")
    p.tap(".pm.full .pgo")                                       # merged with nothing in flight yet: waits
    held.release()
    p.wait_for_selector(".pm.full .psay:not(:empty)", timeout=5000)
    srv.server.shutdown()
