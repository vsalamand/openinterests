"""THE SIGNED-IN SESSION, ON THE SERVER — beta Mainnet mandate (rev. 3) §4.2 and §5, code home §10.3 (`account/`).

A session is bound to one address (EIP-4361: « sessions MUST be bound to the address »); the server knows the
address of a request only from the session, never from the page; signing out closes one session, an account change
in the wallet closes every session of the address. Only the token's hash is ever written.

These tests need no Ethereum library: they run in the fast lane. The signature itself is proved in
`test_account_siwe.py`, against the real pinned `eth_account`."""
from __future__ import annotations

import json
import os
import threading

import pytest

from openinterests.account import sessions as S
from openinterests.account import siwe

A = "0x" + "ab" * 20
B = "0x" + "cd" * 20


class Clock:
    def __init__(self, t: float = 1_800_000_000.0):
        self.t = t

    def __call__(self) -> float:
        return self.t


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def store(tmp_path, clock):
    return S.SessionStore(tmp_path / "sessions.json", clock=clock)


# -- a session belongs to one address ----------------------------------------------------------------------------

def test_an_opened_session_resolves_to_its_address_in_lower_case(store):
    token = store.open(A.upper().replace("0X", "0x"), chain_id=42161)
    assert store.resolve(token) == A


def test_an_unknown_or_malformed_token_resolves_to_nothing(store):
    store.open(A, chain_id=42161)
    for bad in ("", None, 123, "not-a-token", b"bytes"):
        assert store.resolve(bad) is None


def test_two_sessions_never_share_a_token(store):
    assert store.open(A, chain_id=42161) != store.open(A, chain_id=42161)


def test_an_address_that_is_not_one_opens_nothing(store):
    for bad in ("", "0x1234", "ab" * 20, "0x" + "zz" * 20, None):
        with pytest.raises(ValueError):
            store.open(bad, chain_id=42161)


# -- closing: sign out here, sign out everywhere ------------------------------------------------------------------

def test_a_closed_session_resolves_to_nothing_and_the_others_survive(store):
    first, second = store.open(A, chain_id=42161), store.open(A, chain_id=42161)
    assert store.close(first) is True
    assert store.resolve(first) is None
    assert store.resolve(second) == A
    assert store.close(first) is False


def test_close_all_closes_every_session_of_that_address_and_only_those(store):
    a1, a2, b1 = store.open(A, chain_id=42161), store.open(A, chain_id=1), store.open(B, chain_id=42161)
    assert store.close_all(A.upper().replace("0X", "0x")) == 2
    assert store.resolve(a1) is None and store.resolve(a2) is None
    assert store.resolve(b1) == B


# -- expiry: absolute, refused, pruned ----------------------------------------------------------------------------

def test_a_session_resolves_until_its_expiry_and_is_refused_after(store, clock):
    token = store.open(A, chain_id=42161)
    clock.t += S.SESSION_S - 1
    assert store.resolve(token) == A
    clock.t += 1
    assert store.resolve(token) is None


def test_the_expiry_is_absolute_using_a_session_does_not_extend_it(store, clock):
    token = store.open(A, chain_id=42161)
    for _ in range(10):
        clock.t += S.SESSION_S / 10 - 1
        store.resolve(token)
    clock.t += 20
    assert store.resolve(token) is None


def test_an_expired_session_is_pruned_from_the_file(store, clock, tmp_path):
    old = store.open(A, chain_id=42161)
    clock.t += S.SESSION_S + 1
    assert store.resolve(old) is None
    assert json.loads((tmp_path / "sessions.json").read_text()) == {}
    fresh = store.open(B, chain_id=42161)
    assert len(json.loads((tmp_path / "sessions.json").read_text())) == 1
    assert store.resolve(fresh) == B


def test_last_seen_is_kept_without_a_write_on_every_request(store, clock, tmp_path):
    token = store.open(A, chain_id=42161)
    created = next(iter(json.loads((tmp_path / "sessions.json").read_text()).values()))
    assert created["seen"] == created["created"]
    clock.t += S.SEEN_EVERY_S - 1
    store.resolve(token)
    assert next(iter(json.loads((tmp_path / "sessions.json").read_text()).values()))["seen"] == created["seen"]
    clock.t += 1
    store.resolve(token)
    assert next(iter(json.loads((tmp_path / "sessions.json").read_text()).values()))["seen"] == int(clock.t)


# -- what is written ----------------------------------------------------------------------------------------------

def test_the_token_itself_never_appears_in_the_store_file(store, tmp_path):
    tokens = [store.open(A, chain_id=42161) for _ in range(5)]
    text = (tmp_path / "sessions.json").read_text()
    for token in tokens:
        assert token not in text
        assert S.digest(token) in text
    record = json.loads(text)[S.digest(tokens[0])]
    assert record["address"] == A and record["chain_id"] == 42161
    assert record["expires"] == record["created"] + S.SESSION_S
    assert os.stat(tmp_path / "sessions.json").st_mode & 0o777 == 0o600


def test_two_stores_on_one_file_see_each_others_writes(tmp_path, clock):
    one = S.SessionStore(tmp_path / "sessions.json", clock=clock)
    two = S.SessionStore(tmp_path / "sessions.json", clock=clock)
    token = one.open(A, chain_id=42161)
    assert two.resolve(token) == A
    two.close_all(A)
    assert one.resolve(token) is None


def test_concurrent_opens_lose_no_session(tmp_path, clock):
    stores = [S.SessionStore(tmp_path / "sessions.json", clock=clock) for _ in range(4)]
    tokens, guard = [], threading.Lock()

    def work(st):
        mine = [st.open(A, chain_id=42161) for _ in range(15)]
        with guard:
            tokens.extend(mine)

    threads = [threading.Thread(target=work, args=(st,)) for st in stores for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(tokens) == 120
    assert all(stores[0].resolve(t) == A for t in tokens)


# -- account_of: the only way a route learns who asks ------------------------------------------------------------

def test_account_of_reads_the_session_cookie_from_the_headers_or_the_cookie_header(store):
    token = store.open(A, chain_id=42161)
    header = f"theme=dark; {S.COOKIE_NAME}={token}; other=1"
    assert S.account_of(header, store) == A
    assert S.account_of({"Cookie": header}, store) == A
    assert S.account_of({"cookie": header}, store) == A


def test_account_of_never_believes_an_address_sent_by_the_page(store):
    token = store.open(A, chain_id=42161)
    headers = {"Cookie": f"{S.COOKIE_NAME}={token}", "X-Address": B, "X-Account": B}
    assert S.account_of(headers, store) == A
    assert S.account_of({"X-Address": B}, store) is None
    assert S.account_of(f"address={B}", store) is None


def test_account_of_refuses_without_a_session_or_with_two_session_cookies(store):
    a, b = store.open(A, chain_id=42161), store.open(B, chain_id=42161)
    assert S.account_of("", store) is None
    assert S.account_of({}, store) is None
    assert S.account_of(None, store) is None
    assert S.account_of(f"{S.COOKIE_NAME}=", store) is None
    assert S.account_of(f"{S.COOKIE_NAME}={a}; {S.COOKIE_NAME}={b}", store) is None


def test_account_of_after_close_and_after_close_all_is_nothing(store):
    token = store.open(A, chain_id=42161)
    store.close(token)
    assert S.account_of(f"{S.COOKIE_NAME}={token}", store) is None
    other = store.open(A, chain_id=42161)
    store.close_all(A)
    assert S.account_of(f"{S.COOKIE_NAME}={other}", store) is None


# -- the cookie the routes will set ------------------------------------------------------------------------------

def test_the_session_cookie_is_host_only_http_only_secure_and_strict():
    assert S.COOKIE_NAME.startswith("__Host-")
    assert set(S.COOKIE_ATTRIBUTES) == {"HttpOnly", "Secure", "SameSite=Strict", "Path=/"}
    assert all(reason.strip() for reason in S.COOKIE_ATTRIBUTES.values())
    line = S.set_cookie("tok")
    parts = [p.strip() for p in line.split(";")]
    assert parts[0] == f"{S.COOKIE_NAME}=tok"
    assert {"HttpOnly", "Secure", "SameSite=Strict", "Path=/", f"Max-Age={S.SESSION_S}"} <= set(parts)
    assert not any(p.lower().startswith("domain") for p in parts)
    cleared = [p.strip() for p in S.clear_cookie().split(";")]
    assert cleared[0] == f"{S.COOKIE_NAME}=" and "Max-Age=0" in cleared
    assert {"HttpOnly", "Secure", "SameSite=Strict", "Path=/"} <= set(cleared)


# -- the nonces: issued here, used once, short-lived -------------------------------------------------------------

def test_a_nonce_is_alphanumeric_long_and_never_repeated(clock):
    nonces = siwe.Nonces(clock=clock)
    issued = {nonces.issue(lambda n: f"message {n}", clock.t + siwe.NONCE_S) for _ in range(200)}
    assert len(issued) == 200
    assert all(n.isalnum() and n.isascii() and len(n) >= 16 for n in issued)


def test_a_nonce_is_taken_once(clock):
    nonces = siwe.Nonces(clock=clock)
    n = nonces.issue(lambda n: f"message {n}", clock.t + siwe.NONCE_S)
    assert nonces.take(n) == (f"message {n}", clock.t + siwe.NONCE_S)
    assert nonces.take(n) is None
    assert nonces.take("never-issued") is None


def test_expired_nonces_are_pruned_and_their_number_is_bounded(clock):
    nonces = siwe.Nonces(clock=clock, limit=3)
    first = [nonces.issue(lambda n: n, clock.t + siwe.NONCE_S) for _ in range(3)]
    with pytest.raises(siwe.Busy):
        nonces.issue(lambda n: n, clock.t + siwe.NONCE_S)
    clock.t += siwe.NONCE_S
    nonces.issue(lambda n: n, clock.t + siwe.NONCE_S)
    assert all(nonces.take(n) is None for n in first)


# -- a store that cannot be read is never overwritten (Codex adversarial review of 6e4544c1) -----------------------

A1, B1 = "0x" + "1" * 40, "0x" + "2" * 40


@pytest.mark.parametrize("fault", ["unreadable", "not json", "not an object"])
def test_a_store_that_cannot_be_read_is_never_overwritten(store, tmp_path, monkeypatch, fault):
    a, b = store.open(A1, chain_id=42161), store.open(B1, chain_id=42161)
    before = store.path.read_bytes()
    if fault == "unreadable":
        real = type(store.path).read_text
        monkeypatch.setattr(type(store.path), "read_text",
                            lambda self, *k, **kw: (_ for _ in ()).throw(PermissionError("EACCES"))
                            if self == store.path else real(self, *k, **kw))
    else:
        before = b"{" if fault == "not json" else b"[]"
        store.path.write_bytes(before)
    with pytest.raises(S.StoreUnreadable):
        store.open(A1, chain_id=42161)
    with pytest.raises(S.StoreUnreadable):
        store.close(a)
    with pytest.raises(S.StoreUnreadable):
        store.close_all(B1)
    assert store.resolve(b) is None
    monkeypatch.undo()
    assert store.path.read_bytes() == before


def test_a_store_never_written_is_empty_not_an_error(store):
    assert store.resolve("x" * 43) is None
    assert store.open(A1, chain_id=42161)


def test_expiry_is_judged_after_the_lock_not_before(store, clock, monkeypatch):
    """Codex adversarial review of 6c7b3ba9: a request waiting for the lock across the expiry still got the address."""
    from contextlib import contextmanager
    token = store.open(A1, chain_id=42161)
    clock.t += S.SESSION_S - 1                     # one second left, and `seen` old enough to need a write
    real = store._locked

    @contextmanager
    def slow_lock(**kw):
        clock.t += 2                               # another writer held the lock past the expiry
        with real(**kw):
            yield
    monkeypatch.setattr(store, "_locked", slow_lock)
    assert store.resolve(token) is None


def test_expiry_is_judged_after_the_read_on_the_fast_path_too(store, clock, monkeypatch):
    """Codex adversarial review of efc0e0eb: a read spanning the expiry, on a session seen within the minute."""
    token = store.open(A1, chain_id=42161)
    clock.t += S.SESSION_S - 1
    store.resolve(token)                           # refreshes `seen`: the next resolve takes the fast path
    real = store._load

    def slow_load():
        doc = real()
        clock.t += 2                               # the read took long enough to cross the expiry
        return doc
    monkeypatch.setattr(store, "_load", slow_load)
    assert store.resolve(token) is None


def test_a_session_whose_refresh_write_spans_the_expiry_is_refused(store, clock, monkeypatch):
    """Codex adversarial review of 82631443: the write refreshing `seen` crossed the expiry and the address came back."""
    token = store.open(A1, chain_id=42161)
    clock.t += S.SESSION_S - 1
    real = store._save

    def slow_save(doc):
        real(doc)
        clock.t += 2
    monkeypatch.setattr(store, "_save", slow_save)
    assert store.resolve(token) is None
