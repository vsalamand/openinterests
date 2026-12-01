"""AN ASSET'S PAGE CARRIES ITS PANE'S FACTS, NOT ALL OF MARKETS' (Vincent, 2026-11-15: « allège les pages en ciblant
notamment les données Markets embarquées dans Asset »): measured on the served page, 1.31 MB of its 1.51 MB were
Markets' facts — 350 markets × 57 metrics — for a pane showing one column. The page carries, for every market, the
metrics its column ranks and filters on and the scope's; the rest is read from the desk (`/api/markets/facts`) when the
pane is about to change — the pointer on its header, or the first gesture on it, which then acts as before."""
from __future__ import annotations

import json
import re

import pytest

from openinterests.app import columns
from tests.test_asset_page import Served, browser, scene  # noqa: F401 — the fixture
from tests.test_parcours_common import _kept_columns
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _doc(page: str) -> dict:
    m = re.search(r'<script id="oidata" type="application/json">(.*?)</script>', page, re.S)
    return json.loads(m.group(1).replace("<\\/", "</"))


def _saved(s, order, *, timeout=10.0, page=None) -> str:
    """The pane's first column's order as the desk KEEPS it, awaited (the CI's journeys lane, 2026-11-15: the page's own
    setting is updated before its save lands — read at once, the desk's could still be the former)."""
    import time
    end = time.monotonic() + timeout
    while True:
        got = columns.view_columns(columns.load(s.root))[0]["order"]
        if got == order or time.monotonic() > end:
            return got
        #: THROUGH THE PAGE (Playwright's sync API): a route the test serves only answers while the test calls into it
        page.wait_for_timeout(50) if page is not None else time.sleep(0.05)


def _saves(p) -> list:
    """The page's saves of its setting, each counted once the desk answered it (an order back where it started proves
    nothing by itself: Codex's review of #1346)."""
    done = []
    p.on("requestfinished", lambda r: done.append(1) if r.method == "POST" and "/api/markets/columns" in r.url else None)
    return done


def _until(p, cond, timeout_ms=10_000) -> bool:
    waited = 0
    while not cond() and waited < timeout_ms:
        p.wait_for_timeout(50)
        waited += 50
    return cond()


def _metrics(keys) -> set:
    return {k.split("|", 1)[0] for k in keys}


def test_the_page_carries_its_pane_s_metrics_for_every_market_and_where_to_read_the_rest(tmp_path, sdk_types):
    s = scene(tmp_path)
    _kept_columns(s.root)                                       # « My columns »: Open interest $ first
    s.desk.asset_pane("avax", "0")                                   # the column ready, with the page
    d = _doc(s.desk.asset_page("avax", "0"))
    full = s.desk.markets_facts()["facts"]
    cfg = columns.load(s.root)
    shown = columns.view_columns(cfg)[0]
    need = {shown["metric"], *(c["metric"] for c in shown.get("where") or []),
            *(c["metric"] for c in (cfg.get("scope") or {}).get("where") or [])}
    assert d["full"] == "/api/markets/facts" and set(d["facts"]) == set(full)
    for coin, f in d["facts"].items():
        assert _metrics(f["v"]) <= need and _metrics(f["t"]) <= need
        #: the pane's own figures, exactly the full facts'
        assert f["v"] == {k: v for k, v in full[coin]["v"].items() if _metrics([k]) <= need}
        assert {k: f[k] for k in ("u", "type", "name", "px", "sp")} == {k: full[coin][k] for k in ("u", "type", "name", "px", "sp")}


def test_markets_page_keeps_every_fact(tmp_path, sdk_types):
    """Markets draws every column and its editor: its facts whole, nothing to read later."""
    s = scene(tmp_path)
    html = columns.data(s.desk._left_table(s.root, s.now_ms())[3][0], columns.default(), states={}, hrefs={})
    d = _doc(html)
    assert "full" not in d and len(_metrics(next(iter(d["facts"].values()))["v"])) > 10


def test_the_desk_serves_markets_facts_whole(tmp_path, sdk_types):
    s = scene(tmp_path)
    cap, _bases, _extra, (table, per) = s.desk._left_table(s.root, s.now_ms())
    #: WITH ITS CAPTURE'S LATENESS (Vincent, 2026-11-27): what the asset's pane judges at its minute read
    assert s.desk.markets_facts() == {"facts": per, "late_at": columns.late_at(cap)}
    s.tn.sc.t += 16 * 60
    assert s.desk.markets_facts()["stale"] is True


@pytest.mark.render
@pytest.mark.journey
def test_the_pane_reads_the_rest_of_the_facts_before_its_first_change_then_acts_as_before(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    _kept_columns(s.root)
    srv = Served(s, tmp_path)
    try:
        p = browser.new_page(viewport={"width": 1280, "height": 900})
        p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
        asked = []
        p.on("request", lambda r: asked.append(r.url) if "/api/markets/facts" in r.url else None)
        p.goto(srv.url())
        p.wait_for_selector(".lp .row.here")
        p.wait_for_timeout(300)
        assert asked == []                                         # nothing read while the pane is only shown
        first = p.evaluate("[...document.querySelectorAll('.lp .row')].map(r => r.dataset.coin)")
        #: its order flipped: the rest read once, then the gesture done, as before
        p.click('.lp [data-act="order"]')
        p.wait_for_function(f"() => document.querySelector('.lp .row').dataset.coin !== {first[0]!r}")
        assert _saved(s, "lowest", page=p) == "lowest" and len(asked) == 1
        #: another metric chosen in its menu: its figures there, from the facts read
        p.click('.lp [data-act="menu"]')
        p.wait_for_selector(".cpop .pmenu")
        p.click('.cpop [data-m="funding"]')
        assert len(asked) == 1
        p.close()
    finally:
        srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_a_pointer_on_the_pane_s_header_reads_the_rest_ahead(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    _kept_columns(s.root)
    srv = Served(s, tmp_path)
    try:
        p = browser.new_page(viewport={"width": 1280, "height": 900})
        p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
        asked = []
        p.on("request", lambda r: asked.append(r.url) if "/api/markets/facts" in r.url else None)
        p.goto(srv.url())
        p.hover(".lp .ctitle")
        p.wait_for_timeout(300)
        assert len(asked) == 1
        p.close()
    finally:
        srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_a_column_changed_on_another_device_reads_the_rest_before_the_pane_is_drawn_again(tmp_path, sdk_types, browser):
    """Codex's adversarial review of 88380f19: the page asks the setting kept at its opening (`fresh`) and adopts a
    newer one — another device's column, its metric absent from the page's facts, drawn empty. Its facts read first."""
    s = scene(tmp_path)
    _kept_columns(s.root)
    s.desk.asset_pane("avax", "0")                                   # the column ready: carried by the page
    page = s.desk.asset_page("avax", "0")                       # served with « Open interest $ »
    cfg = columns.load(s.root)
    cols = [dict(c) for c in columns.DEFAULT]
    cols[0] = {"metric": "funding", "order": "highest", "window": "%/yr"}
    columns.save(s.root, {"view": "overview", "custom": {"overview": {"columns": cols}}, "views_v": cfg["views_v"]},
                 at_ms=2)                                                            # another device, since
    assert "funding" not in {k.split("|")[0] for k in next(iter(_doc(page)["facts"].values()))["v"]}
    srv = Served(s, tmp_path)
    try:
        p = browser.new_page(viewport={"width": 1280, "height": 900})
        p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
        p.route(re.compile(r".*/asset/avax/(\?.*)?$"), lambda r: r.fulfill(status=200, content_type="text/html", body=page))
        asked = []
        p.on("request", lambda r: asked.append(r.url) if "/api/markets/facts" in r.url else None)
        p.goto(srv.url() + "?from=0")
        p.wait_for_function("document.querySelector('.lp .ctn') && /Funding/.test(document.querySelector('.lp .ctn').textContent)")
        p.wait_for_selector(".lp .row")
        assert len(asked) == 1 and p.locator(".lp .row").count() >= 1
        p.close()
    finally:
        srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_gestures_made_while_the_facts_are_read_are_all_done_in_order(tmp_path, sdk_types, browser):
    """Codex's adversarial review of 2fbbbf11: two gestures while the facts are read — the second, replayed on a button
    the first drew again, was lost. Each is done in its order, on the pane as it then stands."""
    s = scene(tmp_path)
    _kept_columns(s.root)
    srv = Served(s, tmp_path)
    try:
        p = browser.new_page(viewport={"width": 1280, "height": 900})
        p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())

        def slow(route):
            import time
            time.sleep(1.0)
            route.continue_()
        p.route(re.compile(r".*/api/markets/facts$"), slow)
        p.goto(srv.url() + "?from=0")
        p.wait_for_selector(".lp .row.here")
        saves = _saves(p)
        p.evaluate("document.querySelector('.lp [data-act=\"order\"]').click(); document.querySelector('.lp [data-act=\"order\"]').click()")
        assert _until(p, lambda: len(saves) == 2), saves                          # both gestures saved
        assert _saved(s, "highest", page=p) == "highest"                          # lowest, then highest again
        assert p.evaluate("window.oiColumns.config().columns[0].order") == "highest"
        p.close()
    finally:
        srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_a_failed_read_of_the_facts_keeps_the_gestures_and_does_them_once_read(tmp_path, sdk_types, browser):
    """Codex's adversarial review of 8f47c491: a failed read discarded the gestures made meanwhile. They are kept, the
    read tried again, each done once, in order."""
    s = scene(tmp_path)
    _kept_columns(s.root)
    srv = Served(s, tmp_path)
    try:
        p = browser.new_page(viewport={"width": 1280, "height": 900})
        p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
        tries = []

        def first_fails(route):
            tries.append(1)
            route.abort() if len(tries) == 1 else route.continue_()
        p.route(re.compile(r".*/api/markets/facts$"), first_fails)
        p.goto(srv.url() + "?from=0")
        p.wait_for_selector(".lp .row.here")
        p.evaluate("document.querySelector('.lp [data-act=\"order\"]').click(); document.querySelector('.lp [data-act=\"order\"]').click();"
                   "document.querySelector('.lp [data-act=\"order\"]').click()")
        p.wait_for_function("window.oiColumns.config().columns[0].order === 'lowest'", timeout=10_000)
        assert _saved(s, "lowest", page=p) == "lowest" and len(tries) == 2                            # three flips, once each
        p.close()
    finally:
        srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_gestures_kept_through_failed_reads_are_done_first_when_a_later_read_succeeds(tmp_path, sdk_types, browser):
    """Codex's adversarial review of e1319782: its tries spent, a read succeeding later from the pointer left
    the gestures kept stranded, a newer one done before them. Any read that succeeds does them first, in order."""
    s = scene(tmp_path)
    _kept_columns(s.root)
    srv = Served(s, tmp_path)
    try:
        p = browser.new_page(viewport={"width": 1280, "height": 900})
        p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
        down = {"on": True}
        p.route(re.compile(r".*/api/markets/facts$"), lambda r: r.abort() if down["on"] else r.continue_())
        saves = _saves(p)
        p.goto(srv.url() + "?from=0")
        p.wait_for_selector(".lp .row.here")
        p.evaluate("document.querySelector('.lp [data-act=\"order\"]').click()")       # kept: lowest
        p.wait_for_timeout(9_000)                                                          # every try spent
        down["on"] = False
        p.hover(".lp .ctitle")                                                             # a read from the pointer
        p.wait_for_function("window.oiColumns.config().columns[0].order === 'lowest'", timeout=5_000)
        p.evaluate("document.querySelector('.lp [data-act=\"order\"]').click()")       # then: highest
        assert _until(p, lambda: len(saves) == 2), saves                                  # the kept one, then this one
        assert _saved(s, "highest", page=p) == "highest"
        p.close()
    finally:
        srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_a_gesture_kept_is_done_on_the_pane_s_column_as_it_then_stands(tmp_path, sdk_types, browser):
    """Codex's adversarial review of 9a3fcfd1: a gesture kept on the pane's column, that column then removed by a newer
    setting, was dropped. The pane shows one column: the gesture is done on it."""
    s = scene(tmp_path)
    _kept_columns(s.root)
    srv = Served(s, tmp_path)
    try:
        p = browser.new_page(viewport={"width": 1280, "height": 900})
        p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
        hold = {"on": True}
        p.route(re.compile(r".*/api/markets/facts$"), lambda r: r.abort() if hold["on"] else r.continue_())
        p.goto(srv.url() + "?from=1")                                  # the pane: column 1
        p.wait_for_selector('.lp [data-col="1"]')
        p.evaluate("document.querySelector('.lp [data-act=\"order\"]').click()")       # kept, on column 1
        #: a newer setting adopted meanwhile: one column left, the pane drawn on it
        p.evaluate("(function () { var c = window.oiColumns.config(); c.columns = c.columns.slice(0, 1); window.oiColumns.draw(); })()")
        hold["on"] = False
        p.hover(".lp .ctitle")                                          # the facts read: the gesture done
        p.wait_for_function("window.oiColumns.config().columns[0].order === 'lowest'", timeout=5_000)
        assert _saved(s, "lowest", page=p) == "lowest"
        p.close()
    finally:
        srv.server.shutdown()
