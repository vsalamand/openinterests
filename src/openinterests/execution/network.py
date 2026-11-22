"""THE CIRCUIT'S NETWORK, CHOSEN ONCE (Mainnet readiness plan, M1; ratified by Vincent 2026-10-19).

One deployment runs one network, declared by its units in `OI_NETWORK`, without a default: `testnet` or `mainnet`.
- The GO must name the same network (`campaign.read_go`); the Mainnet unit, ratified by Vincent, is the consent the
  transport requires (`i_know_this_is_real`), and only a GO naming Mainnet opens orders there.
- Every reading of the account — balance, positions, orders, fills, funding, the quote's book and marks — goes to
  this network, through `reader`; the levels of a recommendation stay Mainnet's, as they always were.
- Each network keeps its own journal, trades log, state and GO (`trader.paths`): `testnet/` and `mainnet/`. A
  position opened on a network is managed on that network, never on the other; a network opens no new entry while
  the other holds an open trade or one its log cannot tell (`Trader._elsewhere`): unknown is never flat, and the
  positions admitted on the network keep being managed and closed.

Nothing here chooses for the caller: an unset or unknown network is a refusal, never Testnet by default.
"""
from __future__ import annotations

import gzip
import http.client
import json
import os
import threading
import urllib.error
import urllib.request
from urllib.parse import urlsplit

ENV = "OI_NETWORK"
TESTNET, MAINNET = "testnet", "mainnet"
NETWORKS = (TESTNET, MAINNET)
LABELS = {TESTNET: "Testnet", MAINNET: "Mainnet"}
WEBSOCKETS = {TESTNET: "wss://api.hyperliquid-testnet.xyz/ws", MAINNET: "wss://api.hyperliquid.xyz/ws"}


class NetworkUnset(ValueError):
    """No network declared, or one this code does not know: nothing is read, nothing is sent."""


def current(environ=None) -> str:
    """The network the units declare (`OI_NETWORK`), checked; never a default."""
    got = (os.environ if environ is None else environ).get(ENV, "")
    if got not in NETWORKS:
        raise NetworkUnset(f"{ENV} is {got!r}: declare {' or '.join(NETWORKS)} — no network is assumed")
    return got


def other(network: str) -> str:
    return MAINNET if network == TESTNET else TESTNET


def label(network: str) -> str:
    """« Testnet » or « Mainnet », as the pages and the messages say it."""
    return LABELS[network]


#: THE NETWORK A SCREEN NAMES (Vincent, 2026-10-19, a global rule): « Testnet » only — it says the trade is not real —;
#: Mainnet is never named in a journey, on a page, a button, a message or the account menu. A sentence that named the
#: network says where the order goes instead (« Hyperliquid ») or drops the word. ONE EXCEPTION, ON TESTNET ONLY (Vincent,
#: 2026-11-14): an idea's prices, Mainnet's, are named beside the order's, Testnet's (`two_networks`).
VENUE = "Hyperliquid"


def shown(network: "str | None" = None) -> "str | None":
    """« Testnet » on Testnet; None on Mainnet — never named."""
    return LABELS[TESTNET] if (network or current()) == TESTNET else None


#: TWO NETWORKS ON ONE PAGE, EACH NAMED (Vincent, 2026-11-14): on Testnet an idea's price and observations are Mainnet's
#: — its candles judge it, framing 61 §5.2 — while the chart and the order ticket are Testnet's; each says its network
#: where its prices are (« Mainnet price », « Testnet price »). On Mainnet they are one network's: nothing is named.
def two_networks() -> bool:
    """True on Testnet, where an idea's prices (Mainnet's) and the order's (Testnet's) differ; False on Mainnet and when
    no network is declared — a label is never guessed."""
    try:
        return current() == TESTNET
    except NetworkUnset:
        return False


def where(network: "str | None" = None) -> str:
    """Where an order goes, in a sentence: « Testnet » on Testnet, « Hyperliquid » on Mainnet."""
    return shown(network) or VENUE


def prefix(network: "str | None" = None) -> str:
    """« Testnet » before a noun on Testnet (« the Testnet campaign »), nothing on Mainnet (« the campaign »)."""
    s = shown(network)
    return f"{s} " if s else ""


def info_url(network: str) -> str:
    from openinterests.execution.hl_transport import ENDPOINTS
    return ENDPOINTS[network] + "/info"


#: THE CONNECTIONS KEPT (Vincent, 2026-11-04: « lectures réseau »): opening a TLS connection took 0.1–0.18 s of a
#: 0.34–0.42 s read from the VPS, up to 0.9 s when it was busy, and its one processor each time. Idle HTTPS connections
#: per host, shared by the service's request threads (one thread per request: a thread's own would never serve twice)
_POOL: dict = {}
_POOL_LOCK = threading.Lock()
_https = http.client.HTTPSConnection


def _post_kept(url: str, payload: bytes, timeout: float):
    """`url`'s JSON answer to `payload` over a kept connection: a kept one the server closed is opened again once; a
    new one that fails is never retried. Asked compressed; a status other than 200 raises, as urllib's did."""
    u = urlsplit(url)
    for attempt in (1, 2):
        with _POOL_LOCK:
            idle = _POOL.get(u.netloc) or []
            #: THE SECOND ATTEMPT OPENS A NEW CONNECTION (VPS, 2026-11-04 16:19 UTC: three kept connections, all closed
            #: by the server after a pause; the retry took the next one, closed too — « market not read »)
            conn = idle.pop() if idle and attempt == 1 else None
        fresh = conn is None
        if fresh:
            conn = _https(u.hostname, u.port or 443, timeout=timeout)
        try:
            conn.request("POST", u.path, body=payload,
                         headers={"Content-Type": "application/json", "Accept-Encoding": "gzip"})
            answer = conn.getresponse()
            data = answer.read()
        except (OSError, http.client.HTTPException):
            conn.close()
            if fresh or attempt == 2:
                raise
            with _POOL_LOCK:                                # idle as long as this one: closed too, likely
                stale = _POOL.pop(u.netloc, [])
            for other in stale:
                other.close()
            continue
        if answer.status != 200:
            conn.close()
            raise urllib.error.HTTPError(url, answer.status, answer.reason, None, None)
        with _POOL_LOCK:
            _POOL.setdefault(u.netloc, []).append(conn)
        if (answer.getheader("Content-Encoding") or "").lower() == "gzip":
            data = gzip.decompress(data)
        return json.loads(data)


def reader(network: "str | None" = None, *, timeout: float = 10):
    """`body → json` against the network's public `info`: no key. THE ONE READER of the account's network, built
    here once — the approval service, the pages, the notifier and the watch all read through it, over connections
    kept open (`_post_kept`)."""
    url = info_url(network or current())

    def read(body):
        return _post_kept(url, json.dumps(body).encode(), timeout)
    return read
