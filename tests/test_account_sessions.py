"""THE SIGNED-IN SESSION, ON THE SERVER — beta Mainnet mandate (rev. 3) §4.2 and §5, code home §10.3 (`account/`).

A session is bound to one address (EIP-4361: « sessions MUST be bound to the address »); the server knows the
address of a request only from the session, never from the page; signing out pauses this browser's session — no account
served — until the wallet comes back with its address (Vincent, 2026-11-19); « sign out everywhere » closes every
session of the address. A session lives 30 days from its last use. Only the token's hash is ever written.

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


# -- expiry: 30 days, renewed on use (Vincent, 2026-11-19), refused, pruned -------------------------------------------

def test_a_session_lasts_thirty_days_and_its_cookie_outlives_it():
    assert S.SESSION_S == 30 * 86400
    assert S.COOKIE_S >= S.SESSION_S                # the server's expiry decides, never the browser's


def test_a_session_resolves_until_its_expiry_and_is_refused_after(store, clock):
    token = store.open(A, chain_id=42161)
    clock.t += S.SESSION_S - 1
    assert store.record(S.digest(token))["address"] == A        # read without being used: not renewed
    clock.t += 1
    assert store.resolve(token) is None


def test_a_session_used_lives_on_thirty_days_after_its_last_use(store, clock):
    """Sliding (Vincent, 2026-11-19): each use renews it — at most once a minute, with `seen`."""
    token = store.open(A, chain_id=42161)
    for _ in range(12):
        clock.t += S.SESSION_S / 4
        assert store.resolve(token) == A
    clock.t += S.SESSION_S - 1
    assert store.resolve(token) == A
    clock.t += S.SESSION_S + 1
    assert store.resolve(token) is None


def test_a_session_ends_180_days_after_its_sign_in_however_used(store, clock):
    """Security review of 01c8bdb0: the sliding expiry alone kept a used cookie for ever. An absolute end, 180 days from the
    sign-in — the trading agent's own lifetime (Vincent, 2026-11-16) —, then the wallet signs again."""
    assert S.MAX_S == 180 * 86400
    start, token = clock.t, store.open(A, chain_id=42161)
    while clock.t + 86400 < start + S.MAX_S:
        clock.t += 86400
        assert store.resolve(token) == A
    record = json.loads(store.path.read_text())[S.digest(token)]
    assert record["expires"] <= record["created"] + S.MAX_S          # the renewal never writes past the end
    clock.t = start + S.MAX_S
    assert store.resolve(token) is None and store.record(S.digest(token)) is None and store.chain_of(token) is None
    assert store.resume(token, A, chain_id=42161) is None


def test_a_paused_session_is_never_resumed_past_its_180_days(store, clock):
    start, token = clock.t, store.open(A, chain_id=42161)
    while clock.t + 20 * 86400 < start + S.MAX_S:
        clock.t += 20 * 86400
        assert store.resolve(token) == A
    store.sign_out(token, A)
    clock.t = start + S.MAX_S + 1
    assert store.resume(token, A, chain_id=42161) is None
    assert store.sign_out(token, A) is None


def test_a_record_without_its_sign_in_date_serves_nobody(store, clock):
    token = store.open(A, chain_id=42161)
    doc = json.loads(store.path.read_text())
    del doc[S.digest(token)]["created"]
    store.path.write_text(json.dumps(doc))
    assert store.resolve(token) is None and store.record(S.digest(token)) is None
    assert store.resume(token, A, chain_id=42161) is None


def test_a_renewal_never_revives_an_expired_session(store, clock):
    token = store.open(A, chain_id=42161)
    clock.t += S.SESSION_S
    assert store.resolve(token) is None
    assert store.resume(token, A, chain_id=42161) is None
    clock.t -= 10                                   # the clock back: the session is gone all the same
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
    assert {"HttpOnly", "Secure", "SameSite=Strict", "Path=/", f"Max-Age={S.COOKIE_S}"} <= set(parts)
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
    doc = json.loads(store.path.read_text())       # seen within the minute, its expiry one second away: the fast path
    doc[S.digest(token)]["seen"] = int(clock.t)
    store.path.write_text(json.dumps(doc))
    real = store._load

    def slow_load():
        doc = real()
        clock.t += 2                               # the read took long enough to cross the expiry
        return doc
    monkeypatch.setattr(store, "_load", slow_load)
    assert store.resolve(token) is None


def test_a_session_expired_when_its_refresh_takes_the_lock_is_never_renewed(store, clock, monkeypatch):
    """Codex adversarial review of 82631443, sliding since 2026-11-19: the renewal is judged when the lock is taken — a
    session expired by then is pruned, never renewed by the write."""
    token = store.open(A1, chain_id=42161)
    clock.t += S.SESSION_S - 1
    real = store._load

    def slow_load():
        doc = real()
        clock.t += 2                               # the expiry crossed between the read and the locked read
        return doc
    monkeypatch.setattr(store, "_load", slow_load)
    assert store.resolve(token) is None
    monkeypatch.undo()
    assert json.loads(store.path.read_text()) == {}


# -- paused, not closed (Vincent, 2026-11-19): « Sign out » and a wallet disconnect pause THIS browser's session; the
# -- wallet connected again with the same address resumes it, no signature; another address signs ---------------------

def _gone(store, token):
    return (store.resolve(token) is None and store.record(S.digest(token)) is None and store.chain_of(token) is None
            and S.account_of(f"{S.COOKIE_NAME}={token}", store) is None)


def test_a_paused_session_serves_no_account_by_any_read(store):
    token, other = store.open(A, chain_id=42161), store.open(A, chain_id=42161)
    assert store.sign_out(token, A) == A
    assert _gone(store, token)
    assert store.resolve(other) == A                # another browser's session of the address: untouched
    assert S.digest(token) in json.loads(store.path.read_text())        # kept, paused


def test_a_paused_session_is_never_renewed_and_ends_thirty_days_after_its_last_use(store, clock):
    token = store.open(A, chain_id=42161)
    store.sign_out(token, A)
    for _ in range(3):
        clock.t += S.SESSION_S / 4
        assert store.resolve(token) is None
    clock.t += S.SESSION_S / 4 + 1
    assert store.resume(token, A, chain_id=42161) is None


def test_resume_gives_back_the_same_session_to_its_bound_address_and_chain(store, clock):
    token = store.open(A, chain_id=42161)
    store.sign_out(token, A)
    clock.t += S.SESSION_S - 1
    assert store.resume(token, A.upper().replace("0X", "0x"), chain_id=42161) == A
    assert store.resolve(token) == A and store.chain_of(token) == 42161
    clock.t += S.SESSION_S - 1                      # renewed by the resume
    assert store.resolve(token) == A


def test_resume_never_to_another_address_another_chain_or_without_the_session(store, clock):
    token, b = store.open(A, chain_id=42161), store.open(B, chain_id=42161)
    store.sign_out(token, A)
    for who, chain in ((B, 42161), (A, 1), (A, "42161"), (A, True)):
        assert store.resume(token, who, chain_id=chain) is None
        assert _gone(store, token)
    for bad in ("", None, 123, "not-a-token", b + "x"):
        assert store.resume(bad, A, chain_id=42161) is None
    with pytest.raises(ValueError):
        store.resume(token, "me", chain_id=42161)
    assert store.resume(token, A, chain_id=42161) == A


def test_resume_of_a_live_session_of_its_own_address_keeps_it(store):
    token = store.open(A, chain_id=42161)
    assert store.resume(token, A, chain_id=42161) == A
    assert store.resume(token, B, chain_id=42161) is None and store.resolve(token) == A


def test_a_sign_out_names_a_paused_session_s_address_to_no_one(store):
    """A cookie presented with another address than its paused session's learns nothing — no address to resume with."""
    token = store.open(A, chain_id=42161)
    store.sign_out(token, A)
    assert store.sign_out(token, B) is None
    assert store.sign_out(token, A) == A            # its own address: still paused, nothing more
    assert _gone(store, token)


def test_a_stale_sign_out_never_pauses_another_address_s_live_session(store):
    token = store.open(B, chain_id=42161)
    assert store.sign_out(token, A) == B
    assert store.resolve(token) == B


def test_the_hard_closes_end_a_paused_session_too(store):
    """« Disable trading » (`close=True`), « sign out everywhere » (`close_all`), a sign-in over it (`close`): gone, the
    next connection signs."""
    (one, two, three), b = [store.open(A, chain_id=42161) for _ in range(3)], store.open(B, chain_id=42161)
    for t in (one, two, three):
        store.sign_out(t, A)
    assert store.sign_out(one, A, close=True) == A
    assert store.close(two) is True
    assert store.close_all(A) == 1
    for t in (one, two, three):
        assert store.resume(t, A, chain_id=42161) is None and _gone(store, t)
    assert S.digest(one) not in store.path.read_text() and store.resolve(b) == B


def test_a_live_session_closed_hard_at_sign_out(store):
    token = store.open(A, chain_id=42161)
    assert store.sign_out(token, A, close=True) == A
    assert store.resume(token, A, chain_id=42161) is None


# -- a session's first use never holds a request past a short bound (independent review of e8a8a077) -------------------

def _first_use_held(store, token):
    """`(address resolved, seconds)` of a session's first use while another writer holds the store's lock."""
    import time
    got, release, taken = {}, threading.Event(), threading.Event()

    def writer():
        with store._locked():
            taken.set()
            release.wait(5)
    w = threading.Thread(target=writer)
    w.start()
    taken.wait(2)
    t0 = time.perf_counter()
    try:
        got["a"] = store.resolve(token)
        got["s"] = time.perf_counter() - t0
    finally:
        release.set()
        w.join()
    return got["a"], got["s"]


def test_a_first_use_waits_for_the_store_s_lock_a_short_bound_then_serves_the_session(store):
    """Independent adversarial review of e8a8a077 ([high]): a session still unused, its first use waited for the store's
    lock without bound — and every request resolves its session first, an exit's too. It waits FIRST_USE_WAIT_S at most;
    past it, the session served as it is, its first use still owed."""
    token = store.open(A, chain_id=42161, unused_s=86_400)
    address, took = _first_use_held(store, token)
    assert address == A.lower() and took < S.FIRST_USE_WAIT_S + 0.2, took
    assert json.loads(store.path.read_text())[S.digest(token)].get("unused")        # owed, not written
    #: THE NEXT REQUEST, THE LOCK FREE: the first use written — the session lives by today's rule
    assert store.resolve(token) == A.lower()
    assert not json.loads(store.path.read_text())[S.digest(token)].get("unused")
    assert not S._FIRST_USES
