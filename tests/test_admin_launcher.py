"""THE TESTNET SPECIALISTS' ADMIN'S LAUNCHER (`scripts/machine/admin.py`): it starts next to the one key it tolerates,
the former assistant's (`ANTHROPIC_API_KEY`, never read: Vincent's to remove from `/etc/openinterests/admin.env`), and
refuses to start next to any other name that looks like a key (exit 2). Restored from the assistant's page tests when
the assistant left `main` (framing 91, lot 4; tag `code-before-cleanup-2026-12-11`)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ADMIN = Path(__file__).resolve().parents[1] / "scripts" / "machine" / "admin.py"


def _launcher(monkeypatch, served):
    spec = importlib.util.spec_from_file_location("admin_launcher_under_test", ADMIN)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    monkeypatch.setattr(m, "serve", lambda admin, port: served.append((admin, port)))
    return m


def test_the_admin_starts_with_the_former_assistant_key_and_refuses_any_other(monkeypatch, tmp_path):
    served = []
    m = _launcher(monkeypatch, served)
    base = {"OI_AGENTS_DIR": str(tmp_path / "agents"), "OI_PAPER_DIR": str(tmp_path / "paper")}
    assert m.main({**base, "ANTHROPIC_API_KEY": "sk-test"}) == 0
    assert len(served) == 1 and served[0][1] == m.PORT
    assert not hasattr(served[0][0], "assistant")                     # no assistant tab left
    assert m.main({**base, "ANTHROPIC_API_KEY": "sk", "OI_HL_PRIVATE_KEY": "0x"}) == 2
    assert m.main({**base, "OI_HL_PRIVATE_KEY": "0x"}) == 2
    assert len(served) == 1                                              # a refused launch serves nothing


def test_the_admin_refuses_to_start_without_its_folders(monkeypatch, tmp_path):
    served = []
    m = _launcher(monkeypatch, served)
    assert m.main({"OI_AGENTS_DIR": str(tmp_path / "agents")}) == 2
    assert served == []
