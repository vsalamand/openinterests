"""ONE PAGE FOR EVERYBODY (plan A3, lot 2): Markets, Search, Ideas and Library — and the style, the script and the
palette's markets — are rendered once, for nobody (`account_files.serving(None)`): the same bytes for the trader's
account, for another account and for a visitor; no address, no position, no setting, no follow, no idea taken, no
draft, no strategy never saved in them. The account's part comes by its own request (`/api/account/part`, lot 1).

In « session » mode, A the trader's account and B another, their data all different — Markets' columns and words,
follows, a trade taking an idea —, with a strategy's draft, a strategy never saved and an archived one in the store."""
from __future__ import annotations

import json
import logging
import re

import pytest

from openinterests.account import request as R
from openinterests.account import files as af, profile
from openinterests.app import pages
from openinterests.app import playbook
from openinterests.ideas.strategies import store
from tests.momentum_testnet_double import ACCOUNT as A
from tests.test_account_part import NOW, scene  # noqa: F401 — A's and B's own files over the desk's scene
from tests.test_account_routes import B, _dashboard_module, desk_scene, editor_scene  # noqa: F401
from tests.test_wiring_frontier import sdk_types  # noqa: F401

pytestmark = pytest.mark.real_account
UNSAVED, DRAFTED = "Zz never saved", "zz-drafted-words"


@pytest.fixture
def store_scene(scene):
    """A's store: a strategy never saved, a saved one with its draft, a saved one archived."""
    root = scene.tn.sc.root
    rules = store.versions(root, scene.first)[-1]
    with af.account(A):
        store.create(root, ident="zz-unsaved", name=UNSAVED, rules=rules, now=NOW)
        store.edit(root, scene.first, rules=rules, rules_text=DRAFTED, now=NOW)
        store.archive(root, scene.second, now=NOW)
    (root / pages.LISTING_FILE).parent.mkdir(parents=True, exist_ok=True)
    (root / pages.LISTING_FILE).write_text(json.dumps({"at_ms": scene.tn.sc.t * 1000, "markets": ["COINA", "COINB"]}))
    return scene


def _common(root, now_ms) -> dict:
    """The minute's common pass: Markets, Search, the style, the script, the palette's markets; Ideas and Library."""
    files = pages.common_pages(root, rendered_ms=now_ms)
    files.update(playbook.common_files(root, now_ms=now_ms))
    assert set(files) >= set(pages.COMMON_FILES)
    return {k: files[k] for k in pages.COMMON_FILES}


@pytest.mark.parametrize("mode", ["session", "single"])
def test_the_common_pages_are_the_same_bytes_for_a_b_and_nobody_and_hold_nothing_of_either(store_scene, caplog, mode,
                                                                                          monkeypatch):
    """In « single » mode too: the pass is nobody's, the configured account's files never read for it."""
    monkeypatch.setenv(R.MODE_ENV, mode)
    root, now_ms = store_scene.tn.sc.root, store_scene.tn.sc.t * 1000
    caplog.set_level(logging.ERROR, logger="openinterests.account")
    with af.account(A):                                          # as the minute's render names the trader
        under_a = _common(root, now_ms)
    with af.serving(B):
        under_b = _common(root, now_ms)
    nobody = _common(root, now_ms)
    for name in pages.COMMON_FILES:
        assert under_a[name] == under_b[name] == nobody[name], name
    text = "\n".join(nobody.values())
    marks = (A, A.lower(), profile.short_address(A), B, B.lower(), profile.short_address(B), UNSAVED, "zz-unsaved",
             DRAFTED)
    assert not [m for m in marks if m in text], [m for m in marks if m in text]
    #: NO ROW FOLLOWED OR OWNED, NO MARKET'S WORD AS A TAG (Markets' and Ideas' rows)
    for said in (r'<div class="slr[^>]*data-followed="1"', r'<div class="slr[^>]*data-mine="1"',
                 r'<div class="name">[^<]*(?:<span class="dex">[^<]*</span>)?<span class="pill',
                 r'class="inm name">[^<]*(?:<span class="dex">[^<]*</span>)?<span class="pill'):
        assert not re.search(said, text), said
    #: AN ARCHIVED STRATEGY IS ITS OWNER'S ALONE (amendment 3.3; plan A6, lot 5): in nobody's list, never
    library = nobody["watchlist/library/index.html"]
    assert f'data-sid="{store_scene.second}"' not in library
    #: NOBODY'S PASS NEVER ASKS A PERSONAL FILE (a reader swallowing `NoAccount` says it only in the journal)
    assert not [r for r in caplog.records if "no account named" in r.getMessage()]


def test_the_editor_s_library_is_the_minute_s(store_scene):
    root, now_ms = store_scene.tn.sc.root, store_scene.tn.sc.t * 1000
    minute = _common(root, now_ms)["watchlist/library/index.html"]
    for who in (A, B, None):
        with af.serving(who):
            got = playbook.page_at(root, "/watchlist/library/")
        assert got == minute, who


def test_the_trader_s_render_writes_the_common_pages_from_the_common_pass(store_scene, monkeypatch):
    """The minute's render under the trader's account: its Markets, Search, style and script are nobody's."""
    root, now_ms = store_scene.tn.sc.root, store_scene.tn.sc.t * 1000
    monkeypatch.setenv("OI_APPROVAL_DIR", str(store_scene.tn.sc.approval))
    files = pages.render_live(root, pages.load_fiches(root), rendered_ms=now_ms)
    common = pages.common_pages(root, rendered_ms=now_ms)
    for name in ("markets/index.html", "search.html", "oi.css", "oi.js", "search.json"):
        assert files[name] == common[name], name
    #: WHAT MARKETS SAYS OF THE TRADER'S MARKETS, still written for the account's part and the asset's page
    assert (af.account_root(root, A) / af.MARKET_STATES).exists()


def test_the_common_files_are_the_dashboard_s_public_ones():
    """One list, written in the render's module; the dashboard, which imports nothing of ours, serves those to anyone."""
    D = _dashboard_module()
    for name in pages.COMMON_FILES:
        assert D.PUBLIC.fullmatch(name), name
    alternatives = {re.sub(r"\\(.)", r"\1", x) for x in D.PUBLIC.pattern.split("|")}
    assert alternatives == set(pages.COMMON_FILES)


def test_a_common_page_waits_for_its_part_blurred_with_the_chip_s_place_and_the_portfolio_tab(store_scene):
    root, now_ms = store_scene.tn.sc.root, store_scene.tn.sc.t * 1000
    got = _common(root, now_ms)
    for name in ("markets/index.html", "search.html", "watchlist/index.html", "watchlist/library/index.html"):
        page = got[name]
        assert '<html lang="en" data-oi-part="wait">' in page, name
        assert "data-oi-chip" in page and 'class="achip"' not in page, name
        assert '>Portfolio</a>' in page, name                  # removed by the page only on a 401 or a 403
    markets = got["markets/index.html"]
    #: BLURRED AND INERT FROM THE FIRST BYTES — to the keyboard too (Codex on d407a711)
    assert re.search(r'class="gf oi-part" aria-busy="true" inert="" id="oifilters"', markets)
    assert 'class="board oi-part" aria-busy="true" inert=""' in markets
    assert '"states":{}' in markets and '"view":"overview"' in markets     # the product's setting
    assert 'id="sideas" class="oi-part" aria-busy="true" inert' in got["watchlist/index.html"]
    assert 'class="slib oi-part" inert=""' in got["watchlist/library/index.html"]


# -- the caches (plan A3, §7) ------------------------------------------------------------------------------------------

def _dashboard(site, *, api_port=1, strategies_port=None):
    import functools
    import threading
    from http.server import ThreadingHTTPServer
    D = _dashboard_module()
    handler = type("H", (D.Handler,), {"api_port": api_port, "strategies_port": strategies_port})
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(handler, directory=str(site)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def _get(port, path, cookie=None):
    import http.client
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    c.request("GET", path, headers={"Cookie": cookie} if cookie else {})
    r = c.getresponse()
    r.read()
    return r.status, r.getheader("Cache-Control"), r.msg.get_all("Cache-Control") or []


def test_a_strategy_s_page_is_never_kept_by_the_browser_the_library_revalidated(editor_scene, tmp_path):
    """At the address the browser opens, through the dashboard: a strategy's page (its Follow, its owner's actions) the
    editor answers « no-store », relayed and never overwritten; the library everybody's, « no-cache »."""
    from openinterests.ideas import trade_ideas as ideas
    with af.account(A):
        ident = sorted(ideas.install(editor_scene.base, now_iso=NOW))[0]
    site = tmp_path / "site"
    site.mkdir()
    server = _dashboard(site, strategies_port=editor_scene.port)
    try:
        port = server.server_address[1]
        for who in ("A", "B"):
            status, _, said = _get(port, f"/watchlist/{ident}/", editor_scene.cookies[who])
            assert status == 200 and said == ["no-store"], (who, said)
            status, _, said = _get(port, "/watchlist/library/", editor_scene.cookies[who])
            assert status == 200 and said == ["no-cache"], (who, said)
    finally:
        server.shutdown()


def test_the_desk_down_its_fallback_is_never_kept(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    server = _dashboard(site, api_port=1)
    try:
        status, cache, said = _get(server.server_address[1], "/api/account/part")
        assert status == 502 and said == ["no-store"]
    finally:
        server.shutdown()
