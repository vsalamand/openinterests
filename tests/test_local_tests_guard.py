"""NO WHOLE SUITE ON THIS MAC (Vincent, 2026-11-21: « conserve les tests locaux ciblés, à un processus en priorité basse,
et les parcours complets en CI »): the Bash hook refuses a whole suite, several processes or every journey, and lets
targeted tests, and anything else, go."""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import local_tests_guard as G  # noqa: E402


@pytest.mark.parametrize("command", [
    "~/Library/Python/3.9/bin/uv run --python 3.12 --with pytest python -m pytest tests -q -m 'not render' -n 6",
    "python -m pytest tests/ -q",
    "cd x && OI_UX_GOLDENS=write uv run python -m pytest tests -q",
    "python -m pytest tests/test_a.py tests/test_b.py -n 2",
    "python -m pytest tests/test_a.py -n auto",
    "uv run python -m pytest tests -q -rs --color=no -n 2 -m journey",
    "python -m pytest -m journey",
    "python -m pytest -q",                                      # testpaths: the whole suite (Codex on d8784c95)
    "uv run python -m pytest -q -k rounds -p no:cacheprovider",
    "uv run pytest tests -n 6",                                 # a launcher before pytest (Codex on fad64cce)
    "nice -n 19 uv run pytest tests -q",
])
def test_a_whole_suite_several_processes_or_every_journey_is_refused(command):
    assert G.refused(command) and "scripts/local_tests.py" in G.refused(command)


@pytest.mark.parametrize("command", [
    "python3 scripts/local_tests.py --references",
    "nice -n 19 uv run python -m pytest tests/test_a.py tests/test_b.py -q -m 'not render'",
    "PYTHONPATH=src:. python -m pytest tests/test_asset_page.py -m render -k rounds",
    "python -m pytest tests/test_x.py -m journey -q",
    "git commit -m 'Tests: the tests dir' && ls tests",
    "gh run view 1 --log-failed | grep pytest",
    'python -m pytest "tests/test_local_tests_guard.py" -q',   # a quoted path (Codex on fad64cce)
    "uv run pytest tests/test_a.py::test_b -q",
    "rg -n 'pytest tests' docs",
])
def test_targeted_tests_and_anything_else_go(command):
    assert G.refused(command) is None


def test_the_hook_refuses_with_exit_2_and_lets_an_unread_event_go(capsys):
    ev = {"tool_name": "Bash", "tool_input": {"command": "python -m pytest tests -n 6"}}
    assert G.hook(io.StringIO(json.dumps(ev))) == 2 and "local_tests.py" in capsys.readouterr().err
    assert G.hook(io.StringIO(json.dumps({"tool_input": {"command": "ls"}}))) == 0
    assert G.hook(io.StringIO("not json")) == 0


def test_the_project_runs_it_before_every_bash_command():
    settings = json.loads((Path(__file__).resolve().parents[1] / ".claude" / "settings.json").read_text())
    bash = [h for e in settings["hooks"]["PreToolUse"] if e.get("matcher") == "Bash" for h in e["hooks"]]
    assert any("scripts/local_tests_guard.py\" hook" in h["command"] for h in bash)


@pytest.mark.parametrize("command", [
    "PYTHONPATH=src:. nice -n 19 python -m pytest tests/test_a.py -q | tail -20",
    "python3 scripts/local_tests.py 2>&1 | tail -5",
    "cd x && python -m pytest tests/test_a.py -q 2>&1 | head -40"])
def test_a_test_run_cut_by_tail_or_head_is_refused(command):
    """Cause: 2026-11-29, a run piped to `tail` kept 2 of 55 failures' names, the rest found by a CI round. The output
    goes to a file, its failures read there (Vincent: « Il faut juste suivre les process »)."""
    assert "file" in (G.refused(command) or "")


@pytest.mark.parametrize("command", [
    "python -m pytest tests/test_a.py -q > /tmp/log 2>&1; grep -E 'passed|failed' /tmp/log | tail -5",
    "gh pr checks 1568 | head -5", "git log --oneline | head"])
def test_a_test_run_to_a_file_and_other_pipes_go(command):
    assert G.refused(command) is None
