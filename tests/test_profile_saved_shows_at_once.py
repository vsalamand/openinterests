"""THE PROFILE SAVED SHOWS AT ONCE (Vincent, 2026-11-10: « Le bouton "Set my risk" […] ne s'enlève pas automatiquement
une fois que j'ai rempli les trois étapes. Il a fallu que je recharge la page »): the pages are the minute's render —
their card « Risk profile · N of 3 » and their green dots are read again from the Profile at once; Risk and Set my
risk are rendered by the desk when asked, the minute's render served only while the desk is down."""
from __future__ import annotations

import functools
import http.client
import importlib.util
import json
import threading
from decimal import Decimal as D
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from openinterests.research.momentum_breakout import portfolio_page as pf, profile, ui
from tests.portfolio_figures import given as _given

ROOT = Path(__file__).parents[1]
T = 1_794_300_000_000


def _server_module():
    spec = importlib.util.spec_from_file_location("srv", ROOT / "scripts/machine/dashboard_server.py")
    srv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(srv)
    return srv


def _serve(handler):
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def _get(port, path):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.request("GET", path)
    r = c.getresponse()
    return r.status, r.read()


def test_risk_and_set_my_risk_are_asked_of_the_desk_and_served_from_the_render_while_it_is_down(tmp_path):
    srv = _server_module()
    asked = []

    class Desk(BaseHTTPRequestHandler):
        def log_message(self, *a):
            return

        def do_GET(self):
            asked.append(self.path)
            data = b"<!doctype html>live"
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
    (tmp_path / "portfolio" / "risk" / "set").mkdir(parents=True)
    (tmp_path / "portfolio" / "risk" / "index.html").write_text("minute")
    (tmp_path / "portfolio" / "risk" / "set" / "index.html").write_text("minute set")
    desk = _serve(Desk)
    handler = type("H", (srv.Handler,), {"api_port": desk.server_port})
    site = _serve(functools.partial(handler, directory=str(tmp_path)))
    try:
        assert _get(site.server_port, "/portfolio/risk/") == (200, b"<!doctype html>live")
        assert _get(site.server_port, "/portfolio/risk/set/?q=2")[0] == 200
        assert asked == ["/api/page/risk?which=risk", "/api/page/risk?which=set&q=2"]
        desk.shutdown()
        desk.server_close()
        assert _get(site.server_port, "/portfolio/risk/set/?q=2") == (200, b"minute set")
    finally:
        site.shutdown()


def test_settings_and_notifications_are_asked_of_the_desk_and_served_from_the_render_while_it_is_down(tmp_path):
    """AMENDMENT 3.3 POINT 5 (« Settings et Notifications d'abord »): Settings and Notifications rendered by the desk for
    the request's account, as Risk; in « single » mode the minute's file while the desk is down."""
    srv = _server_module()
    asked = []

    class Desk(BaseHTTPRequestHandler):
        def log_message(self, *a):
            return

        def do_GET(self):
            asked.append(self.path)
            data = b"<!doctype html>live"
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
    for folder in ("portfolio/settings", "profile/notifications"):
        (tmp_path / folder).mkdir(parents=True)
        (tmp_path / folder / "index.html").write_text(f"minute {folder}")
    desk = _serve(Desk)
    handler = type("H", (srv.Handler,), {"api_port": desk.server_port})
    site = _serve(functools.partial(handler, directory=str(tmp_path)))
    try:
        assert _get(site.server_port, "/portfolio/settings/") == (200, b"<!doctype html>live")
        assert _get(site.server_port, "/profile/notifications/index.html?q=2")[0] == 200
        assert asked == ["/api/page/risk?which=settings", "/api/page/risk?which=notifications&q=2"]
        desk.shutdown()
        desk.server_close()
        assert _get(site.server_port, "/portfolio/settings/") == (200, b"minute portfolio/settings")
        assert _get(site.server_port, "/profile/notifications/") == (200, b"minute profile/notifications")
    finally:
        site.shutdown()


OPERATOR = "0x2e50a1b2c3d4e5f60718293a4b5c6d7e8f906ba7"


def _operator_s_root(tmp_path, operator_file=None):
    from openinterests.research import recaps
    from openinterests.research.momentum_breakout import account_files as af, trader
    state = trader.paths(tmp_path)["state"]
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(json.dumps({"account": OPERATOR}))
    if operator_file is not None:
        (tmp_path / af.OPERATOR).write_text(operator_file)
    with af.account(OPERATOR):
        recaps.write(tmp_path, {"mode": "times", "times": ["07:35"], "days": ["Mon"]}, at_ms=0)
        profile.write_profile(tmp_path, "500", at_ms=T)
    return tmp_path


def test_the_operator_s_settings_and_notifications_rendered_now_are_the_minute_s_byte_for_byte(tmp_path):
    """No screen changes for Vincent's account: the desk's pages are the minute's render's, the same bytes."""
    from openinterests.research.momentum_breakout import account_files as af, profile_page
    from openinterests.research.strategies import notifications_page
    root = _operator_s_root(tmp_path)
    with af.account(OPERATOR):
        now = {w: profile_page.now(root, w, address=OPERATOR, now_ms=T) for w in ("settings", "notifications")}
        with ui.account(OPERATOR, lambda: profile.risk_steps(root)):
            minute = profile_page.render(root, address=OPERATOR, strategy_dexes=(), now_ms=T)
            minute.update(notifications_page.render(root))
    assert now["settings"] == minute["portfolio/settings/index.html"]
    assert now["notifications"] == minute["profile/notifications/index.html"]
    assert 'href="profile/notifications/"' in now["settings"] and "07:35" in now["notifications"]


@pytest.mark.parametrize("operator_file", ('{"address": "nobody"}', "{", '{"address": "0x' + "b7" * 20 + '"}'),
                         ids=("no address", "unreadable", "another account"))
def test_notifications_are_no_one_s_but_the_operator_s(tmp_path, operator_file):
    """`operator.json` naming another account, or none it can read: Settings without its « Notifications › » row, and
    Notifications' address its Settings — never the configured account's pages in the operator's place."""
    from openinterests.research.momentum_breakout import account_files as af, profile_page
    root = _operator_s_root(tmp_path, operator_file)
    with af.account(OPERATOR):
        for which in ("settings", "notifications"):
            page = profile_page.now(root, which, address=OPERATOR, now_ms=T)
            assert 'href="profile/notifications/"' not in page and "Opportunity recaps" not in page
            assert "07:35" not in page and 'aria-current="page">Settings</a>' in page


def test_the_desk_renders_risk_from_the_profile_saved_now(tmp_path):
    import types
    from openinterests.research.momentum_breakout import web_decide as W
    service = types.SimpleNamespace(_momentum=tmp_path, _now=lambda: "2026-11-10T10:00:00Z", _verrou=threading.Lock())
    desk = W.Desk(service, W.Sessions(tmp_path / "s.json"))
    from openinterests.research.momentum_breakout import trader
    state = trader.paths(tmp_path)["state"]
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(json.dumps({"account": "0x2e50a1b2c3d4e5f60718293a4b5c6d7e8f906ba7"}))
    profile.write_profile(tmp_path, "500", at_ms=T)
    profile.write_risk(tmp_path, "pct", "1", at_ms=T)
    page = desk.risk_page("risk")
    assert "$500" in page and 'class="odot"' in page                       # 2 of 3: the drawdown missing
    profile.write_max_drawdown(tmp_path, "30", at_ms=T)
    page = desk.risk_page("risk")
    assert "30%" in page and 'class="odot"' not in page
    assert "Set my risk · 1 of 3" in desk.risk_page("set")


@pytest.mark.render
@pytest.mark.parametrize("steps, card", [(3, None), (1, "1 of 3")])
def test_the_card_and_the_dots_follow_the_profile_at_once(steps, card, monkeypatch):
    from playwright.sync_api import sync_playwright
    from tests.test_portfolio_components import _page
    monkeypatch.setenv("OI_NETWORK", "testnet")
    with ui.account("0x2e50a1b2c3d4e5f60718293a4b5c6d7e8f906ba7", 2), monkeypatch.context() as m:
        _given(m, VALUE=D("964.96"))
        page = ui.shell("Portfolio", "Portfolio", pf.frame("Portfolio", pf.head({"periods": {}}, {"open": True},
                                                                               now_ms=T)))
    assert "2 of 3" in page and 'class="odot"' in page
    with sync_playwright() as pw:
        b, p = _page(pw, 400, {"index.html": page, "api/profile/steps": json.dumps({"ok": True, "steps": steps}),
                               **ui.assets()})
        p.wait_for_timeout(400)
        if card is None:
            assert p.locator(".prisk").count() == 0 and p.locator(".odot").count() == 0
            assert p.evaluate("[].some.call(document.querySelectorAll('template'),"
                              "t=>t.content.querySelector('.odot'))") is False
        else:
            assert p.locator(".prisk span").inner_text() == card
        b.close()
