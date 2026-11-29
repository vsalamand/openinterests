"""The auto mode rules versioned in `.claude/auto-mode.json` reach the user's settings only by an explicit install of
origin/main's copy, which keeps every other key; the session start hook says when they differ (Vincent, 2026-11-29:
« je ne veux plus avoir à valider des commandes bash à tout bout de champs »)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import auto_mode  # noqa: E402
import session_rules  # noqa: E402

MAIN = {"allow": ["$defaults", "main's"], "soft_deny": ["$defaults"], "environment": ["$defaults"]}


class _Run:
    """A git that has origin/main's rules, or a working copy's other rules it must never be asked for."""

    def __init__(self, fetch_ok=True):
        self.calls, self.fetch_ok = [], fetch_ok

    def __call__(self, cmd, **kw):
        self.calls.append(cmd)
        ok = self.fetch_ok or "fetch" not in cmd
        out = json.dumps(MAIN) if cmd[-1] == auto_mode.BLOB else ""
        return type("R", (), {"returncode": 0 if ok else 1, "stdout": out, "stderr": "offline"})()


def test_main_rules_fetch_then_read_the_origin_main_blob(tmp_path):
    run = _Run()
    assert auto_mode.main_rules(tmp_path, fetch=True, run=run) == MAIN
    assert run.calls[0][-4:] == ["fetch", "-q", "origin", "main"]
    assert run.calls[1][-2:] == ["show", "origin/main:.claude/auto-mode.json"]


def test_a_failed_fetch_installs_nothing(tmp_path):
    settings = tmp_path / "settings.json"
    settings.write_text("{}")
    try:
        auto_mode.install(settings, rules=lambda: auto_mode.main_rules(tmp_path, fetch=True, run=_Run(fetch_ok=False)))
    except RuntimeError:
        pass
    assert json.loads(settings.read_text()) == {}


def test_install_takes_main_s_rules_never_the_working_copy_s(tmp_path, monkeypatch):
    """Security review of f9cc9a19: a branch that edits .claude/auto-mode.json and runs install must not grant itself
    approvals before Vincent's words merge it — install reads the origin/main blob, not the file on disk."""
    run = _Run()
    monkeypatch.setattr(auto_mode.subprocess, "run", run)
    working = tmp_path / ".claude" / "auto-mode.json"
    working.parent.mkdir()
    working.write_text(json.dumps({"allow": ["$defaults", "the branch's own grant"]}))
    monkeypatch.setattr(auto_mode, "RULES", working)
    settings = tmp_path / "settings.json"
    settings.write_text(json.dumps({"theme": "auto", "permissions": {"defaultMode": "auto"}}))
    auto_mode.install(settings)
    data = json.loads(settings.read_text())
    assert data["autoMode"] == MAIN
    assert data["theme"] == "auto" and data["permissions"] == {"defaultMode": "auto"}
    assert len(list(tmp_path.glob("settings.json.bak-*"))) == 1
    assert auto_mode.check(settings, rules=lambda: MAIN) == ""


def test_stale_or_missing_rules_are_said(tmp_path):
    settings = tmp_path / "settings.json"
    settings.write_text(json.dumps({"autoMode": {"allow": ["$defaults", "old"]}}))
    assert "AUTO MODE RULES NOT INSTALLED" in auto_mode.check(settings, rules=lambda: MAIN)
    assert auto_mode.check(tmp_path / "absent.json", rules=lambda: MAIN)


def test_the_session_hook_says_stale_rules_and_never_installs(tmp_path, monkeypatch, capsys):
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "auto-mode.json").write_text(json.dumps(MAIN))
    settings = tmp_path / "settings.json"
    settings.write_text("{}")
    monkeypatch.setattr(auto_mode, "USER_SETTINGS", settings)
    monkeypatch.setattr(auto_mode, "main_rules", lambda *a, **k: MAIN)
    for name in ("report", "walked", "ratified_open"):
        monkeypatch.setattr(session_rules, name, lambda *a, **k: "")
    monkeypatch.setitem(sys.modules, "actions_minutes", None)
    monkeypatch.setitem(sys.modules, "daily_digest", None)
    session_rules.main([str(tmp_path)])
    assert "AUTO MODE RULES NOT INSTALLED" in capsys.readouterr().out
    assert json.loads(settings.read_text()) == {}


def test_the_project_rules_are_valid_json_with_the_three_lists():
    data = json.loads(auto_mode.RULES.read_text(encoding="utf-8"))
    assert set(data) == {"allow", "soft_deny", "environment"}
