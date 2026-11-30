"""THE SIGNED-IN SESSION — beta Mainnet mandate (rev. 3) §4.2, §5, §9.1; code home §10.3 (`account/`).

A session opens only after `siwe.SignIn.verify` has recovered the address from a wallet signature, and it is bound to
that address (EIP-4361: « sessions MUST be bound to the address »). The server never believes an address sent by the
page: a route learns who asks from `account_of` alone.

PAUSED, NOT CLOSED (Vincent, 2026-11-19, over plan A5 §4.1: « un sign out sur Hyperliquid ne conduit pas à une nouvelle
signature lors de la reconnexion suivante. Il faut le même comportement »): « Sign out », an account change, a wallet
disconnect or a network change in the wallet PAUSE this browser's session (`sign_out`, through the sign-out route) —
while paused it serves no account to any read (`resolve`, `record`, `chain_of`): every page answers as signed out, every
signed route refuses. The wallet connected again in this browser, with the address and on the chain the session is
bound to, RESUMES it without a signature (`resume`): the server resumes only the session the cookie names, only to its
own address — never one the page sends; another address, or another chain, signs in (and that sign-in closes the paused
session the request presents, `routes`). The trust boundary is this browser, as with Hyperliquid's agent key kept in
it: the page reports the wallet's address (`eth_accounts`), which the server cannot verify without a signature.

The hard closes stay: « Disable trading » closes this browser's session (`sign_out(close=True)`); « sign out
everywhere » every session of the address (`close_all`); revoking the trading agent is a wallet signature on
Hyperliquid, not done here. A session of another device never ends by this browser's sign-out.

The token is opaque (`secrets.token_urlsafe`), handed to the browser once in an HttpOnly cookie; only its SHA-256 is
written, so a read of the file opens no session. One JSON file, written atomically (temp file + `os.replace`, mode
0600) under an `flock` on a sibling lock file — the pattern of `web_decide.Sessions` and `profile.locked`, not
imported from them: one writer at a time, across threads and processes."""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import secrets
import threading
import time
from collections.abc import Mapping
from contextlib import contextmanager
from pathlib import Path

from . import usage

#: HOW LONG A SESSION LIVES: 30 DAYS FROM ITS LAST USE (Vincent, 2026-11-19: 30 days, renewed on use, instead of 7 days
#: fixed) — each use renews it, with `seen`; a paused session is never renewed, and ends 30 days after its last use.
#: Unused for 30 days, the wallet signs again; and 180 days after the sign-in in any case (`MAX_S`). « Sign out
#: everywhere » (`close_all`) and « Disable trading » end it before.
SESSION_S = 30 * 86400
#: AND NEVER PAST 180 DAYS FROM ITS SIGN-IN, HOWEVER USED (security review of 01c8bdb0: sliding alone kept a used cookie
#: for ever) — the trading agent's own lifetime (Vincent, 2026-11-16); then the wallet signs again. Judged on every read
MAX_S = 180 * 86400
#: THE COOKIE OUTLIVES THE SESSION — 400 days, the longest a browser keeps one: the server's expiry, which slides, is the
#: session's. Never written again after the sign-in: an answer arriving after another tab's sign-in would put back an
#: older token (Codex adversarial review of 727099f6)
COOKIE_S = 400 * 86400
#: `seen` — and the expiry with it — is refreshed at most once a minute: without a write per request.
SEEN_EVERY_S = 60

#: THE COOKIE THE ROUTES MUST SET. `__Host-` makes the browser itself refuse it without Secure, with a Domain or
#: with a Path other than / — the « cookie of this single host » of §9.1.
COOKIE_NAME = "__Host-oi_session"
COOKIE_ATTRIBUTES = {
    "HttpOnly": "no script of the page — ours or one injected — can read the token (§5: a page script is the risk)",
    "Secure": "sent over HTTPS only, never in clear on the network; required by the __Host- prefix",
    "SameSite=Strict": "never sent on a request another site starts: no cross-site request acts as the account",
    "Path=/": "one session for the whole app, as the __Host- prefix requires; no Domain, so no subdomain sees it",
}

_ADDRESS = re.compile(r"0x[0-9a-fA-F]{40}")


def address_of(value) -> str:
    """`value` as a lower-case 0x address, or ValueError: the one form a session and its records carry."""
    if not isinstance(value, str) or not _ADDRESS.fullmatch(value):
        raise ValueError(f"not an address: {value!r}")
    return value.lower()


def digest(token: str) -> str:
    """What is written of a token: its SHA-256. The token is 256 bits of randomness, so no salt and no slow hash."""
    return hashlib.sha256(token.encode()).hexdigest()


class Full(Exception):
    """The client that asks has opened its most sessions lately (`SessionStore.open`, `limits.SESSIONS`); `seconds`,
    until the oldest of them no longer counts."""

    def __init__(self, seconds: float):
        super().__init__(f"full for {seconds} s")
        self.seconds = seconds


class StoreUnreadable(Exception):
    """The session store exists and cannot be read: nothing may be written over it."""


def _end(record) -> float:
    """THE INSTANT A SESSION ENDS: its sliding expiry, never past 180 days from its sign-in (`MAX_S`) — a record without
    its sign-in's date has already ended."""
    return min(record.get("expires", 0), record.get("created", float("-inf")) + MAX_S)


def _serves(record, now: float) -> bool:
    """WHETHER A SESSION'S RECORD SERVES ITS ACCOUNT NOW: a record, not paused, not ended — every read's one rule."""
    return isinstance(record, dict) and not record.get("paused") and _end(record) > now


def _renew(record, now: float) -> None:
    """USED NOW: `seen`, and its expiry 30 days on — never past its 180 days; no longer `unused`."""
    record["seen"], record["expires"] = int(now), min(int(now) + SESSION_S, record["created"] + MAX_S)
    record.pop("unused", None)


#: THE FIRST USES BEING WRITTEN NOW, {(store path, digest)} — one request per session waits for the lock (`resolve`)
_FIRST_USES: set = set()
_FIRST_GUARD = threading.Lock()
#: HOW LONG A FIRST USE WAITS FOR THE STORE'S LOCK (independent adversarial review of e8a8a077, [high]: unbounded, an
#: exit that was a session's first use waited for whatever writer held it). A write holds it a few milliseconds (a JSON
#: of the sessions, written then renamed); a quarter of a second covers a burst of them, and costs an exit nothing next
#: to its 5 s. Past it, the session served as read, its first use still owed: the next request of it writes it
FIRST_USE_WAIT_S = 0.25


class SessionStore:
    """The sessions, on disk: {sha256(token): {address, chain_id, created, seen, expires[, paused]}}."""

    def __init__(self, path, *, clock=time.time):
        self.path, self.clock = Path(path), clock
        self._lockfile = self.path.with_name(self.path.name + ".lock")

    @contextmanager
    def _locked(self, *, wait: "bool | float" = True):
        """The whole read-change-write under one `flock`: two opens of the lock file exclude each other, in one
        process too (each call opens its own descriptor). Never nested. `wait=False`: BlockingIOError when taken; a
        number: waited that many seconds at most, then BlockingIOError."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._lockfile.open("a") as f:
            if wait is True or wait is False:
                fcntl.flock(f, fcntl.LOCK_EX if wait else fcntl.LOCK_EX | fcntl.LOCK_NB)
            else:
                deadline = time.monotonic() + wait
                while True:
                    try:
                        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        break
                    except BlockingIOError:
                        if time.monotonic() >= deadline:
                            raise
                        time.sleep(0.005)
            try:
                yield
            finally:
                fcntl.flock(f, fcntl.LOCK_UN)

    def _load(self) -> dict:
        """The store as written; empty only when it was never written. A store that exists and cannot be read is
        StoreUnreadable, never an empty one: a write after it would replace every other session (Codex adversarial
        review of 6e4544c1)."""
        try:
            doc = json.loads(self.path.read_text())
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as exc:
            raise StoreUnreadable(f"the session store cannot be read ({type(exc).__name__})") from None
        if not isinstance(doc, dict):
            raise StoreUnreadable("the session store is not an object")
        return doc

    def _save(self, doc: dict) -> None:
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(doc, sort_keys=True))
        os.chmod(tmp, 0o600)
        os.replace(tmp, self.path)

    def _live(self, doc: dict, now: float) -> dict:
        return {h: s for h, s in doc.items() if isinstance(s, dict) and _end(s) > now}

    def open(self, address, *, chain_id: int, client: "str | None" = None, most: "int | None" = None,
             within: float = 0, live: "int | None" = None, unused_s: "int | None" = None, replacing=()) -> str:
        """A new session for `address` (already proved by a signature), its token returned once and never kept.
        Expired sessions are pruned on the way. `replacing`: the tokens the request presented, closed in the same lock
        (no fixation) — and only if this one opens. `client`, the tag of the client that asks (`limits.tag`), kept in
        the record; `most`, its ceiling: Full when that many sessions it opened within the last `within` seconds are
        still there — what it ADDED to the store lately (a replaced or closed session leaves nothing, to count or to
        read), never the sessions it keeps: none is closed or touched by it; `live`, the
        most sessions it opened still live, whatever their age: Full past it too, that client's sign-in alone. Counted
        and written under the one lock, so two never pass it together and none takes the place of one being replaced.
        `unused_s`: the session ends that soon unless used (`resolve`, `resume`), then lives by today's rule — what a
        scripted sign-in leaves behind lives a day, not 30."""
        address = address_of(address)
        token = secrets.token_urlsafe(32)
        with self._locked():
            now = int(self.clock())
            doc = self._live(self._load(), now)
            for presented in replacing:
                doc.pop(digest(presented), None)
            if most is not None:
                lately = sorted(s.get("created", 0) for s in doc.values()
                                if s.get("client") == client and s.get("created", 0) > now - within)
                if len(lately) >= most:
                    raise Full(lately[len(lately) - most] + within - now)
            if live is not None:
                ends = sorted(_end(s) for s in doc.values() if s.get("client") == client)
                if len(ends) >= live:
                    raise Full(ends[len(ends) - live] - now)
            doc[digest(token)] = {"address": address, "chain_id": int(chain_id), "created": now, "seen": now,
                                  "expires": now + (unused_s or SESSION_S), **({"client": client} if client else {}),
                                  **({"unused": True} if unused_s else {})}
            self._save(doc)
        #: THE SIGN-IN, IN THE USAGE EVENTS (lot A0): its account's keyed digest only — never waited for, never a failure
        usage.emit("signin", address, ref=digest(token))
        return token

    def resolve(self, token) -> "str | None":
        """The lower-case address of a live session, or None — unknown, closed or expired. An expired one is pruned;
        `seen` is refreshed at most every SEEN_EVERY_S."""
        if not isinstance(token, str) or not token:
            return None
        key = digest(token)
        try:
            record = self._load().get(key)
        except StoreUnreadable:
            return None                     # unread is nobody: a page answers as signed out, nothing is written
        #: A PAUSED SESSION SERVES NO ACCOUNT, and is never renewed (Vincent, 2026-11-19): only `resume` gives it back
        if not isinstance(record, dict) or record.get("paused"):
            return None
        #: EVERY EXPIRY IS JUDGED AT THE MOMENT OF USE — the clock read after the store, on every path (Codex
        #: adversarial reviews of 6c7b3ba9 and efc0e0eb): a read or a lock that spans the expiry never lets it pass
        now = self.clock()
        live = _end(record) > now
        #: AN UNUSED SESSION'S FIRST USE IS WRITTEN AT ONCE: it gives the session its 30 days (`open`, `unused_s`)
        if live and now - record.get("seen", 0) < SEEN_EVERY_S and not record.get("unused"):
            return record["address"]
        #: NEVER WAITED FOR (Codex adversarial review of e89c8cd7): a writer holding the lock would hold every request —
        #: EXCEPT A SESSION'S FIRST USE, once in its life: lost, the session would end after a day as if never used
        #: (Codex adversarial review of 4a8b438d). ONE REQUEST WAITS FOR IT, the others as any use (review of b7aee4d8:
        #: overlapping first uses queued their reads ahead of every client) — AT MOST FIRST_USE_WAIT_S (independent review
        #: of e8a8a077): past it, the session served as read (`except OSError` below), its first use owed to its next request
        first = (str(self.path), key)
        with _FIRST_GUARD:
            wait = bool(record.get("unused")) and first not in _FIRST_USES
            if wait:
                _FIRST_USES.add(first)
        try:
            with self._locked(wait=FIRST_USE_WAIT_S if wait else False):
                try:
                    doc = self._load()
                except StoreUnreadable:
                    return None
                #: THE EXPIRY JUDGED NOW, after the lock: a request that waited for it is judged when it got it, never
                #: when it asked (Codex adversarial review of 6c7b3ba9)
                now = self.clock()
                held = doc.get(key)
                if not isinstance(held, dict) or held.get("paused"):
                    return None
                if _end(held) <= now:
                    self._save(self._live(doc, now))
                    return None
                #: ALREADY RENEWED BY A REQUEST THAT HAD THE LOCK FIRST: nothing written again (Codex adversarial review
                #: of 3c86dd1c — overlapping first uses each rewrote the store, on the lock every client shares)
                if not held.get("unused") and now - held.get("seen", 0) < SEEN_EVERY_S:
                    return held["address"] if _serves(held, now) else None
                #: RENEWED ON USE (Vincent, 2026-11-19): judged live when the lock was taken, never revived after
                _renew(held, now)
                self._save(doc)
                return held["address"] if _serves(held, self.clock()) else None
        except OSError:
            #: THE REFRESH IS BEST EFFORT (Codex adversarial review of e82c3a9a): a lock taken or denied, a write failed,
            #: never holds nor aborts the request that asked — the session as read, its expiry judged now
            return record["address"] if _serves(record, self.clock()) else None
        finally:
            if wait:
                with _FIRST_GUARD:
                    _FIRST_USES.discard(first)

    def held(self, token) -> "dict | None":
        """THE SESSION `token` NAMES IF STILL THERE — paused or not, not ended —, read without the lock (as `record`);
        None when the store cannot say."""
        try:
            got = self._load().get(digest(token)) if isinstance(token, str) and token else None
        except StoreUnreadable:
            return None
        return got if isinstance(got, dict) and _end(got) > self.clock() else None

    def record(self, key) -> "dict | None":
        """THE LIVE SESSION WHOSE TOKEN'S DIGEST IS `key` — {address, chain_id, …} — or None: unknown, closed, expired,
        or the store unread. A signed action is bound to its session by this digest (trading plan, lot L1, §3.1)."""
        try:
            got = self._load().get(key) if isinstance(key, str) else None
        except StoreUnreadable:
            return None
        return got if _serves(got, self.clock()) else None

    def chain_of(self, token) -> "int | None":
        """The chain a live session was signed on — a page compares its wallet's (plan A5, lot L3) —, or None."""
        try:
            record = self._load().get(digest(token)) if isinstance(token, str) and token else None
        except StoreUnreadable:
            return None
        return record.get("chain_id") if _serves(record, self.clock()) else None

    def close(self, token) -> bool:
        """This session ends, paused or not — a sign-in over it (`routes`, no fixation). True if it was there."""
        if not isinstance(token, str) or not token:
            return False
        with self._locked():
            doc = self._load()
            gone = doc.pop(digest(token), None)
            if gone is not None:
                self._save(self._live(doc, self.clock()))
            return gone is not None

    def sign_out(self, token, address, *, close: bool = False, ended: "list | None" = None) -> "str | None":
        """SIGN-OUT, CONDITIONAL (plan A5 §4.1, B1), in one lock: the session of `token` is PAUSED — or ended, `close` («
        Disable trading ») — only if it is `address`'s. Its address — paused or closed, or another's live one left as it
        is —; None if `token` names no session, or a paused one of another address (whose address is never told: it
        would be the one to resume with); StoreUnreadable when the store cannot say (never read as « no session »).
        `ended`, a list given: True appended when a session was paused or closed here — a paused one paused again is
        left as it is, unwritten."""
        address = address_of(address)
        if not isinstance(token, str) or not token:
            return None
        with self._locked():
            doc = self._load()
            record = doc.get(digest(token))
            if not isinstance(record, dict) or _end(record) <= self.clock():
                return None
            if record.get("paused") and record.get("address") != address:
                return None
            if record.get("address") == address and (close or not record.get("paused")):
                if close:
                    del doc[digest(token)]
                else:
                    record["paused"] = True
                self._save(self._live(doc, self.clock()))
                if ended is not None:
                    ended.append(True)
            return record.get("address")

    def resume(self, token, address, *, chain_id) -> "str | None":
        """THE SESSION OF `token` GIVEN BACK WITHOUT A SIGNATURE (Vincent, 2026-11-19), in one lock: only if it is
        `address`'s, signed on `chain_id`, and not expired — paused or still live —; renewed. Its address, or None:
        no session, another address, another chain (a network change still signs again). Never another session, never
        an address the session is not bound to: the address said by the page is a condition, never an identity."""
        address = address_of(address)
        if not isinstance(token, str) or not token or not isinstance(chain_id, int) or isinstance(chain_id, bool):
            return None
        with self._locked():
            doc = self._load()
            record = doc.get(digest(token))
            now = self.clock()
            if not isinstance(record, dict) or _end(record) <= now:
                return None
            if record.get("address") != address or record.get("chain_id") != chain_id:
                return None
            record.pop("paused", None)
            _renew(record, now)
            self._save(self._live(doc, now))
            return record["address"] if _serves(record, self.clock()) else None

    def close_all(self, address) -> int:
        """Every session of `address` ends, paused ones too — « sign out everywhere » (plan A5 §4.1): the next connection
        signs. Other addresses keep theirs. The number closed."""
        address = address_of(address)
        with self._locked():
            doc = self._load()
            kept = {h: s for h, s in doc.items() if not (isinstance(s, dict) and s.get("address") == address)}
            closed = len(doc) - len(kept)
            if closed:
                self._save(self._live(kept, self.clock()))
            return closed


def _cookie_values(header: str, name: str) -> list:
    values = []
    for part in header.split(";"):
        key, sep, value = part.strip().partition("=")
        if sep and key.strip() == name:
            values.append(value.strip())
    return values


def account_of(headers_or_cookie, store: SessionStore) -> "str | None":
    """WHO ASKS — the only way a route learns it: the lower-case address of the session named by the session cookie,
    or None. Takes the request's headers (any mapping; the Cookie header found whatever its case) or the Cookie
    header's value itself. Reads nothing else: an address, an account or any other header the page sends is never
    believed (§4.2). Two session cookies in one request — a cookie planted beside ours — resolve to nobody."""
    header = headers_or_cookie
    if isinstance(headers_or_cookie, Mapping):
        found = [v for k, v in headers_or_cookie.items() if isinstance(k, str) and k.lower() == "cookie"]
        header = "; ".join(v for v in found if isinstance(v, str))
    if not isinstance(header, str) or not header:
        return None
    values = _cookie_values(header, COOKIE_NAME)
    if len(values) != 1 or not values[0]:
        return None
    return store.resolve(values[0])


def set_cookie(token: str) -> str:
    """The Set-Cookie value that hands `token` to the browser, with every attribute of COOKIE_ATTRIBUTES."""
    return "; ".join([f"{COOKIE_NAME}={token}", *COOKIE_ATTRIBUTES, f"Max-Age={COOKIE_S}"])


def clear_cookie() -> str:
    """The Set-Cookie value that removes it (sign-out), with the same attributes: a __Host- cookie is only replaced by
    one that carries them."""
    return "; ".join([f"{COOKIE_NAME}=", *COOKIE_ATTRIBUTES, "Max-Age=0"])
