"""THE PAGES' ENFORCED SCRIPT POLICY (trading plan, lot L6; mandate §5; risk A1; on every page since framing 91, lot 6):
every inline script a page runs is allowed — its own, the Markets column's read apart, those that carry data —, never
one an injection adds; the dashboard sends the desk's policy on the pages that sign, its own — from the same list — on
every other, enforced, with `nosniff`, a referrer policy and the device's features the app never uses denied."""
from __future__ import annotations

import functools
import gzip
import http.client
import re
from http.server import BaseHTTPRequestHandler
from pathlib import Path

import pytest

from openinterests.app import columns, idea_list, markets_filters, policy
from openinterests.app import ui
from tests.test_account_routes import A, dashboard, desk_scene, sdk_types  # noqa: F401
from tests.test_no_trader import editor, no_trader  # noqa: F401
from tests.test_profile_saved_shows_at_once import _serve, _server_module

FIXTURES = Path(__file__).parent / "fixtures"
PAGES = sorted((FIXTURES / "manual" / "web").glob("asset-*.html"))
SIGNER = "http://localhost:8785"
#: THE PINNED PAGES NO PUBLIC HOST SERVES: the hypotheses' admin (its own server on 127.0.0.1:8788, its own policy,
#: `scripts/machine/hypotheses_admin.py`) and the Watchlist's section (every page under `/watchlist/` answers 301 to the
#: Home, `dashboard_server.GONE_SECTIONS`: Library, Ideas, the Builder, a strategy's page, a public profile)
NOT_SERVED = ("admin-hypotheses/", "strategies_ideas/web/", "ideas/web/library-list", "ideas/web/playbook-builder",
              "ideas/web/playbook-new", "ideas/web/playbook-fiche")
SERVED_PAGES = sorted(p for p in FIXTURES.rglob("*.html")
                      if not any(p.relative_to(FIXTURES).as_posix().startswith(x) for x in NOT_SERVED))
#: THE HEADERS OF EVERY RESPONSE (framing 91, lot 6, its observable: `curl -sI https://app.openinterests.trade/`)
EVERY = {"X-Content-Type-Options": "nosniff", "Referrer-Policy": "strict-origin-when-cross-origin"}


def _inline(page: str) -> list:
    return [b for a, b in re.findall(r"<script([^>]*)>(.*?)</script>", page, re.S | re.I)
            if "src=" not in a and "application/json" not in a]


def _hashes(text: str) -> set:
    return set(re.findall(r"'sha256-[^']+'", text))


def _allowed(page: str) -> set:
    return _hashes(policy.strict(page, SIGNER).split(";")[0])


@pytest.mark.parametrize("path", PAGES, ids=lambda p: p.stem)
def test_every_inline_script_of_the_asset_s_page_runs(path):
    page = path.read_text()
    inline = _inline(page)
    assert len(inline) >= 4 and all(policy._sha(b) in _allowed(page) for b in inline)
    assert policy._sha("this.style.visibility='hidden'") in _allowed(page)        # the logo's handler, on every row
    head, connect, img, frames = policy.strict(page, SIGNER).split("; ")
    assert head.startswith("script-src 'self' 'unsafe-hashes' 'sha256-") and "unsafe-inline" not in head
    assert "https://api.hyperliquid.xyz" in connect and "https://api.hyperliquid-testnet.xyz" in connect
    assert img == "img-src 'self' data: https://app.hyperliquid.xyz"
    assert frames == f"frame-src 'self' {SIGNER}"


def test_the_markets_column_read_apart_runs_its_own_scripts():
    """The Markets column's scripts: allowed whether or not the page carries them."""
    allowed = _allowed("")
    for body in (markets_filters.SCRIPT, columns.SCRIPT, idea_list.SCRIPT):
        assert policy._sha(body) in allowed


INJECTED = (
    "alert(1)",
    'window.oiNow={"a":1};alert(1);' + ui.SEED_GUARD,
    "window.oiNow=alert(1);" + ui.SEED_GUARD,
    'oiTimeframes(document.getElementById("oichart"),document.getElementById("oitf"),{}),alert(1));',
    'oiTimeframes(document.getElementById("oichart"),document.getElementById("oitf"),alert(1));',
    "window.oiNow={};" + ui.SEED_GUARD + "alert(1)",
    "window.oiNow={}" + ";alert(1)//".ljust(len(ui.SEED_GUARD) + 1),          # its data JSON, its words around not ours
    'location.replace("/home/");alert(1);("" + location.hash)',
    "location.replace(alert(1) + location.hash)",
    #: A REDIRECT TO ANOTHER SITE (adversarial review of c57d13c4, finding 1): its address a JSON string, never ours
    'location.replace("https://evil.example/asset/btc/" + location.hash)',
    'location.replace("//evil.example/asset/btc/" + location.hash)',
    'location.replace("/\\\\evil.example/asset/btc/" + location.hash)',
    'location.replace("/\\t/evil.example/" + location.hash)',
    'location.replace("javascript:alert(1)" + location.hash)',
    'location.replace(["/home/"] + location.hash)',
)


@pytest.mark.parametrize("body", INJECTED)
def test_a_script_an_injection_adds_never_runs(body):
    page = PAGES[0].read_text().replace("<body>", f"<body><script>{body}</script>", 1)
    assert policy._sha(body) not in _allowed(page) and not policy.ours(body)
    srv = _server_module()
    assert not srv._ours(body.encode()) and policy._sha(body) not in _hashes(srv.page_policy(page.encode()))


def test_the_dashboard_s_list_is_the_code_s():
    """The list the dashboard reads (it imports nothing of ours) is the one the code makes — after a change of an
    inline script: `PYTHONPATH=src python3 -m openinterests.app.page_scripts --write`."""
    from openinterests.app import page_scripts
    assert policy.SERVED.read_text(encoding="utf-8") == page_scripts.served_text()


@pytest.mark.parametrize("path", SERVED_PAGES, ids=lambda p: p.relative_to(FIXTURES).as_posix())
def test_every_inline_script_of_every_served_page_runs_under_the_dashboard_s_policy(path):
    """Every pinned page a public host serves: each inline script allowed by the policy the dashboard sends with it —
    the same, hash for hash, as the code's (`policy.scripts`)."""
    page = path.read_text()
    srv = _server_module()
    sent = srv.page_policy(page.encode())
    assert sent == policy.scripts(page)
    missing = [b[:60] for b in _inline(page) if policy._sha(b) not in _hashes(sent)]
    assert missing == []
    assert "unsafe-inline" not in sent and "unsafe-eval" not in sent


@pytest.mark.parametrize("href", ["/asset/btc/?trade=3", "/markets/", "/home/", "/trade/12/orders/7"])
def test_a_former_address_s_redirect_runs_its_script(href):
    """`ui.redirect`: its « #limit » carried by its script, allowed as data — a path of our own site only."""
    page = ui.redirect(href)
    (body,) = _inline(page)
    assert policy.ours(body) and _server_module()._ours(body.encode())
    assert policy._sha(body) in _hashes(_server_module().page_policy(page.encode()))


def test_both_readers_judge_a_path_alike():
    """The dashboard reads the policy's path rule again (it imports nothing of ours): the same rule, the same kinds."""
    assert _server_module()._PATH.pattern == policy._PATH.pattern
    assert {s["data"] for s in policy._served()["shapes"]} == {policy.JSON, policy.PATH}


def _get(port, path, headers=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.request("GET", path, headers=headers or {})
    r = c.getresponse()
    r.body = r.read()
    return r


def test_the_dashboard_enforces_a_policy_on_every_response_the_desk_s_on_the_pages_that_sign(tmp_path):
    srv = _server_module()
    redirect = ui.redirect("/asset/btc/?trade=3").encode()

    class Desk(BaseHTTPRequestHandler):
        def log_message(self, *a):
            return

        def do_GET(self):
            data = b"<!doctype html>live" + (redirect if "risk" in self.path else b"")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            if "settings" in self.path:
                self.send_header("Content-Security-Policy", "script-src 'self'")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
    (tmp_path / "markets").mkdir()
    markets = (FIXTURES / "momentum" / "web" / "screener-0601.html").read_text()
    (tmp_path / "markets" / "index.html").write_text(markets)
    (tmp_path / "oi.css").write_text("body{}")
    desk = _serve(Desk)
    site = _serve(functools.partial(type("H", (srv.Handler,), {"api_port": desk.server_port}), directory=str(tmp_path)))
    try:
        port = site.server_port
        signs, other, plain, zipped, css, gone = (
            _get(port, "/portfolio/settings/"), _get(port, "/portfolio/risk/"), _get(port, "/markets/"),
            _get(port, "/markets/", {"Accept-Encoding": "gzip"}), _get(port, "/oi.css"), _get(port, "/nothing.html"))
        assert sorted(signs.headers.get_all("Content-Security-Policy")) == sorted([srv.FRAMING[0][1], "script-src 'self'"])
        for r in (signs, other, plain, zipped, css, gone):
            assert r.getheader("Content-Security-Policy-Report-Only") is None
            for k, v in EVERY.items():
                assert r.getheader(k) == v
            assert "camera=()" in r.getheader("Permissions-Policy") and "payment=()" in r.getheader("Permissions-Policy")
        for r, page in ((other, b"<!doctype html>live" + redirect), (plain, markets.encode()),
                        (zipped, markets.encode())):
            got = r.headers.get_all("Content-Security-Policy")
            assert got == [srv.FRAMING[0][1], policy.scripts(page.decode())]
        assert gzip.decompress(zipped.body) == markets.encode()
        assert policy._sha(_inline(redirect.decode())[0]) in _hashes(other.headers.get_all("Content-Security-Policy")[1])
        for r in (css, gone):
            assert r.headers.get_all("Content-Security-Policy")[1] == policy.scripts("")
    finally:
        site.shutdown()
        desk.shutdown()


def test_an_asset_s_page_rendered_now_runs_every_inline_script_the_visitor_s_one_included(tmp_path):
    """Codex review of 20d1edaf: the visitor's script in every page's head (`ui.VISITOR_JS`), refused by the asset's
    strict policy, left the Portfolio tab flashing there. Rendered now, never only the pinned references."""
    from tests.test_asset_page import scene
    page = scene(tmp_path).desk.asset_page("avax")
    inline = _inline(page)
    assert ui.VISITOR_BODY in inline
    assert all(policy._sha(b) in _allowed(page) for b in inline), [b[:60] for b in inline
                                                                    if policy._sha(b) not in _allowed(page)]


# -- every script, whether or not a reference shows it (2026-12-22: Notifications' switch refused on the served product) --
#: THE MODULES WHOSE PAGES ARE ALL UNDER `/watchlist/`, never served (`dashboard_server.GONE_SECTIONS`: 301 to the Home), and
#: the hypotheses' admin, its own server and policy
GONE_MODULES = {"playbook", "strategy_pages", "edit_page", "preview_page", "builder_page", "builder_simple", "library",
                "ideas_page", "admin_hypotheses"}


def _refused(page: str, sent: str) -> list:
    """What the browser would refuse of `page` under the policy `sent`: its inline scripts, its handlers."""
    markup = re.sub(r"<script[^>]*>.*?</script>", "", page, flags=re.S | re.I)
    handlers = [b for _, b in re.findall(r"""\son[a-z]+=(["'])(.*?)\1""", markup)]
    return [b[:80] for b in _inline(page) + handlers if policy._sha(b) not in _hashes(sent)]


def test_every_script_written_in_the_code_is_listed():
    """A module's script, tagged (`X = "<script>…"`) or wrapped where it is drawn (`<script>{X}</script>`)."""
    import importlib
    import pkgutil
    missing = []
    for package in ("openinterests.app", "openinterests.ideas.strategies"):
        for m in pkgutil.iter_modules(importlib.import_module(package).__path__):
            if m.name in GONE_MODULES:
                continue
            module = importlib.import_module(f"{package}.{m.name}")
            wrapped = re.findall(r"<script>\{(\w+)\}</script>", Path(module.__file__).read_text())
            for name, value in list(vars(module).items()):
                if isinstance(value, str):
                    bodies = [value] if name in wrapped else policy._SCRIPT.findall(value)
                    missing += [f"{m.name}.{name}" for b in bodies
                                if policy._sha(b) not in policy._static() and not policy.ours(b)]
    assert missing == []


@pytest.mark.real_account
def test_every_page_of_an_account_runs_its_scripts_under_the_policy_it_is_served_with(dashboard, desk_scene, editor,  # noqa: F811
                                                                                      no_trader, tmp_path, monkeypatch):  # noqa: F811
    """Asked of the shipped dashboard, before the real desk and the real strategy editor, by the operator (its recaps),
    by another account, by nobody: each page read with its own headers."""
    from openinterests.app import pages
    root, now = desk_scene.tn.sc.root, int(desk_scene.tn.sc.t * 1000)
    for rel, text in pages.common_pages(root, rendered_ms=now).items():
        (tmp_path / "site" / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "site" / rel).write_text(text)
    dashboard.handler.strategies_port = editor
    seen = {}
    for path in ("/home/", "/markets/", "/search.html", "/portfolio/", "/portfolio/journal/", "/portfolio/risk/",
                 "/portfolio/risk/set/", "/portfolio/settings/", "/profile/notifications/", "/trade/12/", "/asset/coina/"):
        for who in ("A", "B", None):
            r = _get(dashboard.port, path, {"Cookie": dashboard.cookies[who]} if who else {})
            page = r.body.decode()
            assert _refused(page, "; ".join(r.headers.get_all("Content-Security-Policy"))) == [], (path, who, r.status)
            seen[path, who] = r.status, page
    for path in ("/portfolio/", "/portfolio/journal/", "/portfolio/risk/", "/portfolio/risk/set/", "/portfolio/settings/",
                 "/profile/notifications/"):
        assert [seen[path, w][0] for w in ("A", "B", None)] == [200, 200, 401], path
        assert "page of A" not in seen[path, "A"][1]
    assert 'id="nfal"' in seen["/profile/notifications/", "B"][1]
    #: AN ADDRESS THIS ACCOUNT HAS NOT (403): its words in the app's frame, the scripts of any page (framing 107, group 3)
    desk_scene.tn.sc.service.web.trading = None
    monkeypatch.setattr("openinterests.app.web_decide.SIGNED_ROUTES", ("/api/page/risk",))
    r = _get(dashboard.port, "/portfolio/settings/", {"Cookie": dashboard.cookies["B"]})
    page = r.body.decode()
    assert r.status == 403 and 'data-oi-part="wait"' in page and '<p class="afor">Not available for this account</p>' in page
    assert _refused(page, "; ".join(r.headers.get_all("Content-Security-Policy"))) == []


@pytest.mark.real_account
def test_every_page_of_the_minute_s_render_runs_its_scripts(desk_scene):  # noqa: F811
    """The trader's own pages, written each minute: its trades, its plan's, the page that pairs a phone."""
    from openinterests.account import files as af
    from openinterests.app import pages
    root = desk_scene.tn.sc.root
    with af.account(A):
        files = pages.render_live(root, pages.load_fiches(root), rendered_ms=int(desk_scene.tn.sc.t * 1000))
    srv, html = _server_module(), {k: v for k, v in files.items() if k.endswith(".html") and not k.startswith("watchlist/")}
    assert {"pair.html", "markets/index.html", "portfolio/index.html", "portfolio/journal/index.html"} <= set(html)
    bad = {k: _refused(v, srv.page_policy(v.encode())) for k, v in html.items()}
    assert {k: v for k, v in bad.items() if v} == {}
