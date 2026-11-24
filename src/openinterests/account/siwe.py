"""SIGN-IN WITH ETHEREUM (EIP-4361), THE SERVER'S HALF — beta Mainnet mandate (rev. 3) §4.2, §5, §9.1; §10.3.

The main wallet is asked to prove one thing here: the address (§5). The server builds the message; the wallet the
browser holds (wagmi, Vincent 2026-11-16) signs it with `personal_sign` (EIP-191); the server recovers the signer
and opens a session for THAT address — never for one the page announces (§4.2).

    challenge(address, chain_id)  ->  the EIP-4361 text, with a nonce issued here
    verify(text, signature)       ->  the lower-case signer, or Refused(reason)

`verify` is strict, and each check has its own reason, in this order: the text has exactly the form we build
(`malformed`); its nonce was issued here and not yet used (`nonce`) — taken out whether the rest succeeds or fails;
it is not past its end (`expired`); the domain and the URI are exactly ours (`domain`, `uri`; EIP-4361: a message for
another domain is a phishing page's); version 1 (`version`); a chain the server accepts, read at verification too
(`chain`); issued at no later than SKEW_S from now (`issued`); the text is byte for byte the one issued with that
nonce (`altered`); a well-formed signature (`signature`); its signer is the message's address, case aside
(`signer`). Externally owned accounts only: a contract wallet's signature (EIP-1271) recovers no key and is refused.

Ethereum code (`eth_account`, `eth_utils`, pinned in deploy/probe-requirements.txt) is imported where it is used, so
this module and its nonces import without it."""
from __future__ import annotations

import re
import secrets
import threading
import time
from datetime import datetime, timezone

from .sessions import address_of

#: HOW LONG A SIGN-IN MESSAGE AND ITS NONCE LIVE: five minutes — the time to read the wallet's pop-up and sign.
NONCE_S = 300
#: How far in the future an Issued At may be: the server's clock may move between issue and verify.
SKEW_S = 60
#: AT MOST THIS MANY NONCES OUTSTANDING: anyone may ask for one before signing in; memory stays bounded.
NONCE_LIMIT = 10_000
#: THE STATEMENT THE WALLET SHOWS — words to be validated by Vincent with the sign-in screen.
STATEMENT = "Sign in to Open Interests."

_TIME = r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ"
_MESSAGE = re.compile(
    r"(?P<domain>[^\s/]+) wants you to sign in with your Ethereum account:\n"
    r"(?P<address>0x[0-9a-fA-F]{40})\n"
    r"\n"
    r"(?P<statement>[^\n]*)\n"
    r"\n"
    r"URI: (?P<uri>[^\n]+)\n"
    r"Version: (?P<version>[^\n]+)\n"
    r"Chain ID: (?P<chain>[0-9]{1,19})\n"
    r"Nonce: (?P<nonce>[A-Za-z0-9]{8,})\n"
    rf"Issued At: (?P<issued>{_TIME})\n"
    rf"Expiration Time: (?P<expires>{_TIME})")
_NONCE_LINE = re.compile(r"^Nonce: (\S+)$", re.MULTILINE)
_SIGNATURE = re.compile(r"0x[0-9a-fA-F]{130}")


class Refused(Exception):
    """A sign-in refused; `reason` names the check (see the module's docstring). Never opens a session."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class Busy(Exception):
    """NONCE_LIMIT nonces are outstanding: no new one until some end."""


def _stamp(t: int) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _epoch(stamp: str) -> int:
    return int(datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())


class Nonces:
    """THE NONCES ISSUED HERE, IN MEMORY — {nonce: (the exact message issued with it, its end)}.

    In memory, not on disk: a nonce lives five minutes and serves one sign-in, so a restart of the service costs only
    the sign-ins in flight (the user signs again), while a file would put a disk write behind every anonymous request.
    It holds because the web service is one process (`ThreadingHTTPServer`); served by several processes, the nonces
    would move to a shared store. A nonce is 128 bits of randomness in hex: alphanumeric, as EIP-4361 requires."""

    def __init__(self, *, clock=time.time, limit: int = NONCE_LIMIT):
        self.clock, self.limit = clock, limit
        self._issued, self._lock = {}, threading.Lock()

    def issue(self, make, end: float) -> str:
        """A new nonce, stored with the message `make(nonce)` builds for it and the end that message signs; Busy at
        the limit. ONE END, the one written in the message (Codex adversarial review of 82631443)."""
        nonce = secrets.token_hex(16)
        message = make(nonce)
        with self._lock:
            now = self.clock()
            self._issued = {n: v for n, v in self._issued.items() if v[1] > now}
            if len(self._issued) >= self.limit:
                raise Busy()
            self._issued[nonce] = (message, end)
        return nonce

    def take(self, nonce) -> "tuple | None":
        """(message, end) of `nonce`, removed for good — whatever the caller then decides; None if never issued or
        already taken."""
        with self._lock:
            return self._issued.pop(nonce, None) if isinstance(nonce, str) else None


class SignIn:
    """The server's sign-in: its domain (the page's host, `host[:port]`), its URI (the page's origin), the chain ids
    it accepts — the server's parameters, never the page's."""

    def __init__(self, *, domain: str, uri: str, chain_ids, nonces: Nonces, clock=time.time):
        chain_ids = frozenset(int(c) for c in chain_ids)
        if not domain or not uri or not chain_ids:
            raise ValueError("a sign-in needs its domain, its URI and at least one chain id")
        self.domain, self.uri, self.chain_ids, self.nonces, self.clock = domain, uri, chain_ids, nonces, clock

    def challenge(self, address, chain_id: int) -> str:
        """The EIP-4361 message for `address` to sign on `chain_id`, its nonce issued and kept with it. The address
        is written EIP-55 as the standard requires; it proves nothing until a signature by it comes back."""
        address = address_of(address)
        if isinstance(chain_id, bool) or not isinstance(chain_id, int) or chain_id not in self.chain_ids:
            raise ValueError(f"chain {chain_id!r} is not accepted")
        now = int(self.clock())
        built = []

        def make(nonce: str) -> str:
            built.append("\n".join([
                f"{self.domain} wants you to sign in with your Ethereum account:",
                self._checksum(address),
                "",
                STATEMENT,
                "",
                f"URI: {self.uri}",
                "Version: 1",
                f"Chain ID: {chain_id}",
                f"Nonce: {nonce}",
                f"Issued At: {_stamp(now)}",
                f"Expiration Time: {_stamp(now + NONCE_S)}"]))
            return built[0]

        self.nonces.issue(make, now + NONCE_S)
        return built[0]

    def proof(self, message, signature) -> "tuple[str, int]":
        """(the lower-case signer, the chain id) of a signed challenge, or Refused — every check of the docstring."""
        m = _MESSAGE.fullmatch(message) if isinstance(message, str) else None
        if m is None:
            loose = _NONCE_LINE.search(message) if isinstance(message, str) else None
            if loose:
                self.nonces.take(loose.group(1))
            raise Refused("malformed")
        issued = self.nonces.take(m["nonce"])
        if issued is None:
            raise Refused("nonce")
        text, end = issued
        now = self.clock()
        #: THE END STORED AND THE END SIGNED, both enforced: they are one instant (`challenge`), and either passed is
        #: an expired challenge (Codex adversarial review of 82631443)
        if end <= now or _epoch(m["expires"]) <= now:
            raise Refused("expired")
        if m["domain"] != self.domain:
            raise Refused("domain")
        if m["uri"] != self.uri:
            raise Refused("uri")
        if m["version"] != "1":
            raise Refused("version")
        if int(m["chain"]) not in self.chain_ids:
            raise Refused("chain")
        if _epoch(m["issued"]) > now + SKEW_S:
            raise Refused("issued")
        # The Expiration Time written is the nonce's end (`challenge`), and any other is `altered` below: the
        # nonce's end above is the expiry check.
        if message != text:
            raise Refused("altered")
        signer = self._recover(message, signature)
        if signer.lower() != m["address"].lower():
            raise Refused("signer")
        return signer.lower(), int(m["chain"])

    def verify(self, message, signature) -> str:
        """The lower-case address that signed `message`, or Refused."""
        return self.proof(message, signature)[0]

    #: THE TWO CALLS TO THE ETHEREUM LIBRARY, methods so that test code alone — never an environment variable, an
    #: argument or a file — replaces them in its own process (the strict test table, plan A5 §8, I3)
    def _checksum(self, address: str) -> str:
        from eth_utils import to_checksum_address
        return to_checksum_address(address)

    def _recover(self, message: str, signature) -> str:
        return _recover(message, signature)


#: THE ORDER OF THE secp256k1 CURVE
_SECP256K1_N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141


def _recover(message: str, signature) -> str:
    """The address whose key made `signature` over `message` as `personal_sign` does (EIP-191, version 0x45)."""
    from eth_account import Account
    from eth_account.messages import encode_defunct

    if not isinstance(signature, str) or not _SIGNATURE.fullmatch(signature):
        raise Refused("signature")
    #: ONE SIGNATURE, ONE FORM (EIP-2, Codex adversarial review of 8fc36e03): r and s in range, s in the lower half of
    #: the curve order and v canonical — the high-s twin of a valid signature recovers the same address and is refused
    raw = bytes.fromhex(signature[2:])
    r, s, v = int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:64], "big"), raw[64]
    if not (1 <= r < _SECP256K1_N and 1 <= s <= _SECP256K1_N // 2 and v in (0, 1, 27, 28)):
        raise Refused("signature")
    try:
        return Account.recover_message(encode_defunct(text=message), signature=signature)
    except Exception:  # noqa: BLE001 — only this call: an invalid v, r or s raises one of several library errors
        raise Refused("signature") from None


def sign_in(signin: SignIn, store, message, signature, **opening) -> "tuple[str, str]":
    """THE ONE PATH THAT OPENS A SESSION: (token, address) for a signed challenge that passes every check, the
    session bound to the recovered address and its chain; Refused, and nothing opened, otherwise. `opening`: the
    client's ceiling (`limits.SignInLimits.ceiling`), `sessions.Full` past it, and the presented sessions it replaces
    (`replacing`), closed in the store's same lock."""
    address, chain_id = signin.proof(message, signature)
    return store.open(address, chain_id=chain_id, **opening), address
