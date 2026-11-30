"""THE USAGE EVENTS (lot A0, framing `openinterests-reviews/77-trade-like-a-machine/v2/build/D1/KPI.md`, « La collecte
minimale »; Vincent's O43, O44): one append-only file a day per network, each kind for a KPI row, the account and every
public reference a keyed digest; each fact one `id`, so a replay counts once; written off the request's thread — a writer
that fails, hangs or is slow never changes nor holds an order, a cancellation or an answer of the relay."""
from __future__ import annotations

import ast
import hashlib
import hmac
import json
import stat
import threading
import time
from pathlib import Path

import pytest

from openinterests.account import sessions as SS
from openinterests.account import usage as U
from openinterests.orders import journal as J
from openinterests.orders import relay as RL
from tests.test_orders_journal import (AT, CLOSE_MS, LATER, NET, OPEN_MS, Hyperliquid as JournalHL, enter as journal_enter,
                                       fill, round_trip)
from tests.test_orders_manage import s  # noqa: F401 — the fixture
from tests.test_orders_relay import A, call, disable, enable, fetch, sign, t  # noqa: F401 — the fixture
from tests.test_orders_sequences import PLAN, kinds, run, step

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def ev(tmp_path):
    """Events on, under their own root, for this test only."""
    U.stop()
    U._keys.clear()
    U._said.clear()
    root = tmp_path / "events-root"
    U.start(root, "testnet")
    yield root
    U.drain()
    U.stop()


def lines(root) -> list:
    assert U.drain()
    folder = root / "testnet" / U.DIR
    out = []
    for p in sorted(folder.glob("*.jsonl")) if folder.is_dir() else ():
        raw = p.read_bytes()
        raw.decode("ascii")                                 # ASCII on disk
        out += [json.loads(x) for x in raw.splitlines() if x]
    return out


def keyed(root, text) -> str:
    k = bytes.fromhex((root / U.KEY_FILE).read_text())
    return hmac.new(k, text.encode(), hashlib.sha256).hexdigest()


# -- the log itself ---------------------------------------------------------------------------------------------------

def test_every_kind_serves_a_kpi_row_of_the_framing():
    """O44 and the review of 2026-11-30: a kind no KPI uses is not collected."""
    assert set(U.KINDS) == {"signin", "placed", "filled", "refused"}


def test_nothing_is_written_before_the_service_starts_the_events(tmp_path):
    U.stop()
    U.emit("signin", A, ref="s")
    assert U.drain() and not any(tmp_path.rglob("*.jsonl"))


def test_an_event_is_one_ascii_line_of_its_day_its_account_a_keyed_digest(ev):
    U.emit("signin", "0x" + A[2:].upper(), ref="session-1")
    [got] = lines(ev)
    assert set(got) == {"t", "kind", "acct", "id"} and got["kind"] == "signin"
    assert got["acct"] == keyed(ev, A) and got["id"] == keyed(ev, f"signin|{A}|session-1")[:32]
    files = list((ev / "testnet" / "events").glob("*.jsonl"))
    assert len(files) == 1 and files[0].name == time.strftime("%Y-%m-%d.jsonl", time.gmtime(got["t"] / 1000))
    key = ev / U.KEY_FILE
    assert stat.S_IMODE(key.stat().st_mode) == 0o600 and len(key.read_text()) == 64
    #: NOTHING OF THE ADDRESS ANYWHERE UNDER THE ROOT
    assert all(A[2:] not in p.read_text().lower() for p in ev.rglob("*") if p.is_file())


def test_the_key_is_born_once_never_replaced_and_never_logged(ev, caplog):
    U.emit("signin", A, ref="1")
    lines(ev)
    first = (ev / U.KEY_FILE).read_bytes()
    U._keys.clear()
    U.emit("signin", A, ref="2")
    got = lines(ev)
    assert (ev / U.KEY_FILE).read_bytes() == first and got[0]["acct"] == got[1]["acct"]
    assert first.decode() not in caplog.text


def test_a_malformed_key_is_never_written_over_and_writes_nothing(ev):
    ev.mkdir(parents=True)
    (ev / U.KEY_FILE).write_text("not a key")
    U.emit("signin", A, ref="1")
    assert lines(ev) == [] and (ev / U.KEY_FILE).read_text() == "not a key"


@pytest.mark.parametrize("kind,address,fields", [
    ("signin", A, {"coin": "BTC"}), ("press", A, {}), ("refused", "not an address", {"why": "x"}),
    ("placed", A, {"idea": "of " + A})])
def test_a_kind_or_a_field_outside_the_list_or_an_address_in_a_field_is_dropped(ev, kind, address, fields):
    U.emit(kind, address, **fields)
    assert lines(ev) == []


def test_a_refusal_keeps_its_words_never_a_figure_nor_an_address(ev):
    U.refused(A, RL.PREPARE_PATH, {"gesture": "enter", "gid": "ab" * 16}, None,
              {"say": "Above $20 an order · max loss 12.5 for 0x" + "ab" * 20})
    [got] = lines(ev)
    assert got["why"] == "Above $# an order · max loss # for 0x" and got["gesture"] == "enter"


# -- the relay: placed and refused, and the writer never holds nor changes it ------------------------------------------

class Desk:
    """The desk of `test_orders_sequences`, its ticket from an idea (« Use this plan »)."""

    def entry_plan(self, coin, quote):
        return dict(PLAN, idea="idea-AVAX-1", source={"system_id": "momentum", "version": 3, "setup_id": None}), ""

    def entry_press(self, coin, quote):
        return quote, ""

    def entry_still(self, coin, quote):
        return ""


def _scene(t):  # noqa: F811
    t.desk = Desk()
    enable(t)
    t.hl_.sent.clear()
    first = run(t, "enter")
    refused = run(t, "enter")                               # one trade per market: refused at its press
    _out, closed = disable(t)
    return first, refused, closed[:2], kinds(t)


def test_an_entry_placed_from_an_idea_and_a_refusal_are_written_once_each(ev, t):  # noqa: F811
    first, refused, _closed, _k = _scene(t)
    assert first == (200, {"done": True, "say": None}) and refused[0] == 409
    every = lines(ev)
    #: THE FIXTURE'S THREE SIGN-INS FIRST (two of A, one of B), then the gestures
    assert [x["kind"] for x in every[:3]] == ["signin"] * 3 and len({x["acct"] for x in every[:3]}) == 2
    got = every[3:]
    assert [x["kind"] for x in got] == ["placed", "refused"] and {x["acct"] for x in got} == {keyed(ev, A)}
    placed = got[0]
    [cloid] = [p["action"]["orders"][0]["c"] for p in t.hl_.sent if p["action"]["type"] == "order"
               and (p["action"]["orders"][0]["t"].get("limit") or {}).get("tif") == "Ioc"]      # the Ioc entry
    assert {k: placed[k] for k in ("coin", "idea", "system_id", "version", "setup_id")} == {
        "coin": "AVAX", "idea": "idea-AVAX-1", "system_id": "momentum", "version": 3, "setup_id": None}
    #: ITS ORDER AND ITS ID KEYED BY ITS ENTRY'S CLOID, NEVER THE CLOID ITSELF (public on Hyperliquid beside its address)
    assert placed["order"] == keyed(ev, cloid)[:32] and placed["id"] == keyed(ev, f"placed|{A}|{cloid}")[:32]
    assert cloid[2:] not in json.dumps(got)
    assert got[1]["gesture"] == "enter" and got[1]["why"] == "one trade per market · a position is open on AVAX"
    assert got[1]["class"] == "functional"


def _baseline(tmp_path):
    from tests import test_orders_relay as TR
    clock, store = TR.Clock(), SS.SessionStore(tmp_path / "base.json")
    hl = TR.Hyperliquid()
    base = RL.Trading(tmp_path / "base", net="testnet", signer=TR.SIGNER, hl=hl, clock=clock)
    base.budget.minute = 10 ** 9
    base.later = lambda job: None
    base.typed_signed, base.l1_signed = {}, {}
    base._recover_typed = lambda typed, sig: base.typed_signed[(repr(typed), sig["r"])]
    base._recover_l1 = lambda p, sig: base.l1_signed[(p["nonce"], sig["r"])]
    base.store, base.clock_, base.hl_ = store, clock, hl
    base.cookies = {"A": f"{SS.COOKIE_NAME}={store.open(A, chain_id=42161)}"}
    return base


@pytest.mark.parametrize("writer", ("raises", "slow", "hangs", "emit raises"))
def test_a_writer_that_fails_is_slow_or_hangs_changes_no_order_and_holds_no_answer(ev, t, tmp_path, monkeypatch,  # noqa: F811
                                                                                   writer):
    """O43: the same scene, events off, then with a writer that raises, one that takes 2 s an event, one that never
    returns, and `emit` itself failing: the same answers, the same actions sent to Hyperliquid, and the scene never
    waits for the writer."""
    U.stop()
    expected = _scene(_baseline(tmp_path))
    U.start(ev, "testnet")
    release, written = threading.Event(), []
    if writer == "raises":
        monkeypatch.setattr(U, "write", lambda item: (_ for _ in ()).throw(OSError("disk full")))
    elif writer == "slow":
        monkeypatch.setattr(U, "write", lambda item: (time.sleep(2), written.append(item)))
    elif writer == "hangs":
        monkeypatch.setattr(U, "write", lambda item: release.wait(30))
    else:
        monkeypatch.setattr(U._queue, "put_nowait", lambda item: (_ for _ in ()).throw(RuntimeError("broken")))
    t0 = time.monotonic()
    try:
        got = _scene(t)
        took = time.monotonic() - t0
    finally:
        release.set()
    #: THE SAME: the answers, the ends, the kinds of actions sent (each its own nonce and cloid)
    assert got == expected
    assert took < 1.5, took                                 # never one slow write waited for
    if writer == "slow":
        assert U.drain(10) and len(written) == 2            # written all the same, later, off the request


def test_the_writer_imports_nothing_of_the_orders_and_calls_nothing_back():
    """O43: no event write can retry, re-enter or repeat an order — the module imports the standard library alone."""
    tree = ast.parse((ROOT / "src" / "openinterests" / "account" / "usage.py").read_text())
    names = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    names |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    assert names <= {"__future__", "atexit", "hashlib", "hmac", "json", "logging", "os", "queue", "re", "secrets",
                     "threading", "time", "datetime", "decimal", "pathlib"}, names


# -- the sign-in ------------------------------------------------------------------------------------------------------

def test_a_sign_in_is_written_once_its_id_its_session_s(ev, tmp_path):
    store = SS.SessionStore(tmp_path / "s.json")
    token = store.open(A, chain_id=1)
    assert store.resolve(token) == A
    [got] = lines(ev)
    assert got["kind"] == "signin" and got["id"] == keyed(ev, f"signin|{A}|{SS.digest(token)}")[:32]


# -- the journal: one `filled` per execution, never twice ---------------------------------------------------------------

def test_each_execution_is_written_once_whatever_the_passes_and_the_partial_fills(ev, tmp_path):
    """O44: two partial fills in one pass, its exit in a later pass, then the same pass replayed: three executions, three
    lines, each named by its trade id; a replay adds nothing. The notional and fees are the execution's own."""
    hl = JournalHL()
    cloid = journal_enter(tmp_path, A, gtc=True)
    hl.fills[A] = [fill("AVAX", "B", "7.2", "0.74", "1.0", OPEN_MS, 2, "0.002", cloid),
                   fill("AVAX", "B", "7.2", "1.0", "0.0", OPEN_MS, 1, "0.003", cloid)]
    assert J.reconcile(tmp_path, A, NET, now_ms=OPEN_MS + 120_000, read=hl)[f"AVAX@{AT}"]["status"] == J.OPEN
    hl.fills[A].append(fill("AVAX", "A", "7.0", "1.74", "1.74", OPEN_MS + 600_000, 3, "0.005", None))
    assert J.reconcile(tmp_path, A, NET, now_ms=LATER, read=hl)[f"AVAX@{AT}"]["status"] == J.RECONCILED
    J.reconcile(tmp_path, A, NET, now_ms=LATER + 60_000, read=hl)
    got = lines(ev)
    assert [x["kind"] for x in got] == ["filled"] * 3
    assert [x["id"] for x in got] == [keyed(ev, f"filled|{A}|{tid}")[:32] for tid in (1, 2, 3)]
    assert [(x["notional_usd"], x["fees_usd"]) for x in got] == [("7.20", "0.003"), ("5.33", "0.002"),
                                                                 ("12.18", "0.005")]
    assert {x["order"] for x in got} == {keyed(ev, cloid)[:32]}           # joined to its `placed`


def test_a_replay_writes_the_same_ids_so_a_reader_counts_each_fact_once(ev, tmp_path):
    """O44: a pass whose events were written, its journal lost (a restore): the same executions, the same ids."""
    hl = JournalHL()
    round_trip(hl, A, journal_enter(tmp_path, A))
    J.reconcile(tmp_path, A, NET, now_ms=LATER, read=hl)
    (tmp_path / NET / "accounts" / A / J.FILE).unlink()
    J.reconcile(tmp_path, A, NET, now_ms=LATER, read=hl)
    got = lines(ev)
    assert len(got) == 4 and len({x["id"] for x in got}) == 2


def test_a_final_trade_beside_an_active_one_is_never_written_again(ev, tmp_path):
    """Review of lot A0: every pass with a trade still open re-wrote the executions of the trades already final."""
    hl = JournalHL()
    round_trip(hl, A, journal_enter(tmp_path, A))
    J.reconcile(tmp_path, A, NET, now_ms=LATER, read=hl)
    journal_enter(tmp_path, A, coin="BTC", at=LATER, gtc=True)                 # a limit resting, never filled
    for i in range(3):
        assert J.reconcile(tmp_path, A, NET, now_ms=LATER + 60_000 * (i + 1), read=hl)[f"BTC@{LATER}"]["status"] \
            == J.UNFILLED
    assert [x["kind"] for x in lines(ev)] == ["filled", "filled"]


def test_an_execution_is_written_at_its_own_instant_in_its_own_day(ev, tmp_path):
    """Adversarial review of lot A0: read by a later pass, an execution stays in its day — the same in a replay."""
    hl = JournalHL()
    round_trip(hl, A, journal_enter(tmp_path, A))
    J.reconcile(tmp_path, A, NET, now_ms=LATER + 86_400_000 * 3, read=hl)
    got = lines(ev)
    assert sorted(x["t"] for x in got) == [OPEN_MS, CLOSE_MS]
    assert {p.name for p in (ev / NET / "events").glob("*.jsonl")} == {
        time.strftime("%Y-%m-%d.jsonl", time.gmtime(OPEN_MS / 1000))}


def test_a_save_that_fails_after_the_events_writes_the_same_ids_again(ev, tmp_path, monkeypatch):
    """Adversarial review of lot A0: the events are queued before the journal's save; a save that fails leaves its
    executions to the next pass, which writes the same ids — counted once — and the trades end as before."""
    hl = JournalHL()
    round_trip(hl, A, journal_enter(tmp_path, A))
    real, calls = J._save, []

    def failing(*a):
        calls.append(1)
        if len(calls) == 2:                                 # the pass's last save
            raise OSError("disk full")
        return real(*a)
    monkeypatch.setattr(J, "_save", failing)
    with pytest.raises(OSError):
        J.reconcile(tmp_path, A, NET, now_ms=LATER, read=hl)
    monkeypatch.setattr(J, "_save", real)
    assert J.reconcile(tmp_path, A, NET, now_ms=LATER, read=hl)[f"AVAX@{AT}"]["status"] == J.RECONCILED
    got = lines(ev)
    assert len(got) == 4 and len({x["id"] for x in got}) == 2


def test_a_modified_order_s_placement_is_written_marked_so_its_fills_join_it(ev):
    """Review of lot A0: « Modify order » places a new order (its own cloid, which its fills name) — written, marked."""
    U.placed(A, {"coin": "AVAX", "cloids": {"entry": "0x" + "1f" * 16}, "idea": "idea-1", "replaces": True})
    U.placed(A, {"coin": "AVAX", "cloids": {"entry": "0x" + "2e" * 16}})
    got = lines(ev)
    assert [x["modified"] for x in got] == [True, False]
    assert got[0]["order"] == keyed(ev, "0x" + "1f" * 16)[:32] and got[0]["idea"] == "idea-1"


# -- the service starts them, on its own network -------------------------------------------------------------------------

def test_the_service_starts_them_on_its_network_and_never_fails_without_one(tmp_path, monkeypatch):
    U.stop()
    monkeypatch.delenv("OI_NETWORK", raising=False)
    assert U.start_here(tmp_path) is False and U._sink is None
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    assert U.start_here(tmp_path) is True and U._sink == (tmp_path, "mainnet")
    U.stop()
    src = (ROOT / "src" / "openinterests" / "execution" / "l4" / "service.py").read_text()
    assert src.index("usage.start_here(self._momentum)") < src.index("web_decide.serve(self.web, self._web_port)")


def test_an_entry_filled_and_closed_before_its_outcome_is_read_is_still_placed(ev, s):  # noqa: F811
    """Review of lot A0: « Not filled » read flat, its order filled all the same (`_put`, rule 7) — no record, so the
    usual hook never fires; the order Hyperliquid accepted and filled is written all the same, once."""
    from tests import test_orders_wave1_transitions as W1
    W1.test_rule7_an_entry_filled_and_closed_before_its_first_recovery_read_is_in_history_without_r(s)
    got = [x for x in lines(ev) if x["kind"] != "signin"]
    assert [x["kind"] for x in got] == ["placed"] and got[0]["coin"] == "AVAX" and got[0]["modified"] is False



# -- O46: a refusal's class ----------------------------------------------------------------------------------------------

def test_a_refusal_the_product_decides_is_functional_hyperliquid_unread_is_technical(ev, t):  # noqa: F811
    """O46 (KPI.md « États des composants »): « Enable trading. » before any agent — the product's rule —, then
    Hyperliquid unread at a leverage's preparation (502 « Unavailable. ») — technical."""
    assert call(t, RL.PREPARE_PATH, {"coin": "AVAX"})[0] == 409
    enable(t)
    t.hl_.down = True
    assert call(t, RL.PREPARE_PATH, {"coin": "AVAX"})[0] == 502
    got = [x for x in lines(ev) if x["kind"] == "refused"]
    assert [(x["why"], x["class"]) for x in got] == [("Enable trading.", "functional"), ("Unavailable.", "technical")]


@pytest.mark.parametrize("status,say,expected", [
    (409, "one trade per market · a position is open on AVAX", "functional"),
    (403, "Trading is not open for this account.", "functional"),
    (403, "Trading is not open.", "technical"),             # no GO, or a GO or a release unreadable: never a rule
    (409, "Above $0 an order", "technical"),                # the GO unread (`_cap`)
    (409, "Changed.", "technical"),
    (409, "Not available", "technical"),
    (403, "Not available for this account.", "functional"),
    (404, "Not traded.", "functional"),
    (409, "Above $20 an order", "functional"),
    (502, "Unavailable.", "technical"),
    (503, "Busy.", "technical"),
    (401, "Not signed by this account.", "technical"),
    (400, "Refused.", "technical"),
    (409, "Refused.", "technical"),
    (409, "Refused by Hyperliquid.", "technical"),
    (409, "Busy — try again in 12 s", "technical"),
    (200, "anything", "technical"),                          # a path not known here
    (None, None, "technical"),
])
def test_each_refusal_path_has_one_class_an_unknown_one_technical(status, say, expected):
    assert U.refusal_class(status, say) == expected



# -- O46/O47: the failures inside a gesture, technical -------------------------------------------------------------------

@pytest.fixture
def sq(t):  # noqa: F811
    """`test_orders_sequences`'s scene: its desk, the agent enabled."""
    from tests.test_orders_sequences import Desk as SequencesDesk
    t.desk = SequencesDesk()
    enable(t)
    t.hl_.sent.clear()
    return t


ENTER = {"coin": "AVAX", "gesture": "enter", "quote": "q1", "gid": "c" * 32, "price": None}


def _refusals(ev) -> list:
    return [(x["gesture"], x["class"], x["why"]) for x in lines(ev) if x["kind"] == "refused"]


def _broken(monkeypatch):
    """`emit` failing inside: every hook's answer must stay the same."""
    monkeypatch.setattr(U._queue, "put_nowait", lambda item: (_ for _ in ()).throw(RuntimeError("broken")))


@pytest.mark.parametrize("writer", ("ok", "broken"))
def test_a_send_hyperliquid_refuses_inside_a_gesture_is_a_technical_refusal(ev, sq, monkeypatch, writer):
    """Hyperliquid refuses the entry's leverage: the gesture ends « Not placed » (answered 200, never an `answer`
    « refused ») — written `technical`, in Hyperliquid's words without a figure."""
    if writer == "broken":
        _broken(monkeypatch)
    sq.hl_.refuse_types = {"updateLeverage"}
    assert run(sq, "enter") == (200, {"done": True, "say": "Not placed"})
    assert _refusals(ev) == ([] if writer == "broken" else [("updateLeverage", "technical", "err: refused")])


@pytest.mark.parametrize("writer", ("ok", "broken"))
def test_a_send_without_an_answer_is_a_technical_refusal(ev, sq, monkeypatch, writer):
    """A close's order lost on its way (never reached Hyperliquid, not landed): the relay asks the page to wait for its
    expiry, as before — written `technical`, « no answer from Hyperliquid »."""
    if writer == "broken":
        _broken(monkeypatch)
    from decimal import Decimal as D
    sq.hl_.position, sq.hl_.entry = D("2"), D("10.5")
    x = call(sq, RL.PREPARE_PATH, dict(ENTER, gesture="close", gid="e" * 32))[1]
    assert fetch(sq, x["id"])[0] == 200
    sq.hl_.drop = {"order"}
    status, r, _h = call(sq, RL.RELAY_PATH, {"id": x["id"], "signature": sign(sq, x["id"])})
    assert status == 200 and r.get("next") is True
    assert _refusals(ev) == ([] if writer == "broken" else [("close", "technical", "no answer from Hyperliquid")])


@pytest.mark.parametrize("writer", ("ok", "broken"))
def test_a_step_not_posted_hyperliquid_unread_is_a_technical_refusal(ev, sq, monkeypatch, writer):
    """`test_orders_relay_unread`'s scene: the entry's relay cannot read Hyperliquid — not posted, the page waits."""
    if writer == "broken":
        _broken(monkeypatch)
    step(sq, "enter"), step(sq, "enter")
    x = call(sq, RL.PREPARE_PATH, ENTER)[1]
    assert fetch(sq, x["id"])[0] == 200
    sq.hl_.down = True
    sq.hl_.sent.clear()
    status, r, _h = call(sq, RL.RELAY_PATH, {"id": x["id"], "signature": sign(sq, x["id"])})
    assert status == 200 and 0 < r["wait"] <= 26_000 and sq.hl_.sent == []
    assert _refusals(ev) == ([] if writer == "broken" else [("entry", "technical", "Not placed")])


def test_a_step_whose_checks_end_past_its_expiry_is_a_technical_refusal(ev, sq):
    step(sq, "enter"), step(sq, "enter")
    x = call(sq, RL.PREPARE_PATH, ENTER)[1]
    assert fetch(sq, x["id"])[0] == 200
    slow = sq.desk.entry_still

    def queued(coin, quote):
        sq.clock_.t += 26
        return slow(coin, quote)
    sq.desk.entry_still = queued
    status, r, _h = call(sq, RL.RELAY_PATH, {"id": x["id"], "signature": sign(sq, x["id"])})
    assert status == 200 and r.get("wait") is not None
    assert _refusals(ev) == [("entry", "technical", "Not placed")]


@pytest.mark.parametrize("writer", ("ok", "broken"))
def test_the_minute_full_at_a_step_s_relay_is_a_technical_refusal(ev, sq, monkeypatch, writer):
    """The read budget full at the entry's relay checks (`budget.Busy`): not posted, the page waits — `technical`."""
    from openinterests.orders import budget as B
    if writer == "broken":
        _broken(monkeypatch)
    step(sq, "enter"), step(sq, "enter")
    x = call(sq, RL.PREPARE_PATH, ENTER)[1]
    assert fetch(sq, x["id"])[0] == 200
    real = sq._refusal
    sq._refusal = lambda p, seq: (_ for _ in ()).throw(B.Busy(7)) if p["step"] == "entry" else real(p, seq)
    status, r, _h = call(sq, RL.RELAY_PATH, {"id": x["id"], "signature": sign(sq, x["id"])})
    assert status == 200 and r.get("wait") is not None
    got = _refusals(ev)
    assert got == ([] if writer == "broken" else [("entry", "technical", got[0][2] if got else "")])
    if writer == "ok":
        assert got[0][2].startswith("Busy")


def test_a_step_not_given_to_sign_says_its_class(ev, sq):
    """At the signer's fetch: Hyperliquid unread — `technical`; the desk's own check refusing — `functional`."""
    step(sq, "enter"), step(sq, "enter")
    x = call(sq, RL.PREPARE_PATH, ENTER)[1]
    sq.hl_.down = True
    assert fetch(sq, x["id"])[0] == 404
    sq.hl_.down = False
    sq.desk.why = "The ask $11 is above the confirmed limit $10.6"
    x = call(sq, RL.PREPARE_PATH, ENTER)[1]                 # a step is given once: prepared again
    assert fetch(sq, x["id"])[0] == 404
    got = _refusals(ev)
    assert [c for _g, c, _w in got] == ["technical", "functional"]
    assert got[0][2].startswith("Unavailable (") and got[1][2] == "The ask $# is above the confirmed limit $#"
