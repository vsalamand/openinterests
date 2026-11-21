"""ONE LOCK PER ACCOUNT FOR A SIGNED ACCOUNT'S DESK (lot L2; beta Mainnet mandate §6.6, §11.4). The simulated load of
2026-11-20: twenty « Place order » from twenty accounts in the same second, 19 ended « Not placed » — their checks read
Hyperliquid under the service's one press lock (`service._verrou`), one account after another, past their step's life;
a view waited 15 s for it. A signed account's requests take its own lock (`Desk.lock`), its entry's checks read
Hyperliquid under none; the trader, a visitor and « single » mode keep the press lock itself, byte for byte (§6.7).
The relay's own state — a sequence, its nonces, a record — is guarded by its own locks, unchanged."""
from __future__ import annotations

import json
import threading
import time

import pytest

from openinterests.account import files as af
from openinterests.app import web_decide as W
from tests.test_account_routes import A, B, GET, POST, _call, _desk_body, _desk_path, desk_scene  # noqa: F401
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

C = "0x" + "c7" * 20


def _held_elsewhere(lock):
    """`lock` taken by another thread until the returned event is set."""
    taken, done = threading.Event(), threading.Event()

    def hold():
        with lock:
            taken.set()
            done.wait(20)
    threading.Thread(target=hold, daemon=True).start()
    assert taken.wait(5)
    return done


@pytest.mark.parametrize("method,path", [(GET, W.ASSET_VIEW_PATH), (POST, W.PREPARE_PATH), (POST, W.LEAVE_PATH)])
def test_a_signed_account_s_view_and_preparation_never_wait_on_the_press_lock(desk_scene, method, path):
    s = desk_scene
    done = _held_elsewhere(s.tn.sc.service._verrou)            # the trader's press, Telegram's, a page for nobody
    try:
        start = time.monotonic()
        status, _text = _call(s.port, method, _desk_path(method, path, s.pid), cookie=s.cookies["B"],
                              body=_desk_body(s, path))
        assert status == 200 and time.monotonic() - start < 5
    finally:
        done.set()


def test_each_signed_account_its_own_lock_the_trader_a_visitor_and_single_mode_the_press_lock(desk_scene, monkeypatch):
    s = desk_scene
    desk = s.tn.sc.service.web
    with af.serving(B):
        b = desk.lock()
        assert b is desk.lock() and b is not desk.service._verrou
    with af.serving(C):
        assert desk.lock() is not b
    with af.serving(A):                                      # the trader's account: today's path
        assert desk.lock() is desk.service._verrou
    with af.serving(None):                                   # a visitor
        assert desk.lock() is desk.service._verrou
    desk.trading = None                                      # no signed trading configured
    with af.serving(B):
        assert desk.lock() is desk.service._verrou


def test_an_entry_s_checks_read_hyperliquid_under_no_lock(desk_scene, monkeypatch):
    s = desk_scene
    desk = s.tn.sc.service.web
    seen = {}

    def inputs(coin, rec):
        for name, lock in (("press", desk.service._verrou), ("account", desk.lock())):
            got = []
            t = threading.Thread(target=lambda lock=lock: got.append(lock.acquire(timeout=1) and (lock.release() or True)))
            t.start()
            t.join(3)
            seen[name] = bool(got and got[0])
        return "unread"
    monkeypatch.setattr(desk, "entry_plan", lambda coin, q: ({"qty": "1"}, ""))
    monkeypatch.setattr(desk, "_quote_inputs", inputs)
    with af.serving(B):
        desk._per_account("shown")["COINA"] = {"q1": ({"qty": "1"}, None, 0)}
        desk._per_account("plans")["q1"] = ({"risk_unset": False}, None)
        monkeypatch.setattr("openinterests.research.momentum_breakout.idea_dead.why", lambda *a, **k: "")
        monkeypatch.setattr("openinterests.account.profile.attach", lambda root, rec: rec)
        monkeypatch.setattr("openinterests.account.profile.allocated", lambda root: None)
        assert desk.entry_still("COINA", "q1") == "unread"
    assert seen == {"press": True, "account": True}


def test_a_quote_pruned_meanwhile_is_new_figures_never_an_unknown_outcome(desk_scene, monkeypatch):
    """Its checks read the account's quotes under its lock: one pruned by a view after `entry_plan` is « New figures »
    (shown again), never a KeyError said « Unavailable » with an outcome unknown at the relay."""
    s = desk_scene
    desk = s.tn.sc.service.web
    monkeypatch.setattr(desk, "entry_plan", lambda coin, q: ({"qty": "1"}, ""))
    with af.serving(B):
        desk._per_account("shown").pop("COINA", None)          # pruned by a view of the same account
        assert desk.entry_still("COINA", "q1") == W.NEW_FIGURES


def test_the_markets_column_shared_by_every_page_is_computed_once_when_many_ask_together(desk_scene, monkeypatch):
    from openinterests.market import capture
    s = desk_scene
    desk = s.tn.sc.service.web
    real, calls = capture.ctx_at, []
    monkeypatch.setattr(capture, "ctx_at", lambda *a, **k: (calls.append(1), time.sleep(0.05), real(*a, **k))[2])
    now = int(desk.clock() * 1000)
    from pathlib import Path
    #: A CAPTURE TO COMPUTE THE BASES OF (`columns.bases`: each window before its own time; none without one)
    capture.append(Path(desk.service._momentum), {"t_ms": now - 60_000, "ctx": {"COINA": ["1", "3.45", "3.45", "0", "1"]}})
    errors = []

    def table():
        try:
            desk._left_table(Path(desk.service._momentum), now)
        except Exception as exc:                             # noqa: BLE001 — said below, never lost in a thread
            errors.append(exc)
    threads = [threading.Thread(target=table) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(10)
    from openinterests.research.momentum_breakout import columns
    assert errors == [] and len(calls) == len(columns.WINDOW_MS)    # once per window, not once per page


def test_the_shared_table_is_keyed_by_the_capture_it_was_computed_from(desk_scene, monkeypatch):
    """Codex adversarial review of 796a0372: a trader's request refreshing the service's capture while a signed view
    computed the Markets column kept the column of the old capture under the new one's key — the next pages showed the
    new capture beside the old figures. The capture and its key are read as one snapshot."""
    s = desk_scene
    desk = s.tn.sc.service.web
    svc, real = desk.service, W._facts_doc

    def doc(root):
        svc._capture_seen = (("refreshed meanwhile", 0, 0), {"t_ms": 1, "ctx": {}})
        return real(root)
    from pathlib import Path
    from openinterests.market import capture
    now = int(desk.clock() * 1000)
    capture.append(svc._momentum, {"t_ms": now - 60_000, "ctx": {"COINA": ["1", "3.45", "3.45", "0", "1"]}})
    monkeypatch.setattr(W, "_facts_doc", doc)
    desk._left_table(Path(svc._momentum), now)
    assert desk._left[0][0] is not None and desk._left[0][0] != ("refreshed meanwhile", 0, 0)
