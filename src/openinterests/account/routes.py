"""THE SIGN-IN ROUTES — plan A5 (wallet connection), lot L1, §4; beta Mainnet mandate (rev. 3) §4.2, §5, §9.1.

Five routes of the decisions service, of kind MARKET (`web_decide.ROUTES`), served in « session » mode only — in
« single » mode (Vincent's Testnet) each answers 409, no session existing there:

    GET  /api/account/me         {"address": the session's | null, "chainId": the chain it was signed on | null}
    POST /api/account/challenge  {address, chainId} -> {"message"}: the EIP-4361 text; the address proves nothing
    POST /api/account/verify     {message, signature} -> {"address"} and the session cookie, for the RECOVERED signer;
                                 the session the request presented is closed first (no fixation); 401 for any refusal
    POST /api/account/signout    {address[, close]}: the address the page showed — the session is PAUSED only if it
                                 is that address's (Vincent, 2026-11-19), closed with `close` (« Disable trading »);
                                 another live one (reopened by another tab) stays: 409 {"address": its}
    POST /api/account/resume     {address, chainId}: the wallet connected again — the session the cookie names given
                                 back without a signature, only if bound to that address and chain; 401 otherwise, and
                                 the page signs in (`sessions.SessionStore.resume`)

THE FOUR POSTS ARE LIMITED PER CLIENT (`limits`): POSTS per window, and the live sessions /verify opens from one
client — past either, 429 « Busy — try again in N s », the client named by the TCP peer or, behind the local proxy
only, by its X-Forwarded-For (the Mainnet app is served without a password in front of it).

The four POSTs come from our own pages only: `Origin` is exactly OI_PUBLIC_ORIGIN, `Sec-Fetch-Site` same-origin when
sent (403 otherwise), on top of the `X-OI-Decide` header every POST needs. OI_PUBLIC_ORIGIN is the host's one setting
(§9.1): the domain and URI the wallet signs, the origin compared."""
from __future__ import annotations

import logging
import os
import re

from . import limits as door, request, sessions, siwe

log = logging.getLogger(__name__)

ORIGIN_ENV = "OI_PUBLIC_ORIGIN"
#: THE CHAINS A SIGN-IN IS ACCEPTED ON (plan A5 §4.2, I5): Ethereum, Arbitrum One, HyperEVM, Base — none imposed
CHAINS = (1, 42161, 999, 8453)
ME_PATH = "/api/account/me"
CHALLENGE_PATH, VERIFY_PATH, SIGNOUT_PATH = "/api/account/challenge", "/api/account/verify", "/api/account/signout"
RESUME_PATH = "/api/account/resume"
POSTS = (CHALLENGE_PATH, VERIFY_PATH, SIGNOUT_PATH, RESUME_PATH)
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
    """A PAGE REFUSED, in its words — for another account (403). For want of a session (401) the desk sends the page's
    frame with the Connect window instead (`ui.connect_page`, plan A5, lot L4)."""
    return f"<!doctype html><title>{say}</title><p>{say}"


def _busy(busy) -> tuple:
    """A CLIENT PAST ITS LIMIT: 429, its words and the seconds to wait."""
    return 429, {"say": str(busy)}, [("Retry-After", str(busy.seconds))]


def _charge(limits: door.SignInLimits, client: str):
    """One POST of `client` counted: None, or its refusal (429)."""
    try:
        limits.take(client)
    except door.Limited as busy:
        return _busy(busy)
    return None


def _sign_out(tokens, body, store, limits, client, mine: bool) -> tuple:
    """SIGN-OUT, CONDITIONAL (plan A5 §4.1, B1): the address posted identifies no one — it is compared with the session's,
    so a tab left on A never pauses the session of B another tab has just opened. PAUSED, NOT CLOSED (Vincent,
    2026-11-19), closed with `close` (« Disable trading »). 204 only when the session presented is paused or closed, or
    none was; two session cookies say nothing (400), an unreadable store neither (503) — security review of 727099f6.
    The cookie is left as it is: a paused or closed token is nobody, and an answer arriving after another tab's verify
    never deletes the newer session's (Codex adversarial review of 727099f6).

    NEVER HELD BY THE POSTS' LIMIT WHEN IT ENDS SOMETHING: a flood from a user's address never keeps that user from
    pausing its live session or closing it (Codex adversarial review of 568ae5a4). Judged before (`_ending`), by the one
    sign-out of that session under way (`mine`, `limits.ending`: overlapping ones are charged before any store work —
    review of ffa1aa55), and after: one that ended nothing after all is charged then (review of d49dab58)."""
    ending = mine and _ending(tokens, body, store)
    if not ending:
        busy = _charge(limits, client)
        if busy:
            return busy
    try:
        shown, close = sessions.address_of(body.get("address")), body.get("close", False)
        if len(tokens) > 1 or not isinstance(close, bool):
            raise ValueError("two session cookies")
        ended = []
        owner = store.sign_out(tokens[0], shown, close=close, ended=ended) if tokens else None
    except ValueError:
        return 400, {"say": "Refused."}, []
    except (sessions.StoreUnreadable, OSError):
        return 503, {"say": "Unavailable."}, []
    answer = (409, {"address": owner}, []) if owner is not None and owner != shown else (204, None, [])
    return (_charge(limits, client) or answer) if ending and not ended else answer


def _ending(tokens, body, store) -> bool:
    """WHETHER A SIGN-OUT WILL END SOMETHING, as the store reads now (without its lock): one session presented, still
    there, the address posted its own, and a pause of a live one or a close (`close` a yes or no)."""
    close = body.get("close", False)
    if len(tokens) != 1 or not isinstance(close, bool):
        return False
    held = store.held(tokens[0])
    try:
        shown = sessions.address_of(body.get("address"))
    except ValueError:
        return False
    return held is not None and held.get("address") == shown and (close or not held.get("paused"))


def _ours(headers, origin: str) -> bool:
    """A request our own page made: one `Origin`, ours; `Sec-Fetch-Site` same-origin when the browser sends it."""
    sites = headers.get_all("Sec-Fetch-Site") or []
    return (headers.get_all("Origin") or []) == [origin] and sites in ([], ["same-origin"])


def answer(path: str, headers, body: dict, signin, store: sessions.SessionStore, *, limits: door.SignInLimits,
           peer) -> tuple:
    """(status, JSON body or None, extra headers) for one of the five routes; `peer`, the TCP peer's address, which
    with `headers` names the client `limits` counts."""
    if request.mode() != request.SESSION or signin is None:
        return 409, {"say": "Not in session mode."}, []
    cookie = "; ".join(headers.get_all("Cookie") or ())
    tokens = sessions._cookie_values(cookie, sessions.COOKIE_NAME)
    if path == ME_PATH:
        #: AND THE CHAIN IT WAS SIGNED ON: a chain changed in the wallet while no page was open closes it at the next
        #: page (plan A5, lot L3; Codex adversarial review of #1390)
        who = sessions.account_of(cookie, store)
        return 200, {"address": who, "chainId": store.chain_of(tokens[0]) if who else None}, []
    #: EVERY SIGN-IN POST COUNTED, BEFORE ANYTHING IS READ OR WRITTEN — refused ones too (no password at the door) —
    #: EXCEPT A SIGN-OUT THAT ENDS SOMETHING (below, `_sign_out`)
    client = door.client_of(peer, headers)
    if path != SIGNOUT_PATH or not _ours(headers, signin.uri):
        busy = _charge(limits, client)
        if busy:
            return busy
    if not _ours(headers, signin.uri):
        return 403, {"say": "Refused."}, []
    if path == SIGNOUT_PATH:
        with limits.ending(sessions.digest(tokens[0]) if len(tokens) == 1 else None) as mine:
            return _sign_out(tokens, body, store, limits, client, mine)
    try:
        if path == CHALLENGE_PATH:
            #: Anyone may ask: the nonces outstanding are bounded here (`siwe.NONCE_LIMIT`, then Busy), and each client's
            #: share of them by its limit above (`limits.POSTS`)
            return 200, {"message": signin.challenge(body.get("address"), body.get("chainId"))}, []
        if path == VERIFY_PATH:
            #: NO FIXATION: whatever session the request presented ends before any other opens — in the store's one lock
            #: with the new one's opening and the client's ceiling (`limits.SESSIONS` opened per `limits.OPENED_S`),
            #: after the signature (Codex adversarial review of 2bb9bf0a: closed first, a concurrent sign-in of the same
            #: client took its place). Refused at the ceiling, nothing opened and nothing closed. TWO SESSION COOKIES SAY
            #: NOTHING (400), as for resume and sign-out — before any store work: each was closed in its own lock (Codex
            #: adversarial review of d674d425: thousands per POST)
            if len(tokens) > 1:
                raise ValueError("two session cookies")
            try:
                token, address = siwe.sign_in(signin, store, body.get("message"), body.get("signature"),
                                              replacing=tokens, **limits.ceiling(client))
            except sessions.Full as full:
                return _busy(door.Limited(full.seconds))
            except siwe.Refused as refused:
                for token in tokens:
                    store.close(token)
                log.info("sign-in refused: %s", refused.reason)
                return 401, {"say": "Not signed in."}, []
            return 200, {"address": address}, [("Set-Cookie", sessions.set_cookie(token))]
        if path == RESUME_PATH:
            #: RESUMED WITHOUT A SIGNATURE (Vincent, 2026-11-19): the session THIS cookie names, only to the address and
            #: on the chain it is bound to — the address posted is a condition, never an identity; nothing else opened.
            #: No cookie set: the token is the one the browser holds already
            shown, chain = sessions.address_of(body.get("address")), body.get("chainId")
            if len(tokens) > 1 or not isinstance(chain, int) or isinstance(chain, bool):
                raise ValueError("two session cookies, or no chain")
            who = store.resume(tokens[0], shown, chain_id=chain) if tokens else None
            if who is None:
                return 401, {"say": "Not signed in."}, []
            return 200, {"address": who}, []
        raise AssertionError(path)                     # the four POSTs only (`web_decide.ROUTES`)
    except ValueError:
        return 400, {"say": "Refused."}, []
    except siwe.Busy:
        return 503, {"say": "Busy."}, []
    #: THE STORE UNREAD, ITS LOCK DENIED, A WRITE FAILED: an answer all the same, nothing said done (Codex adversarial
    #: review of 8799e2c8)
    except (sessions.StoreUnreadable, OSError):
        return 503, {"say": "Unavailable."}, []
