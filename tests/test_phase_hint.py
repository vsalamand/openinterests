"""THE PHASE OF EACH OF VINCENT'S MESSAGES (Vincent, 2026-11-26 : « les controles de regles pour les phases de cadrages,
livraison, et qualité […] sont oubliés à chaque nouvelle session ou en cours de session »): `scripts/phase_hint.py`,
the UserPromptSubmit hook, names the phase and its skill with the message that opens it — never blocks, never fails."""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import phase_hint as ph  # noqa: E402

#: VINCENT'S OWN MESSAGES THAT OPENED A PHASE — and the phase the skill had to carry
SEEN = [
    ("regarde ce qu'il y a à faire pour stabiliser la beta mainnet et propose un plan de cadrage", "cadrage"),
    ("Je veux qu'on remtte à plat les process pour passer ce cap", "cadrage"),
    ("je ne vois pas la revue marketing non plus ici ?", "qualite"),
    ("Je ratifie #1543 à 159fb276", "livraison"),
    ("Oui je valide.", "livraison"),
    ("déploie le commit sur testnet", "livraison"),
    ("les écrans du portfolio à 400 px", "qualite"),
    ("ok go pour #1560 à 3f2a9c1d", "livraison"),
    ("go sur 3f2a9c1d", "livraison"),
]


@pytest.mark.parametrize("prompt,phase", SEEN)
def test_vincent_s_messages_name_their_phase(prompt, phase):
    assert phase in ph.phases(prompt)


@pytest.mark.parametrize("prompt", ["merci", "ok", "il est quelle heure ?", ""])
def test_a_message_with_no_phase_adds_nothing(prompt):
    assert ph.phases(prompt) == [] and ph.said([]) == ""


def _run(monkeypatch, capsys, stdin):
    monkeypatch.setattr(sys, "stdin", io.StringIO(stdin))
    code = ph.main(["hook"])
    return code, capsys.readouterr().out


def test_the_hook_adds_the_phase_and_its_skill_as_context(monkeypatch, capsys):
    code, out = _run(monkeypatch, capsys, json.dumps({"prompt": "propose un plan de cadrage"}))
    got = json.loads(out)["hookSpecificOutput"]
    assert code == 0 and got["hookEventName"] == "UserPromptSubmit"
    assert "`cadrage`" in got["additionalContext"] and "CLAUDE.md" in got["additionalContext"]


@pytest.mark.parametrize("prompt", [
    "<task-notification>\n<task-id>b0cnw0533</task-id>\n<status>completed</status>\n<summary>Agent \"review the PR\" "
    "completed</summary>\n<result>The tests pass; the PR is ready to merge.</result>\n</task-notification>",
    "<teammate-message teammate_id=\"builder\">PR #1553 opened, Codex review done</teammate-message>",
    "<local-command-stdout>deploy done</local-command-stdout>"])
def test_a_message_claude_code_delivers_for_an_agent_or_a_command_names_no_phase(prompt):
    """Reviews/73, item 7: an agent's return is not Vincent opening a phase."""
    assert ph.phases(prompt) == []


def test_vincent_quoting_a_tag_in_his_own_words_still_names_his_phase():
    assert "livraison" in ph.phases("pourquoi la <task-notification> n'a pas fusionné la PR ?")


def test_an_unreadable_event_never_blocks_the_message(monkeypatch, capsys):
    assert _run(monkeypatch, capsys, "not json") == (0, "")


def test_each_phase_has_its_skill_in_the_project():
    for name, _ in ph.PHASES:
        assert (ROOT / ".claude" / "skills" / name / "SKILL.md").exists(), name


def test_the_hook_is_declared_on_each_message():
    hooks = json.loads((ROOT / ".claude" / "settings.json").read_text())["hooks"]["UserPromptSubmit"]
    assert any("scripts/phase_hint.py" in h["command"] for e in hooks for h in e["hooks"])
