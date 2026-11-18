"""THE BUILDER'S CHECK, OPEN TO EVERY ACCOUNT (plan A6, lot 9), NEVER REFUSED FOR ANOTHER CHECK (Vincent, 2026-11-18:
« oui je donne mon accord »: the « one Check at a time » lock of lot 6 is dropped — #1411 makes the Check a filter over
the table the facts pass writes, 2.5–8 ms on the VPS, so a lock would protect nothing).

« Check » (`/api/strategies/ideas-preview`) reads only what the account asking may read: another account's archived or
never-saved strategy lends it nothing."""
from __future__ import annotations

import importlib.util
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _editor():
    spec = importlib.util.spec_from_file_location("strategy_editor", ROOT / "scripts" / "machine" / "strategy_editor.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_second_check_meanwhile_runs_never_refused(tmp_path):
    se = _editor()
    started, release, ran = threading.Event(), threading.Event(), []

    def slow(body, now_ms):
        ran.append(body["who"])
        if body["who"] == "A":
            started.set()
            release.wait(5)
        return {"ok": body["who"]}
    check = se.checker(tmp_path, check=slow)
    first = threading.Thread(target=lambda: check({"who": "A"}))
    first.start()
    assert started.wait(5)
    assert check({"who": "B"}) == {"ok": "B"}                  # while A's runs
    release.set()
    first.join(5)
    assert ran == ["A", "B"] and not hasattr(se, "CHECK_BUSY")


def test_a_check_never_reads_a_strategy_its_account_may_not(tmp_path, monkeypatch):
    """Codex adversarial review of the opening: Check (`ideas.check`) read the id it was sent — another account's archived
    strategy lent its production, an id that does not exist none. An id the account may not read is no id."""
    import json
    from openinterests.account import request as R
    from openinterests.research.momentum_breakout import account_files as af
    from openinterests.research.strategies import starting, store
    from tests.test_account_routes import SIMPLE
    se = _editor()
    A, B, now = "0x" + "a1" * 20, "0x" + "b7" * 20, "2026-11-18T00:00:00.000Z"
    monkeypatch.setenv(R.MODE_ENV, R.SESSION)
    (tmp_path / af.OPERATOR).write_text(json.dumps({"address": A}))
    with af.serving(A):
        for ident in ("a-pub", "a-arch"):
            store.create(tmp_path, ident=ident, name=ident, rules=starting.simple_rules(SIMPLE), now=now)
            store.save(tmp_path, ident, now=now)
        store.archive(tmp_path, "a-arch", now=now)
    check = se.checker(tmp_path, check=lambda body, now_ms: {"id": body.get("id")})
    with af.serving(B):
        assert [check({"id": i}) for i in ("a-arch", "never-was", "a-pub")] == [{"id": None}, {"id": None}, {"id": "a-pub"}]
    with af.serving(A):
        assert check({"id": "a-arch"}) == {"id": "a-arch"}
