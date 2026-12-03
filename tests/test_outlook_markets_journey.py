"""Outlook's visit through the dashboard, the common Markets page and the desk's real routes."""
from __future__ import annotations

import functools
import json
import re
import threading
from http.server import ThreadingHTTPServer

import pytest

from openinterests.account import files as af
from openinterests.app import columns, home_page, ui, web_decide
from openinterests.market import capture, chart
from tests import home_scene
from tests.test_account_routes import A, B, ORIGIN, TableSignIn, _dashboard_module, _sessions
from tests.test_asset_page import browser, scene  # noqa: F401
from tests.test_markets_themes import BASES, CAP, FACTS, mk
from tests.test_wiring_frontier import sdk_types  # noqa: F401

pytestmark = [pytest.mark.journey, pytest.mark.render, pytest.mark.part_unwaited, pytest.mark.real_account]


@pytest.fixture
def outlook_site(tmp_path, monkeypatch, sdk_types):
    with af.account(A):
        s = scene(tmp_path)
    now = s.now_ms()
    cap = {**CAP, "t_ms": now - 30_000,
           "ctx": {**CAP["ctx"], "xyz:SP500": ["2000000", "6100", "6100", "0.00002", "600000000"]},
           "categories": {**CAP["categories"], "xyz:SP500": "indices"}}
    facts = {**FACTS, "t_ms": now - 60_000,
             "markets": {**FACTS["markets"], "xyz:SP500": mk(-2, trend=("down", "down"))}}
    capture.append(s.root, cap)
    (s.root / "markets-facts.json").write_text(json.dumps(facts))
    cookies = _sessions(tmp_path, monkeypatch)
    monkeypatch.delenv("OI_TRADING", raising=False)
    s.desk.signin = TableSignIn(ORIGIN)
    with af.account(B):
        columns.save_view(s.root, "positioning")
        columns.save_scope(s.root, {"tf": "24h", "types": ["Crypto"], "where": [columns.FLOOR]}, at_ms=now)
        original = columns.load(s.root)
    outlook = home_scene.outlook(at_ms=now - 60_000)
    for cell in outlook["cells"]:
        if cell["cell"] == "Stocks":
            cell["word"] = "Downtrend"
    files = ui.pages([], capture=cap, now_ms=now, bases=BASES, extra=facts, common=True)
    files["home/index.html"] = home_page.page(
        {"unread": True, "ready": [], "watching": []}, outlook,
        updated_ms=None, checked_ms=now, now_ms=now, current=True)
    files[chart.LIBRARY_FILE] = chart.library()
    site = tmp_path / "outlook-site"
    for name, body in files.items():
        path = site / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body)
    desk = web_decide.serve(s.desk, 0)
    handler = type("Dashboard", (_dashboard_module().Handler,),
                   {"api_port": desk.server_address[1], "strategies_port": None})
    dashboard = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(handler, directory=site))
    threading.Thread(target=dashboard.serve_forever, daemon=True).start()
    try:
        yield s, f"http://127.0.0.1:{dashboard.server_address[1]}", cookies["B"], original
    finally:
        dashboard.shutdown()
        dashboard.server_close()
        desk.shutdown()
        desk.server_close()


def _home(browser, base, width, now, cookie=None):
    p = browser.new_page(viewport={"width": width, "height": 900})
    p.clock.set_fixed_time(now)
    if cookie:
        name, value = cookie.split("=", 1)
        p.context.add_cookies([{"name": name, "value": value, "url": base.replace("http:", "https:") + "/",
                                "secure": True}])
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.route_web_socket(re.compile(r"wss?://.*"), lambda ws: None)
    p.goto(base + "/home/")
    return p


def _filled(p):
    p.wait_for_function("() => document.documentElement.dataset.oiPart !== 'wait'")


@pytest.mark.parametrize("width", (1280, 400))
def test_outlook_stocks_opens_the_same_column_on_the_visitors_asset(browser, outlook_site, width):
    s, base, _, _ = outlook_site
    p = _home(browser, base, width, s.now_ms())
    p.locator('.ol9 a[data-u="Stocks"]').click()
    _filled(p)
    rows = p.locator('.board [data-col="1"] [data-coin]')
    assert rows.evaluate_all("rs => rs.map(r => r.dataset.coin).sort()") == ["xyz:NVDA", "xyz:SP500"]
    if width == 400:
        assert p.locator(".rd.ph").get_attribute("data-col") == "1"
    with p.expect_response(lambda r: "/api/asset/pane?" in r.url) as pane:
        p.locator('.board [data-col="1"] [data-coin="xyz:NVDA"]').click()
    assert p.url.startswith(base + "/asset/xyz-nvda/")
    assert pane.value.ok
    p.wait_for_selector("aside.lp .row.here", state="attached")
    assert p.locator("aside.lp .ctn").text_content() == "Downtrend · 1D"
    assert p.locator("aside.lp [data-coin]").evaluate_all(
        "rs => rs.map(r => r.dataset.coin).sort()") == ["xyz:NVDA", "xyz:SP500"]
    assert "theme=trend" in p.locator('aside.lp [data-coin="xyz:SP500"]').get_attribute("href")
    plain = p.request.get(base + "/asset/xyz-nvda/?from=1")
    assert plain.ok and 'data-pane="/api/asset/pane?coin=xyz-nvda&amp;from=1"' in plain.text()


@pytest.mark.parametrize("width", (1280, 400))
def test_outlook_overall_replaces_the_account_type_only_for_the_visit(browser, outlook_site, width):
    s, base, cookie, original = outlook_site
    p = _home(browser, base, width, s.now_ms(), cookie)
    parts = []
    p.route("**/api/account/part", lambda r: parts.append(r))
    p.locator(".ol9 a.ov9").click()
    p.wait_for_selector('#oithemes [data-view="overview"].on')
    with p.expect_response("**/api/account/part") as part:
        assert parts
        parts[0].continue_()
    assert part.value.ok and part.value.json()["markets"]["config"]["scope"]["types"] == ["Crypto"]
    _filled(p)
    assert p.evaluate("oiColumns.config().scope.types") == []
    assert p.locator('.board [data-col="2"] [data-coin="xyz:NVDA"]').count() == 1
    assert p.locator('.board [data-col="2"] [data-coin="BTC"]').count() == 1
    if width == 400:
        assert p.locator(".rd.ph").get_attribute("data-col") == "2"
    assert p.evaluate("localStorage.getItem('oiTab.overview')") is None
    p.unroute("**/api/account/part")
    p.reload()
    _filled(p)
    assert p.evaluate("oiColumns.config().scope.types") == []
    assert p.locator('#oithemes [data-view="overview"].on').count() == 1
    with af.account(B):
        assert columns.load(s.root) == original
