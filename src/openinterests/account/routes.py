"""THE SIGN-IN ROUTES — plan A5 (wallet connection), lot L1, §4; beta Mainnet mandate (rev. 3) §4.2, §5, §9.1.

Four routes of the decisions service, of kind MARKET (`web_decide.ROUTES`), served in « session » mode only — in
« single » mode (Vincent's Testnet) each answers 409, no session existing there:

    GET  /api/account/me         {"address": the session's | null, "chainId": the chain it was signed on | null}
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


def refused_page(status: int, say: str) -> str:
    """A PAGE REFUSED, in its words. For want of a session (401), with our script: arrived by a link from another site,
    the session's cookie (SameSite=Strict) was not sent — the script asks for it, and loads the same address again if
    a session is there (plan A5, lot L3, §5 I6; `ui.LIVE_JS`). The dashboard's own pages say it the same way."""
    if status != 401:
        return f"<!doctype html><title>{say}</title><p>{say}"
    return f'<!doctype html><html data-oi-arrive><base href="/"><title>{say}</title><p>{say}<script src="oi.js"></script>'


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
        #: AND THE CHAIN IT WAS SIGNED ON: a chain changed in the wallet while no page was open closes it at the next
        #: page (plan A5, lot L3; Codex adversarial review of #1390)
        who = sessions.account_of(cookie, store)
        return 200, {"address": who, "chainId": store.chain_of(tokens[0]) if who else None}, []
    if not _ours(headers, signin.uri):
        return 403, {"say": "Refused."}, []
    try:
        if path == CHALLENGE_PATH:
            #: Anyone may ask: the nonces outstanding are bounded here (`siwe.NONCE_LIMIT`, then Busy); a limit per client
            #: is a condition of the opening, at the public door (plan A5 §9, §10)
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
        #: session's, so a tab left on A never closes the session of B another tab has just opened. 204 only when the
        #: session presented is closed, or none was; two session cookies say nothing (400), an unreadable store neither
        #: (503) — security review of 727099f6. The cookie is left as it is: a closed token is nobody, and an answer
        #: arriving after another tab's verify never deletes the newer session's (Codex adversarial review of 727099f6)
        shown = sessions.address_of(body.get("address"))
        if len(tokens) > 1:
            raise ValueError("two session cookies")
        owner = store.close_if(tokens[0], shown) if tokens else None
        if owner is not None and owner != shown:
            return 409, {"address": owner}, []
        return 204, None, []
    except ValueError:
        return 400, {"say": "Refused."}, []
    except siwe.Busy:
        return 503, {"say": "Busy."}, []
    #: THE STORE UNREAD, ITS LOCK DENIED, A WRITE FAILED: an answer all the same, nothing said done (Codex adversarial
    #: review of 8799e2c8)
    except (sessions.StoreUnreadable, OSError):
        return 503, {"say": "Unavailable."}, []
