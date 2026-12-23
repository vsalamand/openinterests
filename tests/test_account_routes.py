"""EVERY ROUTE ANSWERS ONLY FOR ITS REQUEST'S ACCOUNT (beta Mainnet mandate rev. 3, §4.1, §4.2, §11.1; plan A2, lot L3).

One seam names the account of a request (`openinterests.account.request.ask`): in « single » mode the configured Testnet
account, today's behaviour; in « session » mode the session cookie's, none without one — never an address the page
sends. These tests read every (method, path) the decisions service and the strategy editor dispatch, FROM THEIR CODE,
and try each one in « session » mode with account B's session over account A's data: nothing of A rendered, written or
returned; without a cookie, refused (or answered with nothing of an account). A route added without its line in the
tables below fails the suite. The static account pages the dashboard serves are tried the same way."""
from __future__ import annotations

import ast
import hashlib
import http.client
import inspect
import json
import textwrap
import threading
import types
import http.server
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from openinterests.account import request as R, routes as AR
from openinterests.account import sessions as S
from openinterests.orders import relay as RL
from openinterests.account import files as af, profile
from openinterests.app import web_decide as W
from tests.account_signin_table import TableSignIn
from tests.momentum_testnet_double import ACCOUNT as A
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

pytestmark = pytest.mark.real_account
B = "0x" + "b7" * 20
GET, POST = "GET", "POST"
ORIGIN = "http://localhost:8787"

#: THE DESK'S ROUTES AND WHOM EACH ANSWERS — written by hand, compared with the handler's code
DESK = {
    #: AN ASSET'S VIEW AND ITS PREPARATION, EVERY ACCOUNT'S OWN WHERE SIGNED TRADING IS CONFIGURED (trading plan, lot L2)
    (GET, W.ASSET_PAGE_PATH): R.MARKET, (GET, W.ASSET_VIEW_PATH): R.OWN, (GET, W.ASSET_PATH): R.TRADER,
    (GET, W.STATE_PATH): R.TRADER, (GET, W.PAGES_PATH): R.TRADER,
    (GET, W.RISK_PAGE_PATH): R.OWN, (GET, W.STEPS_PATH): R.OWN, (GET, W.WARM_PATH): R.MARKET,
    (GET, W.ACCOUNT_PAGE_PATH): R.OWN,
    (GET, W.COLUMNS_PATH): R.OWN, (GET, W.PANE_PATH): R.MARKET, (GET, W.SERIES_PATH): R.MARKET, (GET, W.LEVELS_PATH): R.MARKET,
    #: THE HOME'S OPEN INTEREST, THE MARKET'S, FOR ANYONE (framing 90, lot 3)
    (GET, W.HOME_OI_PATH): R.MARKET,
    #: THE HOME'S ACCOUNT PART, THE ACCOUNT'S OWN; A VISITOR'S MARKETS AT ANOTHER PERIOD, ANYONE'S (framing 90, lot 4)
    (GET, W.HOME_PART_PATH): R.OWN, (GET, W.HOME_MARKETS_PATH): R.MARKET,
    (GET, W.PART_PATH): R.OWN, (GET, W.WATCHLIST_PATH): R.OWN,
    (GET, W.asset_page_facts_path()): R.MARKET, (GET, AR.ME_PATH): R.MARKET,
    #: SIGNED TRADING (trading plan, lot L1): the agent the account's own; a prepared action the signer's (no cookie)
    (GET, RL.AGENT_PATH): R.OWN, (GET, RL.PREPARED_PATH): R.MARKET, (GET, RL.NOSTOP_PATH): R.OWN,
    **{(POST, p): R.OWN for p in (RL.APPROVAL_PATH, RL.APPROVE_PATH, RL.PREPARE_PATH, RL.RELAY_PATH, RL.REGISTER_PATH,
                                  RL.DISABLE_PATH)},
    #: THE VIEW AND THE BANNER ASKED AGAIN WITH THE READS THE ACCOUNT'S BROWSER MADE (trading plan, lot L5)
    (POST, W.ASSET_VIEW_PATH): R.OWN, (POST, RL.NOSTOP_PATH): R.OWN,
    **{(POST, p): R.MARKET for p in (AR.CHALLENGE_PATH, AR.VERIFY_PATH, AR.SIGNOUT_PATH, AR.RESUME_PATH)},
    **{(POST, p): R.OWN for p in (W.ALLOCATED_PATH, W.RISK_PATH, W.DRAWDOWN_PATH, W.LIMITS_PATH, W.STYLE_PATH,
                                  W.NOTIFICATIONS_PATH, W.ALERTS_PATH,
                                  W.COLUMNS_PATH, W.SCOPE_PATH, W.WATCHLIST_PATH, W.USAGE_PATH)},
    #: A PROFILE NAMED BY THE USER, THE ACCOUNT'S OWN NAMES FILE (history report S3, HR-REQ-59)
    (POST, W.HISTORY_NAME_PATH): R.OWN,
    #: THE GREEN DOT ON « PORTFOLIO », THE ACCOUNT'S OWN STATE AND COUNTS (history report S5, HR-REQ-100 to HR-REQ-104)
    (GET, W.HISTORY_DOT_PATH): R.OWN, (POST, W.HISTORY_DOT_PATH): R.OWN,
    **{(POST, p): R.TRADER for p in (W.PLACE_ASSET_PATH, W.APPROVE_ASSET_PATH, W.CANCEL_ASSET_PATH,
                                     W.MODIFY_PREVIEW_PATH, W.MODIFY_ORDER_PATH, W.MODIFY_STATUS_PATH,
                                     W.MOVE_STATUS_PATH)},
    **{(POST, p): R.OWN for p in (W.LEAVE_PATH, W.PREPARE_PATH)},
    #: THE LONG / SHORT POSITION TOOL'S SIZE, the account's own ticket's (framing 88, lot 4, B1)
    (POST, W.TOOL_PATH): R.OWN,
    #: THE PRE-ORDER REVIEW OF THE ACCOUNT'S OWN TICKET (epic-pre-order-review, S1.4)
    (POST, W.REVIEW_PATH): R.OWN,
    #: THE TICKET FILLED FROM A LIVE EVENT, THE ACCOUNT'S OWN TICKET (epic-spotting-notifications, story 7.3, AD-16)
    (POST, W.SPOTTING_FILL_PATH): R.OWN,
    **{(POST, "/api/" + g): R.TRADER for g in ("approve", "confirm", "reject", "again", "close", "close_confirm",
                                               "close_keep", "move_stop", "move_target", "reduce", "move_confirm",
                                               "move_keep", "cancel", "dismiss", "entry_price", "entry_use",
                                               "entry_choose")},
}
#: THE EDITOR'S, the strategy's id written `<id>` — after the opening (plan A6, lot 9): a strategy's page anyone's, the
#: simple strategies' acts any signed-in account's (each judged on its own strategy), the composed ones' the trader's
EDITOR = {
    (GET, "/api/strategies/page"): R.MARKET, (GET, "/api/strategies"): R.OWN,
    **{(GET, "/api/strategies/<id>" + v): R.TRADER for v in ("", "/draft", "/preview", "/scan", "/observed")},
    **{(POST, "/api/strategies/" + p): R.TRADER for p in ("new", "preview", "levels")},
    #: A MANUAL TRADE'S PROPOSED PRICES, ANY SIGNED-IN ACCOUNT'S (scene S-A rehearsal, 2026-11-19: a beta account's Stop and
    #: Target windows said « Not read », the route the trader's alone — UX-B1's inventory: the price windows « same »)
    **{(POST, "/api/strategies/" + p): R.OWN for p in ("ideas-preview", "counts", "assisted")},
    #: THE CHART'S KEY LEVELS ANYONE'S (Vincent, 2026-12-15: signed out, his asset page drew none of them)
    (POST, "/api/strategies/key-levels"): R.MARKET,
    **{(POST, "/api/strategies/<id>/" + v): R.OWN for v in (
        "follow", "unfollow", "simple", "observe", "unobserve", "archive", "restore", "delete")},
    **{(POST, "/api/strategies/<id>/" + v): R.TRADER for v in (
        "edit", "save", "discard", "activate", "deactivate", "apply", "scan", "rename")},
}
#: THE STATIC PAGES THE DASHBOARD SERVES, every one rendered by the minute for the trader's account — its chip and its
#: menu on each, its positions, follows and trades on some (Codex adversarial review of 6a673f63): the trade pages'
#: former addresses, a strategy's Builder, its page and its copy — Markets, Search, Ideas and the library everybody's
#: since A3 renders them for nobody (plan A3, lot 2: `COMMON`); Risk and Settings each account's, rendered by the desk
#: for the request's (`NOW`); Portfolio, its Journal and the trade pages the trader's minute's file for the trader's
#: session, every other account's own (`BY_SESSION`); Notifications the trader's until the switch's lot B
STATIC = ("/profile/notifications/", "/trade-p1.html", "/order-9.html", "/fiche-p1.html", "/rec-p1.html", "/plan-p1.html",
          "/watchlist/momentum-breakout-swing/simple/",
          "/watchlist/new/", "/watchlist/momentum-breakout-swing/",
          "/watchlist/momentum-breakout-swing/duplicate/")
#: THE ACCOUNT'S PAGES THE DESK RENDERS NOW FOR THE REQUEST'S ACCOUNT, their minute's file a fallback in « single » mode
#: only: Risk, Set my risk; Settings (beta Mainnet mandate, amendment 3.3 point 5)
NOW = ("/portfolio/risk/", "/portfolio/risk/set/", "/portfolio/settings/")
#: PORTFOLIO, ITS JOURNAL AND THE TRADE PAGES (Testnet switch, lot P2; amendment 3.3 point 5): the trader's session the
#: minute's file, as before, byte for byte; any other account's its own, rendered now by the desk — a trade page none
BY_SESSION = ("/portfolio/", "/portfolio/journal/", "/trade/12/", "/trade/12/orders/9/")


# -- the table, read from the code ------------------------------------------------------------------------------------

def _resolved(node, module) -> list:
    """What a compared expression names: a path, or the paths of a collection of them."""
    if isinstance(node, ast.Constant):
        return [node.value]
    if isinstance(node, ast.Starred):
        return _resolved(node.value, module)
    if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
        return [v for e in node.elts for v in _resolved(e, module)]
    if isinstance(node, ast.Name):
        got = getattr(module, node.id)
        return [got] if isinstance(got, str) or got is None else list(got)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.args:
        return [getattr(module, node.func.id)()]
    raise AssertionError(f"a route compared with what this test cannot read: {ast.dump(node)}")


def _dispatched(module, handler, methods: dict, *, path, verb=None, prefix="") -> set:
    """Every (method, path) the handler's code compares a request's path with: `path(node)` says which expressions are
    the path; `verb(node)` those compared with a verb, whose routes are `prefix + verb`."""
    tree = ast.parse(textwrap.dedent(inspect.getsource(handler)))
    out, found = set(), set()
    for fn in ast.walk(tree):
        if not (isinstance(fn, ast.FunctionDef) and fn.name in methods):
            continue
        found.add(fn.name)
        for node in ast.walk(fn):
            if not isinstance(node, ast.Compare):
                continue
            if path(node.left):
                out |= {(methods[fn.name], p) for c in node.comparators for p in _resolved(c, module)}
            elif verb is not None and verb(node.left):
                out |= {(methods[fn.name], prefix(v)) for c in node.comparators for v in _resolved(c, module)}
    #: EVERY DISPATCHER READ (Codex adversarial review of 2232b3cb): a renamed one is never silently left out
    assert found == set(methods), (found, methods)
    return out


def _is(src: str):
    return lambda node: ast.unparse(node) == src


def test_the_desk_s_table_is_every_route_its_handler_dispatches_and_each_has_its_line():
    got = _dispatched(W, W._handler, {"_get": GET, "_post": POST}, path=_is("url.path"),
                      verb=_is("url.path[5:]"), prefix=lambda g: "/api/" + g)
    assert got == set(W.ROUTES) == set(DESK)
    assert W.ROUTES == DESK


def test_the_editor_s_table_is_every_route_its_handler_dispatches_and_each_has_its_line():
    from openinterests.ideas.strategies import editor as ed
    got = _dispatched(ed, ed.handler, {"_get": GET, "_post": POST}, path=_is("path"), verb=_is("m['verb']"),
                      prefix=lambda v: "/api/strategies" if v is None else "/api/strategies/<id>/" + v)
    #: a GET's verb None is the catalogue without an id, a strategy's draft with one
    assert got | {(GET, "/api/strategies/<id>")} == set(ed.ROUTES) == set(EDITOR)
    assert ed.ROUTES == EDITOR


# -- a scene: A's data, A's and B's sessions --------------------------------------------------------------------------

def _cookie(token):
    return f"{S.COOKIE_NAME}={token}"


def _sessions(tmp_path, monkeypatch):
    monkeypatch.setenv(R.MODE_ENV, R.SESSION)
    monkeypatch.setenv(R.STORE_ENV, str(tmp_path / "sessions" / "s.json"))
    store = R.store(tmp_path)
    return {"A": _cookie(store.open(A, chain_id=421614)), "B": _cookie(store.open(B, chain_id=421614)), None: None}


def _marks_of_a() -> tuple:
    #: « Your COINA trades »: the tile A's history record draws on COINA's asset view, its sum never A's marker figure
    return (A.lower(), A, profile.short_address(A), "a-only-strategy", "a-only-word", "a-only-name", "7,654.32",
            "Your COINA trades")


def _a_s_history() -> dict:
    """A's history record (history report S3): COINA's trades, one of them A's marker figure, its profiles listed."""
    from tests.test_your_trades import ms, record, trade
    rec = record([trade("COINA", "Long", ms(2026, 12, 1), "-7654.32"),
                  trade("COINA", "Long", ms(2026, 12, 2), "-20.00", hold="1–24h"),
                  trade("COINA", "Short", ms(2026, 12, 3), "30.00", hold="1–24h"),
                  trade("COINA", "Short", ms(2026, 12, 4), "40.00")])
    #: ITS FIRST COMPLETE READ (history report S5): A's dot raised — and its state written — on A's read alone
    return dict(rec, baseline={"at_ms": ms(2026, 12, 5)})


def _a_s_profile_key() -> str:
    """A listed profile of A's record, by its definition: the key B's name POST names."""
    from openinterests.account import insights as I
    return I.definition((_a_s_history()["profiles"]["costs"] + _a_s_history()["profiles"]["pays"])[0])


def _a_s_own_files(root):
    """A's own files beside the trader's: its follows, what Markets says of its markets, its history record and its
    profile's name — markers B must never get."""
    from openinterests.account import history as AH, insights as I
    from openinterests.execution import network
    mine = af.account_root(root, A)
    (mine / "strategies").mkdir(parents=True, exist_ok=True)
    (mine / "strategies" / "following.json").write_text(json.dumps({"following": ["a-only-strategy"], "at": "x"}))
    (mine / af.MARKET_STATES).write_text(json.dumps({"words": {"COINA": "a-only-word"}, "hrefs": {}}))
    with af.account(A):
        folder = AH.folder(root, network.current())
        AH._keep(folder / I.FILE, _a_s_history())
        AH._keep(folder / I.NAMES_FILE, {"names": {_a_s_profile_key(): "a-only-name"}, "renames": 1})


def _tree(base: Path, *, but=()) -> dict:
    return {str(p.relative_to(base)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(base.rglob("*"))
            if p.is_file() and not any(str(p).startswith(str(x)) for x in but)}


def _call(port, method, path, *, cookie=None, body=None, extra=None, full=False):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    headers = {"Content-Type": "application/json", W.HEADER: "1", "Origin": ORIGIN, "Sec-Fetch-Site": "same-origin",
               **({"Cookie": cookie} if cookie else {}), **(extra or {})}
    c.request(method, path, body=json.dumps(body or {}) if method == POST else None, headers=headers)
    r = c.getresponse()
    got = r.status, r.read().decode("utf-8", "replace")
    return (*got, r) if full else got


@pytest.fixture
def desk_scene(tmp_path, monkeypatch, sdk_types):
    from tests.momentum_v3_example import PID
    from tests.test_momentum_testnet_trader import TN
    with af.account(A):                                 # the scene's own steps, as its processes name the trader's
        tn = TN(tmp_path)
        tn.notify()
        _a_s_own_files(tn.sc.root)
    (tn.sc.root / af.OPERATOR).write_text(json.dumps({"address": A}))   # the trader's account is the operator's (A6)
    cookies = _sessions(tmp_path, monkeypatch)
    tn.sc.service.web.signin = TableSignIn(ORIGIN)          # test code, in its own process (plan A5 §8, I3)
    from tests.test_orders_relay import Hyperliquid          # signed trading over Hyperliquid's double (lot L1)
    tn.sc.service.web.trading = RL.Trading(tmp_path, net="testnet", signer="http://localhost:8785", hl=Hyperliquid())
    server = W.serve(tn.sc.service.web, 0)
    yield types.SimpleNamespace(tn=tn, port=server.server_address[1], cookies=cookies, pid=PID, base=tmp_path)
    server.shutdown()


def _desk_path(method, path, pid):
    if method == GET:
        return f"{path}?plan={pid}&coin=COINA&slug=coina&which=risk&ideas=1"
    return path


def _desk_body(s, path):
    if path == AR.VERIFY_PATH:                              # a challenge for B, signed by B, fresh at each call
        return _signed(s.port, s.tn.sc.service.web.signin, B)
    if path == W.HISTORY_NAME_PATH:                     # a profile listed in A's record: a misplaced write changes A's
        return {"key": _a_s_profile_key(), "name": "b-name"}
    if path == W.HISTORY_DOT_PATH:                      # A's record read for B would raise and write A's dot
        return {"seen": "portfolio"}
    return {"plan": s.pid, "coin": "COINA", "amount": "777", "mode": "usd", "value": "5", "key": "stop",
            "request": "r", "quote": "q", "changes": {}, "columns": [], "base": "COINA",
            #: B's session was signed on 421614 (`_sessions`): its resume names that chain
            **({"address": B, "chainId": 421614 if path == AR.RESUME_PATH else 42161} if path in AR.POSTS else {})}


def _signed(port, table, address, *, by=None) -> dict:
    message = json.loads(_call(port, POST, AR.CHALLENGE_PATH, body={"address": address, "chainId": 42161})[1])["message"]
    return {"message": message, "signature": table.sign(message, by or address)}


@pytest.mark.parametrize("route", sorted(DESK), ids=lambda r: f"{r[0]} {r[1]}")
def test_each_desk_route_with_b_s_session_over_a_s_data_gives_nothing_of_a(desk_scene, route):
    s, (method, path) = desk_scene, route
    url, body = _desk_path(method, path, s.pid), lambda: _desk_body(s, path)
    #: B: the trader's routes refused; its own and the market's answered — nothing of A in them, nothing of A written;
    #: the read counters — the pages' (plan A3, lot 4a), the machine's (`orders.budget`): units and a source, no account
    #: — aside
    from openinterests.execution import network
    if path == W.ASSET_PAGE_PATH:                       # the market the page names, captured (plan A3, lot 3)
        from openinterests.market import capture
        capture.append(s.tn.sc.root, {"t_ms": s.tn.sc.t * 1000 - 60_000,
                                      "ctx": {"COINA": ["1000", "3.45", "3.45", "0.00001", "100000"]}})
    but = (s.base / "sessions", af.account_root(s.tn.sc.root, B), s.tn.sc.root / "reads",
           s.base / "reads")
    before = _tree(s.base, but=but)
    status, text = _call(s.port, method, url, cookie=s.cookies["B"], body=body())
    assert status == 403 if DESK[route] == R.TRADER or path == RL.PREPARED_PATH else status not in (401, 403), (status, text)
    assert not [m for m in _marks_of_a() + (s.pid,) if m in text], text[:400]
    assert _tree(s.base, but=but) == before
    #: no cookie: refused, but the market's — a prepared action the signer's origin's alone, whoever asks
    status, text = _call(s.port, method, url, body=body())
    assert status == (401 if DESK[route] != R.MARKET or path == AR.RESUME_PATH else 403 if path == RL.PREPARED_PATH
                      else 204 if path in (AR.SIGNOUT_PATH, W.WARM_PATH) else 200), (status, text)
    assert not [m for m in _marks_of_a() + (s.pid,) if m in text]
    #: A, the trader's account: served
    #: (a resume names the session's own address: A's, with A's cookie)
    mine = {**body(), "address": A} if path == AR.RESUME_PATH else body()
    assert path == RL.PREPARED_PATH or _call(s.port, method, url, cookie=s.cookies["A"], body=mine)[0] not in (401, 403)


def test_the_order_posts_come_from_our_pages_the_signer_s_registration_alone_from_its_origin(desk_scene):
    """Security review 2026-11-18, I3: the signer's registration skips the page's header and the page's origin — its own
    origin, its site and the session's account checked by the relay. No other order route skips them."""
    s, signer = desk_scene, "http://localhost:8785"
    for path in (RL.APPROVAL_PATH, RL.APPROVE_PATH, RL.PREPARE_PATH, RL.RELAY_PATH):
        assert _call(s.port, POST, path, cookie=s.cookies["B"], body={"coin": "COINA"},
                     extra={"Origin": signer, "Sec-Fetch-Site": "same-site"})[0] == 403, path
    status, text, r = _call(s.port, POST, RL.REGISTER_PATH, cookie=s.cookies["B"],
                            body={"account": B, "agent": "0x" + "c3" * 20},
                            extra={"Origin": signer, "Sec-Fetch-Site": "same-site", "Content-Type": "text/plain"}, full=True)
    assert status == 200 and r.getheader("Access-Control-Allow-Origin") == signer, text
    assert r.getheader("Access-Control-Allow-Credentials") == "true"
    assert _call(s.port, POST, RL.REGISTER_PATH, cookie=s.cookies["B"], body={"account": B, "agent": "0x" + "c3" * 20}
                 )[0] == 409                                     # from our pages' origin: never the signer's


def test_a_page_sent_address_or_header_is_never_believed(desk_scene):
    s = desk_scene
    forged = f"oi_session=x; account={A}; address={A}"
    for headers in ({"Cookie": forged}, {"X-OI-Account": A, "Cookie": s.cookies["B"]}):
        c = http.client.HTTPConnection("127.0.0.1", s.port, timeout=20)
        c.request(GET, f"{W.STATE_PATH}?plan={s.pid}&account={A}", headers=headers)
        r = c.getresponse()
        assert r.status in (401, 403) and s.pid not in r.read().decode()
    #: two session cookies in one request — one planted beside B's — are nobody
    status, _ = _call(s.port, GET, f"{W.STATE_PATH}?plan={s.pid}", cookie=f"{s.cookies['A']}; {s.cookies['B']}")
    assert status == 401


def test_an_asset_s_view_and_preparation_are_another_account_s_only_where_signed_trading_is_configured(desk_scene):
    """Trading plan, lot L2, the one switch: without signed trading, B is refused as before; A, the trader's, served."""
    s = desk_scene
    s.tn.sc.service.web.trading = None
    for method, path in ((GET, W.ASSET_VIEW_PATH), (POST, W.PREPARE_PATH), (POST, W.LEAVE_PATH)):
        url, body = _desk_path(method, path, s.pid), _desk_body(s, path)
        assert _call(s.port, method, url, cookie=s.cookies["B"], body=body)[0] == 403
        assert _call(s.port, method, url, cookie=s.cookies["A"], body=body)[0] == 200


def test_b_s_own_route_writes_b_s_files_and_a_s_stay_as_they_were(desk_scene):
    s = desk_scene
    a_before = (af.account_root(s.tn.sc.root, A) / "profile.json").read_text()
    assert _call(s.port, POST, W.ALLOCATED_PATH, cookie=s.cookies["B"], body={"amount": "777"})[0] == 200
    assert json.loads((af.account_root(s.tn.sc.root, B) / "profile.json").read_text())["allocated_usd"] == "777"
    assert (af.account_root(s.tn.sc.root, A) / "profile.json").read_text() == a_before


def test_a_star_is_written_to_its_own_account_s_watchlist_only_never_a_visitor_s(desk_scene):
    """Framing 90, lot 2: B's star in B's profile, A's as it was; no session, refused and nothing written; B reads its
    own list, never A's."""
    from openinterests.app import watchlist
    from openinterests.market import capture
    s = desk_scene
    capture.append(s.tn.sc.root, {"t_ms": s.tn.sc.t * 1000 - 60_000,
                                  "ctx": {"COINA": ["1000", "3.45", "3.45", "0.00001", "100000"]}})
    with af.account(A):
        watchlist.star(s.tn.sc.root, "BTC", True, base=None, at_ms=1)
    a_before = (af.account_root(s.tn.sc.root, A) / "profile.json").read_text()
    star = {"coin": "COINA", "on": True, "v": None}
    assert _call(s.port, POST, W.WATCHLIST_PATH, body=star)[0] == 401
    assert _call(s.port, POST, W.WATCHLIST_PATH, cookie=s.cookies["B"], body=star)[0] == 200
    assert json.loads((af.account_root(s.tn.sc.root, B) / "profile.json").read_text())["watchlist"]["coins"] == ["COINA"]
    assert (af.account_root(s.tn.sc.root, A) / "profile.json").read_text() == a_before
    status, text = _call(s.port, GET, W.WATCHLIST_PATH, cookie=s.cookies["B"])
    assert status == 200 and json.loads(text)["coins"] == ["COINA"]
    assert _call(s.port, GET, W.WATCHLIST_PATH)[0] == 401


def test_usage_is_counted_in_its_own_account_s_file_never_a_visitor_s(desk_scene):
    """Framing 93-markets-levels, lot 5: B's theme opened counted in B's usage, A's file untouched; no session, refused
    and nothing written; an event not named, refused."""
    from openinterests.app import usage
    s = desk_scene
    with af.account(A):
        usage.count(s.tn.sc.root, "theme", "levels", "markets", at_ms=1)
    a_before = (af.account_root(s.tn.sc.root, A) / usage.FILE).read_text()
    use = {"what": "theme", "v": "movers", "where": "markets"}
    assert _call(s.port, POST, W.USAGE_PATH, body=use)[0] == 401
    assert _call(s.port, POST, W.USAGE_PATH, cookie=s.cookies["B"], body=use)[0] == 200
    assert _call(s.port, POST, W.USAGE_PATH, cookie=s.cookies["B"], body=dict(use, v="nope"))[0] == 400
    with af.account(B):
        days = usage.load(s.tn.sc.root)
    assert [d for d in days.values()] == [{"theme|movers|markets": 1}]
    assert (af.account_root(s.tn.sc.root, A) / usage.FILE).read_text() == a_before


def test_the_home_part_is_its_own_account_s_and_a_visitor_reads_the_product_s_markets(desk_scene):
    """Framing 90, lot 4: B's Home part says B's watchlist at B's Markets period (one period for the page), never A's; no session, refused; a
    visitor's Markets at another period, the product's setting."""
    from openinterests.app import columns, watchlist
    from openinterests.market import capture
    s = desk_scene
    capture.append(s.tn.sc.root, {"t_ms": s.tn.sc.t * 1000 - 60_000,
                                  "ctx": {"COINA": ["1000", "3.45", "3.45", "0.00001", "100000"]}})
    with af.account(A):
        watchlist.star(s.tn.sc.root, "BTC", True, base=None, at_ms=1)
        watchlist.set_tf(s.tn.sc.root, "7d")
    with af.account(B):
        watchlist.star(s.tn.sc.root, "COINA", True, base=None, at_ms=1)
        columns.save_scope(s.tn.sc.root, {"tf": "4h", "types": [], "where": [columns.FLOOR]}, at_ms=2)
    assert _call(s.port, GET, W.HOME_PART_PATH)[0] == 401
    status, text = _call(s.port, GET, W.HOME_PART_PATH, cookie=s.cookies["B"])
    got = json.loads(text)
    assert status == 200 and got["watch"]["tf"] == "4h" and got["watch"]["n"] == 1
    assert 'data-coin="COINA"' in got["watch"]["html"] and 'data-coin="BTC"' not in got["watch"]["html"]
    assert got["markets"]["tf"] == "4h"
    status, text = _call(s.port, GET, W.HOME_MARKETS_PATH + "?tf=1h")
    assert status == 200 and json.loads(text)["tf"] == "1h"
    star = {"tf": "1h"}
    assert _call(s.port, POST, W.WATCHLIST_PATH, body=star)[0] == 401
    assert _call(s.port, POST, W.WATCHLIST_PATH, cookie=s.cookies["B"], body=star)[0] == 200
    with af.account(B):
        assert watchlist.period(s.tn.sc.root) == "1h" and watchlist.load(s.tn.sc.root)["coins"] == ["COINA"]
    with af.account(A):
        assert watchlist.period(s.tn.sc.root) == "7d"


def test_single_mode_serves_the_configured_account_as_today(desk_scene, monkeypatch):
    s = desk_scene
    monkeypatch.setenv(R.MODE_ENV, R.SINGLE)
    status, text = _call(s.port, GET, f"{W.STATE_PATH}?plan={s.pid}")
    assert status == 200 and json.loads(text)["panel"] == "to_decide"
    status, text = _call(s.port, GET, f"{W.RISK_PAGE_PATH}?which=risk")
    assert status == 200 and profile.short_address(A) in text
    monkeypatch.setenv(R.MODE_ENV, "sessions")             # a mode misspelled is never one of the two
    with pytest.raises(ValueError):
        R.mode()


def test_two_sessions_at_once_on_the_same_route_each_get_their_own_account(desk_scene, monkeypatch):
    """The L1 counter-case through the seam: A's request enters, B's enters while A's is still inside, then A renders."""
    s, original = desk_scene, W.Desk.risk_page
    a_in, b_in = threading.Event(), threading.Event()

    def risk_page(self, which):
        if af.named().lower() == A.lower():
            a_in.set()
            b_in.wait(10)
        else:
            a_in.wait(10)
            b_in.set()
        return original(self, which)
    monkeypatch.setattr(W.Desk, "risk_page", risk_page)
    out = {}
    threads = [threading.Thread(target=lambda k=k: out.__setitem__(k, _call(
        s.port, GET, f"{W.RISK_PAGE_PATH}?which=risk", cookie=s.cookies[k]))) for k in ("A", "B")]
    [t.start() for t in threads]
    [t.join(30) for t in threads]
    assert out["A"][0] == out["B"][0] == 200
    assert profile.short_address(A) in out["A"][1] and profile.short_address(B) not in out["A"][1]
    assert profile.short_address(B) in out["B"][1] and profile.short_address(A) not in out["B"][1]


# -- per-account memory ----------------------------------------------------------------------------------------------

def _bare_desk(root):
    from openinterests.execution import network
    (root / network.current()).mkdir(parents=True, exist_ok=True)
    (root / network.current() / "state.json").write_text(json.dumps({"account": A}))       # the trader's account
    desk = W.Desk.__new__(W.Desk)
    desk.service = types.SimpleNamespace(_momentum=root)
    return desk


def test_a_first_press_and_a_quote_shown_are_kept_per_account(tmp_path):
    desk = _bare_desk(tmp_path)
    with af.account(A):
        desk._close_first["t1"], desk._move_first["t1"] = 1.0, (1.0, "stop", "9", None)
        desk._per_account("shown")["COINA"] = {"q1": ("quote", "draft", 1)}
    with af.account(B):
        assert "t1" not in desk._close_first and "t1" not in desk._move_first
        assert desk._per_account("shown") == {}
    with af.account(A.upper().replace("0X", "0x")):        # one address in two cases is one account
        assert desk._close_first == {"t1": 1.0}


def test_the_desk_s_memory_is_the_account_it_serves_whoever_names_it(tmp_path):
    """CI journeys on c0e79348: a quote shown while the page rendered (its account named by the render) was looked for,
    at Place order, under no account — the desk's direct calls name none — and never found: the button stayed
    « Sending… ». The memory is keyed by the account the desk serves (`Desk._account`): the request's, else the
    process's configured one."""
    desk = _bare_desk(tmp_path)
    with af.account(A):                                     # a render naming the trader's account
        desk._per_account("shown")["AVAX"] = {"q1": 1}
    assert desk._per_account("shown") == {"AVAX": {"q1": 1}}          # a direct call of the process: the same account
    with af.serving(None):                                  # a request naming none: never the trader's
        assert desk._per_account("shown") == {}


def test_a_web_confirm_s_figures_are_its_request_s_own():
    """`Service.web_quote` is set for one press: another thread — a Telegram press, another request — never sees it."""
    from openinterests.execution.l4.service import Service
    svc, seen = Service.__new__(Service), {}
    svc.web_quote = ("i1", "q1")
    t = threading.Thread(target=lambda: seen.__setitem__("other", svc.web_quote))
    t.start(), t.join(5)
    assert svc.web_quote == ("i1", "q1") and seen["other"] is None
    svc.web_quote = None


# -- the editor ------------------------------------------------------------------------------------------------------

@pytest.fixture
def editor_scene(tmp_path, monkeypatch):
    from openinterests.execution import network
    from openinterests.ideas.strategies import editor as ed, momentum, store
    from tests.momentum_register import in_service
    store.seed(tmp_path)
    in_service(tmp_path)
    (tmp_path / network.current()).mkdir(parents=True, exist_ok=True)
    (tmp_path / network.current() / "state.json").write_text(json.dumps({"account": A}))     # the trader's account
    (tmp_path / af.OPERATOR).write_text(json.dumps({"address": A}))       # and the operator's (plan A6, lot 1)
    _a_s_own_files(tmp_path)
    cookies = _sessions(tmp_path, monkeypatch)
    assisted = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), ed.handler(ed.Editor(tmp_path, clock=lambda: 1791400000.0),
                                                              preview=lambda b: {"ok": True},
                                                              levels=lambda b: {"ok": True},
                                                              assisted=lambda b: assisted.append(b) or {"ok": True},
                                                              ideas_preview=lambda b: {"ok": True}))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield types.SimpleNamespace(port=server.server_address[1], cookies=cookies, base=tmp_path, ident=momentum.ID,
                                assisted=assisted)
    server.shutdown()


@pytest.mark.parametrize("route", sorted(EDITOR), ids=lambda r: f"{r[0]} {r[1]}")
def test_each_editor_route_with_b_s_session_over_a_s_data_gives_nothing_of_a(editor_scene, route):
    s, (method, path) = editor_scene, route
    url = path.replace("<id>", s.ident) + ("?path=watchlist/library/" if path.endswith("/page") else "")
    body = {"op": "set", "index": 1, "values": ["50", "75"], "name": "B's", "id": "b-new", "coin": "BTC"}
    before = _tree(s.base, but=(s.base / "sessions", af.account_root(s.base, B)))
    status, text = _call(s.port, method, url, cookie=s.cookies["B"], body=body)
    assert status == 403 if EDITOR[route] == R.TRADER else status not in (401, 403), (status, text)
    assert not [m for m in _marks_of_a() if m in text], text[:400]
    assert _tree(s.base, but=(s.base / "sessions", af.account_root(s.base, B))) == before
    assert (_call(s.port, method, url, body=body)[0] == 401) is (EDITOR[route] != R.MARKET)
    assert _call(s.port, method, url, cookie=s.cookies["A"], body=body)[0] not in (401, 403)


def test_a_visitor_reads_the_chart_s_key_levels_and_nothing_else_of_the_proposed_prices(editor_scene):
    """Vincent, 2026-12-15 (signed out on Mainnet since the day before, his asset page drew the candles and none of the
    key levels, each minute's read answered 401): the key levels are market data, a visitor's too — its market alone
    asked, never a unit's proposed prices nor the profiler, which stay a signed-in account's."""
    s = editor_scene
    asked = {"coin": "xyz:DRAM", "unit": "4h", "profile": True, "entry": "1"}
    assert _call(s.port, POST, "/api/strategies/key-levels", body=asked) == (200, '{"ok": true}')
    assert s.assisted == [{"coin": "xyz:DRAM", "key_levels": 1}]
    assert _call(s.port, POST, "/api/strategies/assisted", body=asked)[0] == 401
    assert s.assisted == [{"coin": "xyz:DRAM", "key_levels": 1}]


def test_b_follows_for_itself_and_sees_no_owner_s_act(editor_scene):
    from openinterests.ideas.strategies import starting, store
    s = editor_scene
    with af.serving(A):                                 # one of the catalogue (plan A4, lot 1)
        store.create(s.base, ident="a-saved", name="A saved", rules=starting.simple_rules(SIMPLE), now=A4)
        store.save(s.base, "a-saved", now=A4)
    assert _call(s.port, POST, "/api/strategies/a-saved/follow", cookie=s.cookies["B"])[0] == 200
    got = json.loads((af.account_root(s.base, B) / "strategies" / "following.json").read_text())["following"]
    assert got == ["a-saved"]
    a = json.loads((af.account_root(s.base, A) / "strategies" / "following.json").read_text())["following"]
    assert a == ["a-only-strategy"]
    from openinterests.ideas.strategies import store
    with af.serving(B):
        assert not store.owns(s.base, s.ident)
    with af.serving(A):
        assert store.owns(s.base, s.ident)
    assert store.owns(s.base, s.ident)                      # a process's own call: the configured account's


@pytest.mark.parametrize("who", (B, None), ids=("another account", "no account"))
def test_the_store_fails_closed_for_any_request_but_the_trader_s(editor_scene, who):
    """Security review of ff222f8c: the strategies of today are the configured account's. A request naming another
    account, or none, reads no draft, no unsaved strategy, and changes nothing — every path through one gate."""
    from openinterests.ideas.strategies import editor as ed, momentum, store
    with af.serving(A):
        store.edit(editor_scene.base, momentum.ID, rules=store.load(editor_scene.base, momentum.ID, 6), now="2026-11-16T00:00:00.000Z")
        assert store.draft(editor_scene.base, momentum.ID) is not None
    e = ed.Editor(editor_scene.base)
    with af.serving(who):
        assert store.draft(editor_scene.base, momentum.ID) is None
        for act in (lambda: store.edit(editor_scene.base, momentum.ID, rules={}, now="2026-11-16T00:00:00.000Z"),
                    lambda: store.discard(editor_scene.base, momentum.ID),
                    lambda: store.rename(editor_scene.base, momentum.ID, "B's"),
                    lambda: store.preview_state(editor_scene.base, momentum.ID)):
            #: A PUBLIC STRATEGY (amendment 3.3): its owner's alone, said so (plan A6, lot 1)
            with pytest.raises(store.StoreRefusal, match="only its owner"):
                act()
        for read in (lambda: e.draft(momentum.ID), lambda: e.observed(momentum.ID), lambda: e.scan_state(momentum.ID)):
            with pytest.raises(ed.Refused, match="not found"):
                read()
        if who is not None:                                 # with none, its follows unreadable: refused at the route
            assert not e.catalogue()["strategies"][0]["draft"]
    with af.serving(A):
        assert store.draft(editor_scene.base, momentum.ID) is not None
    #: through the routes: B's and nobody's draft read refused, nothing of the draft in the answer
    for cookie in (editor_scene.cookies["B"], None):
        status, text = _call(editor_scene.port, GET, f"/api/strategies/{momentum.ID}/draft", cookie=cookie)
        assert status in (401, 403) and '"draft"' not in text


# -- each strategy its owner's (plan A6, lot 1) -------------------------------------------------------------------------
L1 = "2026-11-18T00:00:00.000Z"


def test_a_strategy_another_account_makes_is_its_own_and_its_draft_its_alone(editor_scene):
    """Plan A6, lot 1: the owner is the account that made the strategy — `"user"` for the operator, else its address —;
    only its owner writes it, and its draft is its alone. The operator owns nothing of B's, nobody owns anything."""
    from openinterests.ideas.strategies import starting, store
    root = editor_scene.base
    with af.serving(B):
        store.create(root, ident="b-own", name="B own", rules=starting.simple_rules(SIMPLE), now=L1)
        assert store.owner(root, "b-own") == B.lower() and store.owns(root, "b-own")
        assert store.draft(root, "b-own") is not None
        store.save(root, "b-own", now=L1)
        store.rename(root, "b-own", "B renamed")
        assert not store.owns(root, editor_scene.ident)                 # the operator's
    with af.serving(A):
        assert not store.owns(root, "b-own") and store.owns(root, editor_scene.ident)
        with pytest.raises(store.StoreRefusal, match="only its owner"):
            store.rename(root, "b-own", "A's now")
        store.create(root, ident="a-own", name="A own", rules=starting.simple_rules(SIMPLE), now=L1)
        assert store.owner(root, "a-own") == store.USER                  # the operator's, as today
    with af.serving(B):
        store.edit(root, "b-own", rules=starting.simple_rules(dict(SIMPLE, n="20")), now=L1)
        assert store.draft(root, "b-own") is not None and store.draft(root, "a-own") is None
    with af.serving(A):
        assert store.draft(root, "b-own") is None
    with af.serving(None):
        assert not store.owns(root, "b-own") and not store.owns(root, "a-own")
        with pytest.raises(store.StoreRefusal, match="not found"):
            store.create(root, ident="nobody-s", name="Nobody's", rules=starting.simple_rules(SIMPLE), now=L1)
    assert store.name(root, "b-own") == "B renamed"


def test_the_operator_is_the_account_operator_json_names_not_the_trader_s(editor_scene):
    """Plan A6, lot 1: in « session » mode the `"user"` strategies are the operator's (`<root>/operator.json`), one
    source with the notifier's (plan A4) — not the trader's account when another is named there; none named, nobody's."""
    from openinterests.ideas.strategies import store
    root = editor_scene.base
    (root / af.OPERATOR).write_text(json.dumps({"address": B}))
    with af.serving(B):
        assert store.owns(root, editor_scene.ident) and store.owner_asks(root)
    with af.serving(A):
        assert not store.owns(root, editor_scene.ident)
    (root / af.OPERATOR).unlink()
    for who in (A, B):
        with af.serving(who):
            assert not store.owns(root, editor_scene.ident)


def test_a_trader_who_is_not_the_operator_learns_nothing_of_the_operator_s_private_strategies(editor_scene):
    """Codex adversarial review of 74749e88: the trader's routes passed another account than the operator to the editor,
    which listed every strategy and refused a hidden one otherwise than an absent one. The catalogue is the public one
    and the account's own; a write on a strategy never saved, or archived, of another is answered as on none."""
    from openinterests.ideas.strategies import starting, store
    root = editor_scene.base
    with af.serving(A):
        store.create(root, ident="op-unsaved", name="Op unsaved", rules=starting.simple_rules(SIMPLE), now=L1)
        store.create(root, ident="op-archived", name="Op archived", rules=starting.simple_rules(SIMPLE), now=L1)
        store.save(root, "op-archived", now=L1)
        store.archive(root, "op-archived", now=L1)
    (root / af.OPERATOR).write_text(json.dumps({"address": B}))      # the operator is B, A the trader
    text = _call(editor_scene.port, GET, "/api/strategies", cookie=editor_scene.cookies["A"])[1]
    assert "op-unsaved" not in text and "op-archived" not in text
    (root / af.OPERATOR).write_text(json.dumps({"address": A}))
    text = _call(editor_scene.port, GET, "/api/strategies", cookie=editor_scene.cookies["A"])[1]
    assert "op-archived" in text                                     # its own again
    (root / af.OPERATOR).write_text(json.dumps({"address": B}))
    for verb in ("rename", "archive", "restore", "delete", "save"):
        got = [_call(editor_scene.port, POST, f"/api/strategies/{i}/{verb}", cookie=editor_scene.cookies["A"],
                     body={"name": "x"}) for i in ("op-unsaved", "op-archived", "op-none")]
        assert [g[0] for g in got] == [422] * 3, (verb, got)
        assert [json.loads(g[1])["say"].replace(i, "<id>") for g, i in zip(got, ("op-unsaved", "op-archived",
                                                                                "op-none"))] == [
            "no strategy '<id>'"] * 3, (verb, got)


def test_the_editor_reads_a_strategy_for_its_owner_alone_whoever_the_owner_is(editor_scene):
    """Plan A6, lot 2: the editor's reads of a strategy — its draft, what it produced, its scans — and its owner's acts
    are decided strategy by strategy: another account's own strategy is its; the operator's, or another's, is not found
    for it — a public one's acts « only its owner can … », a hidden one's as none."""
    from openinterests.ideas.strategies import editor as ed, starting, store
    root, e = editor_scene.base, ed.Editor(editor_scene.base, clock=lambda: 1791400000.0)
    with af.serving(B):
        e.create("b-comp", "B composed")
        store.create(root, ident="b-unsaved", name="B unsaved", rules=starting.simple_rules(SIMPLE), now=L1)
        assert e.draft("b-comp")["draft"] is not None and e.observed("b-comp")["records"] == []
        for read in (lambda: e.draft(editor_scene.ident), lambda: e.observed(editor_scene.ident),
                     lambda: e.scan_state(editor_scene.ident), lambda: e.draft("no-such")):
            with pytest.raises(ed.Refused, match="^not found$"):
                read()
        with pytest.raises(ed.Refused, match="only its owner can edit"):
            e._owner_only(editor_scene.ident, "edit")
        e._owner_only("b-comp", "edit")
    for who in (A, None):
        with af.serving(who):
            for read in (lambda: e.draft("b-comp"), lambda: e.observed("b-comp"), lambda: e.scan_state("b-comp")):
                with pytest.raises(ed.Refused, match="^not found$"):
                    read()
            for ident in ("b-comp", "b-unsaved"):
                with pytest.raises(ed.Refused, match=f"^no strategy '{ident}'$"):
                    e._owner_only(ident, "edit")
    with af.serving(A):
        assert e.draft(editor_scene.ident)["base"] is not None


def test_a_name_or_an_id_another_account_took_answers_as_a_free_one(editor_scene):
    """Plan A6, lot 3 (Vincent, 2026-11-17: no name unique across the library, the wallet names the author): B creating
    with the name and the id of A's strategy never saved gets the answer of a free name, its id the server's; a name
    is unique among one's own only — B may take the name of A's public strategy, never twice its own."""
    import re
    from openinterests.ideas.strategies import editor as ed, starting, store
    root, e = editor_scene.base, ed.Editor(editor_scene.base, clock=lambda: 1791400000.0)
    with af.serving(A):
        store.create(root, ident="a-hidden", name="A hidden", rules=starting.simple_rules(SIMPLE), now=L1)
        store.create(root, ident="a-public", name="A public", rules=starting.simple_rules(SIMPLE), now=L1)
        store.save(root, "a-public", now=L1)

    def made(ident, name):
        with af.serving(B):
            got = e.simple(ident, {"name": name, "fields": SIMPLE, "new": True})
        assert re.fullmatch(r"[a-z0-9-]+-[a-z0-9]{10}", got["id"]) and store.owner(root, got["id"]) == B.lower()
        assert got["name"] == name and got["id"].startswith(re.sub(r"[^a-z0-9]+", "-", name.lower()) + "-")
        return json.dumps(dict(got, id="<id>", name="<n>"))

    assert made("a-hidden", "A hidden") == made("b-free", "B free")
    made("a-public", "A public")                                    # another's public name: B's too
    with af.serving(B), pytest.raises(ed.Refused, match="already named"):
        e.simple("x", {"name": "A public", "fields": SIMPLE, "new": True})
    with af.serving(A):
        assert store.name(root, "a-hidden") == "A hidden" and store.versions(root, "a-hidden") == []
        store.rename(root, "a-public", "B free")                    # B's name: A's too


@pytest.mark.parametrize("name", ("12345678901234567890123456 abc", "!!!", "Spot bid · Breakout", "a" * 60, "--x--"))
def test_a_new_id_is_a_valid_one_whatever_the_name(tmp_path, name):
    """Codex code review of 6389301b: a name of digits cut after « s- » left a hyphen at the cut — an id the store
    refuses (`--`)."""
    from openinterests.ideas.strategies import store
    got = store.new_id(tmp_path, name)
    assert store._dir(tmp_path, got) and len(got) <= 40


def test_another_s_strategy_page_is_the_explicit_list_and_any_other_address_answers_as_none(editor_scene):
    """Plan A6, lot 10: the page of another's strategy is served for its saved, not archived ones — Follow and Duplicate,
    none of the owner's acts —; another's archived or never-saved one, a deleted one, and for a visitor `new/` and a
    copy's Builder, answer the same as an address that never was. A visitor's page holds no account value."""
    from openinterests.ideas.strategies import editor as ed, starting, store
    from openinterests.ideas.strategies import library
    from openinterests.app import playbook
    root, e = editor_scene.base, ed.Editor(editor_scene.base, clock=lambda: 1791400000.0)
    with af.serving(A):
        for ident, saved in (("a-pub", True), ("a-arch", True), ("a-gone", True), ("a-unsaved", False)):
            store.create(root, ident=ident, name=ident.upper(), rules=starting.simple_rules(SIMPLE), now=L1)
            if saved:
                store.save(root, ident, now=L1)
        store.archive(root, "a-arch", now=L1)
        e.delete("a-gone")

    def answer(path):
        html = playbook.page_at(root, path)
        return (200, html) if html is not None else playbook.missing(root, path)
    for who in (B, None):
        with af.serving(who):
            status, html = answer("watchlist/a-pub/")
            assert status == 200 and ">Duplicate<" in html and ">Edit<" not in html and "data-act=" not in html
            none = answer("watchlist/never-was/")
            hidden = ["watchlist/a-arch/", "watchlist/a-unsaved/", "watchlist/a-gone/", "watchlist/a-pub/simple/",
                      "watchlist/a-arch/duplicate/"] + (["watchlist/new/", "watchlist/a-pub/duplicate/"] if who is None
                                                         else [])
            assert {p: answer(p) for p in hidden} == {p: none for p in hidden}
    with af.serving(None):
        html = playbook.page_at(root, "watchlist/a-pub/")
        assert "0 trades" in html and "Your risk settings" in html and "✓ Following" not in html
    with af.serving(A):
        assert answer("watchlist/a-arch/")[0] == 200 and answer("watchlist/a-arch/simple/")[0] == 410
    #: THE PUBLIC PROFILE'S READING (mandate §1 bis point 2): an address's saved strategies
    with af.serving(B):
        store.create(root, ident="b-pub", name="B pub", rules=starting.simple_rules(SIMPLE), now=L1)
        store.save(root, "b-pub", now=L1)
    assert [s["id"] for s, _ in library.published_by(root, B.upper())] == ["b-pub"]
    assert "a-pub" in [s["id"] for s, _ in library.published_by(root, A)]
    assert not {"a-arch", "a-unsaved", "b-pub"} & {s["id"] for s, _ in library.published_by(root, A)}


def test_another_s_strategy_says_whose_it_is_by_its_wallet(editor_scene):
    """Plan A6, lot 10 (UX-B1 mockups 14 and 16; Vincent, 2026-11-17: the wallet names the author): another account's
    strategy says « by 0xb7b7…b7b7 » on its page, after its trades, and on its Library row, under its state — never the
    operator's catalogue, never the reader's own."""
    import re
    from openinterests.ideas.strategies import library
    from openinterests.ideas.strategies import starting, store
    from openinterests.app import playbook
    root, short = editor_scene.base, profile.short_address(B.lower())
    with af.serving(B):
        store.create(root, ident="b-pub", name="B pub", rules=starting.simple_rules(SIMPLE), now=L1)
        store.save(root, "b-pub", now=L1)
        assert f"by {short}" not in playbook.page_at(root, "watchlist/b-pub/")
    for who in (A, None):
        with af.serving(who):
            sub = re.search(r'<div class="pbsub">(.*?)</div>', playbook.page_at(root, "watchlist/b-pub/")).group(1)
            assert f"4H · Paused · 0 trades · by {short}" in re.sub(r"<[^>]+>", "", sub), sub
    with af.common():
        page = library.page(root)
    row = re.search(r'<div class="slr" data-sid="b-pub".*?</div>', page).group(0)
    assert f'4H<span class="slby"> · <a href="watchlist/by/{B.lower()}/">by {short}</a></span></small>' in row
    assert page.count(">by ") == 1                                     # the operator's catalogue says no author


def test_after_the_opening_b_makes_runs_and_archives_its_own_through_the_routes_and_nothing_of_a_s(editor_scene):
    """Plan A6, lot 9: through the editor's routes, B's session creates a simple strategy (its own, its id the
    server's), switches it on (observed apart, the order path's register untouched), renames, archives and restores it;
    A's strategy refuses each of B's acts, nothing written; a visitor reads B's page, and a hidden one as none."""
    from openinterests.ideas import activations
    from openinterests.ideas.strategies import store
    s, register = editor_scene, (editor_scene.base / activations.PATH).read_bytes()

    def post(path, body=None, who="B"):
        status, text = _call(s.port, POST, path, cookie=s.cookies[who], body=body or {})
        return status, json.loads(text)
    status, got = post("/api/strategies/anything/simple", {"name": "B own", "fields": SIMPLE, "new": True,
                                                           "active": True})
    assert status == 200, got
    ident = got["id"]
    assert store.owner(s.base, ident) == B.lower() and ident in store.observed(s.base)
    assert post(f"/api/strategies/{ident}/simple", {"name": "B renamed", "fields": SIMPLE})[0] == 200
    assert post(f"/api/strategies/{ident}/unobserve")[0] == 200 and ident not in store.observed(s.base)
    assert post(f"/api/strategies/{ident}/archive")[0] == 200
    assert post(f"/api/strategies/{ident}/restore")[0] == 200
    assert (s.base / activations.PATH).read_bytes() == register
    before = _tree(s.base, but=(s.base / "sessions", af.account_root(s.base, B), s.base / store.ROOT_NAME / ident,
                                s.base / store.ROOT_NAME / store.OBSERVATIONS))
    for verb in ("observe", "unobserve", "archive", "delete", "simple"):
        status, got = post(f"/api/strategies/{s.ident}/{verb}", {"name": "B's", "fields": SIMPLE})
        assert status == 422 and "only its owner" in got["say"], (verb, got)
    assert _tree(s.base, but=(s.base / "sessions", af.account_root(s.base, B), s.base / store.ROOT_NAME / ident,
                              s.base / store.ROOT_NAME / store.OBSERVATIONS)) == before
    page = _call(s.port, GET, f"/api/strategies/page?path=watchlist/{ident}/")
    assert page[0] == 200 and "B renamed" in page[1] and "data-act=" not in page[1]
    assert _call(s.port, GET, f"/api/strategies/page?path=watchlist/{ident}/simple/") == \
        _call(s.port, GET, "/api/strategies/page?path=watchlist/never-was/simple/")


def test_an_archived_strategy_is_its_owner_s_alone_and_a_copy_the_copier_s(editor_scene):
    """Plan A6, lot 5 (amendment 3.3: an archived strategy is its owner's alone; Codex adversarial review of 8ea263f6):
    never in the Library everybody reads nor in another's catalogue; its row given to its owner with its catalogue. A copy
    of another's public strategy is the copier's, its name unique among its own; only the owner archives or deletes."""
    from openinterests.ideas.strategies import editor as ed, starting, store
    from openinterests.ideas.strategies import library
    from openinterests.app import playbook
    root, e = editor_scene.base, ed.Editor(editor_scene.base, clock=lambda: 1791400000.0)
    with af.serving(A):
        store.create(root, ident="a-arch", name="A archived", rules=starting.simple_rules(SIMPLE), now=L1)
        store.save(root, "a-arch", now=L1)
        store.create(root, ident="a-pub", name="A public", rules=starting.simple_rules(SIMPLE), now=L1)
        store.save(root, "a-pub", now=L1)
        store.archive(root, "a-arch", now=L1)
    with af.common():
        assert "a-arch" not in library.page(root) and "a-arch" not in playbook.page_at(root, "watchlist/library/")
    for cookie in (editor_scene.cookies["B"], None):
        assert "a-arch" not in _call(editor_scene.port, GET, "/api/strategies/page?path=watchlist/library/",
                                     cookie=cookie)[1]
    assert "a-arch" not in _call(editor_scene.port, GET, "/api/strategies", cookie=editor_scene.cookies["B"])[1]
    got = json.loads(_call(editor_scene.port, GET, "/api/strategies", cookie=editor_scene.cookies["A"])[1])
    assert 'data-sid="a-arch"' in got["rows"]["archived"]
    with af.serving(B):
        copy = e.simple("a-pub", {"name": store.copy_name(root, "a-pub"), "fields": SIMPLE, "new": True})
        assert store.owner(root, copy["id"]) == B.lower() and copy["name"] == "A public (copy)"
        assert store.copy_name(root, "a-pub") == "A public (copy 2)"
        for act in (lambda: store.archive(root, "a-pub", now=L1), lambda: store.delete(root, "a-pub", now=L1,
                                                                                       history=library.history(root, "a-pub"))):
            with pytest.raises(store.StoreRefusal, match="only its owner"):
                act()
        store.archive(root, copy["id"], now=L1)
        assert 'data-sid="a-arch"' not in library.own_rows(root)["archived"]
        assert f'data-sid="{copy["id"]}"' in library.own_rows(root)["archived"]
    with af.serving(A):
        assert copy["id"] not in library.own_rows(root)["archived"] and not store.archived(root, "a-pub")


def test_the_starting_strategies_are_installed_under_the_operator(tmp_path, monkeypatch):
    """Plan A6, lot 1: installed for the operator whichever account the process names — none in « session » mode
    without `operator.json`: refused, and the facts pass says it at ERROR."""
    from openinterests.ideas import activations, trade_ideas as ideas
    from openinterests.ideas.strategies import store
    monkeypatch.setenv(R.MODE_ENV, R.SESSION)
    with pytest.raises(store.StoreRefusal):
        ideas.install(tmp_path, now_iso=L1)
    assert not store.strategies(tmp_path)
    (tmp_path / af.OPERATOR).write_text(json.dumps({"address": B}))
    got = ideas.install(tmp_path, now_iso=L1)
    assert got and {store.owner(tmp_path, i) for i in got} == {store.USER}
    assert set(got) <= set(activations.observed(tmp_path))


def test_an_unsaved_strategy_is_never_in_another_account_s_catalogue(editor_scene):
    """Codex adversarial review of ff222f8c: the catalogue listed every identity — an unsaved strategy's id and name."""
    from openinterests.ideas.strategies import store
    with af.serving(A):
        store.create(editor_scene.base, ident="a-plain-unsaved", name="A plain unsaved", now="2026-11-16T00:00:00.000Z",
                     rules=store.load(editor_scene.base, editor_scene.ident, 6))
    got = _call(editor_scene.port, GET, "/api/strategies", cookie=editor_scene.cookies["B"])[1]
    assert "a-plain-unsaved" not in got and "A plain unsaved" not in got
    got = _call(editor_scene.port, GET, "/api/strategies", cookie=editor_scene.cookies["A"])[1]
    assert "a-plain-unsaved" in got


# -- the static account pages ------------------------------------------------------------------------------------------

@pytest.fixture
def dashboard(tmp_path, desk_scene):
    import functools
    D = _dashboard_module()
    site = tmp_path / "site"
    for p in STATIC + NOW + BY_SESSION + ("/scan-1.html", "/charts/p1-pre.png") + PUBLIC:
        f = site / p.lstrip("/") / ("index.html" if p.endswith("/") else "")
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(f"<!doctype html><p>{A} page of A")
    for p in COMMON:                                    # everybody's: nothing of an account in them (plan A3, lot 2)
        f = site / p.lstrip("/") / ("index.html" if p.endswith("/") else "")
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("<!doctype html><p>everybody's page")
    handler = type("H", (D.Handler,), {"api_port": desk_scene.port, "strategies_port": None})
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(handler, directory=str(site)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield types.SimpleNamespace(port=server.server_address[1], cookies=desk_scene.cookies, D=D, handler=handler)
    server.shutdown()


def _dashboard_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "dashboard_server", Path(__file__).resolve().parents[1] / "scripts" / "machine" / "dashboard_server.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _page(port, path, cookie=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    c.request(GET, path, headers={"Cookie": cookie} if cookie else {})
    r = c.getresponse()
    return r.status, r.read().decode("utf-8", "replace")


@pytest.mark.parametrize("path", STATIC + ("/scan-1.html", "/charts/p1-pre.png"))
def test_each_static_account_page_is_its_account_s_only(dashboard, path):
    """DENY BY DEFAULT: every file of the site but the public ones is the trader's account's — and a strategy's page,
    its Builder, its copy's, nobody's from the minute's file (plan A6, lot 10): the editor's alone."""
    #: THE WATCHLIST OUT OF THE INTERFACE (lot H1, RETRAIT-SURFACES §2): its pages answer 301 to the Home, whoever asks
    if path.startswith("/watchlist/"):
        for who in ("A", "B", None):
            status, text = _page(dashboard.port, path, dashboard.cookies[who])
            assert status == 301 and A not in text, (who, status, text[:200])
        return
    for who, code in (("B", 403), (None, 401)):
        status, text = _page(dashboard.port, path, dashboard.cookies[who])
        assert status == code and A not in text, (who, status, text[:200])
    status, text = _page(dashboard.port, path, dashboard.cookies["A"])
    assert status == 200 and A in text


@pytest.mark.parametrize("path", ("/watchlist/momentum-breakout-swing/", "/watchlist/%6domentum-breakout-swing/",
                                  "/watchlist/momentum-breakout-swing/SIMPLE/", "/WATCHLIST/momentum-breakout-swing/", "/watchlist/momentum-breakout-swing/duplicate/index.html",
                                  "//watchlist/./momentum-breakout-swing/", "/watchlist/%6eever-was/"))
def test_a_strategy_page_is_never_the_minute_s_file_in_session_mode_whoever_asks_in_whatever_form(dashboard, path):
    """Codex adversarial review of lot 10: the trader's session got the minute's file of a strategy the editor would
    answer as none (archived or deleted since the render) — the editor down, or the address escaped past its relay."""
    status, text = _page(dashboard.port, path, dashboard.cookies["A"])
    #: THE HOME'S 301 SINCE LOT H1 (RETRAIT-SURFACES §2), before any file, account or strategy is looked up
    assert status == 301 and A not in text, (status, text[:200])
    #: A FILE THERE OR NOT, THE SAME ANSWER (Codex adversarial review of 2d089d1e): never whether one existed
    assert _page(dashboard.port, "/watchlist/%6eever-was/", dashboard.cookies["A"]) == (status, text)


@pytest.mark.parametrize("path", ("../watchlist/momentum-breakout-swing/", "%2e%2e/watchlist/momentum-breakout-swing/",
                                  "watchlist/momentum-breakout-swing/", "/x/../watchlist/momentum-breakout-swing/",
                                  "/strategies%2fmomentum-breakout-swing/", "//watchlist//momentum-breakout-swing//",
                                  "/%2e%2e/watchlist/momentum-breakout-swing/simple/"))
def test_a_hostile_address_of_a_strategy_page_is_never_its_minute_s_file(dashboard, path):
    """The coordinator's security finding on 1600495c: the address was judged by its own normalisation, the file served
    by the server's (`translate_path`) — a target such as `../watchlist/<id>/` was judged no strategy's and served its
    file. Judged on the file it is served: never the minute's file of a strategy's page, a target without its `/`
    refused."""
    status, text = _page(dashboard.port, path, dashboard.cookies["A"])
    assert status != 200 and A not in text, (status, text[:200])


#: THE ONE ACCOUNT PAGE ASKED IN EVERY FORM A SERVER RESOLVES TO THE SAME FILE (security review of 93c136a0): doubled,
#: dotted and climbing segments, a letter or a slash escaped, the query — and the letters' case, which this Mac's disk
#: ignores
BYPASSES = ("//portfolio/", "/./portfolio/", "/x/../portfolio/", "/%70ortfolio/", "/portfolio%2Findex.html",
            "/portfolio/./journal/", "//trade/12/", "/%74rade-p1.html", "/portfolio/?x=/index.html",
            "/PORTFOLIO/", "/Portfolio/Journal/", "/oi.css/../portfolio/")
#: THE PUBLIC FILES, of no account: the style, the script, the chart's library (a visitor's asset page draws its chart:
#: without it the page's script stopped at « oiTimeframes is not defined », no ticket, 2026-11-18), the search palette's
#: markets — and the common pages
PUBLIC = ("/oi.css", "/oi.js", "/lwc.js", "/search.json")
COMMON = ("/markets/", "/search.html", "/home/")


@pytest.mark.parametrize("path", BYPASSES)
def test_an_account_page_asked_in_another_form_is_refused_without_its_session(dashboard, path):
    """Without a session, refused; with B's, never A's file — refused, or B's own page (`BY_SESSION`), or none."""
    status, text = _page(dashboard.port, path)
    assert status == 401 and A not in text, (path, status, text[:200])
    status, text = _page(dashboard.port, path, dashboard.cookies["B"])
    assert status in (403, 200, 404, 503) and A not in text and "page of A" not in text, (path, status, text[:200])


def test_a_public_name_linked_to_an_account_page_is_judged_as_that_page(dashboard, tmp_path):
    """Codex adversarial review of 2233b3cb: the file served follows a symbolic link; a public name linked to an account
    page, or to a file outside the site, is judged as what it reaches — never public."""
    import os
    site = tmp_path / "site"
    outside = tmp_path / "outside.html"
    outside.write_text(f"<p>{A}")
    #: (a page the trader's alone: Portfolio is every account's own since the Testnet switch's lot P2)
    for name, target in (("oi.css", site / "profile" / "notifications" / "index.html"), ("search.json", outside)):
        (site / name).unlink()
        os.symlink(target, site / name)
        for who, code in (("B", 403), (None, 401)):
            status, text = _page(dashboard.port, "/" + name, dashboard.cookies[who])
            assert status == code and A not in text, (name, who, status)
    assert _page(dashboard.port, "/oi.js")[0] == 200


def test_a_head_request_says_nothing_of_an_account_page(dashboard):
    """HEAD is answered by the base class beside GET: its length and its date are an account page's too."""
    for who in ("B", None):
        c = http.client.HTTPConnection("127.0.0.1", dashboard.port, timeout=20)
        c.request("HEAD", "/portfolio/", headers={"Cookie": dashboard.cookies[who]} if who else {})
        r = c.getresponse()
        assert r.status != 200 and r.getheader("Last-Modified") is None


@pytest.mark.parametrize("path", PUBLIC + COMMON + ("//oi.css", "/./oi.js", "/x/../search.json", "/%6Fi.css"))
def test_a_public_page_is_served_without_a_session_in_any_form(dashboard, path):
    assert _page(dashboard.port, path)[0] == 200


@pytest.mark.parametrize("path", COMMON)
def test_a_common_page_is_revalidated_never_stored_never_a_cookie(dashboard, path):
    """Plan A3, §7: everybody's pages — « no-cache » and 304, never « no-store », never a Set-Cookie."""
    for who in ("A", "B", None):
        c = http.client.HTTPConnection("127.0.0.1", dashboard.port, timeout=20)
        c.request(GET, path, headers={"Cookie": dashboard.cookies[who]} if who else {})
        r = c.getresponse()
        r.read()
        assert r.status == 200 and r.getheader("Cache-Control") == "no-cache" and r.getheader("Set-Cookie") is None


def test_a_page_of_strategies_leads_to_the_home_whatever_the_editor_says(dashboard):
    """Lot H1 (RETRAIT-SURFACES §2): the editor refusing, or down — its page, its owner's Builder, the library answer
    301 to the Home before the editor is asked, nothing of any account's file served."""
    class Refusing(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(401)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"say": "Not signed in."}')

        def log_message(self, *a):
            return
    editor = ThreadingHTTPServer(("127.0.0.1", 0), Refusing)
    threading.Thread(target=editor.serve_forever, daemon=True).start()
    try:
        for port in (editor.server_address[1], 1):         # refusing, then down
            dashboard.handler.strategies_port = port
            for who in ("A", "B", None):
                for path in ("/watchlist/momentum-breakout-swing/", "/watchlist/momentum-breakout-swing/simple/",
                             "/watchlist/library/"):
                    status, text = _page(dashboard.port, path, dashboard.cookies[who])
                    assert status == 301 and A not in text, (port, who, path, status)
    finally:
        editor.shutdown()


def test_a_common_page_stays_served_and_single_mode_asks_nothing(dashboard, monkeypatch):
    assert _page(dashboard.port, "/oi.css")[0] == 200
    monkeypatch.setenv(R.MODE_ENV, R.SINGLE)
    dashboard.handler.api_port = 1                          # the desk unreachable: a static page needs it not
    assert _page(dashboard.port, "/portfolio/")[0] == 200


def test_a_desk_in_single_mode_never_vouches_for_a_session_mode_dashboard(dashboard, monkeypatch):
    """Codex adversarial review of aa3c993d: two processes, two settings — a dashboard in « session » mode and its desk
    left in « single » mode answered 204 to everyone. The desk vouches for an account page only in « session » mode."""
    monkeypatch.setattr(R, "mode", lambda: R.SINGLE)        # the desk's process only: the dashboard reads its own
    for who in ("B", None, "A"):
        status, text = _page(dashboard.port, "/portfolio/", dashboard.cookies[who])
        assert status != 200 and A not in text, (who, status)


def test_the_desk_itself_vouches_for_no_account_page_outside_session_mode(desk_scene, monkeypatch):
    """The test above goes through the dashboard, whose mode header the desk refuses first (`request.ask`, 409): the
    desk's own refusal is never reached there, and the campaign on 3034d953 let « a desk in single mode vouches for a
    session-mode dashboard's account pages » survive. Asked directly — no mode said, or « single » said by a dashboard
    in the same mode — a desk in « single » mode still never answers the 204 that vouches for an account's pages."""
    monkeypatch.setattr(R, "mode", lambda: R.SINGLE)
    for extra in ({}, {R.MODE_HEADER: R.SINGLE}):
        for who in ("A", "B", None):
            status, _ = _call(desk_scene.port, GET, W.PAGES_PATH, cookie=desk_scene.cookies[who], extra=extra)
            assert status == 409, (extra, who, status)


def test_a_session_dashboard_never_forwards_to_a_desk_in_another_mode(dashboard, desk_scene, monkeypatch):
    """Codex adversarial review of 0e99963f: Risk, an asset's page and every /api/ route were forwarded to a desk left in
    « single » mode, which answers — and writes for — the configured account whoever asks. The dashboard says its mode
    on every forward; a desk in another mode refuses before anything is read or written."""
    monkeypatch.setattr(R, "mode", lambda: R.SINGLE)        # the desk's process only
    profile_a = (af.account_root(desk_scene.tn.sc.root, A) / "profile.json").read_text()
    for who in ("B", None):
        for path in ("/portfolio/risk/", "/asset/coina/", f"/api/state?plan={desk_scene.pid}", "/api/markets/facts"):
            status, text = _page(dashboard.port, path, dashboard.cookies[who])
            assert status == 409 and A not in text and desk_scene.pid not in text, (who, path, status)
        c = http.client.HTTPConnection("127.0.0.1", dashboard.port, timeout=20)
        c.request(POST, W.ALLOCATED_PATH, body=json.dumps({"amount": "1"}),
                  headers={W.HEADER: "1", "Content-Type": "application/json",
                           **({"Cookie": dashboard.cookies[who]} if who else {})})
        assert c.getresponse().status == 409
    assert (af.account_root(desk_scene.tn.sc.root, A) / "profile.json").read_text() == profile_a
    #: and a page sent to the desk directly with another mode than its own is refused as well
    assert _call(desk_scene.port, GET, f"{W.STATE_PATH}?plan={desk_scene.pid}")[0] == 200
    c = http.client.HTTPConnection("127.0.0.1", desk_scene.port, timeout=20)
    c.request(GET, f"{W.STATE_PATH}?plan={desk_scene.pid}", headers={R.MODE_HEADER: R.SESSION})
    assert c.getresponse().status == 409


def test_an_editor_in_another_mode_refuses_what_the_dashboard_forwards(editor_scene, monkeypatch):
    monkeypatch.setattr(R, "mode", lambda: R.SINGLE)
    for method, path in ((GET, "/api/strategies/page?path=watchlist/library/"),
                         (POST, f"/api/strategies/{editor_scene.ident}/archive")):
        c = http.client.HTTPConnection("127.0.0.1", editor_scene.port, timeout=20)
        c.request(method, path, body="{}" if method == POST else None,
                  headers={R.MODE_HEADER: R.SESSION, W.HEADER: "1", "Content-Type": "application/json"})
        r = c.getresponse()
        assert r.status == 409 and A not in r.read().decode()


@pytest.mark.parametrize("path", NOW)
def test_an_account_page_rendered_now_has_no_static_fallback_without_the_desk_in_session_mode(dashboard, path):
    dashboard.handler.api_port = 1                          # the desk down
    for who in ("A", "B", None):
        status, text = _page(dashboard.port, path, dashboard.cookies[who])
        assert status in (502, 503) and A not in text
    assert _page(dashboard.port, "/portfolio/", dashboard.cookies["A"])[0] == 503


@pytest.mark.parametrize("path", BY_SESSION + ("//portfolio/", "/%70ortfolio/", "/PORTFOLIO/", "/Portfolio/Journal/",
                                               "/portfolio/./journal/", "//trade/12/", "/trade/99/", "/trade/12-eth/"))
def test_portfolio_its_journal_and_a_trade_page_are_each_account_s_own(dashboard, path):
    """TESTNET SWITCH, LOT P2 (amendment 3.3 point 5): B, signed in, gets its own Portfolio and Journal, rendered now —
    its chip, nothing of A —, and no trade page of A's, there or not (the same answer); A, the trader's session, the
    minute's file as before; nobody, the Connect window."""
    status, text = _page(dashboard.port, path, dashboard.cookies["B"])
    assert "page of A" not in text and not [m for m in _marks_of_a() if m in text], (status, text[:300])
    if "trade" in path:
        assert (status, text) == _page(dashboard.port, "/trade/99/", dashboard.cookies["B"]) and status == 404
    else:
        assert status == 200 and profile.short_address(B) in text, (status, text[:300])
    assert _page(dashboard.port, path)[0] == 401
    if path in BY_SESSION:
        assert _page(dashboard.port, path, dashboard.cookies["A"]) == (200, f"<!doctype html><p>{A} page of A")


@pytest.mark.parametrize("path", BY_SESSION)
def test_another_account_s_page_by_session_is_never_the_minute_s_file_without_the_desk(dashboard, path):
    dashboard.handler.api_port = 1                          # the desk down
    for who in ("A", "B", None):
        status, text = _page(dashboard.port, path, dashboard.cookies[who])
        assert status == 503 and A not in text, (who, status)


@pytest.mark.parametrize("which", ("portfolio", "journal"))
def test_b_s_portfolio_asked_of_the_desk_gives_nothing_of_a_and_writes_only_b_s(desk_scene, which):
    s = desk_scene
    from openinterests.execution import network
    but = (s.base / "sessions", af.account_root(s.tn.sc.root, B), s.tn.sc.root / "reads",
           s.base / "reads")
    before = _tree(s.base, but=but)
    status, text = _call(s.port, GET, f"{W.ACCOUNT_PAGE_PATH}?which={which}", cookie=s.cookies["B"])
    assert status == 200 and not [m for m in _marks_of_a() + (s.pid,) if m in text], text[:400]
    assert _tree(s.base, but=but) == before
    assert _call(s.port, GET, f"{W.ACCOUNT_PAGE_PATH}?which={which}")[0] == 401


#: OTHER SPELLINGS OF THEM: escaped letters, doubled slashes, dotted segments, the letters' case
NOW_SPELLED = ("/portfolio/%73ettings/index.html", "/portfolio/settings//index.html", "//portfolio/settings/",
               "/portfolio/./settings/", "/portfolio/risk//set/", "/portfolio/%72isk/", "/PORTFOLIO/Settings/index.html")


@pytest.mark.parametrize("path", NOW_SPELLED)
def test_an_account_page_rendered_now_asked_in_another_form_is_never_the_minute_s_file(dashboard, desk_scene, path):
    """Codex adversarial reviews of 9ee46678 and 6610e835: `/portfolio/%73ettings/index.html`, `/PORTFOLIO/SETTINGS/`
    missed the address and reached the minute's file — rendered for the trader, its Notifications row whoever the
    operator is — for the trader's session. Judged on the file the server resolves: the desk's page for the request's
    account, or nothing."""
    (desk_scene.tn.sc.root / af.OPERATOR).write_text(json.dumps({"address": B}))   # the trader is not the operator
    for who in ("A", "B"):
        status, text = _page(dashboard.port, path, dashboard.cookies[who])
        assert status == 200 and "page of A" not in text, (who, status, text[:200])
    status, text = _page(dashboard.port, path)
    assert status == 401 and A not in text
    dashboard.handler.api_port = 1                          # the desk down: never the minute's file
    for who in ("A", "B", None):
        status, text = _page(dashboard.port, path, dashboard.cookies[who])
        assert status in (502, 503) and "page of A" not in text, (who, status)


def test_settings_is_each_account_s_own_rendered_now_by_its_session(dashboard, desk_scene):
    """AMENDMENT 3.3 POINT 5 (« Settings et Notifications d'abord »): Settings is every account's, rendered by the desk
    for the request's session — never the minute's file, rendered for the trader's; its « Notifications › » row every
    signed-in account's (spotting story 7.4, SP-REQ-49; the mandate's « no notification to the beta's users » lifted
    for watchlist alerts on 2026-12-21). B, signed in, gets its own; nobody, the Connect window."""
    status, text = _page(dashboard.port, "/portfolio/settings/", dashboard.cookies["B"])
    assert status == 200 and "page of A" not in text, (status, text[:200])
    assert not [m for m in _marks_of_a() if m in text] and 'class="arow" href="profile/notifications/"' in text
    assert profile.short_address(B) in text                             # its own account's frame
    status, text = _page(dashboard.port, "/portfolio/settings/")
    assert status == 401 and A not in text
    status, text = _page(dashboard.port, "/portfolio/settings/", dashboard.cookies["A"])
    assert status == 200 and "page of A" not in text and 'href="profile/notifications/"' in text


def test_b_s_settings_asked_of_the_desk_gives_nothing_of_a_and_writes_nothing(desk_scene):
    s = desk_scene
    from openinterests.execution import network
    but = (s.base / "sessions", af.account_root(s.tn.sc.root, B), s.tn.sc.root / "reads",
           s.base / "reads")
    before = _tree(s.base, but=but)
    status, text = _call(s.port, GET, f"{W.RISK_PAGE_PATH}?which=settings", cookie=s.cookies["B"])
    assert status == 200 and not [m for m in _marks_of_a() if m in text], text[:400]
    assert 'class="arow" href="profile/notifications/"' in text                         # its own row (story 7.4)
    assert _call(s.port, GET, f"{W.RISK_PAGE_PATH}?which=settings")[0] == 401
    assert _tree(s.base, but=but) == before


def test_settings_says_a_session_s_trading_and_its_three_gestures_under_the_enforced_policy(desk_scene):
    """UX-B1 MOCKUP 12 (trading plan, lot L6): B, trading by its browser's signature, reads its agent's end with
    « Renew », « Disable trading », « Revoke » and « Withdraw on Hyperliquid »; its agent ended, « Not enabled » and
    « Enable ». A, the trader's account, nothing of an agent. The pages that
    sign — Settings, the asset's — are served with their policy enforced; Risk is not."""
    s, t = desk_scene, desk_scene.tn.sc.service.web.trading
    until = t._ms() + 86_400_000 * 40
    t._state(B).set_agent({"address": "0x" + "c3" * 20, "valid_until": until})
    t.hl.agents = [{"name": "openinterests", "address": "0x" + "c3" * 20, "validUntil": until}]
    status, text, r = _call(s.port, GET, f"{W.RISK_PAGE_PATH}?which=settings", cookie=s.cookies["B"], full=True)
    rows = [x for x in ("<b>Trading</b><small>Enabled until ", 'data-oi-renew="Trading renewed">Renew<',
                        "<b>Disable trading</b><small>Signs you out</small>", "data-oi-disable>Disable<",
                        'href="https://app.hyperliquid-testnet.xyz/API"', "Revoke on Hyperliquid",
                        'href="https://app.hyperliquid-testnet.xyz/portfolio"', "Withdraw on Hyperliquid") if x in text]
    assert status == 200 and len(rows) == 8, rows
    #: « SIGN OUT » IS THE ACCOUNT MENU'S ALONE (framing 107)
    assert text.count("data-oi-signout") == 1 and f'data-oi-signout data-account="{B}" data-close>' in text and "This browser" not in text
    assert "script-src 'self' 'unsafe-hashes' 'sha256-" in r.getheader("Content-Security-Policy")
    assert "frame-src 'self' http://localhost:8785" in r.getheader("Content-Security-Policy")
    #: REVOKED AT HYPERLIQUID: not enabled, what is recorded untouched (`relay.agent_listed`)
    t.hl.agents = []
    t._listings.clear()                                             # kept five minutes (`test_orders_relay`)
    text = _call(s.port, GET, f"{W.RISK_PAGE_PATH}?which=settings", cookie=s.cookies["B"])[1]
    assert '<b>Trading</b><small>Not enabled</small>' in text and "Disable trading" not in text and t._state(B).agent()["valid_until"] == until
    t._state(B).set_agent({"address": "0x" + "c3" * 20, "valid_until": t._ms() - 1})
    text = _call(s.port, GET, f"{W.RISK_PAGE_PATH}?which=settings", cookie=s.cookies["B"])[1]
    assert "Enabled until" not in text and "Disable trading" not in text and "Revoke on Hyperliquid" in text
    assert '<b>Trading</b><small>Not enabled</small>' in text and 'data-oi-renew="Trading enabled">Enable<' in text
    text = _call(s.port, GET, f"{W.RISK_PAGE_PATH}?which=settings", cookie=s.cookies["A"])[1]
    assert "Revoke" not in text and "<b>Trading</b>" not in text and "Withdraw on Hyperliquid" in text
    risk = _call(s.port, GET, f"{W.RISK_PAGE_PATH}?which=risk", cookie=s.cookies["B"], full=True)[2]
    assert risk.getheader("Content-Security-Policy") is None
    from openinterests.market import capture
    capture.append(s.tn.sc.root, {"t_ms": s.tn.sc.t * 1000 - 60_000,
                                  "ctx": {"COINA": ["1000", "3.45", "3.45", "0.00001", "100000"]}})
    status, page, r = _call(s.port, GET, f"{W.ASSET_PAGE_PATH}?slug=coina", cookie=s.cookies["B"], full=True)
    assert status == 200 and "'sha256-" in r.getheader("Content-Security-Policy")


def test_a_route_the_table_does_not_name_is_not_found(desk_scene, monkeypatch):
    """Fail closed: a route dispatched in the code but missing from the table is answered by no one."""
    monkeypatch.delitem(W.ROUTES, (GET, W.STATE_PATH))
    assert _call(desk_scene.port, GET, f"{W.STATE_PATH}?plan={desk_scene.pid}", cookie=desk_scene.cookies["A"])[0] == 404


def test_a_request_naming_no_account_is_never_given_the_trader_s(tmp_path):
    from openinterests.execution import network
    (tmp_path / network.current()).mkdir(parents=True)
    (tmp_path / network.current() / "state.json").write_text(json.dumps({"account": A}))
    assert af.asking(tmp_path) == A                         # the process's own call: the configured account
    with af.serving(None):
        assert af.asking(tmp_path) is None
    with af.serving(B):
        assert af.asking(tmp_path) == B


def test_the_dashboard_reads_the_seam_s_mode_variable():
    D = _dashboard_module()
    assert (D.MODE_ENV, D.SESSION, D.PAGES_PATH) == (R.MODE_ENV, R.SESSION, W.PAGES_PATH)


@pytest.mark.parametrize("mode", ("sessions", "Session", "on"))
def test_a_mode_misspelled_is_never_single_for_the_dashboard(dashboard, monkeypatch, mode):
    """Codex adversarial review of 337dc5fb: `sessions` read as « not session » served every static file to anyone,
    while the desk refused to start on it. The dashboard refuses to start, and no page is served under it."""
    monkeypatch.setenv(R.MODE_ENV, mode)

    def started(*_a, **_k):
        raise AssertionError("the dashboard started")
    monkeypatch.setattr(dashboard.D, "ThreadingHTTPServer", started)
    #: AND THE CLASS `main` STARTS (#1444 gave it its own, `Server`, for its backlog): stubbing only its base let a
    #: dashboard that did start serve forever on port 0 — the campaign on 3034d953 stopped there, past its 900 s, on
    #: « a misspelled account mode serves the dashboard as single », instead of killing it
    monkeypatch.setattr(dashboard.D, "Server", started)
    with pytest.raises(ValueError):
        dashboard.D.main(["--directory", "x", "--port", "0"])
    for path in ("/portfolio/", "/portfolio/risk/"):
        try:
            status, text = _page(dashboard.port, path)
        except (http.client.HTTPException, OSError):
            continue                                        # the connection closed: nothing served
        assert status != 200 and A not in text, (path, status)
    with pytest.raises(ValueError):
        R.mode()
    monkeypatch.delenv(R.MODE_ENV)
    assert R.mode() == R.SINGLE and dashboard.D._mode() == R.SINGLE


def test_an_owner_s_draft_is_never_said_to_another_account(editor_scene):
    s = editor_scene
    edit = {"op": "set", "index": 1, "values": ["50", "75"]}
    assert _call(s.port, POST, f"/api/strategies/{s.ident}/edit", cookie=s.cookies["A"], body=edit)[0] == 200

    def drafts(who):
        got = json.loads(_call(s.port, GET, "/api/strategies", cookie=s.cookies[who])[1])
        return {x["id"]: x["draft"] for x in got["strategies"]}
    assert drafts("A")[s.ident] is True and drafts("B")[s.ident] is False


def test_a_strategy_page_through_the_dashboard_is_rendered_for_the_request_s_account(editor_scene):
    """The dashboard asks the editor for a page of Strategies with the request's session: the page is B's, never the
    minute's file rendered for A."""
    import functools
    D = _dashboard_module()
    site = editor_scene.base / "site"
    (site / "watchlist" / "library").mkdir(parents=True)
    (site / "watchlist" / "library" / "index.html").write_text(f"<!doctype html><p>{A}")
    handler = type("H", (D.Handler,), {"api_port": 1, "strategies_port": editor_scene.port})
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(handler, directory=str(site)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        #: THE LIBRARY OUT OF THE INTERFACE (lot H1): 301 to the Home; the editor's own page route, through the
        #: dashboard's API relay, still renders it for nobody — no chip, B's comes by its part
        status, text = _page(server.server_address[1], "/watchlist/library/", editor_scene.cookies["B"])
        assert status == 301 and A not in text
        status, text = _page(server.server_address[1], "/api/strategies/page?path=/watchlist/library/",
                             editor_scene.cookies["B"])
        assert status == 200 and "data-oi-chip" in text and A not in text and profile.short_address(B) not in text
    finally:
        server.shutdown()


def test_a_request_naming_no_account_is_never_the_trader_s_in_session_mode(tmp_path, monkeypatch):
    """FAILING CLOSED (plan A2, lot L3): in « session » mode only the configured account is the trader's — a request
    naming none is nobody's, never the trader's. `Desk._signed()` reads it for a visitor: taken for the trader's, a
    visitor would be served the trader's path. The campaign on 3034d953 let « a request naming no account is taken
    for the trader's (fails open) » survive: no test asked it."""
    from openinterests.execution import network
    (tmp_path / network.current()).mkdir(parents=True, exist_ok=True)
    (tmp_path / network.current() / "state.json").write_text(json.dumps({"account": A}))
    monkeypatch.setattr(R, "mode", lambda: R.SESSION)
    monkeypatch.setattr(R, "_no_trader_said", lambda: False)
    assert R.is_trader(A, tmp_path) and R.is_trader(A.upper(), tmp_path)
    assert not R.is_trader(None, tmp_path) and not R.is_trader(B, tmp_path)
    monkeypatch.setattr(R, "mode", lambda: R.SINGLE)               # « single » mode: the configured account, always
    assert R.is_trader(None, tmp_path)


def test_an_owner_s_own_strategy_page_reaches_it_through_the_dashboard_with_its_session(editor_scene):
    """The library became everybody's (plan A3, lot 2), so the test above no longer tells whether the dashboard relays
    the request's session to the editor: the campaign on 3034d953 let « a page of Strategies is asked of the editor
    without the request's session » survive. A page only its owner may see does: A's unsaved strategy, asked through
    the dashboard with A's session, is A's page — never refused nor the minute's file for want of the session."""
    import functools
    from openinterests.ideas.strategies import starting, store
    with af.serving(A):
        store.create(editor_scene.base, ident="a-unsaved", name="A unsaved idea",
                     rules=starting.simple_rules(SIMPLE), now=A4)
    D = _dashboard_module()
    site = editor_scene.base / "site"
    (site / "watchlist" / "a-unsaved").mkdir(parents=True)
    (site / "watchlist" / "a-unsaved" / "index.html").write_text("<!doctype html><p>the minute's file")
    handler = type("H", (D.Handler,), {"api_port": 1, "strategies_port": editor_scene.port})
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(handler, directory=str(site)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        #: THE PAGE'S ADDRESS LEADS TO THE HOME SINCE LOT H1; THE DASHBOARD STILL RELAYS THE REQUEST'S SESSION TO THE
        #: EDITOR (its API, and Notifications' page): A's own page asked of the editor through it is A's alone
        status, text = _page(server.server_address[1], "/watchlist/a-unsaved/", editor_scene.cookies["A"])
        assert status == 301 and "A unsaved idea" not in text and "the minute's file" not in text
        ask = "/api/strategies/page?path=/watchlist/a-unsaved/"
        status, text = _page(server.server_address[1], ask, editor_scene.cookies["A"])
        assert status == 200 and "A unsaved idea" in text and "the minute's file" not in text, (status, text[:300])
        status, text = _page(server.server_address[1], ask, editor_scene.cookies["B"])
        assert "A unsaved idea" not in text, (status, text[:300])
    finally:
        server.shutdown()


def test_an_owner_s_unsaved_strategy_is_never_rendered_for_another_account(editor_scene):
    """Codex adversarial review of 4b18a813: a strategy created and not yet saved — or whose first save failed — has
    only its draft; the library, its page and its copy rendered it for any account. Only its owner sees it."""
    from openinterests.ideas.strategies import starting, store
    fields = {"direction": "short", "unit": "4h", "context": [{"reading": "Short covering", "window": "24h"}],
              "setup": [{"metric": "price_change", "window": "7d", "op": "below", "value": "0"}], "n": "55",
              "entry_pct": "0.5", "r": "3", "candles": "4"}
    store.create(editor_scene.base, ident="a-unsaved", name="A unsaved idea", rules=starting.simple_rules(fields),
                 now="2026-11-16T00:00:00.000Z")
    assert store.versions(editor_scene.base, "a-unsaved") == [] and store.simple(editor_scene.base, "a-unsaved")
    for path in ("watchlist/library/", "watchlist/a-unsaved/", "watchlist/a-unsaved/duplicate/", "watchlist/"):
        status, text = _call(editor_scene.port, GET, f"/api/strategies/page?path={path}", cookie=editor_scene.cookies["B"])
        assert "A unsaved idea" not in text and "a-unsaved" not in text, (path, status)
    assert "a-unsaved" not in _call(editor_scene.port, GET, "/api/strategies", cookie=editor_scene.cookies["B"])[1]
    #: ITS OWNER'S ALONE: never in the library everybody reads (plan A3, lot 2), its row given to A by the editor
    status, text = _call(editor_scene.port, GET, "/api/strategies/page?path=watchlist/library/",
                         cookie=editor_scene.cookies["A"])
    assert status == 200 and "A unsaved idea" not in text
    status, text = _call(editor_scene.port, GET, "/api/strategies", cookie=editor_scene.cookies["A"])
    assert status == 200 and "A unsaved idea" in json.loads(text)["rows"]["library"]
    assert "rows" not in json.loads(_call(editor_scene.port, GET, "/api/strategies", cookie=editor_scene.cookies["B"])[1])


# -- the catalogue and the follow's gate (plan A4, lot 1; mandate §1 ter) -----------------------------------------------
A4 = "2026-11-17T00:00:00.000Z"
SIMPLE = {"direction": "short", "unit": "4h", "context": [{"reading": "Short covering", "window": "24h"}],
          "setup": [{"metric": "price_change", "window": "7d", "op": "below", "value": "0"}], "n": "55",
          "entry_pct": "0.5", "r": "3", "candles": "4"}


@pytest.fixture
def gate_scene(editor_scene):
    """In A's store (the trader's): a strategy never saved, one archived, one saved with a draft, one B followed before A
    archived it, a classic one archived, and one saved by another owner."""
    from openinterests.ideas.strategies import momentum, starting, store
    s = editor_scene

    def made(ident, *, save=True):
        store.create(s.base, ident=ident, name=ident.title(), rules=starting.simple_rules(SIMPLE), now=A4)
        if save:
            store.save(s.base, ident, now=A4)
        return ident
    with af.serving(A):
        cases = {"never saved": made("a-unsaved", save=False), "archived": made("a-archived"),
                 "archived after B followed": made("a-later"), "classic archived": momentum.ID}
        s.drafted, s.other = made("a-drafted"), made("z-other")
        store.archive(s.base, "a-archived", now=A4)
        store.edit(s.base, s.drafted, rules=starting.simple_rules(dict(SIMPLE, n="20")), now=A4)
    for ident, field in ((s.other, {"owner": "someone-else"}), (momentum.ID, {"archived_at": A4})):
        path = s.base / store.ROOT_NAME / ident / "strategy.json"
        path.write_text(json.dumps(dict(json.loads(path.read_text()), **field)))
    assert _call(s.port, POST, "/api/strategies/a-later/follow", cookie=s.cookies["B"])[0] == 200
    with af.serving(A):
        store.archive(s.base, "a-later", now=A4)
    s.cases = cases
    return s


def _told_b(s, ident) -> list:
    """What B's session is told of `ident` — its part, its catalogue, Follow, Unfollow —, the id itself written `<id>`."""
    from openinterests.app import pages
    with af.serving(B):
        part = pages.account_part(s.base, s.base / "approval")["strategies"]
    catalogue = _call(s.port, GET, "/api/strategies", cookie=s.cookies["B"])[1]
    acts = [_call(s.port, POST, f"/api/strategies/{ident}/{v}", cookie=s.cookies["B"]) for v in ("follow", "unfollow")]
    return [ident in part["followed"], ident in part["mine"], ident in catalogue,
            *(str(a).replace(ident, "<id>") for a in acts)]


@pytest.mark.parametrize("case", ["never saved", "archived", "archived after B followed", "classic archived"])
def test_b_is_told_of_a_strategy_it_may_not_follow_what_it_is_told_of_none(gate_scene, case):
    """Fable's review B1: the gate is what is public — saved, not archived — and the account's own; anything else is
    answered as a strategy that does not exist, byte for byte, and leaves B's follows (one archived after B followed
    it included: Unfollow takes it out, said the same)."""
    s, ident = gate_scene, gate_scene.cases[case]
    assert _told_b(s, ident) == _told_b(s, "no-such-strategy")
    kept = af.account_root(s.base, B) / "strategies" / "following.json"
    assert ident not in (json.loads(kept.read_text())["following"] if kept.exists() else [])


def test_b_follows_the_catalogue_saved_with_a_draft_and_another_owner_s(gate_scene):
    s = gate_scene
    for ident in (s.drafted, s.other):
        status, text = _call(s.port, POST, f"/api/strategies/{ident}/follow", cookie=s.cookies["B"])
        assert status == 200 and json.loads(text)["followed"] is True
        assert ident in json.loads(_call(s.port, GET, "/api/strategies", cookie=s.cookies["B"])[1])["library"]


def test_library_lists_the_simple_public_strategies_of_every_owner(gate_scene):
    """Fable's review I4: Library, everybody's, is the simple public strategies, on their latest saved version."""
    from openinterests.app import idea_list
    from openinterests.ideas.strategies import library
    from openinterests.ideas.strategies import store
    s = gate_scene
    with af.serving(None):
        published = {x["id"] for x, _ in library.published(s.base)}
    assert {s.drafted, s.other} <= published and not published & set(s.cases.values())
    for who in (A, B, None):
        with af.serving(who):
            assert {i for i in idea_list.public(s.base) if store.simple(s.base, i)} == published


def test_nothing_a_does_makes_b_follow(editor_scene):
    """Mandate §1 ter, point 2: a strategy created, saved and put in service by another is followed by nobody."""
    from openinterests.app import idea_list
    from openinterests.ideas.strategies import starting, store
    s = editor_scene
    with af.serving(A):
        store.create(s.base, ident="a-new", name="A new", rules=starting.simple_rules(SIMPLE), now=A4)
        store.save(s.base, "a-new", now=A4)
        store.observe(s.base, "a-new", now=A4)
        assert "a-new" in store.observed(s.base)
    with af.serving(B):
        assert idea_list.following(s.base) == set()


# -- the sign-in's routes (plan A5, lot L1) -----------------------------------------------------------------------------

@pytest.fixture
def signin_scene(tmp_path, monkeypatch):
    cookies = _sessions(tmp_path, monkeypatch)
    desk = _bare_desk(tmp_path)
    desk.signin = TableSignIn(ORIGIN)                       # test code, in its own process (plan A5 §8, I3)
    server = W.serve(desk, 0)
    yield types.SimpleNamespace(port=server.server_address[1], table=desk.signin, cookies=cookies)
    server.shutdown()


def _me(port, cookie=None):
    return json.loads(_call(port, GET, AR.ME_PATH, cookie=cookie)[1])["address"]


def test_verify_opens_a_session_only_for_the_signer_of_the_challenge_it_issued(signin_scene):
    s = signin_scene
    first = _signed(s.port, s.table, A)
    status, text, r = _call(s.port, POST, AR.VERIFY_PATH, body=first, full=True)
    cookie = r.getheader("Set-Cookie")
    assert status == 200 and json.loads(text) == {"address": A.lower()}
    assert cookie.startswith(S.COOKIE_NAME + "=") and set(S.COOKIE_ATTRIBUTES) <= set(cookie.split("; "))
    assert _me(s.port, cookie.split(";")[0]) == A.lower() and _me(s.port) is None
    #: the address posted proves nothing: A's challenge signed by B, altered, replayed, made up — no session, no cookie
    good = _signed(s.port, s.table, A)
    altered = {**good, "message": good["message"].replace("Sign in", "Sign  in")}
    for body in (_signed(s.port, s.table, A, by=B), altered, first, {"message": "x", "signature": "0x00"}):
        status, text, r = _call(s.port, POST, AR.VERIFY_PATH, body=body, full=True)
        assert status == 401 and r.getheader("Set-Cookie") is None and A.lower() not in text


def test_the_session_a_request_presents_at_verify_is_closed_first(signin_scene):
    s = signin_scene
    status, _, r = _call(s.port, POST, AR.VERIFY_PATH, cookie=s.cookies["A"], body=_signed(s.port, s.table, B), full=True)
    assert status == 200 and r.getheader("Set-Cookie").split(";")[0] != s.cookies["A"]
    assert _me(s.port, s.cookies["A"]) is None
    #: refused, the session presented is closed all the same
    assert _call(s.port, POST, AR.VERIFY_PATH, cookie=s.cookies["B"], body={"message": "x"})[0] == 401
    assert _me(s.port, s.cookies["B"]) is None


def test_a_stale_sign_out_for_another_address_closes_nothing(signin_scene):
    """B1: a tab left on A posts « sign out A » after another tab opened B's session: B's stays, 409 says it."""
    s = signin_scene
    status, text, r = _call(s.port, POST, AR.SIGNOUT_PATH, cookie=s.cookies["B"], body={"address": A}, full=True)
    assert status == 409 and json.loads(text) == {"address": B} and r.getheader("Set-Cookie") is None
    assert _me(s.port, s.cookies["B"]) == B
    assert _call(s.port, POST, AR.SIGNOUT_PATH, cookie=s.cookies["B"], body={"address": "B"})[0] == 400
    status, _, r = _call(s.port, POST, AR.SIGNOUT_PATH, cookie=s.cookies["B"], body={"address": "0x" + B[2:].upper()},
                         full=True)
    #: ENDED ON THE SERVER, THE COOKIE LEFT AS IT IS (Codex adversarial review of 727099f6): a sign-out answer arriving
    #: after another tab's verify would otherwise delete the newer session's cookie; a closed token is nobody
    assert status == 204 and r.getheader("Set-Cookie") is None and _me(s.port, s.cookies["B"]) is None
    assert _me(s.port, s.cookies["A"]) == A.lower()        # another browser's session: never closed here
    assert _call(s.port, POST, AR.SIGNOUT_PATH, body={"address": A})[0] == 204


def test_a_sign_out_never_says_ended_what_it_did_not_end(signin_scene):
    """Security review of 727099f6: two session cookies, or a store that cannot be read, answered 204 with no session
    ended. 204 only when the session presented for the address shown is closed, or none was presented."""
    import os
    s = signin_scene
    status, _, r = _call(s.port, POST, AR.SIGNOUT_PATH, cookie=f"{s.cookies['A']}; {s.cookies['B']}",
                         body={"address": A}, full=True)
    assert status == 400 and r.getheader("Set-Cookie") is None and _me(s.port, s.cookies["A"]) == A.lower()
    store = Path(os.environ[R.STORE_ENV])
    kept = store.read_text()
    store.write_text("{not json")
    status, _, r = _call(s.port, POST, AR.SIGNOUT_PATH, cookie=s.cookies["A"], body={"address": A}, full=True)
    assert status == 503 and r.getheader("Set-Cookie") is None
    store.write_text(kept)
    assert _me(s.port, s.cookies["A"]) == A.lower()


# -- paused, not closed (Vincent, 2026-11-19): a sign-out pauses this browser's session; the wallet connected again with
# -- its address resumes it, no signature; another address signs; « Disable trading » closes -------------------------

def _resume(s, cookie, address, chain=421614, **kw):
    return _call(s.port, POST, AR.RESUME_PATH, cookie=cookie, body={"address": address, "chainId": chain}, full=True, **kw)


def test_a_sign_out_pauses_the_session_and_the_same_address_resumes_it_without_a_signature(signin_scene):
    s = signin_scene
    assert _call(s.port, POST, AR.SIGNOUT_PATH, cookie=s.cookies["A"], body={"address": A})[0] == 204
    assert _me(s.port, s.cookies["A"]) is None
    #: paused: every account's route answers as signed out
    assert _call(s.port, GET, W.RISK_PAGE_PATH + "?which=risk", cookie=s.cookies["A"])[0] == 401
    status, text, r = _resume(s, s.cookies["A"], "0x" + A[2:].upper())
    assert status == 200 and json.loads(text) == {"address": A.lower()} and r.getheader("Set-Cookie") is None
    assert _me(s.port, s.cookies["A"]) == A.lower()
    assert _call(s.port, GET, W.RISK_PAGE_PATH + "?which=risk", cookie=s.cookies["A"])[0] != 401


def test_a_paused_session_is_resumed_only_to_its_own_address_and_chain_with_its_cookie(signin_scene):
    s = signin_scene
    _call(s.port, POST, AR.SIGNOUT_PATH, cookie=s.cookies["A"], body={"address": A})
    for cookie, who, chain in ((s.cookies["A"], B, 421614), (s.cookies["A"], A, 1), (None, A, 421614),
                               (s.cookies["B"], A, 421614), (S.COOKIE_NAME + "=forged", A, 421614)):
        status, text, r = _resume(s, cookie, who, chain)
        assert status == 401 and A.lower() not in text.lower() and r.getheader("Set-Cookie") is None, (who, chain)
    assert _me(s.port, s.cookies["A"]) is None and _me(s.port, s.cookies["B"]) == B
    for body in ({"address": "me", "chainId": 421614}, {"address": A, "chainId": "421614"}, {"address": A}):
        assert _call(s.port, POST, AR.RESUME_PATH, cookie=s.cookies["A"], body=body)[0] in (400, 401)
    assert _resume(s, f"{s.cookies['A']}; {s.cookies['B']}", A)[0] == 400
    assert _me(s.port, s.cookies["A"]) is None
    assert _resume(s, s.cookies["A"], A)[0] == 200


def test_another_address_signs_in_and_its_sign_in_closes_the_paused_session(signin_scene):
    s = signin_scene
    _call(s.port, POST, AR.SIGNOUT_PATH, cookie=s.cookies["A"], body={"address": A})
    status, _, r = _call(s.port, POST, AR.VERIFY_PATH, cookie=s.cookies["A"], body=_signed(s.port, s.table, B), full=True)
    assert status == 200 and r.getheader("Set-Cookie")
    assert _resume(s, s.cookies["A"], A)[0] == 401                     # replaced: the next connection of A signs


def test_a_paused_session_never_tells_its_address_to_a_sign_out_of_another(signin_scene):
    """A stale tab's sign-out says 409 with the live session's address — never a paused one's: the address to resume."""
    s = signin_scene
    _call(s.port, POST, AR.SIGNOUT_PATH, cookie=s.cookies["B"], body={"address": B})
    status, text = _call(s.port, POST, AR.SIGNOUT_PATH, cookie=s.cookies["B"], body={"address": A})
    assert status == 204 and B.lower() not in text.lower()
    assert _resume(s, s.cookies["B"], B)[0] == 200


def test_disable_trading_s_sign_out_closes_the_session_for_good(signin_scene):
    s = signin_scene
    assert _call(s.port, POST, AR.SIGNOUT_PATH, cookie=s.cookies["A"], body={"address": A, "close": True})[0] == 204
    assert _me(s.port, s.cookies["A"]) is None and _resume(s, s.cookies["A"], A)[0] == 401
    _call(s.port, POST, AR.SIGNOUT_PATH, cookie=s.cookies["B"], body={"address": B})
    assert _call(s.port, POST, AR.SIGNOUT_PATH, cookie=s.cookies["B"], body={"address": B, "close": True})[0] == 204
    assert _resume(s, s.cookies["B"], B)[0] == 401
    assert _call(s.port, POST, AR.SIGNOUT_PATH, cookie=s.cookies["B"], body={"address": B, "close": "yes"})[0] == 400


def test_a_session_store_locked_by_another_writer_never_holds_a_request(signin_scene):
    """Codex adversarial review of e89c8cd7: the `seen` refresh waited for the store's lock — a writer holding it stalled
    every desk request before it answered. The refresh is skipped when the lock is taken; the session read answers."""
    import fcntl
    import os
    import time
    s = signin_scene
    old = S.SessionStore(os.environ[R.STORE_ENV], clock=lambda: time.time() - 2 * S.SEEN_EVERY_S)
    stale, got = _cookie(old.open(A, chain_id=1)), {}
    with old._lockfile.open("a") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        t = threading.Thread(target=lambda: got.__setitem__("me", _me(s.port, stale)), daemon=True)
        t.start()
        t.join(5)
        answered = not t.is_alive()
        fcntl.flock(held, fcntl.LOCK_UN)
    t.join(20)
    assert answered and got["me"] == A.lower()


def test_a_session_store_that_cannot_be_locked_or_written_answers_503(signin_scene, monkeypatch):
    """Codex adversarial reviews of 8799e2c8 and e82c3a9a: a lock denied or a write failed escaped the route — no answer
    at all —, in the route itself and in the account every request resolves first (its `seen` refreshed after a minute):
    that refresh is best effort; the route answers."""
    import os
    import time
    s = signin_scene
    old = S.SessionStore(os.environ[R.STORE_ENV], clock=lambda: time.time() - 2 * S.SEEN_EVERY_S)
    stale = _cookie(old.open(A, chain_id=1))

    def denied(self, **_):
        raise PermissionError("denied")
    signed = _signed(s.port, s.table, A)
    with monkeypatch.context() as m:
        m.setattr(S.SessionStore, "_locked", denied)
        assert _me(s.port, stale) == A.lower()
        for cookie, path, body in ((s.cookies["A"], AR.SIGNOUT_PATH, {"address": A}), (stale, AR.SIGNOUT_PATH,
                                   {"address": A}), (s.cookies["A"], AR.VERIFY_PATH, signed)):
            status, _, r = _call(s.port, POST, path, cookie=cookie, body=body, full=True)
            assert status == 503 and r.getheader("Set-Cookie") is None, path
    assert _me(s.port, s.cookies["A"]) == A.lower()


@pytest.mark.parametrize("extra", ({"Origin": "https://evil.example"}, {"Origin": ""}, {"Origin": ORIGIN + "/"},
                                   {"Sec-Fetch-Site": "cross-site"}, {"Sec-Fetch-Site": "same-site"}),
                         ids=("foreign", "none", "not-exact", "cross-site", "same-site"))
def test_a_sign_in_post_another_site_starts_is_refused_and_does_nothing(signin_scene, extra):
    s = signin_scene
    body = _signed(s.port, s.table, B)
    for path, sent in ((AR.CHALLENGE_PATH, {"address": B, "chainId": 1}), (AR.VERIFY_PATH, body),
                       (AR.SIGNOUT_PATH, {"address": A}), (AR.RESUME_PATH, {"address": A, "chainId": 421614})):
        status, _, r = _call(s.port, POST, path, cookie=s.cookies["A"], body=sent, extra=extra, full=True)
        assert status == 403 and r.getheader("Set-Cookie") is None, (path, status)
    assert _me(s.port, s.cookies["A"]) == A.lower()        # neither closed nor replaced
    assert _call(s.port, POST, AR.VERIFY_PATH, body=body)[0] == 200    # its nonce untouched by the refusal


def test_a_challenge_is_refused_for_a_chain_or_an_address_not_accepted(signin_scene):
    s = signin_scene
    for body in ({"address": A, "chainId": 421614}, {"address": A, "chainId": True}, {"address": "me", "chainId": 1}):
        assert _call(s.port, POST, AR.CHALLENGE_PATH, body=body)[0] == 400
    for chain in AR.CHAINS:
        assert _call(s.port, POST, AR.CHALLENGE_PATH, body={"address": A, "chainId": chain})[0] == 200


def test_single_mode_answers_409_on_each_sign_in_route(signin_scene, monkeypatch):
    s = signin_scene
    monkeypatch.setenv(R.MODE_ENV, R.SINGLE)
    for method, path in ((GET, AR.ME_PATH), *((POST, p) for p in AR.POSTS)):
        status, _, r = _call(s.port, method, path, body={"address": A, "chainId": 1}, full=True)
        assert status == 409 and r.getheader("Set-Cookie") is None, path


@pytest.mark.parametrize("origin", (None, "", "localhost:8787", "http://localhost:8787/", "ftp://x",
                                    "https://u@x.example", "HTTP://X"))
def test_session_mode_refuses_to_start_without_its_public_origin(tmp_path, monkeypatch, origin):
    _sessions(tmp_path, monkeypatch)
    monkeypatch.delenv(AR.ORIGIN_ENV, raising=False)
    if origin is not None:
        monkeypatch.setenv(AR.ORIGIN_ENV, origin)
    with pytest.raises(ValueError):
        W.serve(_bare_desk(tmp_path), 0)


def test_session_mode_refuses_to_start_without_eth_account_and_starts_the_real_sign_in_with_it(tmp_path, monkeypatch):
    import sys
    _sessions(tmp_path, monkeypatch)
    monkeypatch.setenv(AR.ORIGIN_ENV, "https://oi.example:8443")
    for name in ("eth_account", "eth_utils"):
        monkeypatch.setitem(sys.modules, name, types.ModuleType(name))
    monkeypatch.setitem(sys.modules, "eth_account", None)
    with pytest.raises(ImportError):
        W.serve(_bare_desk(tmp_path), 0)
    monkeypatch.setitem(sys.modules, "eth_account", types.ModuleType("eth_account"))
    desk = _bare_desk(tmp_path)
    W.serve(desk, 0).shutdown()
    #: THE SHIPPED PATH BUILDS THE REAL SIGN-IN, never the test table (I3)
    got = desk.signin
    assert type(got) is AR.siwe.SignIn and (got.domain, got.uri) == ("oi.example:8443", "https://oi.example:8443")
    assert got.chain_ids == {1, 42161, 999, 8453}


def test_no_shipped_file_reaches_the_test_table():
    """I3: the table enters a process by test code only. No file of the product names it, and the desk's sign-in is set
    nowhere but in `serve` — which builds the real one (above)."""
    root = Path(__file__).resolve().parents[1]
    for f in [*root.glob("src/**/*.py"), *root.glob("scripts/**/*.py"), *root.glob("deploy/**/*")]:
        if f.is_file():
            text = f.read_text(errors="replace")
            assert "account_signin_table" not in text and "TableSignIn" not in text, f
    assert [f.name for f in root.glob("src/**/*.py") if ".signin =" in f.read_text()] == ["web_decide.py"]
    assert inspect.getsource(W).count(".signin =") == 1


def test_the_host_is_one_setting_never_written_in_the_sign_in_s_code():
    import re
    for f in Path(AR.__file__).parent.glob("*.py"):
        assert not re.search(r"localhost|127\.0\.0\.1|https?://[a-z]", f.read_text()), f


def test_framing_headers_on_a_static_page_a_relayed_answer_and_an_error_in_every_mode(signin_scene, tmp_path,
                                                                                       monkeypatch):
    """Vincent's Testnet (« single » mode) gets them too: every response of the dashboard carries them."""
    import functools
    D = _dashboard_module()
    (tmp_path / "site").mkdir()
    (tmp_path / "site" / "oi.css").write_text("x")
    handler = type("H", (D.Handler,), {"api_port": signin_scene.port, "strategies_port": None})
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(handler, directory=str(tmp_path / "site")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        port = server.server_address[1]
        for mode, path, code in ((R.SESSION, "/oi.css", 200), (R.SESSION, AR.ME_PATH, 200), (R.SINGLE, "/oi.css", 200),
                                 (R.SINGLE, "/nothing.html", 404), (R.SINGLE, AR.ME_PATH, 409)):
            monkeypatch.setenv(R.MODE_ENV, mode)
            status, _, r = _call(port, GET, path, full=True)
            assert status == code, (mode, path, status)
            assert r.getheader("X-Frame-Options") == "SAMEORIGIN"
            policies = r.headers.get_all("Content-Security-Policy")
            assert any("frame-ancestors 'self'" in p for p in policies)
            assert any(p.startswith("script-src 'self' 'unsafe-hashes'") for p in policies)
            assert r.getheader("Content-Security-Policy-Report-Only") is None
        #: the sign-in's POST through the dashboard: its Origin relayed, a foreign one refused
        monkeypatch.setenv(R.MODE_ENV, R.SESSION)
        assert _call(port, POST, AR.CHALLENGE_PATH, body={"address": A, "chainId": 1})[0] == 200
        for extra in ({"Origin": "https://evil.example"}, {"Sec-Fetch-Site": "cross-site"}):
            assert _call(port, POST, AR.CHALLENGE_PATH, body={"address": A, "chainId": 1}, extra=extra)[0] == 403
        #: A HEADER SENT TWICE IS RELAYED WHOLE (Codex adversarial review of 77cb55b1): the dashboard forwarded its first
        #: value only — two session cookies reached the desk as one, and A's was signed out
        def twice(name, values, body):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
            c.putrequest(POST, AR.SIGNOUT_PATH)
            data = json.dumps(body).encode()
            for k, v in (("Origin", ORIGIN), ("Content-Type", "application/json"), (W.HEADER, "1"),
                         ("Content-Length", str(len(data))), *((name, v) for v in values)):
                if not (k == "Origin" and name == "Origin"):
                    c.putheader(k, v)
            c.endheaders(data)
            return c.getresponse().status
        assert twice("Cookie", (signin_scene.cookies["A"], signin_scene.cookies["B"]), {"address": A}) == 400
        assert _me(signin_scene.port, signin_scene.cookies["A"]) == A.lower()
        assert twice("Origin", (ORIGIN, "https://evil.example"), {"address": A}) == 403
    finally:
        server.shutdown()


# -- the session in the browser (plan A5, lot L3) -----------------------------------------------------------------------

def test_a_press_from_a_page_of_another_account_than_the_session_s_is_refused_and_writes_nothing(dashboard, desk_scene):
    """Codex adversarial review of #1390: a page left on A while another tab signed in as B posted under B's cookie. Its
    press says the account it was drawn for (`X-OI-Account`, a condition, never an identity): another one, 409."""
    s, mine = desk_scene, af.account_root(desk_scene.tn.sc.root, B) / "profile.json"
    for said, code in ((A, 409), ("0x" + A[2:].upper(), 409), (B, 200)):
        assert _call(dashboard.port, POST, W.ALLOCATED_PATH, cookie=s.cookies["B"], body={"amount": "777"},
                     extra={"X-OI-Account": said})[0] == code, said
        assert mine.exists() == (code == 200)


def test_me_says_the_chain_the_session_was_signed_on(signin_scene):
    """A chain changed in the wallet while no page was open is seen at the next page (Codex on #1390): the page compares."""
    s = signin_scene
    assert json.loads(_call(s.port, GET, AR.ME_PATH, cookie=s.cookies["A"])[1]) == {"address": A.lower(), "chainId": 421614}
    assert json.loads(_call(s.port, GET, AR.ME_PATH)[1]) == {"address": None, "chainId": None}


def test_an_account_page_refused_for_want_of_a_session_asks_for_it_again_by_its_script(dashboard, desk_scene):
    """Arrived by a link from another site, the session's cookie (SameSite=Strict) is not sent: the 401 page loads our
    script, which asks /me with the cookie and loads the same address again (plan A5 §5, I6), else opens « Connect » —
    the render's frame (`ui.connect_page`, mockup 22) when the site has it, the desk's own. A 403 does not."""
    from openinterests.app import ui
    status, text = _page(dashboard.port, "/portfolio/")
    assert status == 401 and "data-oi-arrive" in text and '<script src="oi.js"></script>' in text
    assert "data-oi-arrive" not in _page(dashboard.port, "/portfolio/", dashboard.cookies["B"])[1]
    (desk_scene.base / "site" / ui.CONNECT_FILE).write_text(ui.connect_page())
    assert _page(dashboard.port, "/portfolio/journal/") == (401, ui.connect_page())
    status, text = _call(desk_scene.port, GET, W.RISK_PAGE_PATH + "?which=set")
    assert (status, text) == (401, ui.connect_page()) and "data-oi-arrive" in text and "data-oi-part" in text
