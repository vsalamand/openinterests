"""THE SIGN-IN ROUTES — plan A5 (wallet connection), lot L1, §4; beta Mainnet mandate (rev. 3) §4.2, §5, §9.1.

Four routes of the decisions service, of kind MARKET (`web_decide.ROUTES`), served in « session » mode only — in
« single » mode (Vincent's Testnet) each answers 409, no session existing there:

    GET  /api/account/me         {"address": the session's | null}
    POST /api/account/challenge  {address, chainId} -> {"message"}: the EIP-4361 text; the address proves nothing
    POST /api/account/verify     {message, signature} -> {"address"} and the session cookie, for the RECOVERED signer;
                                 the session the request presented is closed first (no fixation); 401 for any refusal
    POST /api/account/signout    {address}: the address the page showed — the session closes only if it is that
                                 address's; another one (reopened by another tab) stays: 409 {"address": its}

The three POSTs come from our own pages only: `Origin` is exactly OI_PUBLIC_ORIGIN, `Sec-Fetch-Site` same-origin when
sent (403 otherwise), on top of the `X-OI-Decide` header every POST needs. OI_PUBLIC_ORIGIN is the host's one setting
(§9.1): the domain and URI the wallet signs, the origin compared."""
from __future__ import annotations

import logging
import os
import re

from . import request, sessions, siwe

log = logging.getLogger(__name__)

ORIGIN_ENV = "OI_PUBLIC_ORIGIN"
#: THE CHAINS A SIGN-IN IS ACCEPTED ON (plan A5 §4.2, I5): Ethereum, Arbitrum One, HyperEVM, Base — none imposed
CHAINS = (1, 42161, 999, 8453)
ME_PATH = "/api/account/me"
CHALLENGE_PATH, VERIFY_PATH, SIGNOUT_PATH = "/api/account/challenge", "/api/account/verify", "/api/account/signout"
POSTS = (CHALLENGE_PATH, VERIFY_PATH, SIGNOUT_PATH)
#: SCHEME, HOST, OPTIONAL PORT — nothing else: an origin as a browser writes it in `Origin`
_ORIGIN = re.compile(r"https?://[a-z0-9.-]+(?::[0-9]{1,5})?")


def public_origin(environ=None) -> str:
    """OI_PUBLIC_ORIGIN, or ValueError: absent, or anything but `scheme://host[:port]` in lower case."""
    got = (os.environ if environ is None else environ).get(ORIGIN_ENV) or ""
    if not _ORIGIN.fullmatch(got):
        raise ValueError(f"{ORIGIN_ENV}={got!r}: the public origin, scheme://host[:port], is required in session mode")
    return got


def signin(environ=None) -> siwe.SignIn:
    """THE SERVICE'S SIGN-IN, built at its start in « session » mode — or no start: without OI_PUBLIC_ORIGIN, or
    without the Ethereum library, the first sign-in would fail (plan A5 §4.1)."""
    origin = public_origin(environ)
    import eth_account  # noqa: F401
    import eth_utils  # noqa: F401
    return siwe.SignIn(domain=origin.split("://", 1)[1], uri=origin, chain_ids=CHAINS, nonces=siwe.Nonces())


def _ours(headers, origin: str) -> bool:
    """A request our own page made: one `Origin`, ours; `Sec-Fetch-Site` same-origin when the browser sends it."""
    sites = headers.get_all("Sec-Fetch-Site") or []
    return (headers.get_all("Origin") or []) == [origin] and sites in ([], ["same-origin"])


def answer(path: str, headers, body: dict, signin, store: sessions.SessionStore) -> tuple:
    """(status, JSON body or None, extra headers) for one of the four routes."""
    if request.mode() != request.SESSION or signin is None:
        return 409, {"say": "Not in session mode."}, []
    cookie = "; ".join(headers.get_all("Cookie") or ())
    tokens = sessions._cookie_values(cookie, sessions.COOKIE_NAME)
    if path == ME_PATH:
        return 200, {"address": sessions.account_of(cookie, store)}, []
    if not _ours(headers, signin.uri):
        return 403, {"say": "Refused."}, []
    try:
        if path == CHALLENGE_PATH:
            return 200, {"message": signin.challenge(body.get("address"), body.get("chainId"))}, []
        if path == VERIFY_PATH:
            #: NO FIXATION: whatever session the request presented ends before any other opens
            for token in tokens:
                store.close(token)
            try:
                token, address = siwe.sign_in(signin, store, body.get("message"), body.get("signature"))
            except siwe.Refused as refused:
                log.info("sign-in refused: %s", refused.reason)
                return 401, {"say": "Not signed in."}, []
            return 200, {"address": address}, [("Set-Cookie", sessions.set_cookie(token))]
        #: SIGN-OUT, CONDITIONAL (plan A5 §4.1, B1): the address posted identifies no one — it is compared with the
        #: session's, so a tab left on A never closes the session of B another tab has just opened
        shown = sessions.address_of(body.get("address"))
        current = store.resolve(tokens[0]) if len(tokens) == 1 else None
        if current is not None and current != shown:
            return 409, {"address": current}, []
        if current is not None:
            store.close(tokens[0])
        return 204, None, [("Set-Cookie", sessions.clear_cookie())]
    except ValueError:
        return 400, {"say": "Refused."}, []
    except siwe.Busy:
        return 503, {"say": "Busy."}, []
    except sessions.StoreUnreadable:
        return 503, {"say": "Unavailable."}, []
