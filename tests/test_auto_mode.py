"""The auto mode rules versioned in `.claude/auto-mode.json` reach the user's settings only by an explicit install,
which keeps every other key; the session start hook says when they differ (Vincent, 2026-11-29: « je ne veux plus avoir
à valider des commandes bash à tout bout de champs »)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import auto_mode  # noqa: E402
import session_rules  # noqa: E402


def _rules(tmp_path):
    rules = tmp_path / "auto-mode.json"
    rules.write_text(json.dumps({"allow": ["$defaults", "x"], "soft_deny": ["$defaults"], "environment": ["$defaults"]}))
    return rules


def test_stale_rules_are_said_and_installing_keeps_every_other_key(tmp_path):
    rules, settings = _rules(tmp_path), tmp_path / "settings.json"
    settings.write_text(json.dumps({"theme": "auto", "permissions": {"defaultMode": "auto"},
                                    "autoMode": {"allow": ["$defaults", "old"]}}))
    assert "AUTO MODE RULES NOT INSTALLED" in auto_mode.check(rules, settings)
    auto_mode.install(rules, settings)
    data = json.loads(settings.read_text())
    assert data["autoMode"] == json.loads(rules.read_text())
    assert data["theme"] == "auto" and data["permissions"] == {"defaultMode": "auto"}
    assert auto_mode.check(rules, settings) == ""
    assert len(list(tmp_path.glob("settings.json.bak-*"))) == 1


def test_missing_settings_are_said(tmp_path):
    assert auto_mode.check(_rules(tmp_path), tmp_path / "absent.json")


def test_the_session_hook_says_stale_rules_and_never_installs(tmp_path, monkeypatch, capsys):
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "auto-mode.json").write_text(_rules(tmp_path).read_text())
    settings = tmp_path / "settings.json"
    settings.write_text("{}")
    monkeypatch.setattr(auto_mode, "USER_SETTINGS", settings)
    monkeypatch.setattr(auto_mode.check, "__defaults__", (auto_mode.RULES, settings))
    for name in ("report", "walked", "ratified_open"):
        monkeypatch.setattr(session_rules, name, lambda *a, **k: "")
    monkeypatch.setitem(sys.modules, "actions_minutes", None)
    monkeypatch.setitem(sys.modules, "daily_digest", None)
    session_rules.main([str(tmp_path)])
    assert "AUTO MODE RULES NOT INSTALLED" in capsys.readouterr().out
    assert json.loads(settings.read_text()) == {}


def test_the_project_rules_are_valid_json_with_the_three_lists():
    data = auto_mode.wanted()
    assert set(data) == {"allow", "soft_deny", "environment"}
