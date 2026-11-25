"""THE SIGN-IN'S LIMITS PER CLIENT, AT THE PUBLIC DOOR — the Mainnet app served without a password in front of it.

The password was the door the sign-in relied on (`account/routes.py`: « a limit per client is a condition of the
opening, at the public door »). Without it: one client asking ~33 challenges a second keeps the nonces at their cap
(`siwe.NONCE_LIMIT`) and every real user « Busy »; any freshly generated key signs in, and the session store — one file,
read whole on every request carrying a cookie — grows without bound. So, per client: the four sign-in POSTs limited
(`limits.POSTS` per `limits.WINDOW_S`), and the live sessions opened by /verify capped (`limits.SESSIONS`) — refused
« Busy — try again in N s » (429), never another user's session touched.

THE CLIENT is the TCP peer, or — only when that peer is loopback, the local proxy — the LAST X-Forwarded-For entry (the
address Caddy saw). Through two hops (Caddy → dashboard → decisions service) the dashboard passes Caddy's view on:
otherwise every user would be the dashboard's loopback address, one client, and the first flood would lock everyone
out — the two-hop test below is that trap."""
from __future__ import annotations

import email.message
import functools
import http.client
import json
import threading
import time
import types
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from openinterests.account import request as R, routes as AR, sessions as S
from openinterests.app import web_decide as W
from tests.account_signin_table import TableSignIn

try:                                                      # absent before the change: the HTTP tests then fail by behaviour
    from openinterests.account import limits as L
except ImportError:                                       # pragma: no cover
    L = None

ORIGIN = "http://localhost:8787"
X, Y = "203.0.113.7", "198.51.100.9"                      # two clients, as Caddy names them
A, B = "0x" + "a1" * 20, "0x" + "b7" * 20
#: MORE THAN ANY LIMIT CHOSEN: a flood never refused within it is no limit
FLOOD = 200


def _desk(tmp_path, monkeypatch, limits=None):
    monkeypatch.setenv(R.MODE_ENV, R.SESSION)
    monkeypatch.setenv(R.STORE_ENV, str(tmp_path / "sessions.json"))
    monkeypatch.delenv("OI_TRADING", raising=False)
    service = types.SimpleNamespace(_momentum=tmp_path, _now=time.time)
    desk = W.Desk(service, W.Sessions(tmp_path / "phones.json"))
    desk.signin = TableSignIn(ORIGIN)                     # test code, in its own process (plan A5 §8, I3)
    if limits is not None:
        desk.limits = limits
    return desk


@pytest.fixture
def served(tmp_path, monkeypatch):
    servers = []

    def make(limits=None):
        desk = _desk(tmp_path, monkeypatch, limits)
        server = W.serve(desk, 0)
        servers.append(server)
        return types.SimpleNamespace(desk=desk, port=server.server_address[1], store=R.store(tmp_path))
    yield make
    for s in servers:
        s.shutdown()


def _dashboard_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "dashboard_server", Path(__file__).resolve().parents[1] / "scripts" / "machine" / "dashboard_server.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def two_hops(tmp_path, served):
    """CADDY → DASHBOARD → DECISIONS SERVICE: the test's client plays Caddy (loopback, its X-Forwarded-For)."""
    desk = served()
    D = _dashboard_module()
    site = tmp_path / "site"
    site.mkdir()
    handler = type("H", (D.Handler,), {"api_port": desk.port, "strategies_port": None})
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(handler, directory=str(site)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield types.SimpleNamespace(desk=desk, port=server.server_address[1], D=D)
    server.shutdown()


def _post(port, path, body, *, client=None, cookie=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    headers = {"Content-Type": "application/json", W.HEADER: "1", "Origin": ORIGIN, "Sec-Fetch-Site": "same-origin",
               **({"X-Forwarded-For": client} if client else {}), **({"Cookie": cookie} if cookie else {})}
    c.request("POST", path, body=json.dumps(body), headers=headers)
    r = c.getresponse()
    raw = r.read()
    return r.status, (json.loads(raw) if raw else None), r


def _me(port, cookie):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    c.request("GET", AR.ME_PATH, headers={"Cookie": cookie})
    r = c.getresponse()
    return json.loads(r.read())["address"]


def _challenge(port, address, client):
    return _post(port, AR.CHALLENGE_PATH, {"address": address, "chainId": 42161}, client=client)


def _sign_in(s, address, client, *, cookie=None):
    """(status of the last step, the session cookie or None, the answer's body)."""
    status, out, _ = _challenge(s.port, address, client)
    if status != 200:
        return status, None, out
    message = out["message"]
    status, out, r = _post(s.port, AR.VERIFY_PATH,
                           {"message": message, "signature": s.desk.signin.sign(message, address)},
                           client=client, cookie=cookie)
    got = (r.headers.get_all("Set-Cookie") or [""])[0].split(";", 1)[0]
    return status, (got or None), out


def _flood(port, client) -> tuple:
    """Challenges from `client` until one is refused: (how many were answered, the refusal) — or (FLOOD, None)."""
    for n in range(FLOOD):
        status, out, r = _challenge(port, A, client)
        if status != 200:
            return n, (status, out, r)
    return FLOOD, None


def _busy(refusal):
    status, out, r = refusal
    assert status == 429, refusal
    seconds = int(r.getheader("Retry-After"))
    assert seconds >= 1 and out == {"say": f"Busy — try again in {seconds} s"}


# -- one client's flood, another's sign-in ----------------------------------------------------------------------------

def test_a_flood_of_challenges_from_one_client_is_refused_while_another_still_signs_in(served):
    s = served()
    answered, refusal = _flood(s.port, X)
    assert refusal is not None, "a client asked 200 challenges in a row, every one answered: no limit per client"
    assert answered <= 60
    _busy(refusal)
    #: THE NONCES STAY FAR FROM THEIR CAP: the flood holds what its client was allowed, no more
    assert len(s.desk.signin.nonces._issued) == answered
    status, cookie, out = _sign_in(s, B, Y)
    assert (status, out) == (200, {"address": B}) and _me(s.port, cookie) == B
    #: AND THE FLOODING CLIENT'S OTHER SIGN-IN ROUTES WITH IT — the four POSTs, one limit
    for path in (AR.VERIFY_PATH, AR.RESUME_PATH, AR.SIGNOUT_PATH):
        assert _post(s.port, path, {"address": A, "chainId": 42161}, client=X)[0] == 429, path
    #: READS UNTOUCHED: who asks is still answered
    assert _me(s.port, cookie) == B


def test_a_client_s_posts_come_back_as_the_window_passes():
    now = [1000.0]
    door = L.SignInLimits(clock=lambda: now[0])
    for _ in range(L.POSTS):
        door.take("203.0.113.7")
    with pytest.raises(L.Limited) as refused:
        door.take("203.0.113.7")
    assert refused.value.seconds == pytest.approx(L.WINDOW_S / L.POSTS, abs=1)
    assert str(refused.value) == f"Busy — try again in {refused.value.seconds} s"
    now[0] += L.WINDOW_S / L.POSTS
    door.take("203.0.113.7")                              # one back
    with pytest.raises(L.Limited):
        door.take("203.0.113.7")
    now[0] += L.WINDOW_S
    for _ in range(L.POSTS):                              # the whole window back, never more than its burst
        door.take("203.0.113.7")
    with pytest.raises(L.Limited):
        door.take("203.0.113.7")


# -- the live sessions one client opens --------------------------------------------------------------------------------

def test_the_sessions_one_client_opens_stop_at_their_ceiling_and_never_touch_another_s(served):
    #: the posts' limit set aside here: this test is the sessions' ceiling alone
    s = served(L.SignInLimits(posts=10_000) if L else None)
    status, other, _ = _sign_in(s, B, Y)
    assert status == 200
    opened, refusal = [], None
    for n in range(100):
        status, cookie, out = _sign_in(s, "0x" + f"{n:040x}", X)
        if status != 200:
            refusal = (status, out)
            break
        opened.append(cookie)
    assert refusal is not None, "one client opened 100 live sessions, every one accepted: no ceiling per client"
    assert len(opened) <= 40
    assert refusal == (429, {"say": refusal[1]["say"]}) and refusal[1]["say"].startswith("Busy — try again in ")
    #: NEVER ANOTHER'S: Y's session still serves, every session X opened too, and Y still signs in
    assert _me(s.port, other) == B
    assert all(_me(s.port, c) == "0x" + f"{n:040x}" for n, c in enumerate(opened))
    assert _sign_in(s, A, Y)[0] == 200
    #: A SESSION OF X'S CLOSED (« Disable trading ») FREES ITS PLACE
    assert _post(s.port, AR.SIGNOUT_PATH, {"address": "0x" + f"{0:040x}", "close": True}, client=X,
                 cookie=opened[0])[0] == 204
    assert _sign_in(s, "0x" + "c3" * 20, X)[0] == 200
    assert _sign_in(s, "0x" + "c4" * 20, X)[0] == 429


def test_a_sign_in_over_the_client_s_own_session_replaces_it_at_the_ceiling(served):
    """A browser signing in again presents its cookie: that session closes first (no fixation), and its place is the
    new one's — a real user at the ceiling is never locked out of signing in again in the same browser."""
    s = served(L.SignInLimits(posts=10_000, sessions=2) if L else None)
    _, first, _ = _sign_in(s, A, X)
    _, second, _ = _sign_in(s, B, X)
    assert _sign_in(s, "0x" + "c3" * 20, X)[0] == 429
    status, third, _ = _sign_in(s, "0x" + "c3" * 20, X, cookie=second)
    assert status == 200 and _me(s.port, third) == "0x" + "c3" * 20 and _me(s.port, first) == A
    assert _me(s.port, second) is None


# -- who the client is -------------------------------------------------------------------------------------------------

def _headers(*forwarded):
    m = email.message.Message()
    for v in forwarded:
        m["X-Forwarded-For"] = v
    return m


@pytest.mark.parametrize("peer, forwarded, client", [
    ("203.0.113.5", ("1.2.3.4",), "203.0.113.5"),                 # a header alone is never believed
    ("203.0.113.5", (), "203.0.113.5"),
    ("127.0.0.1", ("1.2.3.4",), "1.2.3.4"),                       # the local proxy's view
    ("127.0.0.1", ("9.9.9.9, 1.2.3.4",), "1.2.3.4"),              # appended by the proxy: its own entry, the last
    ("127.0.0.1", ("9.9.9.9", "1.2.3.4"), "1.2.3.4"),             # two header lines, the last entry still
    ("::1", ("1.2.3.4",), "1.2.3.4"),
    ("::ffff:127.0.0.1", ("1.2.3.4",), "1.2.3.4"),
    ("127.0.0.1", (), "127.0.0.1"),                               # the tunnel: loopback itself
    ("127.0.0.1", ("not-an-address",), "127.0.0.1"),              # unreadable: the peer
    ("127.0.0.1", ("1.2.3.4, ",), "127.0.0.1"),
    ("127.0.0.1", ("::ffff:1.2.3.4",), "1.2.3.4"),                # one IPv4 client, whichever spelling
    ("127.0.0.1", ("2001:db8:1:2:aaaa::1",), "2001:db8:1:2::/64"),  # an IPv6 client is its /64: one subscriber
    ("2001:db8:1:2::9", ("1.2.3.4",), "2001:db8:1:2::/64"),
])
def test_the_client_is_the_peer_or_the_local_proxy_s_last_forwarded_address(peer, forwarded, client):
    assert L.client_of(peer, _headers(*forwarded)) == client


@pytest.mark.parametrize("peer, forwarded, mine", [
    ("127.0.0.1", (), True), ("::1", (), True), ("::ffff:127.0.0.1", (), True),
    ("127.0.0.1", ("127.0.0.1",), False),          # Caddy's header present, whatever it says: never this machine's
    ("127.0.0.1", ("",), False), ("127.0.0.1", ("junk",), False),
    ("203.0.113.5", (), False), ("not-an-address", (), False),
])
def test_this_machine_s_own_request_is_a_loopback_peer_without_a_forwarded_address(peer, forwarded, mine):
    assert W.from_machine(peer, _headers(*forwarded)) is mine


def test_a_forwarded_address_from_a_peer_that_is_not_the_local_proxy_never_escapes_the_limit(tmp_path, monkeypatch):
    """Called as the service calls it, from a public peer that rotates its X-Forwarded-For: one client all the same."""
    monkeypatch.setenv(R.MODE_ENV, R.SESSION)
    store = S.SessionStore(tmp_path / "s.json")
    signin, door = TableSignIn(ORIGIN), L.SignInLimits()

    def headers(n):
        m = _headers(f"10.0.{n // 250}.{n % 250}")
        m["Origin"], m["Sec-Fetch-Site"] = ORIGIN, "same-origin"
        return m
    got = [AR.answer(AR.CHALLENGE_PATH, headers(n), {"address": A, "chainId": 42161}, signin, store,
                     limits=door, peer="203.0.113.5")[0] for n in range(L.POSTS + 5)]
    assert got == [200] * L.POSTS + [429] * 5


def test_two_hops_keep_each_client_s_own_address(two_hops):
    """THE TRAP: the dashboard's loopback address for everyone would make every user one client."""
    answered, refusal = _flood(two_hops.port, X)
    assert refusal is not None and answered <= 60
    _busy(refusal)
    status, out, _ = _challenge(two_hops.port, B, Y)
    assert status == 200 and "message" in out
    #: AN OLDER CADDY APPENDS TO WHAT THE CLIENT SENT: the last entry is the one it saw — a forged first one is no escape
    assert _challenge(two_hops.port, B, f"{Y}, {X}")[0] == 429


class _Asking:
    def __init__(self, peer, *forwarded):
        self.client_address, self.headers = (peer, 54321), _headers(*forwarded)


@pytest.mark.parametrize("peer, forwarded", [
    ("203.0.113.5", ("1.2.3.4",)), ("127.0.0.1", ("1.2.3.4",)), ("127.0.0.1", ("9.9.9.9, 1.2.3.4",)),
    ("127.0.0.1", ()), ("::1", ("2001:db8::1",)), ("127.0.0.1", ("junk",)), ("::ffff:127.0.0.1", ("1.2.3.4",)),
])
def test_the_dashboard_passes_on_the_client_the_service_would_name(peer, forwarded):
    """The dashboard imports nothing of ours: its own reading of the client, compared here with the service's."""
    D = _dashboard_module()
    passed = D._client(_Asking(peer, *forwarded))
    relayed = _headers(*([passed] if passed else []))
    assert L.client_of("127.0.0.1", relayed) == L.client_of(peer, _headers(*forwarded))
    #: AND THIS MACHINE'S OWN REQUEST STAYS ITS OWN: nothing passed on for it, something for anyone else
    assert W.from_machine("127.0.0.1", relayed) == W.from_machine(peer, _headers(*forwarded))


# -- memory ------------------------------------------------------------------------------------------------------------

def test_the_table_of_clients_stays_bounded():
    door = L.SignInLimits(clients=64)
    for n in range(5000):
        door.take(f"10.{n // 65536}.{(n // 256) % 256}.{n % 256}")
    assert len(door._buckets) <= 64
    #: THE MOST RECENT CLIENT IS STILL COUNTED: evicting the oldest only ever forgets, never refuses anyone
    with pytest.raises(L.Limited):
        for _ in range(L.POSTS + 1):
            door.take("10.0.19.135")


def test_the_sessions_ceiling_is_the_store_s_never_reset_by_a_forgotten_client_or_a_restart(served):
    """Security review: a ceiling kept in a table that forgets its oldest clients is reset by asking from enough
    others; one kept in memory by a restart. The count is the store's, each session tagged by the client that opened
    it — and the tag is a digest, never the address written out."""
    s = served(L.SignInLimits(posts=10_000, sessions=2, clients=1))
    assert _sign_in(s, A, X)[0] == 200 and _sign_in(s, B, Y)[0] == 200    # Y's sign-in: X forgotten by the table
    assert _sign_in(s, "0x" + "c3" * 20, X)[0] == 200
    assert _sign_in(s, "0x" + "c4" * 20, X)[0] == 429
    again = served(L.SignInLimits(posts=10_000, sessions=2))              # the service started again, same store
    again_s = types.SimpleNamespace(desk=again.desk, port=again.port)
    assert _sign_in(again_s, "0x" + "c4" * 20, X)[0] == 429
    assert _sign_in(again_s, "0x" + "c4" * 20, Y)[0] == 200
    text = Path(s.store.path).read_text()
    assert X not in text and Y not in text and L.tag(X) in text


def test_the_web_service_builds_its_limits_at_its_start(served):
    s = served()
    assert isinstance(s.desk.limits, L.SignInLimits)


def test_the_ceiling_bounds_the_sessions_opened_lately_never_the_ones_kept(tmp_path):
    """Security review: a ceiling on the live sessions would lock a shared address (an office, a carrier's NAT) out for
    weeks. It counts the sessions a client OPENED within `limits.OPENED_S`: past that, a new one opens, and the ceiling
    never closes or touches a session already open."""
    now = [1_000_000.0]
    store = S.SessionStore(tmp_path / "s.json", clock=lambda: now[0])
    door = L.SignInLimits(sessions=2)
    kept = [store.open(A, chain_id=1, **door.ceiling(X)), store.open(B, chain_id=1, **door.ceiling(X))]
    with pytest.raises(S.Full) as full:
        store.open("0x" + "c3" * 20, chain_id=1, **door.ceiling(X))
    assert full.value.seconds == L.OPENED_S
    assert store.open("0x" + "c3" * 20, chain_id=1, **door.ceiling(Y))            # another client: its own count
    now[0] += L.OPENED_S - 10
    with pytest.raises(S.Full) as full:
        store.open("0x" + "c3" * 20, chain_id=1, **door.ceiling(X))
    assert full.value.seconds == 10
    now[0] += 11
    assert store.open("0x" + "c4" * 20, chain_id=1, **door.ceiling(X))
    assert [store.resolve(t) for t in kept] == [A, B]


class _Held(TableSignIn):
    """The signature of one message checked only once `go` is set — `entered` set when its check begins."""

    def __init__(self, origin):
        super().__init__(origin)
        self.held, self.entered, self.go = None, threading.Event(), threading.Event()

    def _recover(self, message, signature):
        if message == self.held:
            self.entered.set()
            self.go.wait(10)
        return super()._recover(message, signature)


def test_a_browser_signing_in_again_at_the_ceiling_keeps_its_place_against_a_concurrent_sign_in(served):
    """Codex adversarial review of 2bb9bf0a: the presented session closed before the signature was checked, a
    concurrent sign-in of the same client took its place, and the browser ended with no session (429, its cookie
    gone). The presented session is replaced in the store's one lock, after the signature."""
    s = served(L.SignInLimits(posts=10_000, sessions=2))
    _, first, _ = _sign_in(s, A, X)
    _, second, _ = _sign_in(s, B, X)
    s.desk.signin = held = _Held(ORIGIN)
    mine = _challenge(s.port, "0x" + "c3" * 20, X)[1]["message"]
    other = _challenge(s.port, "0x" + "c4" * 20, X)[1]["message"]
    held.held = mine
    got = {}

    def again():
        got["mine"] = _post(s.port, AR.VERIFY_PATH, {"message": mine, "signature": held.sign(mine, "0x" + "c3" * 20)},
                            client=X, cookie=second)
    t = threading.Thread(target=again)
    t.start()
    assert held.entered.wait(10)
    competitor = _post(s.port, AR.VERIFY_PATH, {"message": other, "signature": held.sign(other, "0x" + "c4" * 20)},
                       client=X)
    held.go.set()
    t.join(20)
    status, out, r = got["mine"]
    assert competitor[0] == 429
    assert (status, out) == (200, {"address": "0x" + "c3" * 20})
    assert _me(s.port, r.headers["Set-Cookie"].split(";", 1)[0]) == "0x" + "c3" * 20
    assert _me(s.port, first) == A and _me(s.port, second) is None


def test_a_sign_in_refused_at_the_ceiling_keeps_the_session_it_presented(served):
    """Nothing opened, nothing closed: a browser whose session another address opened (a phone that moved from Y's
    network to X's) presents it to X's full count — refused, and its session still serves."""
    s = served(L.SignInLimits(posts=10_000, sessions=2))
    _, moved, _ = _sign_in(s, B, Y)
    _, first, _ = _sign_in(s, A, X)
    _, other, _ = _sign_in(s, "0x" + "c3" * 20, X)
    assert _sign_in(s, "0x" + "c4" * 20, X, cookie=moved)[0] == 429
    assert _me(s.port, moved) == B and _me(s.port, first) == A and _me(s.port, other) == "0x" + "c3" * 20


def test_the_live_sessions_one_client_opened_are_bounded_without_touching_another_s(tmp_path):
    """Security review: a ceiling on the rate alone leaves the stock unbounded (30 a day for 30 days…). A generous
    bound on the live sessions one client opened (`limits.LIVE`) — that client's sign-in refused past it, nobody's
    session closed."""
    now = [1_000_000.0]
    store = S.SessionStore(tmp_path / "s.json", clock=lambda: now[0])
    door = L.SignInLimits(sessions=1000, live=3)
    kept = [store.open(a, chain_id=1, **door.ceiling(X)) for a in (A, B, "0x" + "c3" * 20)]
    for t in kept:
        assert store.resolve(t)                                    # used: they live on
    now[0] += 2 * L.OPENED_S                                       # the rate's window long past: the stock still counts
    with pytest.raises(S.Full):
        store.open("0x" + "c4" * 20, chain_id=1, **door.ceiling(X))
    other = store.open("0x" + "c4" * 20, chain_id=1, **door.ceiling(Y))
    assert [store.resolve(t) for t in kept] == [A, B, "0x" + "c3" * 20] and store.resolve(other) == "0x" + "c4" * 20
    assert L.LIVE >= 100                                           # a real shared address never reaches it


def test_a_session_never_used_after_its_sign_in_ends_in_a_day_a_used_one_lives_on(tmp_path):
    """What a scripted sign-in leaves behind lives `limits.UNUSED_S`, not 30 days; the first use gives it today's rule
    (30 days from the last use, 180 from the sign-in)."""
    now = [1_000_000.0]
    store = S.SessionStore(tmp_path / "s.json", clock=lambda: now[0])
    door = L.SignInLimits()
    unused = store.open(A, chain_id=1, **door.ceiling(X))
    used = store.open(B, chain_id=1, **door.ceiling(X))
    now[0] += 5                                                     # the page loaded right after the sign-in
    assert store.resolve(used) == B
    now[0] += L.UNUSED_S
    assert store.resolve(unused) is None and store.resolve(used) == B
    assert S.digest(unused) not in json.loads(Path(store.path).read_text())
    now[0] += S.SESSION_S - 10
    assert store.resolve(used) == B


def test_a_session_s_first_use_is_kept_even_while_another_writer_holds_the_store(tmp_path):
    """Codex adversarial review of 4a8b438d: the first use, tried without waiting for the store's lock, was lost while
    another sign-in held it — the session, used, then ended after a day as if never used. The first use waits — at most
    FIRST_USE_WAIT_S (independent review of e8a8a077: an exit's request waited for any writer); held longer, the session
    is served and its first use owed: the next request writes it."""
    now = [1_000_000.0]
    store = S.SessionStore(tmp_path / "s.json", clock=lambda: now[0])
    token = store.open(A, chain_id=1, **L.SignInLimits().ceiling(X))
    held, release = threading.Event(), threading.Event()

    def writer():
        with store._locked():
            held.set()
            release.wait(10)
    t = threading.Thread(target=writer)
    t.start()
    assert held.wait(10)
    threading.Timer(0.3, release.set).start()
    now[0] += 5
    assert store.resolve(token) == A                                 # served past the bound, its first use owed
    t.join(10)
    now[0] += 5
    assert store.resolve(token) == A                                 # the next request: the lock free, written
    now[0] += L.UNUSED_S + 1
    assert store.resolve(token) == A


def test_overlapping_first_uses_of_one_session_write_the_store_once(tmp_path, monkeypatch):
    """Codex adversarial review of 3c86dd1c: requests that all read « unused » before the first renewal each waited and
    rewrote the store — one session, a queue of writes on the lock every client shares. Renewed by one, the others
    find it renewed under the lock and write nothing. (The writer released within the first use's bound.)"""
    monkeypatch.setattr(S, "FIRST_USE_WAIT_S", 10.0)
    now = [1_000_000.0]
    store = S.SessionStore(tmp_path / "s.json", clock=lambda: now[0])
    token = store.open(A, chain_id=1, **L.SignInLimits().ceiling(X))
    saves, real = [], store._save
    store._save = lambda doc: (saves.append(1), real(doc))[1]
    held, release = threading.Event(), threading.Event()

    def writer():
        with store._locked():
            held.set()
            release.wait(10)
    w = threading.Thread(target=writer)
    w.start()
    assert held.wait(10)
    now[0] += 5
    got = []
    readers = [threading.Thread(target=lambda: got.append(store.resolve(token))) for _ in range(16)]
    for r in readers:
        r.start()
    time.sleep(0.3)                                   # every reader read « unused » and waits for the lock
    release.set()
    for r in readers + [w]:
        r.join(10)
    assert got == [A] * 16 and len(saves) == 1


@pytest.mark.parametrize("close", (False, True), ids=("sign out", "disable trading"))
def test_a_flood_never_keeps_a_user_from_ending_its_own_session(served, close):
    """Codex adversarial review of 568ae5a4: the POSTs' limit also held the sign-out — a client flooding from a user's
    address kept that user's session from being paused or closed. A sign-out that names a session still there is
    never limited; one that names none still counts."""
    s = served()
    _, mine, _ = _sign_in(s, B, X)
    _, paused, _ = _sign_in(s, A, X)
    assert _post(s.port, AR.SIGNOUT_PATH, {"address": A}, client=X, cookie=paused)[0] == 204
    assert _flood(s.port, X)[1] is not None                        # X's address has no allowance left
    assert _post(s.port, AR.SIGNOUT_PATH, {"address": A}, client=X)[0] == 429
    assert _post(s.port, AR.SIGNOUT_PATH, {"address": B, "close": close}, client=X, cookie=mine)[0] == 204
    assert _me(s.port, mine) is None and s.store.resume(mine.split("=", 1)[1], B, chain_id=42161) == (
        None if close else B)
    #: A PAUSED SESSION CLOSED (« Disable trading » after a pause) too
    assert _post(s.port, AR.SIGNOUT_PATH, {"address": A, "close": True}, client=X, cookie=paused)[0] == 204
    assert s.store.resume(paused.split("=", 1)[1], A, chain_id=42161) is None


def test_a_paused_session_paused_again_counts_as_any_other_post(served):
    """The exemption ends something once: pausing a paused session again would be a write per request, unlimited."""
    s = served()
    _, paused, _ = _sign_in(s, A, X)
    assert _post(s.port, AR.SIGNOUT_PATH, {"address": A}, client=X, cookie=paused)[0] == 204
    assert _flood(s.port, X)[1] is not None
    assert _post(s.port, AR.SIGNOUT_PATH, {"address": A}, client=X, cookie=paused)[0] == 429


@pytest.mark.parametrize("body", ({"address": B}, {"address": A, "close": "yes"}, {"address": "nope"}),
                         ids=("another address", "close not a yes or no", "no address"))
def test_sign_outs_that_end_nothing_are_charged_even_with_a_valid_session(served, body):
    """Codex adversarial review of d49dab58: the exemption was judged on the session alone — a holder of one session
    posting sign-outs that end nothing (another address…) took the store's lock on every one, uncharged. Exempt only
    a sign-out that ends something; any other is charged, and refused past the limit."""
    s = served()
    _, mine, _ = _sign_in(s, A, X)
    refusal = None
    for n in range(FLOOD):
        status = _post(s.port, AR.SIGNOUT_PATH, body, client=X, cookie=mine)[0]
        if status == 429:
            refusal = n
            break
    assert refusal is not None and refusal <= L.POSTS
    assert _me(s.port, mine) == A                                   # nothing ended
    assert _post(s.port, AR.SIGNOUT_PATH, {"address": A}, client=X, cookie=mine)[0] == 204   # a real one, never refused
    assert _me(s.port, mine) is None


def test_overlapping_sign_outs_of_one_session_enter_the_store_once_past_the_limit(tmp_path, monkeypatch):
    """Codex adversarial review of ffa1aa55: overlapping sign-outs all read the session live, all passed the exhausted
    limit and queued on the store's lock — a burst from one session delaying every client. One sign-out per session at
    a time is exempt; the others are charged before any store work."""
    monkeypatch.setenv(R.MODE_ENV, R.SESSION)
    store = S.SessionStore(tmp_path / "s.json")
    token = store.open(A, chain_id=1)
    door, signin = L.SignInLimits(), TableSignIn(ORIGIN)
    for _ in range(L.POSTS):
        door.take("127.0.0.1")                                      # the asking client's allowance spent
    entered, go, real = [], threading.Event(), store.sign_out

    def slow_sign_out(*a, **kw):
        entered.append(1)
        go.wait(10)
        return real(*a, **kw)
    monkeypatch.setattr(store, "sign_out", slow_sign_out)
    m = _headers()
    m["Origin"], m["Sec-Fetch-Site"], m["Cookie"] = ORIGIN, "same-origin", f"{S.COOKIE_NAME}={token}"
    got = []
    threads = [threading.Thread(target=lambda: got.append(AR.answer(AR.SIGNOUT_PATH, m, {"address": A}, signin, store,
                                                                    limits=door, peer="127.0.0.1")[0]))
               for _ in range(16)]
    for t in threads:
        t.start()
    time.sleep(0.3)
    go.set()
    for t in threads:
        t.join(10)
    assert len(entered) == 1 and sorted(got) == [204] + [429] * 15
    assert store.resolve(token) is None


def test_a_verify_presenting_several_session_cookies_is_refused_before_any_store_work(tmp_path, monkeypatch):
    """Codex adversarial review of d674d425: a failed verify closed each session cookie it presented, one store lock and
    read per cookie — thousands for one POST. Two session cookies say nothing, as for resume and sign-out (400)."""
    monkeypatch.setenv(R.MODE_ENV, R.SESSION)
    store = S.SessionStore(tmp_path / "s.json")
    loads, real = [], store._load
    monkeypatch.setattr(store, "_load", lambda: (loads.append(1), real())[1])
    m = _headers()
    m["Origin"], m["Sec-Fetch-Site"] = ORIGIN, "same-origin"
    m["Cookie"] = "; ".join(f"{S.COOKIE_NAME}=t{n}" for n in range(3000))
    got = AR.answer(AR.VERIFY_PATH, m, {"message": "x", "signature": "y"}, TableSignIn(ORIGIN), store,
                    limits=L.SignInLimits(), peer="203.0.113.5")
    assert got[0] == 400 and loads == []


def test_overlapping_first_uses_wait_for_the_store_one_at_a_time(tmp_path, monkeypatch):
    """Codex adversarial review of b7aee4d8: every overlapping first use of one session waited for the store's lock — a
    queue of exclusive reads ahead of every client's sign-out. One waits and writes the first use; the others never
    wait (as any use: the lock tried, else the session as read). (The writer released within the first use's bound.)"""
    monkeypatch.setattr(S, "FIRST_USE_WAIT_S", 10.0)
    now = [1_000_000.0]
    path = tmp_path / "s.json"
    token = S.SessionStore(path, clock=lambda: now[0]).open(A, chain_id=1, **L.SignInLimits().ceiling(X))
    waits, real = [], S.SessionStore._locked

    def counted(self, *, wait=True):
        waits.append(wait)
        return real(self, wait=wait)
    held, release = threading.Event(), threading.Event()

    def writer():
        with S.SessionStore(path)._locked():
            held.set()
            release.wait(10)
    w = threading.Thread(target=writer)
    w.start()
    assert held.wait(10)
    now[0] += 5
    got = []
    S.SessionStore._locked = counted
    try:
        #: a store per request, as the service makes them (`request.store`)
        readers = [threading.Thread(target=lambda: got.append(S.SessionStore(path, clock=lambda: now[0]).resolve(token)))
                   for _ in range(16)]
        for r in readers:
            r.start()
        time.sleep(0.3)
        release.set()
        for r in readers + [w]:
            r.join(10)
    finally:
        S.SessionStore._locked = real
    assert got == [A] * 16 and sum(w is not False for w in waits) == 1
    now[0] += L.UNUSED_S + 1
    assert S.SessionStore(path, clock=lambda: now[0]).resolve(token) == A          # its first use was kept
