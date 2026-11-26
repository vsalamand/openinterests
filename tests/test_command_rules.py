"""THE DELIVERY RULES JUDGED AT A COMMAND (Vincent, 2026-11-26): `scripts/command_rules.py`, the project's PreToolUse hook
on Bash. Its merge gate does not parse shell — three security reviews and Codex's found a dozen differentials — it reads
the raw text: a command naming a merge goes only when it is exactly the canonical call of this project's
`scripts/merge_when_green.sh` by its absolute path, after the hook itself judged the PR's files and Vincent's
ratification (`tests/test_merge_ratified.py`). A guard for this assistant, not a security boundary: GitHub's ruleset is."""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import command_rules as C  # noqa: E402

P = "/Users/v/Claude/openinterests"
S = f"{P}/scripts/merge_when_green.sh"


@pytest.fixture(autouse=True)
def _env(tmp_path, monkeypatch):
    """This project's path, as the harness gives it; never this Mac's own handoff file."""
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", P)
    monkeypatch.setattr(C, "HANDOFF", tmp_path / "merge-session.json")
    return tmp_path / "merge-session.json"


CANONICAL = [f"{S} 1543", f"bash {S} 1543", f'"{S}" 1543', f"nohup caffeinate -i {S} 1543",
             f"caffeinate -i {S} 1543 2>&1 | tail -40", f'{S} 1543 --alone "CI de secours, #1542 rouge"',
             f"{S} 1543 > /tmp/merge-1543.log 2>&1"]


@pytest.mark.parametrize("cmd", CANONICAL)
def test_the_canonical_merge_of_this_project_s_script_goes_to_its_judgement(cmd):
    assert C.merge_gate(cmd) == (None, "1543")


@pytest.mark.parametrize("cmd", [
    # direct merges
    "gh pr merge 1543 --merge", "/opt/homebrew/bin/gh pr merge 12 --auto", "gh api -X PUT repos/o/r/pulls/1543/merge",
    "curl -X PUT https://api.github.com/repos/o/r/pulls/1543/merge",
    # the first security review: wrappers, quotes, nested shells, a variable PR
    "command gh pr merge 1543", "env GH_TOKEN=x gh pr merge 1543", "sudo -u me gh pr merge 1", "nice -n 19 gh pr merge 1",
    "echo 1543 | xargs gh pr merge", "'gh' 'pr' 'merge' 1543", "sh -c 'gh pr merge 1543'", "eval 'gh pr merge 1543'",
    'echo "$(gh pr merge 1543)"', "echo `gh pr merge 1`", f"N=1543; {S} $N", f'{S} "$(cat n.txt)"',
    # Codex's adversarial review of dae513f8
    "gh --repo o/r pr merge 1543 --merge", "gh pr \\\nmerge 1543", "cat <<EOF\n$(gh pr merge 1543 --merge)\nEOF",
    "bash -s -- <<'EOF'\ngh pr merge 1543 --merge\nEOF", f"bash -e {S} 1543", f"{S} --alone 1542 1543",
    # the second security review: shell options, `.`/`source`, env -S, exec -a, functions, $'…', $v, piped heredocs
    f"bash -x {S} 1543", f". {S} 1543", f"source {S} 1543", "env -S 'gh pr merge 1543'", "exec -a x gh pr merge 1543",
    "f() { gh pr merge \"$1\"; }; f 1543", "gh pr $'\\x6derge' 1543", "v=merge; gh pr $v 1543",
    "cat <<'EOF' | bash\ngh pr merge 1543\nEOF", "echo 'gh pr merge 1543' | bash",
    # the third: another copy of the script, `cd … &&`, graphql, `merges`, aliases
    "scripts/merge_when_green.sh 1543", f"cd {P} && scripts/merge_when_green.sh 1543",
    "/tmp/evil/scripts/merge_when_green.sh 1543", f"cd /tmp/evil && {S} 1543",
    "gh api graphql -f query='mutation { mergePullRequest(input: {pullRequestId: \"x\"}) { clientMutationId } }'",
    "gh api graphql -F query=@q.graphql -f m=enablePullRequestAutoMerge",
    "gh api -X POST repos/o/r/merges -f base=main -f head=feature", "gh alias set pm 'pr merge'",
    "gh alias import aliases.yml", "gh api graphql -f query='query { viewer { login } }'",
    # Codex's adversarial review of dd4480f0: a variable verb behind gh's own flags
    "verb=merge\ngh pr --repo vsalamand/openinterests \"$verb\" 1543 --merge", "gh -R o/r pr $v 1543", "gh $group merge 1",
    # the fifth: gh by any path, a merge named on another line, a variable as the command
    "./bin/gh pr merge 1", "~/bin/gh --repo o/r pr merge 1", "v=merge\n/opt/homebrew/bin/gh pr \"$v\" 1",
    "x=merge; $GH pr $x 1", "m=merge; ${G} pr $m 1",
    # one lot, one integration PR
    f"{S} 1541 && {S} 1542", f"for p in 1541 1542; do {S} $p; done", f"{S} 1543; gh pr merge 1544",
    f"echo 1543 | xargs {S}", f"{S} 1543 && scripts/deploy_testnet.sh abc",
])
def test_every_other_command_naming_a_merge_is_refused_with_the_allowed_form(cmd):
    why = C.merge_gate(cmd)[0]
    assert why and "merge_when_green.sh <numéro>" in why, cmd


def test_without_the_project_s_path_no_merge_goes(monkeypatch):
    monkeypatch.delenv("CLAUDE_PROJECT_DIR")
    assert C.merge_gate(f"{S} 1543")[0]


@pytest.mark.parametrize("cmd", ["gh api -X DELETE repos/o/r/git/refs/heads/x", "gh api -X PATCH repos/o/r/pulls/12 -f state=closed",
                                 "gh api repos/o/r/issues/12/labels -f labels[]=ok", "gh api --method PUT repos/o/r/topics",
                                 "gh api repos/o/r/issues/12/comments --input body.json",
                                 "gh api -X DELETE repos/o/r/issues/12/comments", "gh api repos/o/r/topics -fnames[]=x",
                                 "gh api repos/o/r/topics -Fnames[]=x", "gh api repos/o/r/topics --raw-field names=x"])
def test_a_gh_api_write_outside_the_project_s_own_is_refused(cmd):
    assert "gh api" in C.merge_gate(cmd)[0], cmd


@pytest.mark.parametrize("cmd", ["gh api -X POST repos/vsalamand/openinterests/issues/1543/comments -f body='Ratifiée'",
                                 "gh api repos/{owner}/{repo}/issues/12/comments -f body=x",
                                 "gh api -X POST repos/o/r/pulls -f title=x -f head=b -f base=main",
                                 "gh api repos/o/r/pulls/12/files --paginate --jq '.[].filename'",
                                 "gh api 'repos/{owner}/{repo}/compare/main...abc' -q .behind_by"])
def test_what_the_project_writes_or_reads_through_the_api_goes(cmd):
    assert C.merge_gate(cmd) == (None, None), cmd


@pytest.mark.parametrize("cmd", [f"cat {S}", f"sed -n 1,40p {S}", f"grep -n alone {S} | head -3",
                                 "python3 -m pytest tests/test_merge_when_green.py -q",
                                 "gh pr view 1543 --json mergeStateStatus,mergeCommit", "gh pr checks 1543",
                                 "git fetch -q origin && git merge origin/main", "git log --merges --since 2026-11-19",
                                 "ls -la"])
def test_reading_or_testing_the_merge_script_and_ordinary_commands_go(cmd):
    """A trigger on any mention of the script would have refused 183 of the 197 commands naming it since 2026-11-21."""
    assert C.refused(cmd) is None, cmd


@pytest.mark.parametrize("cmd", ["echo x >> ~/.claude/projects/-Users-v-Claude-openinterests/s.jsonl",
                                 "cp /tmp/t.jsonl /Users/v/.claude/projects/-Users-v-Claude-openinterests/s.jsonl",
                                 "tee ~/.claude/projects/p/s.jsonl < /tmp/forged",
                                 "echo '{}' > ~/.cache/openinterests/merge-session.json",
                                 "python3 -c \"open('$HOME/.claude/projects/p/s.jsonl','a').write('x')\""])
def test_a_shell_write_on_the_gate_s_evidence_is_refused(cmd):
    """The fourth security pass: a transcript or the handoff written by the assistant would forge a ratification."""
    assert C.forges(cmd), cmd
    assert C.hook(io.StringIO(json.dumps({"tool_input": {"command": cmd}}))) == 2


@pytest.mark.parametrize("cmd", ["cat >> ~/.claude/projects/-Users-v-Claude-openinterests/memory/etat.md <<'EOF'\nx\nEOF",
                                 "sed -n 1,5p $HOME/.claude/projects/p/memory/MEMORY.md",
                                 "ls /Users/v/.claude/worktrees/x/README.md", "cat ~/.claude/settings.json",
                                 "python3 scratch/extract.py"])
def test_a_memory_note_and_what_names_no_transcript_go(cmd):
    assert C.forges(cmd, cwd="/Users/v") is None, cmd


@pytest.mark.parametrize("cmd", [
    "wc -l ~/.claude/projects/p/s.jsonl", "cat ${HOME}/.claude/projects/p/s.jsonl",
    "cd ~/.claude && echo x >> projects/p/s.jsonl", "ls ~/.claude/projects/*/", "cat $D/.claude/projects/p/s.jsonl",
    "cat ../../.claude/projects/p/s.jsonl", "cat ~/.claude/projects/p/memory/../s.jsonl",
    "echo x | tee \"$(echo ~)/.claude/projects/p/s.jsonl\"", "rm ~/.cache/openinterests/merge-session.json",
])
def test_any_spelling_of_a_transcript_or_the_handoff_is_refused(cmd):
    """The fifth security pass: no more path strings — `.claude` and `projects` in any spelling, `merge-session`."""
    assert C.forges(cmd, cwd="/Users/v/x"), cmd


def test_write_and_edit_never_touch_the_evidence_but_keep_the_memory_notes(capsys):
    home = str(Path.home())
    ev = lambda tool, path: io.StringIO(json.dumps({"tool_name": tool, "tool_input": {"file_path": path}}))  # noqa: E731
    assert C.hook(ev("Write", f"{home}/.claude/projects/p/s.jsonl")) == 2
    assert C.hook(ev("Edit", str(C.HANDOFF))) == 2
    assert C.hook(ev("Write", f"{home}/.claude/projects/p/memory/note.md")) == 0
    assert C.hook(ev("Write", "/tmp/anything.txt")) == 0


def test_the_gate_s_running_code_is_never_edited_in_place_but_freely_in_a_worktree(capsys):
    """Codex, 765ce0f0: an edit of `merge_ratified.judge` in the checkout the hooks run from disabled both checks."""
    ev = lambda tool, path: io.StringIO(json.dumps({"tool_name": tool, "tool_input": {"file_path": path}}))  # noqa: E731
    for f in C.GATE_FILES:
        assert C.hook(ev("Edit", f"{P}/{f}")) == 2, f
        assert C.hook(ev("Write", f"/Users/v/.cache/openinterests/worktrees/x/{f}")) == 0, f
    assert C.forges(f"sed -i '' 's/return None/return None/' {P}/scripts/merge_ratified.py")
    assert C.forges("echo x > scripts/command_rules.py", cwd=P)
    assert C.forges("echo x > scripts/command_rules.py", cwd="/Users/v/.cache/openinterests/worktrees/x") is None
    assert C.forges(f"cat {P}/scripts/merge_ratified.py") is None


def _hook(cmd, judge, **ev):
    return C.hook(io.StringIO(json.dumps({"tool_input": {"command": cmd}, **ev})), judge=judge)


def test_the_hook_judges_the_canonical_merge_itself_and_refuses_what_its_judge_refuses(capsys, _env):
    asked = []
    assert _hook(f"{S} 1543", lambda n, t: asked.append((n, t)) or "Fusion de #1543 refusée : exclusion.",
                 transcript_path="/t.jsonl") == 2
    assert asked == [("1543", "/t.jsonl")] and "exclusion" in capsys.readouterr().err and not _env.exists()


def test_a_canonical_merge_its_judge_lets_go_leaves_the_transcript_for_the_script(_env):
    assert _hook(f"{S} 1543", lambda n, t: None, transcript_path="/t.jsonl", session_id="s") == 0
    h = json.loads(_env.read_text())
    assert h["pr"] == "1543" and h["transcript"] == "/t.jsonl" and h["epoch"] > 0


def test_a_merge_check_that_fails_refuses_fail_closed(capsys):
    def broken(n, t):
        raise RuntimeError("boom")
    assert _hook(f"{S} 1543", broken) == 2 and "échec fermé" in capsys.readouterr().err
    assert _hook("git status", broken) == 0


def test_the_hook_refuses_with_exit_2_and_lets_unrelated_or_unreadable_input_go(capsys):
    assert _hook("gh pr merge 1 --merge", None) == 2 and "merge_when_green" in capsys.readouterr().err
    assert _hook("ls -la", None) == 0
    assert C.hook(io.StringIO("not json")) == 0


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
    assert mine and 'if [ -f "$f" ]' in mine[0] and "exit 2" in mine[0]     # absent: a merge-ish command is refused
    edits = [h["command"] for e in settings["hooks"]["PreToolUse"] if e.get("matcher") == "Write|Edit|MultiEdit|NotebookEdit"
             for h in e["hooks"]]
    assert edits and "command_rules.py" in edits[0]


def test_without_the_script_the_settings_refuse_a_merge_and_let_the_rest_go(tmp_path):
    import subprocess
    cmd = [h["command"] for e in json.loads((ROOT / ".claude" / "settings.json").read_text())["hooks"]["PreToolUse"]
           if e.get("matcher") == "Bash" for h in e["hooks"] if "command_rules.py" in h["command"]][0]
    env = {"CLAUDE_PROJECT_DIR": str(tmp_path), "PATH": "/usr/bin:/bin"}
    run = lambda c: subprocess.run(["sh", "-c", cmd], input=json.dumps({"tool_input": {"command": c}}), env=env,  # noqa: E731
                                   capture_output=True, text=True, timeout=20)
    assert run("gh pr merge 1").returncode == 2 and run("ls -la").returncode == 0
