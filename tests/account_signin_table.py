"""THE STRICT (MESSAGE, SIGNATURE) TABLE — TEST CODE ONLY (plan A5 §8, I3).

The fast lanes have no Ethereum library. A test signs as an account by writing (message, signature) → address in this
table; the service recovers only what the table holds, any other pair refused. Every other check of the sign-in is the
real one (`siwe.SignIn.proof`). It reaches the service ONLY by test code setting `Desk.signin` in its own process before
`web_decide.serve` — never through an environment variable, an argument or a file; `tests/test_account_routes.py`
proves no shipped file names it. The real recovery is proved in `tests/test_account_siwe.py` (the SDK lane)."""
from __future__ import annotations

import hashlib

from openinterests.account import routes, siwe


class TableSignIn(siwe.SignIn):
    def __init__(self, origin: str):
        super().__init__(domain=origin.split("://", 1)[1], uri=origin, chain_ids=routes.CHAINS, nonces=siwe.Nonces())
        self.signed = {}

    def sign(self, message: str, address: str) -> str:
        signature = "0x" + hashlib.sha256(f"{message}|{address}".encode()).hexdigest() * 2 + "1b"
        self.signed[(message, signature)] = address.lower()
        return signature

    def _checksum(self, address: str) -> str:
        return address                                      # lower case: an EIP-4361 address all the same

    def _recover(self, message, signature) -> str:
        try:
            return self.signed[(message, signature)]
        except (KeyError, TypeError):
            raise siwe.Refused("signature") from None
