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

import json
import os
import urllib.request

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
#: network says where the order goes instead (« Hyperliquid ») or drops the word.
VENUE = "Hyperliquid"


def shown(network: "str | None" = None) -> "str | None":
    """« Testnet » on Testnet; None on Mainnet — never named."""
    return LABELS[TESTNET] if (network or current()) == TESTNET else None


def where(network: "str | None" = None) -> str:
    """Where an order goes, in a sentence: « Testnet » on Testnet, « Hyperliquid » on Mainnet."""
    return shown(network) or VENUE


def prefix(network: "str | None" = None) -> str:
    """« Testnet » before a noun on Testnet (« the Testnet campaign »), nothing on Mainnet (« the campaign »)."""
    s = shown(network)
    return f"{s} " if s else ""


def info_url(network: str) -> str:
    from ..machine.hl_transport import ENDPOINTS
    return ENDPOINTS[network] + "/info"


def reader(network: "str | None" = None, *, timeout: float = 10):
    """`body → json` against the network's public `info`: no key. THE ONE READER of the account's network, built
    here once — the approval service, the pages, the notifier and the watch all read through it."""
    url = info_url(network or current())

    def read(body):
        request = urllib.request.Request(url, data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=timeout) as answer:
            return json.load(answer)
    return read
