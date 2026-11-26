"""THE DELIVERY RULES JUDGED AT A COMMAND (Vincent, 2026-11-26): `scripts/command_rules.py`, the project's PreToolUse hook
on Bash. Its merge gate does not parse shell — two security reviews and Codex's found a dozen differentials — it reads
the raw text: a command naming a merge goes only when it is exactly the canonical call of `scripts/merge_when_green.sh`,
which checks the exclusions and Vincent's ratification itself (`tests/test_merge_ratified.py`). It is a guard for this
assistant, not a security boundary: GitHub's ruleset is the robust layer."""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import command_rules as C  # noqa: E402


@pytest.fixture(autouse=True)
def _handoff(tmp_path, monkeypatch):
    """Never this Mac's own handoff file."""
    monkeypatch.setattr(C, "HANDOFF", tmp_path / "merge-session.json")
    return tmp_path / "merge-session.json"


CANONICAL = ["scripts/merge_when_green.sh 1543", "bash scripts/merge_when_green.sh 1543",
             "cd /Users/v/Claude/openinterests && scripts/merge_when_green.sh 1543",
             "nohup caffeinate -i scripts/merge_when_green.sh 1543",
             "caffeinate -i scripts/merge_when_green.sh 1543 2>&1 | tail -40",
             '~/.cache/openinterests/worktrees/x/scripts/merge_when_green.sh 1543 --alone "CI de secours, #1542 rouge"']


@pytest.mark.parametrize("cmd", CANONICAL)
def test_the_canonical_merge_goes(cmd):
    assert C.refused(cmd) is None
    assert C.merge_gate(cmd)[1] == "1543"


@pytest.mark.parametrize("cmd", [
    # direct merges
    "gh pr merge 1543 --merge", "/opt/homebrew/bin/gh pr merge 12 --auto", "gh api -X PUT repos/o/r/pulls/1543/merge",
    "curl -X PUT https://api.github.com/repos/o/r/pulls/1543/merge",
    # the first review: wrappers, quotes, nested shells
    "command gh pr merge 1543", "env GH_TOKEN=x gh pr merge 1543", "sudo -u me gh pr merge 1", "nice -n 19 gh pr merge 1",
    "echo 1543 | xargs gh pr merge", "'gh' 'pr' 'merge' 1543", "sh -c 'gh pr merge 1543'", "eval 'gh pr merge 1543'",
    'echo "$(gh pr merge 1543)"', "echo `gh pr merge 1`",
    # Codex's adversarial review of dae513f8
    "gh --repo o/r pr merge 1543 --merge", "gh pr \\\nmerge 1543", "cat <<EOF\n$(gh pr merge 1543 --merge)\nEOF",
    "bash -s -- <<'EOF'\ngh pr merge 1543 --merge\nEOF", "bash -e scripts/merge_when_green.sh 1543",
    "scripts/merge_when_green.sh --alone 1542 1543",
    # the second review: shell options, `.`/`source`, env -S, exec -a, functions, $-expansions and $'…', piped heredocs
    "bash -x scripts/merge_when_green.sh 1543", ". scripts/merge_when_green.sh 1543", "source scripts/merge_when_green.sh 1543",
    "env -S 'gh pr merge 1543'", "exec -a x gh pr merge 1543", "f() { gh pr merge \"$1\"; }; f 1543",
    "gh pr $'\\x6derge' 1543", "v=merge; gh pr $v 1543", "N=1543; scripts/merge_when_green.sh $N",
    "scripts/merge_when_green.sh \"$(cat n.txt)\"", "cat <<'EOF' | bash\ngh pr merge 1543\nEOF",
    "echo 'gh pr merge 1543' | bash",
    # one lot, one integration PR
    "scripts/merge_when_green.sh 1541 && scripts/merge_when_green.sh 1542",
    "for p in 1541 1542; do scripts/merge_when_green.sh $p; done",
    "scripts/merge_when_green.sh 1543; gh pr merge 1544", "echo 1543 | xargs scripts/merge_when_green.sh",
    "scripts/merge_when_green.sh 1543 && scripts/deploy_testnet.sh abc",
])
def test_every_other_command_naming_a_merge_is_refused_with_the_allowed_form(cmd):
    why = C.refused(cmd)
    assert why and "merge_when_green.sh <numéro>" in why, cmd


@pytest.mark.parametrize("cmd", ["cat scripts/merge_when_green.sh", "sed -n 1,40p scripts/merge_when_green.sh",
                                 "grep -n alone scripts/merge_when_green.sh | head -3",
                                 "python3 -m pytest tests/test_merge_when_green.py -q",
                                 "gh pr view 1543 --json mergeStateStatus,mergeCommit", "gh pr checks 1543",
                                 "git fetch -q origin && git merge origin/main", "git log --merges --since 2026-11-19",
                                 "ls -la"])
def test_reading_or_testing_the_merge_script_and_ordinary_commands_go(cmd):
    """The coordinator's literal trigger — any mention of the script — would have refused 183 of the 197 commands that
    named it since 2026-11-21 (reading, editing, testing it): the gate triggers on the script given an argument."""
    assert C.refused(cmd) is None, cmd


def test_the_canonical_merge_leaves_the_session_s_transcript_for_the_script(_handoff, capsys):
    ev = {"tool_input": {"command": "scripts/merge_when_green.sh 1543"}, "transcript_path": "/t.jsonl",
          "session_id": "s"}
    assert C.hook(io.StringIO(json.dumps(ev))) == 0
    h = json.loads(_handoff.read_text())
    assert h["pr"] == "1543" and h["transcript"] == "/t.jsonl" and h["epoch"] > 0


def test_the_hook_refuses_with_exit_2_and_lets_unrelated_or_unreadable_input_go(capsys):
    ev = {"tool_name": "Bash", "tool_input": {"command": "gh pr merge 1 --merge"}}
    assert C.hook(io.StringIO(json.dumps(ev))) == 2 and "merge_when_green" in capsys.readouterr().err
    assert C.hook(io.StringIO(json.dumps({"tool_input": {"command": "ls -la"}}))) == 0
    assert C.hook(io.StringIO("not json")) == 0


def test_a_merge_check_that_fails_refuses_fail_closed(capsys, monkeypatch):
    def broken(raw):
        raise RuntimeError("boom")
    monkeypatch.setattr(C, "merge_gate", broken)
    ev = {"tool_input": {"command": "scripts/merge_when_green.sh 1543"}}
    assert C.hook(io.StringIO(json.dumps(ev))) == 2 and "échec fermé" in capsys.readouterr().err
    assert C.hook(io.StringIO(json.dumps({"tool_input": {"command": "git status"}}))) == 0


@pytest.mark.parametrize("cmd", ['gh pr create --title x --body "Voir `scripts/x.py`"',
                                 'gh pr edit 12 --body "$(printf \'**Result.** `x`\')"'])
def test_a_pr_body_the_shell_would_run_is_refused(cmd):
    assert "--body-file" in C.refused(cmd)


@pytest.mark.parametrize("cmd", ["gh pr create --title x --body-file /tmp/body.md",
                                 "gh pr create --title x --body \"$(cat <<'EOF'\n**Result.** `x`\nEOF\n)\"",
                                 'gh pr create --title x --body "plain words"'])
def test_a_pr_body_from_a_file_or_a_quoted_heredoc_goes(cmd):
    assert C.refused(cmd) is None


@pytest.mark.parametrize("cmd", ["python3 -m pytest tests/test_x.py -q | tail -3 && git commit -am x",
                                 "cd w && python -m pytest tests/test_x.py -q 2>&1 | tail -3; git add -A && git commit -qm x",
                                 "python3 scripts/local_tests.py | grep -c passed && git commit -m y"])
def test_a_filtered_test_run_then_a_commit_is_refused(cmd):
    assert "pipefail" in C.refused(cmd)
    assert C.refused("set -o pipefail; " + cmd) is None


@pytest.mark.parametrize("cmd", ["python3 -m pytest tests/test_x.py -q | tail -3",
                                 "git commit -m 'run pytest | tail before'",
                                 "git add -A && git commit -qm x && python3 -m pytest tests/test_x.py | tail -3",
                                 "python3 -m pytest tests/test_x.py -q && git commit -am x",
                                 "until ! pgrep -f 'facts_pass.py l3root' >/dev/null; do sleep 3; done"])
def test_a_test_run_read_before_any_commit_and_polling_go(cmd):
    assert C.refused(cmd) is None


def test_the_project_runs_it_before_every_bash_command_safely_when_absent():
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text())
    bash = [h["command"] for e in settings["hooks"]["PreToolUse"] if e.get("matcher") == "Bash" for h in e["hooks"]]
    mine = [c for c in bash if "command_rules.py" in c]
    assert mine and '[ ! -f "$f" ] ||' in mine[0]                    # a checkout without the script runs every command
