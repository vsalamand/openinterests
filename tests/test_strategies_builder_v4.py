"""THE BUILDER, VERSION 4 — the mockup Vincent validated on 2026-10-09 (« C'est bien … sinon je
valide »), built: criteria as cards with an On/Paused switch, « + Add criterion » opening a
searchable catalogue with a way back, every setting in a sheet confirmed by its button, the
plan as a card of six rows, one preview Run with its time and « Outdated », and no sentence of
explanation anywhere in the interface (Vincent, 2026-10-09). Reasons are never lost: every
reason a plan is not executable, every market's first blocking criterion, in short labels.
At 400 and 1 280 px."""
from __future__ import annotations

import functools
import json
import threading
from http.server import ThreadingHTTPServer

import pytest

from openinterests.app import builder_page
from openinterests.market import chart as mchart
from openinterests.ideas.strategies import editor as ed
from openinterests.ideas.strategies import momentum, store
from tests.momentum_register import in_service
from tests.profile_scene import allocated_at as _allocated_at
from tests.test_strategies_edit_page import _dashboard

pytestmark = pytest.mark.render
WIDTHS = [400, 1280]


def _serve(tmp_path):
    """Momentum's Builder served by its editor behind the dashboard, as production serves it."""
    root, site = tmp_path / "root", tmp_path / "site"
    store.seed(root)
    in_service(root)                                        # Momentum's v6, as production's register begins
    page = site / "watchlist" / momentum.ID / "edit" / "index.html"
    page.parent.mkdir(parents=True)
    page.write_text(builder_page.builder_page(momentum.ID, momentum.NAME))
    from openinterests.app import ui
    for name, text in ui.assets().items():                  # the site's own script and style
        (site / name).write_text(text)
    editor = ThreadingHTTPServer(("127.0.0.1", 0), ed.handler(ed.Editor(root)))
    dash = _dashboard()
    dash.Handler.strategies_port, dash.Handler.api_port = editor.server_address[1], 9
    front = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(dash.Handler, directory=str(site)))
    for s in (editor, front):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    return root, (editor, front), f"http://127.0.0.1:{front.server_address[1]}/watchlist/{momentum.ID}/edit/"


def converted(p, timeout=10000):
    """A VERSION BEFORE, AT ITS FIRST EDIT (Playbook v15 review): what its conversion changes in its behaviour is said in a
    sheet before anything is written — Convert, then the edit is written and the sheets close."""
    p.wait_for_function("!!document.getElementById('bconverts') || (document.getElementById('blayer').innerHTML === '' &&"
                        " document.getElementById('bstatus').textContent !== 'Saving…')", timeout=timeout)
    if p.locator("#bconverts").count():
        p.click("#blayer [data-sa='1']")
    p.wait_for_function("document.getElementById('blayer').innerHTML === '' && document.getElementById('bstatus').textContent !== 'Saving…'",
                        timeout=timeout)


def draft(root):
    return store.draft(root, momentum.ID) or store.load(root, momentum.ID, 6)


def closed(p):
    converted(p)


#: THE PLAYBOOK PAGE (2026-10-27): one page, its anchors Context · Setup · Entry · Plan — the old sections' places
ANCHOR = {"universe": "context", "rules": "context", "risk": "plan", "trade": "plan"}


def sec(p, name):
    p.locator(f"[data-sec={ANCHOR.get(name, name)}]:visible").first.click()


@pytest.fixture
def page(tmp_path, request):
    playwright = pytest.importorskip("playwright.sync_api")
    from tests.test_strategies_preview import NOW, contexts, oi_at, read
    from tests.test_strategies_process import PROCESS
    root, servers, url = _serve(tmp_path)
    (tmp_path / "site" / mchart.LIBRARY_FILE).write_text(mchart.library())
    _allocated_at(root, "500", "2026-10-02T10:00:00.000Z")
    servers[0].RequestHandlerClass = ed.handler(ed.Editor(root), preview=PROCESS.previewer(
        root, clock=lambda: NOW / 1000, read=read, contexts=contexts, oi_at=oi_at, acct=lambda: None))
    pw = playwright.sync_playwright().start()
    try:
        b = pw.chromium.launch()
        p = b.new_page(viewport={"width": request.param, "height": 900})
        errors = []
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.add_init_script("try { localStorage.setItem('oi-preview-coins', 'DOGE, AVAX') } catch (e) {}")
        p.goto(url)
        p.wait_for_selector(".kcard")
    except BaseException:
        pw.stop()       # never a loop left to the worker's next tests (CI of #1625: 147 tests after one timeout)
        raise
    yield p, root, request.param
    assert errors == []
    b.close()
    pw.stop()
    for s in servers:
        s.shutdown()


@pytest.mark.parametrize("page", WIDTHS, indirect=True)
@pytest.mark.retired
def test_run_shows_it_is_running_then_its_result(page):
    """Vincent, 2026-10-09: « Il manque un feedback après avoir cliqué sur Run »."""
    p, _root, w = page
    p.route("**/api/strategies/preview", lambda route: (p.wait_for_timeout(800), route.continue_())[1]
            if route.request.method == "POST" else route.continue_())
    if w < 800:
        p.click("#bsheet")
    p.click("#brun")
    p.wait_for_function("document.getElementById('brun').disabled && document.getElementById('brun').textContent === 'Running…'")
    assert p.inner_text("#bstatus") == "Running · 2 markets"
    p.wait_for_selector("#bpvstate", timeout=20000)
    p.wait_for_function("!document.getElementById('brun').disabled && document.getElementById('brun').textContent === 'Run'")
    assert p.inner_text("#bstatus").startswith("Preview · ") and p.inner_text("#bstatus").endswith(" · 2 markets")


@pytest.mark.parametrize("page", WIDTHS, indirect=True)
@pytest.mark.retired
def test_active_inactive_is_the_strategy_s_control_confirmed_in_a_sheet(page):
    """Activation mandate §2.1, Vincent 2026-10-09: Momentum like any strategy; Builder only."""
    p, root, _w = page
    assert p.inner_text("#bact") == "Active" and p.get_attribute("#bact", "aria-checked") == "true"
    p.click("#bact")
    assert p.inner_text("#blayer h3") == "Deactivate"
    p.click("#blayer [data-sa='1']")
    closed(p)
    p.wait_for_function("document.getElementById('bact').textContent === 'Inactive'")
    assert momentum.ID not in store.running(root) and store.register(root)[-1]["event"] == "deactivate"
    p.click("#bact")
    p.click("#blayer [data-sa='1']")
    closed(p)
    p.wait_for_function("document.getElementById('bact').textContent === 'Active'")
    assert store.running(root) == {momentum.ID: 6}
