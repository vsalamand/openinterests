"""SIGN-IN WITH ETHEREUM, ON THE SERVER — beta Mainnet mandate (rev. 3) §4.2, §5 and §9.1 (« the message the wallet
signs carries the domain »), code home §10.3 (`account/`).

The main wallet is asked for one thing here: prove the address. The server builds the EIP-4361 message, the wallet
signs it (EIP-191, `personal_sign`), and the server opens a session for the address it RECOVERS from the signature —
never for one the page announces. Each refusal below names the check that refused it, so a check removed makes its
test fail on another reason, or pass a message it should refuse.

Real signatures, by throwaway keys made in each test, with the pinned `eth_account` (deploy/probe-requirements.txt).
THE IMPORTS ARE MANDATORY (as `test_probe_pilot.py` says): an absent library makes these tests fail, never skip;
the fast lane, which has no Ethereum library, deselects them by their `sdk_contract` marker."""
from __future__ import annotations

import pytest

from openinterests.account import sessions as S
from openinterests.account import siwe

pytestmark = pytest.mark.sdk_contract

DOMAIN = "openinterests.example"
URI = "https://openinterests.example/"
ARBITRUM = 42161


class Clock:
    def __init__(self, t: float = 1_800_000_000.0):
        self.t = t

    def __call__(self) -> float:
        return self.t


@pytest.fixture
def eth():
    from eth_account import Account
    from eth_account.messages import encode_defunct

    def sign(key, text: str) -> str:
        return "0x" + bytes(Account.sign_message(encode_defunct(text=text), private_key=key.key).signature).hex()

    return Account, sign


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def signin(clock):
    return siwe.SignIn(domain=DOMAIN, uri=URI, chain_ids={ARBITRUM}, nonces=siwe.Nonces(clock=clock), clock=clock)


def refused(signin, message, signature) -> str:
    with pytest.raises(siwe.Refused) as caught:
        signin.verify(message, signature)
    return caught.value.reason


# -- the message ---------------------------------------------------------------------------------------------------

def test_the_challenge_is_an_eip4361_message_built_by_the_server(eth, signin, clock):
    Account, _ = eth
    me = Account.create()
    text = signin.challenge(me.address.lower(), ARBITRUM)
    lines = text.split("\n")
    assert lines[0] == f"{DOMAIN} wants you to sign in with your Ethereum account:"
    assert lines[1] == me.address  # EIP-55, whatever case the page sent
    assert lines[2] == "" and lines[3] == siwe.STATEMENT and lines[4] == ""
    nonce = lines[8].removeprefix("Nonce: ")
    assert lines[5:] == [f"URI: {URI}", "Version: 1", f"Chain ID: {ARBITRUM}", f"Nonce: {nonce}",
                         "Issued At: 2027-01-15T08:00:00Z", "Expiration Time: 2027-01-15T08:05:00Z"]
    assert siwe.NONCE_S == 300 and nonce.isalnum() and len(nonce) >= 16


def test_a_challenge_for_a_chain_not_accepted_or_a_non_address_is_never_issued(eth, signin):
    Account, _ = eth
    with pytest.raises(ValueError):
        signin.challenge(Account.create().address, 1)
    for bad in ("", "0x1234", "0x" + "zz" * 20, None):
        with pytest.raises(ValueError):
            signin.challenge(bad, ARBITRUM)


# -- the one path that opens a session -----------------------------------------------------------------------------

def test_a_valid_signature_opens_a_session_for_the_signer(eth, signin, clock, tmp_path):
    Account, sign = eth
    me = Account.create()
    store = S.SessionStore(tmp_path / "sessions.json", clock=clock)
    text = signin.challenge(me.address, ARBITRUM)
    clock.t += 30
    token, address = siwe.sign_in(signin, store, text, sign(me, text))
    assert address == me.address.lower()
    assert store.resolve(token) == me.address.lower()
    assert S.account_of(f"{S.COOKIE_NAME}={token}", store) == me.address.lower()


def test_the_address_is_compared_without_regard_to_case_and_kept_in_lower_case(eth, signin):
    Account, sign = eth
    me = Account.create()
    text = signin.challenge(me.address.lower(), ARBITRUM)
    assert signin.verify(text, sign(me, text)) == me.address.lower()


# -- every refusal, each by its own check -------------------------------------------------------------------------

def test_a_signature_by_another_key_is_refused(eth, signin):
    Account, sign = eth
    me, thief = Account.create(), Account.create()
    text = signin.challenge(me.address, ARBITRUM)
    assert refused(signin, text, sign(thief, text)) == "signer"


def test_an_address_the_signer_does_not_hold_is_refused(eth, signin):
    """The page claims someone else's address; its own key signs the challenge issued for that address."""
    Account, sign = eth
    claimed, holder = Account.create(), Account.create()
    text = signin.challenge(claimed.address, ARBITRUM)
    assert refused(signin, text, sign(holder, text)) == "signer"


SECP256K1_N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141


def _high_s(signature: str) -> str:
    """The same signature, malleated: s replaced by n − s and v flipped — it recovers the same address."""
    raw = bytes.fromhex(signature[2:])
    r, s, v = raw[:32], int.from_bytes(raw[32:64], "big"), raw[64]
    flipped = {27: 28, 28: 27, 0: 1, 1: 0}[v]
    return "0x" + (r + (SECP256K1_N - s).to_bytes(32, "big") + bytes([flipped])).hex()


def test_a_malleated_high_s_signature_is_refused_and_consumes_the_nonce(eth, signin):
    """Codex adversarial review of 8fc36e03: a high-s twin of a valid signature authenticated as the signer."""
    Account, sign = eth
    me = Account.create()
    text = signin.challenge(me.address, ARBITRUM)
    good = sign(me, text)
    assert refused(signin, text, _high_s(good)) == "signature"
    assert refused(signin, text, good) == "nonce"


def test_an_r_or_s_out_of_range_is_refused(eth, signin):
    Account, sign = eth
    me = Account.create()
    for bad in ("0x" + "00" * 32 + "11" * 32 + "1b", "0x" + "11" * 32 + "00" * 32 + "1b",
                "0x" + "ff" * 32 + "11" * 32 + "1b"):
        text = signin.challenge(me.address, ARBITRUM)
        assert refused(signin, text, bad) == "signature"


def test_a_reused_nonce_is_refused(eth, signin):
    Account, sign = eth
    me = Account.create()
    text = signin.challenge(me.address, ARBITRUM)
    signature = sign(me, text)
    assert signin.verify(text, signature) == me.address.lower()
    assert refused(signin, text, signature) == "nonce"


def test_a_failed_attempt_consumes_the_nonce(eth, signin):
    Account, sign = eth
    me, thief = Account.create(), Account.create()
    text = signin.challenge(me.address, ARBITRUM)
    assert refused(signin, text, sign(thief, text)) == "signer"
    assert refused(signin, text, sign(me, text)) == "nonce"


def test_a_nonce_never_issued_is_refused(eth, signin):
    Account, sign = eth
    me = Account.create()
    text = signin.challenge(me.address, ARBITRUM)
    nonce = text.split("Nonce: ")[1].split("\n")[0]
    forged = text.replace(nonce, "a" * len(nonce))
    assert refused(signin, forged, sign(me, forged)) == "nonce"


def test_an_expired_nonce_is_refused(eth, signin, clock):
    Account, sign = eth
    me = Account.create()
    text = signin.challenge(me.address, ARBITRUM)
    clock.t += siwe.NONCE_S
    assert refused(signin, text, sign(me, text)) == "expired"


def test_a_nonce_one_second_before_its_end_is_still_good(eth, signin, clock):
    Account, sign = eth
    me = Account.create()
    text = signin.challenge(me.address, ARBITRUM)
    clock.t += siwe.NONCE_S - 1
    assert signin.verify(text, sign(me, text)) == me.address.lower()


def test_a_wrong_domain_is_refused(eth, signin):
    """A phishing page takes our nonce, puts its own domain in the message (its wallet accepts it there), and the
    user signs it."""
    Account, sign = eth
    me = Account.create()
    text = signin.challenge(me.address, ARBITRUM).replace(DOMAIN, "openinterests.example.evil", 1)
    assert refused(signin, text, sign(me, text)) == "domain"


def test_a_wrong_uri_is_refused(eth, signin):
    Account, sign = eth
    me = Account.create()
    text = signin.challenge(me.address, ARBITRUM).replace(f"URI: {URI}", "URI: https://evil.example/")
    assert refused(signin, text, sign(me, text)) == "uri"


def test_a_wrong_chain_id_is_refused(eth, signin):
    Account, sign = eth
    me = Account.create()
    text = signin.challenge(me.address, ARBITRUM).replace(f"Chain ID: {ARBITRUM}", "Chain ID: 1")
    assert refused(signin, text, sign(me, text)) == "chain"


def test_a_version_other_than_1_is_refused(eth, signin):
    Account, sign = eth
    me = Account.create()
    text = signin.challenge(me.address, ARBITRUM).replace("Version: 1", "Version: 2")
    assert refused(signin, text, sign(me, text)) == "version"


def test_a_malformed_text_still_consumes_the_nonce_it_names(eth, signin):
    Account, sign = eth
    me = Account.create()
    text = signin.challenge(me.address, ARBITRUM)
    assert refused(signin, text + "\n", sign(me, text + "\n")) == "malformed"
    assert refused(signin, text, sign(me, text)) == "nonce"


def test_a_chain_the_server_no_longer_accepts_is_refused(eth, clock):
    """The accepted set is the server's parameter, read at verification too, not only when the nonce is issued."""
    Account, sign = eth
    me, nonces = Account.create(), siwe.Nonces(clock=clock)
    before = siwe.SignIn(domain=DOMAIN, uri=URI, chain_ids={ARBITRUM, 421614}, nonces=nonces, clock=clock)
    after = siwe.SignIn(domain=DOMAIN, uri=URI, chain_ids={ARBITRUM}, nonces=nonces, clock=clock)
    text = before.challenge(me.address, 421614)
    assert refused(after, text, sign(me, text)) == "chain"


def test_a_message_issued_in_the_future_is_refused(eth, signin, clock):
    Account, sign = eth
    me = Account.create()
    text = signin.challenge(me.address, ARBITRUM)
    clock.t -= siwe.SKEW_S + 1
    assert refused(signin, text, sign(me, text)) == "issued"


def test_a_message_tampered_after_signing_is_refused(eth, signin):
    Account, sign = eth
    me = Account.create()
    text = signin.challenge(me.address, ARBITRUM)
    signature = sign(me, text)
    tampered = text.replace(siwe.STATEMENT, siwe.STATEMENT + " Also approve everything.")
    assert refused(signin, tampered, signature) == "altered"


def test_a_message_altered_from_the_one_issued_is_refused_even_signed(eth, signin):
    """Same nonce, same domain, same chain — but a later expiry the server never wrote."""
    Account, sign = eth
    me = Account.create()
    text = signin.challenge(me.address, ARBITRUM)
    longer = text.replace("Expiration Time: 2027-01-15T08:05:00Z", "Expiration Time: 2030-01-01T00:00:00Z")
    assert refused(signin, longer, sign(me, longer)) == "altered"


def test_the_address_line_swapped_for_the_signer_is_refused(eth, signin):
    """The nonce was issued for one address; the message now names the signer's."""
    Account, sign = eth
    claimed, holder = Account.create(), Account.create()
    text = signin.challenge(claimed.address, ARBITRUM).replace(claimed.address, holder.address)
    assert refused(signin, text, sign(holder, text)) == "altered"


def test_a_signature_without_the_personal_sign_prefix_is_refused(eth, signin):
    """EIP-191 `personal_sign` only: a raw hash signature of the same text recovers another address."""
    Account, _ = eth
    from eth_utils import keccak
    me = Account.create()
    text = signin.challenge(me.address, ARBITRUM)
    raw = "0x" + bytes(Account.unsafe_sign_hash(keccak(text=text), private_key=me.key).signature).hex()
    assert refused(signin, text, raw) == "signer"


def test_a_malformed_signature_or_message_is_refused(eth, signin):
    Account, sign = eth
    me = Account.create()
    text = signin.challenge(me.address, ARBITRUM)
    for bad in ("", "0x", "0x1234", "zz" * 65, None, 42):
        assert refused(signin, text, bad) in {"signature", "nonce"}
    assert refused(signin, "hello", sign(me, "hello")) == "malformed"
    assert refused(signin, None, "0x") == "malformed"


def test_a_refused_sign_in_opens_no_session(eth, signin, clock, tmp_path):
    Account, sign = eth
    me, thief = Account.create(), Account.create()
    store = S.SessionStore(tmp_path / "sessions.json", clock=clock)
    text = signin.challenge(me.address, ARBITRUM)
    with pytest.raises(siwe.Refused):
        siwe.sign_in(signin, store, text, sign(thief, text))
    assert not (tmp_path / "sessions.json").exists() or (tmp_path / "sessions.json").read_text() == "{}"


def test_the_signed_expiration_time_is_enforced_even_if_the_stored_end_is_later(eth, signin, clock):
    """Codex adversarial review of 82631443: the end stored and the end signed are one instant; either passed refuses."""
    Account, sign = eth
    me = Account.create()
    text = signin.challenge(me.address, ARBITRUM)
    nonce = text.split("Nonce: ")[1].split("\n")[0]
    message, end = signin.nonces._issued[nonce]
    signin.nonces._issued[nonce] = (message, end + 60)         # a stored end later than the one signed
    clock.t += siwe.NONCE_S                                      # the signed Expiration Time has passed
    assert refused(signin, text, sign(me, text)) == "expired"


def test_the_stored_end_is_the_one_written_in_the_message(eth, signin):
    Account, _sign = eth
    me = Account.create()
    text = signin.challenge(me.address, ARBITRUM)
    nonce = text.split("Nonce: ")[1].split("\n")[0]
    written = text.split("Expiration Time: ")[1].strip()
    assert signin.nonces._issued[nonce][1] == siwe._epoch(written)
