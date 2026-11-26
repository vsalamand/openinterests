"""THE DELIVERY RULES JUDGED AT A COMMAND (Vincent, 2026-11-26): `scripts/command_rules.py`, the project's PreToolUse hook
on Bash, refuses a direct merge, successive merges, a merge exclusion merged without Vincent's words in the session, a PR
body whose backquotes the shell runs, a `pgrep -f` that finds its own shell, and a filtered test run followed by a
commit. Anything else goes."""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import command_rules as C  # noqa: E402

PLAIN = lambda n: ["scripts/x.py", "tests/test_x.py"]          # noqa: E731 — a PR touching no exclusion
EXCLUDED = lambda n: ["CLAUDE.md", "scripts/x.py"]             # noqa: E731


@pytest.mark.parametrize("cmd", ["gh pr merge 1543 --merge", "cd /x && gh pr merge 1543 --squash --admin",
                                 "/opt/homebrew/bin/gh pr merge 12 --auto",
                                 "gh api -X PUT repos/o/r/pulls/1543/merge"])
def test_a_direct_merge_is_refused(cmd):
    assert "merge_when_green.sh" in C.refused(cmd, files=PLAIN)


@pytest.mark.parametrize("cmd", ["gh pr merge --help", "gh pr view 1543 --json mergeStateStatus",
                                 "scripts/merge_when_green.sh 1543", "git merge origin/main",
                                 "git log --merges --since 2026-11-19"])
def test_what_is_not_a_direct_merge_goes(cmd):
    assert C.refused(cmd, files=PLAIN) is None


@pytest.mark.parametrize("cmd", [
    "scripts/merge_when_green.sh 1541 && scripts/merge_when_green.sh 1542",
    "sh -c 'scripts/merge_when_green.sh 1541; scripts/merge_when_green.sh 1533'",
    "for p in 1541 1542 1533; do scripts/merge_when_green.sh $p; done",
])
def test_successive_merges_are_refused_one_integration_pr_instead(cmd):
    assert "intégration" in C.refused(cmd, files=PLAIN)


def _transcript(tmp_path, *entries) -> str:
    t = tmp_path / "t.jsonl"
    t.write_text("\n".join(json.dumps(e) for e in entries) + "\n")
    return str(t)


def _user(content, **kw) -> dict:
    return {"type": "user", "isSidechain": False, "message": {"role": "user", "content": content}, **kw}


def test_a_merge_exclusion_without_vincent_s_words_in_the_session_is_refused(tmp_path):
    t = _transcript(tmp_path, _user("Où en est #1543 ?"),
                    {"type": "assistant", "message": {"role": "assistant", "content": [
                        {"type": "text", "text": "Réponds « Je ratifie #1543 »."}]}},
                    _user([{"type": "tool_result", "content": "Je ratifie #1543"}]),
                    _user("<task-notification>Je ratifie #1543</task-notification>"),
                    _user("Je ratifie #1543", isMeta=True))
    why = C.refused("scripts/merge_when_green.sh 1543", t, files=EXCLUDED)
    assert why and "CLAUDE.md" in why and "ratifi" in why


@pytest.mark.parametrize("said", ["Je ratifie #1543", "ok pour merger 1543", "#1543 ratifiée, vas-y"])
def test_a_merge_exclusion_ratified_by_vincent_in_the_session_goes(tmp_path, said):
    t = _transcript(tmp_path, _user(said))
    assert C.refused("scripts/merge_when_green.sh 1543", t, files=EXCLUDED) is None


def _assistant(*blocks) -> dict:
    return {"type": "assistant", "isSidechain": False, "message": {"role": "assistant", "content": list(blocks)}}


def test_vincent_answering_the_request_that_named_the_pr_ratifies_it(tmp_path):
    """The session of 2026-11-26: « Réponds « Je ratifie #1543 » », then Vincent: « Je ratifie »."""
    t = _transcript(tmp_path, _assistant({"type": "text", "text": "Réponds **« Je ratifie #1543 »**."}),
                    _user("Je ratifie"))
    assert C.refused("scripts/merge_when_green.sh 1543", t, files=EXCLUDED) is None


def test_a_bare_word_long_after_or_after_a_command_naming_the_pr_does_not_ratify(tmp_path):
    late = _transcript(tmp_path, _assistant({"type": "text", "text": "Réponds « Je ratifie #1543 »."}),
                       _user("Et la CI ?"), _user("Et Markets ?"), _user("ok"))
    assert C.refused("scripts/merge_when_green.sh 1543", late, files=EXCLUDED)
    ran = _transcript(tmp_path, _assistant({"type": "tool_use", "name": "Bash", "input": {"command": "gh pr view 1543"}}),
                      _user("ok"))
    assert C.refused("scripts/merge_when_green.sh 1543", ran, files=EXCLUDED)
    summary = _transcript(tmp_path, _user("This session is being continued from a previous conversation. Je ratifie "
                                          "#1543 a été demandé."))
    assert C.refused("scripts/merge_when_green.sh 1543", summary, files=EXCLUDED)


def test_a_ratification_of_another_pr_does_not_count(tmp_path):
    t = _transcript(tmp_path, _user("Je ratifie #15430"), _user("Je ratifie #1542"))
    assert C.refused("scripts/merge_when_green.sh 1543", t, files=EXCLUDED)


@pytest.mark.parametrize("paths", [["docs/CONTRAT-CAPITAL.md"], [".github/workflows/tests.yml"], ["deploy/update.sh"],
                                   [".claude/skills/checkpoint/SKILL.md"], ["docs/LIVRAISON.md"], ["CLAUDE.md"],
                                   ["deploy/secrets.env"], ["config/credentials.json"]])
def test_every_merge_exclusion_is_seen(paths):
    assert [p for p in paths if C.EXCLUDED.search(p)] == paths


@pytest.mark.parametrize("path", ["deploy/run-qa.sh", "docs/machine/RULES-ENFORCED.md", "scripts/merge_when_green.sh",
                                  "tests/fixtures/ux/manifest.json", ".claude/settings.json", "docs/PILOTAGE.md"])
def test_what_merges_alone_is_not_an_exclusion(path):
    assert not C.EXCLUDED.search(path)


def test_files_that_cannot_be_read_let_the_merge_script_judge(tmp_path):
    assert C.refused("scripts/merge_when_green.sh 1543", None, files=lambda n: None) is None


@pytest.mark.parametrize("cmd", ['gh pr create --title x --body "Voir `scripts/x.py`"',
                                 'gh pr edit 12 --body "$(printf \'**Result.** `x`\')"'])
def test_a_pr_body_the_shell_would_run_is_refused(cmd):
    assert "--body-file" in C.refused(cmd, files=PLAIN)


@pytest.mark.parametrize("cmd", ["gh pr create --title x --body-file /tmp/body.md",
                                 "gh pr create --title x --body \"$(cat <<'EOF'\n**Result.** `x`\nEOF\n)\"",
                                 'gh pr create --title x --body "plain words"'])
def test_a_pr_body_from_a_file_or_a_quoted_heredoc_goes(cmd):
    assert C.refused(cmd, files=PLAIN) is None


@pytest.mark.parametrize("cmd", ["until ! pgrep -f 'facts_pass.py l3root' >/dev/null; do sleep 3; done",
                                 "pgrep -fl uvicorn", "ps aux | grep python"])
def test_polling_a_process_goes(cmd):
    """macOS's `pgrep` leaves out its own ancestors: polling is not refused (586 uses measured)."""
    assert C.refused(cmd, files=PLAIN) is None


@pytest.mark.parametrize("cmd", ["python3 -m pytest tests/test_x.py -q | tail -3 && git commit -am x",
                                 "cd w && python -m pytest tests/test_x.py -q 2>&1 | tail -3; git add -A && git commit -qm x",
                                 "python3 scripts/local_tests.py | grep -c passed && git commit -m y"])
def test_a_filtered_test_run_then_a_commit_is_refused(cmd):
    assert "pipefail" in C.refused(cmd, files=PLAIN)
    assert C.refused("set -o pipefail; " + cmd, files=PLAIN) is None


@pytest.mark.parametrize("cmd", ["python3 -m pytest tests/test_x.py -q | tail -3",
                                 "git commit -m 'run pytest | tail before'",
                                 "git add -A && git commit -qm x && python3 -m pytest tests/test_x.py | tail -3",
                                 "python3 -m pytest tests/test_x.py -q && git commit -am x"])
def test_a_test_run_read_before_any_commit_goes(cmd):
    assert C.refused(cmd, files=PLAIN) is None


def test_one_merge_from_a_variable_goes_a_loop_of_merges_does_not():
    one = "N=$(gh pr view perf/x --json number -q .number) && scripts/merge_when_green.sh $N && git pull -q --ff-only"
    assert C.refused(one, files=PLAIN) is None
    assert C.refused("for p in 1396 1398; do scripts/merge_when_green.sh $p; done", files=PLAIN)


def test_the_hook_refuses_with_exit_2_and_never_blocks_what_it_cannot_read(capsys):
    ev = {"tool_name": "Bash", "tool_input": {"command": "gh pr merge 1 --merge"}}
    assert C.hook(io.StringIO(json.dumps(ev))) == 2 and "merge_when_green" in capsys.readouterr().err
    assert C.hook(io.StringIO(json.dumps({"tool_input": {"command": "ls -la"}}))) == 0
    assert C.hook(io.StringIO("not json")) == 0


def test_the_project_runs_it_before_every_bash_command_safely_when_absent():
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text())
    bash = [h["command"] for e in settings["hooks"]["PreToolUse"] if e.get("matcher") == "Bash" for h in e["hooks"]]
    mine = [c for c in bash if "command_rules.py" in c]
    assert mine and '[ ! -f "$f" ] ||' in mine[0]                    # a checkout without the script runs every command
