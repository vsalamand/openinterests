"""THE ACCOUNT'S PART OF A COMMON PAGE, ASKED ON ITS OWN (plan A3, lot 1): `GET /api/account/part`, a route of the
signed-in account (`OWN`), composed of the readers the minute's render uses, no network read — the chip and its menu,
the risk steps set, Markets' setting with what Markets says of each market and its page, the ideas taken, the
strategies followed, the account's own. Each session gets its own account's part only; none, 401; in « single » mode,
the trader's part is what the minute's render writes into the pages today."""
from __future__ import annotations

import http.client
import json
import re
import socket
import urllib.request

import pytest

from openinterests.account import request as R
from openinterests.ideas import trade_ideas as ideas
from openinterests.orders import manual
from openinterests.account import files as af, profile
from openinterests.app import pages, ui, web_decide as W
from openinterests.app import playbook
from tests.momentum_testnet_double import ACCOUNT as A
from tests.test_account_routes import B, desk_scene  # noqa: F401 — the desk over A's data, A's and B's sessions
from tests.test_wiring_frontier import sdk_types  # noqa: F401

pytestmark = pytest.mark.real_account
NOW = "2026-10-01T09:00:00.000Z"


def _get(port, cookie=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    c.request("GET", W.PART_PATH, headers={"Cookie": cookie} if cookie else {})
    r = c.getresponse()
    return r.status, r.getheader("Cache-Control"), json.loads(r.read() or b"null")


def _own_files(root, who, *, states, columns, follows, idea, now_ms):
    """`who`'s Markets words and pages, Markets' columns, follows and a manual trade taking an idea."""
    mine = af.account_root(root, who)
    (mine / "strategies").mkdir(parents=True, exist_ok=True)
    (mine / af.MARKET_STATES).write_text(json.dumps({"words": states, "hrefs": {c: "trade/7/" for c in states}}))
    #: « MY COLUMNS » RETIRED (M2): the account's own Movers (formerly Overview)
    (mine / "profile.json").write_text(json.dumps({"markets": {"views": {"view": "movers", "custom": {
        "movers": {"columns": columns}}}, "views_set_at_ms": 5}}))
    (mine / "strategies" / "following.json").write_text(json.dumps({"following": follows, "at": NOW}))
    (mine / "recommendations" / "manual").mkdir(parents=True, exist_ok=True)
    m = dict(manual.build(coin="COINA", direction="long", entry={"kind": "limit", "price": "3"}, stop="2",
                          target="5", now_ms=now_ms), idea={"idea": idea})
    (mine / "recommendations" / "manual" / f"{m['id']}.json").write_text(json.dumps(m))


@pytest.fixture
def scene(desk_scene):
    root = desk_scene.tn.sc.root
    with af.account(A):
        starting = ideas.install(root, now_iso=NOW)
    first, second = sorted(starting)[:2]
    _own_files(root, A, states={"COINA": "Long"}, follows=[first], idea="idea-a", now_ms=desk_scene.tn.sc.t * 1000,
               columns=[{"metric": "oi", "order": "highest", "type": "All"}])
    _own_files(root, B, states={"COINB": "Short"}, follows=[second], idea="idea-b", now_ms=desk_scene.tn.sc.t * 1000,
               columns=[{"metric": "funding", "order": "lowest", "window": "%/yr"}])
    desk_scene.first, desk_scene.second = first, second
    return desk_scene


def test_b_s_session_gets_b_s_part_and_nothing_of_a(scene):
    status, cache, part = _get(scene.port, scene.cookies["B"])
    assert status == 200 and cache == "no-store"
    assert part["account"] == B.lower() and profile.short_address(B) in part["chip"]
    assert part["markets"]["states"] == {"COINB": "Short"} and part["markets"]["hrefs"] == {"COINB": "trade/7/"}
    assert [c["metric"] for c in part["markets"]["config"]["custom"]["movers"]["columns"]] == ["funding"]
    assert part["ideas"] == {"taken": ["idea-b"]}
    assert part["strategies"] == {"followed": [scene.second], "mine": []}       # the store is the trader's (A6)
    text = json.dumps(part)
    assert not [m for m in (A, A.lower(), profile.short_address(A), "idea-a", "COINA") if m in text], text[:300]
    #: A's own, under A's session
    status, _, part = _get(scene.port, scene.cookies["A"])
    assert status == 200 and part["account"] == A.lower() and part["ideas"]["taken"] == ["idea-a"]
    assert part["markets"]["states"] == {"COINA": "Long"} and part["strategies"]["mine"]
    assert not [m for m in (B.lower(), profile.short_address(B), "idea-b", "COINB") if m in json.dumps(part)]


def test_another_account_s_follows_never_disclose_the_trader_s(scene):
    """Security review of 5fb6f0ce: without its own choice, an account other than the trader's follows nothing — never
    the strategies the trader put in service (the register) —; a follow of a strategy it may not see (unsaved, another
    account's draft) is never said back. The trader's default is unchanged."""
    from pathlib import Path
    from openinterests.ideas import activations
    from openinterests.ideas.strategies import store
    root = scene.tn.sc.root
    assert activations.observed(root)                                    # strategies in service, by the trader
    (af.account_root(root, B) / "strategies" / "following.json").unlink()
    assert _get(scene.port, scene.cookies["B"])[2]["strategies"]["followed"] == []
    with af.account(A):                                                  # the trader's draft, never saved
        store.create(root, ident="a-private", name="A private", now=NOW,
                     rules=json.loads(next(Path("docs/strategies/configs").glob("*.json")).read_text()))
    (af.account_root(root, B) / "strategies" / "following.json").write_text(json.dumps(
        {"following": [scene.second, "a-private", "no-such-strategy"], "at": NOW}))
    assert _get(scene.port, scene.cookies["B"])[2]["strategies"]["followed"] == [scene.second]
    (af.account_root(root, A) / "strategies" / "following.json").unlink()
    got = _get(scene.port, scene.cookies["A"])[2]["strategies"]["followed"]
    assert got == sorted(activations.observed(root)) and got                # the trader's default, as before


def test_without_a_session_nothing(scene):
    status, cache, part = _get(scene.port)
    assert status == 401 and cache == "no-store" and "chip" not in (part or {})


def test_the_part_reads_no_network(scene, monkeypatch):
    def refused(*a, **k):
        raise AssertionError("a network read for the account's part")
    monkeypatch.setattr(socket, "create_connection", refused)
    monkeypatch.setattr(urllib.request, "urlopen", refused)
    seen = []
    monkeypatch.setattr(scene.tn.sc.service, "_testnet_info", lambda *a, **k: seen.append(a) or refused())
    with af.serving(B):
        part = pages.account_part(scene.tn.sc.root, scene.tn.sc.approval)
    assert part["ideas"]["taken"] == ["idea-b"] and seen == []


def _between(text, start, end):
    got = re.search(re.escape(start) + r"(.*?)" + re.escape(end), text, re.S)
    return got and got.group(1)


def test_single_mode_the_trader_s_part_is_what_the_minute_s_render_writes_today(scene, monkeypatch):
    """The chip's bytes, Markets' setting and words, Ideas' follows and Library's marks as the trader's readers give
    them — the render's own until the pages became everybody's (plan A3, lot 2), the part's since; taken as its readers
    take it (`pages.trade_ideas`, `ideas_page.read`)."""
    from openinterests.app import columns
    from openinterests.execution import network
    from openinterests.ideas.strategies import ideas_page, library
    root, approval = scene.tn.sc.root, scene.tn.sc.approval
    now_ms = scene.tn.sc.t * 1000
    monkeypatch.setenv(R.MODE_ENV, R.SINGLE)
    monkeypatch.setenv("OI_APPROVAL_DIR", str(approval))
    #: A POSITION MARKETS SAYS, as the render computes it from the trades and the account's positions
    monkeypatch.setattr(ui, "market_states", lambda *a, **k: ({"COINA": "Long"}, {"COINA": "trade/3/"}))
    pages.render_live(root, pages.load_fiches(root), rendered_ms=now_ms)
    status, cache, part = _get(scene.port)
    assert status == 200 and cache == "no-store" and part["chip"]
    with ui.account(pages.trader_account(root), lambda: profile.risk_steps(root)):
        assert part["chip"] == ui.account_chip(network.shown())
        assert part["markets"]["config"] == columns.load(root)
        lib, ideas_html = library.page(root, now_ms=now_ms), ideas_page.page(root, now_ms=now_ms)
    with af.account(A):
        assert part["steps"] == profile.risk_steps(root)
        assert part["ideas"]["taken"] == sorted(ideas.taken(root, str(approval))) == ["idea-a"]
    kept = json.loads((af.account_root(root, A) / af.MARKET_STATES).read_text())
    assert part["markets"]["hrefs"] == kept["hrefs"] == {"COINA": "trade/3/"}
    assert part["markets"]["states"] == kept["words"] == {"COINA": "Long"}
    assert part["markets"]["config"]["custom"]["movers"]["columns"][0]["metric"] == "oi"
    #: EACH LIST KEEPS THOSE IT SHOWS: Library's rows their marks, Ideas the published ones followed
    rows = re.findall(r'data-sid="([^"]+)" data-followed="(\d)" data-mine="(\d)"', lib)
    followed, mine = set(part["strategies"]["followed"]), set(part["strategies"]["mine"])
    assert rows and [(s, str(int(s in followed)), str(int(s in mine))) for s, _, _ in rows] == rows
    sidata = json.loads(_between(ideas_html, 'id="sidata">', "</script>"))
    assert sidata["followed"] == sorted(s for s, _, _ in rows if s in followed) == [scene.first]
