"""THE SIGN-IN'S LIMITS PER CLIENT, AT THE PUBLIC DOOR — beta Mainnet mandate (rev. 3) §9.1; plan A5 §9, §10.

The Mainnet app is served with no password in front of it (Vincent's decision): the password was the door the sign-in
relied on. Two limits take its place, per client, in memory (one process, `ThreadingHTTPServer`, as `siwe.Nonces`):

    the four sign-in POSTs (challenge, verify, sign-out, resume)   POSTS per WINDOW_S, a token bucket
    the sessions /verify opened from one client                   SESSIONS per OPENED_S, LIVE at once
    a session never used after its sign-in                        ends after UNUSED_S

Past either, « Busy — try again in N s » (429, the words of `orders.budget.Busy`). Nothing else is limited: exits,
orders and reads never pass here, and another client's sessions are never touched.

THE NUMBERS. A sign-in is three POSTs (a resume tried, a challenge, a verify), a sign-out one: POSTS = 30 per five
minutes is ten sign-ins in a row from one address, then one every half-minute — beyond any user, a household or an
office behind one address included. A flood held to it keeps at most 60 nonces outstanding per client (a burst of 30,
then 30 more over a nonce's five minutes), so the cap of 10 000 (`siwe.NONCE_LIMIT`) takes some 170 distinct clients
instead of one. SESSIONS = 30 sessions opened from one address within the hour (OPENED_S): thirty people behind one
office or carrier address signing in within the same hour — beyond what a beta's shared address sees; a refusal lasts
until the oldest of them is an hour old, never longer. It bounds the RATE a client fills the session store (a session
lives 30 days: at most 720 a day per address, where the posts' limit alone allowed some 4 300), never the sessions it
keeps: none is closed or touched by it — a ceiling on the live ones would lock a shared address out for weeks (security
review). That count is the STORE's — each session's record keeps a tag of the client that opened it (`tag`), counted and
written under the store's one lock with the presented session's replacement (`SessionStore.open`) —: neither a restart
nor a table forgetting a client resets it, and two sign-ins never pass it together.

THE STOCK (security review: the rate alone let one address keep some 21 000 sessions over their 30 days): LIVE = 200
sessions one client opened live at once — that client's sign-in refused past it, nobody's session closed; and a session
never used after its sign-in ends after a day (UNUSED_S), so a scripted sign-in that never comes back leaves a day's
worth at most. A record is some 275 bytes: at most ~55 KB of the store per address. Many addresses together are not
bounded here — the store is one JSON file read whole (its redesign is not this change).

THE CLIENT (`client_of`): the TCP peer — or, ONLY WHEN THAT PEER IS LOOPBACK (the local proxy), the LAST entry of
X-Forwarded-For: the address the outermost trusted proxy saw (Caddy sets it, ≥ 2.5 replacing what the client sent,
older versions appending to it — the last entry is Caddy's either way). A header alone is never believed. Through two
hops (Caddy → dashboard → this service) the dashboard passes Caddy's view on (`scripts/machine/dashboard_server.py`,
`_client`): every user one loopback address would lock everyone out at the first flood. A request with no
X-Forwarded-For from a loopback peer is this machine's own (`from_machine`): the tunnel, a check —
never Caddy's. An IPv6 client is its /64 — a
subscriber's prefix, whose 2^64 addresses would otherwise be as many clients.

MEMORY BOUNDED: the posts' table holds at most CLIENTS clients, the least recently seen forgotten first — some 1 MB.
Forgetting a client gives it back its allowance and never refuses anyone; it takes more than CLIENTS clients asking in
turn, each with its own allowance anyway. A client with many addresses — IPv6 /48s, a botnet — is not one client: no
limit per client holds it (this deployment serves IPv4 only: `deploy/mainnet-env.sh` refuses an AAAA record)."""
from __future__ import annotations

import ipaddress
import math
import threading
import time
import hashlib
from collections import OrderedDict
from contextlib import contextmanager

#: THE WINDOW AND THE POSTS IT ALLOWS ONE CLIENT — the burst, and the rate it comes back at (POSTS / WINDOW_S)
WINDOW_S = 300
POSTS = 30
#: THE SESSIONS /verify OPENS FROM ONE CLIENT WITHIN AN HOUR — the rate it opens them, never the sessions it keeps
SESSIONS = 30
OPENED_S = 3600
#: AND AT MOST THIS MANY OF THE SESSIONS IT OPENED LIVE AT ONCE, whatever their age — the stock, a real shared address
#: never near it
LIVE = 200
#: A SESSION NEVER USED AFTER ITS SIGN-IN ENDS AFTER A DAY (its first use gives it 30 days, `sessions.SessionStore`)
UNUSED_S = 86400
#: THE CLIENTS EACH TABLE REMEMBERS
CLIENTS = 4096
#: THE ASSET PAGE'S RENDERS ONE ADDRESS MAY ASK (`renders`, `app.web_decide`; on top of one render at a time, #1523: one
#: address streaming distinct pages took 109 of 169 renders at one page a second): a page that misses the kept bytes
#: counts, RENDERS in a row then one every RENDERS_WINDOW_S / RENDERS = 10 s — a person opens a few asset pages a minute,
#: and a page someone opened within 5 s is kept for all. The machine renders at most about 20 a minute (one at a time,
#: a duty ceiling of a quarter): one address keeps at most some 6 of them, the others the rest
RENDERS, RENDERS_WINDOW_S = 10, 100
#: THE WORDS OF A REFUSAL, `orders.budget.Busy`'s
BUSY = "Busy"
FORWARDED = "X-Forwarded-For"


class Limited(Exception):
    """A client past its limit: « Busy — try again in N s »."""

    def __init__(self, seconds: float):
        self.seconds = max(1, math.ceil(seconds))
        super().__init__(f"{BUSY} — try again in {self.seconds} s")


def _address(text):
    """An IP address, its IPv4-mapped IPv6 spelling read as the IPv4 — or None."""
    try:
        ip = ipaddress.ip_address(text.strip()) if isinstance(text, str) else None
    except ValueError:
        return None
    return ip.ipv4_mapped if getattr(ip, "ipv4_mapped", None) else ip


def forwarded(peer, headers):
    """THE CLIENT'S ADDRESS: the peer's; the last X-Forwarded-For entry when the peer is loopback and that entry is an
    address. None for a peer that is no address."""
    ip = _address(peer)
    if ip is None or not ip.is_loopback:
        return ip
    hops = ",".join(headers.get_all(FORWARDED) or ()).split(",")
    return _address(hops[-1]) or ip


def tag(client: str) -> str:
    """WHAT A SESSION'S RECORD KEEPS OF THE CLIENT THAT OPENED IT: a digest of its key, not the address written out —
    personal data all the same (an IPv4's digest is found again by trying them all), kept as long as the session and
    removed with it."""
    return hashlib.sha256(f"oi-client|{client}".encode()).hexdigest()[:32]


def client_of(peer, headers) -> str:
    """THE CLIENT A LIMIT COUNTS: the address `forwarded` names, an IPv6 one as its /64."""
    ip = forwarded(peer, headers)
    if ip is None:
        return str(peer)
    if ip.version == 6:
        return str(ipaddress.ip_network(f"{ip}/64", strict=False))
    return str(ip)


def from_machine(peer, headers) -> bool:
    """A REQUEST FROM THIS MACHINE ITSELF — the SSH tunnel, a check run on it: a loopback peer and no X-Forwarded-For at
    all (Caddy always sets one, the dashboard passes it on: `scripts/machine/dashboard_server.py`, `_client`). The one
    rule for every operator's switch — the profilers of the asset page, of its view and of the proposed prices
    (amendment 3.7: no password in front of the app, any fresh key signs in); the client a limit counts is
    `client_of`'s."""
    try:
        ip = ipaddress.ip_address(str(peer).split("%", 1)[0])
    except ValueError:
        return False
    ip = getattr(ip, "ipv4_mapped", None) or ip
    return ip.is_loopback and not headers.get_all(FORWARDED)


def renders(clock=time.monotonic) -> "SignInLimits":
    """THE ASSET PAGE'S RENDERS PER ADDRESS (RENDERS per RENDERS_WINDOW_S), the same bucket and the same client."""
    return SignInLimits(clock=clock, posts=RENDERS, window_s=RENDERS_WINDOW_S)


class SignInLimits:
    """THE TWO LIMITS, per client (see the module). `clock`: seconds, monotonic."""

    def __init__(self, *, clock=time.monotonic, posts: int = POSTS, window_s: float = WINDOW_S,
                 sessions: int = SESSIONS, live: int = LIVE, clients: int = CLIENTS):
        self.clock, self.posts, self.rate, self.sessions, self.clients = clock, posts, posts / window_s, sessions, clients
        self.live = live
        #: {client: [tokens, when]}, least recently seen first; the sessions a sign-out is ending now
        self._buckets, self._lock, self._ending = OrderedDict(), threading.Lock(), set()

    def _keep(self, table: OrderedDict, client: str, value):
        """`client`'s entry, the most recent; the oldest forgotten past CLIENTS."""
        got = table.pop(client, None)
        table[client] = value if got is None else got
        while len(table) > self.clients:
            table.popitem(last=False)
        return table[client]

    @contextmanager
    def ending(self, key):
        """ONE SIGN-OUT AT A TIME PER SESSION (`key`, its digest; None, none): True for the one that holds it — the
        others, False, are charged as any POST before any store work (Codex adversarial review of ffa1aa55)."""
        with self._lock:
            mine = key is not None and key not in self._ending
            if mine:
                self._ending.add(key)
        try:
            yield mine
        finally:
            if mine:
                with self._lock:
                    self._ending.discard(key)

    def ceiling(self, client: str) -> dict:
        """WHAT `sessions.SessionStore.open` IS GIVEN to keep `client` under its ceiling: its tag and SESSIONS."""
        return {"client": tag(client), "most": self.sessions, "within": OPENED_S, "live": self.live,
                "unused_s": UNUSED_S}

    def take(self, client: str) -> None:
        """ONE SIGN-IN POST of `client`, or Limited."""
        with self._lock:
            now = self.clock()
            bucket = self._keep(self._buckets, client, [float(self.posts), now])
            bucket[0] = min(float(self.posts), bucket[0] + (now - bucket[1]) * self.rate)
            bucket[1] = now
            if bucket[0] < 1:
                raise Limited((1 - bucket[0]) / self.rate)
            bucket[0] -= 1

