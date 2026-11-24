"""THE SIGN-IN'S LIMITS PER CLIENT, AT THE PUBLIC DOOR — beta Mainnet mandate (rev. 3) §9.1; plan A5 §9, §10.

The Mainnet app is served with no password in front of it (Vincent's decision): the password was the door the sign-in
relied on. Two limits take its place, per client, in memory (one process, `ThreadingHTTPServer`, as `siwe.Nonces`):

    the four sign-in POSTs (challenge, verify, sign-out, resume)   POSTS per WINDOW_S, a token bucket
    the live sessions /verify opened from one client              SESSIONS at most

Past either, « Busy — try again in N s » (429, the words of `orders.budget.Busy`). Nothing else is limited: exits,
orders and reads never pass here, and another client's sessions are never touched.

THE NUMBERS. A sign-in is three POSTs (a resume tried, a challenge, a verify), a sign-out one: POSTS = 30 per five
minutes is ten sign-ins in a row from one address, then one every half-minute — beyond any user, a household or an
office behind one address included. A flood held to it keeps at most 60 nonces outstanding per client (a burst of 30,
then 30 more over a nonce's five minutes), so the cap of 10 000 (`siwe.NONCE_LIMIT`) takes some 170 distinct clients
instead of one. A browser holds one session (a sign-in over it closes it first, `routes`); SESSIONS = 20 live sessions
opened from one address is twenty browsers signing in from it — and since the service started only: the count is in
memory, a restart forgets it.

THE CLIENT (`client_of`): the TCP peer — or, ONLY WHEN THAT PEER IS LOOPBACK (the local proxy), the LAST entry of
X-Forwarded-For: the address the outermost trusted proxy saw (Caddy sets it, ≥ 2.5 replacing what the client sent,
older versions appending to it — the last entry is Caddy's either way). A header alone is never believed. Through two
hops (Caddy → dashboard → this service) the dashboard passes Caddy's view on (`scripts/machine/dashboard_server.py`,
`_client`): every user one loopback address would lock everyone out at the first flood. A request with no
X-Forwarded-For from a loopback peer is this machine's own (`from_machine`): the tunnel, a check — never Caddy's. An IPv6 client is its /64 — a
subscriber's prefix, whose 2^64 addresses would otherwise be as many clients.

MEMORY BOUNDED: each table holds at most CLIENTS clients (the least recently seen forgotten first — forgetting a client
only ever gives it back its allowance, never refuses anyone), a client's sessions at most SESSIONS digests: some 10 MB
at worst."""
from __future__ import annotations

import ipaddress
import math
import threading
import time
from collections import OrderedDict
from contextlib import contextmanager

from . import sessions

#: THE WINDOW AND THE POSTS IT ALLOWS ONE CLIENT — the burst, and the rate it comes back at (POSTS / WINDOW_S)
WINDOW_S = 300
POSTS = 30
#: THE LIVE SESSIONS /verify OPENS FROM ONE CLIENT
SESSIONS = 20
#: THE CLIENTS EACH TABLE REMEMBERS
CLIENTS = 4096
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


def from_machine(peer, headers) -> bool:
    """A REQUEST FROM THIS MACHINE ITSELF — the SSH tunnel, a check run on it: a loopback peer and no X-Forwarded-For at
    all. Caddy always sets one, and the dashboard passes it on (`_client`): a public request is never this machine's.
    What only the operator may ask is judged by it (the asset page's `profile=1`, `app/web_decide.py`)."""
    ip = _address(peer)
    return ip is not None and ip.is_loopback and not headers.get_all(FORWARDED)


def client_of(peer, headers) -> str:
    """THE CLIENT A LIMIT COUNTS: the address `forwarded` names, an IPv6 one as its /64."""
    ip = forwarded(peer, headers)
    if ip is None:
        return str(peer)
    if ip.version == 6:
        return str(ipaddress.ip_network(f"{ip}/64", strict=False))
    return str(ip)


class SignInLimits:
    """THE TWO LIMITS, per client (see the module). `clock`: seconds, monotonic."""

    def __init__(self, *, clock=time.monotonic, posts: int = POSTS, window_s: float = WINDOW_S,
                 sessions: int = SESSIONS, clients: int = CLIENTS):
        self.clock, self.posts, self.rate, self.sessions, self.clients = clock, posts, posts / window_s, sessions, clients
        #: {client: [tokens, when]} and {client: [the digests of the sessions it opened]}, least recently seen first
        self._buckets, self._sessions = OrderedDict(), OrderedDict()
        self._lock, self._opening = threading.Lock(), threading.Lock()

    def _keep(self, table: OrderedDict, client: str, value):
        """`client`'s entry, the most recent; the oldest forgotten past CLIENTS."""
        got = table.pop(client, None)
        table[client] = value if got is None else got
        while len(table) > self.clients:
            table.popitem(last=False)
        return table[client]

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

    @contextmanager
    def opening(self, client: str, store: sessions.SessionStore):
        """A SESSION ABOUT TO OPEN FOR `client`: Limited at its ceiling — its sessions still live in `store` counted,
        paused ones too —; else the body runs and calls the function given with the token it opened. One opening at a
        time: two never pass the count together."""
        with self._opening:
            known = self._sessions.get(client, ())
            live = store.live(known) if known else set()
            mine = [d for d in known if d in live]
            if len(mine) >= self.sessions:
                self._keep(self._sessions, client, mine)[:] = mine
                raise Limited(WINDOW_S)
            opened = []
            yield opened.append
            self._keep(self._sessions, client, mine)[:] = mine + [sessions.digest(t) for t in opened]
