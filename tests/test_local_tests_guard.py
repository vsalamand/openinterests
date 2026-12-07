"""NO WHOLE SUITE ON THIS MAC (Vincent, 2026-11-21: « conserve les tests locaux ciblés, à un processus en priorité basse,
et les parcours complets en CI »): the Bash hook refuses a whole suite, several processes by hand (the four at once,
Vincent 2026-12-06, are the script's own: lot C) or every journey, and lets targeted tests, and anything else, go."""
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
    "python -m pytest tests/test_a.py -n logical",
    "python -m pytest tests/test_a.py -n4",                     # the four at once are the script's own (lot C)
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
    "python -m pytest tests/test_a.py -n 1",
    "python -m pytest tests/test_a.py --numprocesses=0",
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


#: REFUSED BY MISTAKE, read in the session transcripts of 2026-12-01 to 2026-12-06 (adversarial review of the plan, n10:
#: « `grep -n … pytest … | head` sur un fichier de workflow a été refusé ») — a `|` inside quotes read as a pipe, the
#: script's name read as an argument of `grep` or `sed`, `--with pytest` read as pytest run, a heredoc's text read as
#: commands, a run that runs no test (`--help`, `--dry`, `--collect-only`)
FALSE_POSITIVES = [
    'grep -n -E "^  [a-z_-]+:|runs-on|matrix|timeout|pytest|name:|needs|-m |shard" '
    ".github/workflows/browser-nightly.yml | head -80",
    "python3 scripts/local_tests.py --help 2>&1 | head -30",
    "python3 scripts/local_tests.py --dry 2>&1 | tail -15",
    'sed -n 1,60p scripts/local_tests.py | grep -n "argparse\\|add_argument" | head -30',
    'grep -nE "playwright|venv312|sys.executable|PYTHON" scripts/local_tests.py | head -20',
    'cd /x/worktrees/flow-coverage; sed -n 1,23p scripts/push_guard.py; grep -n "deselect" scripts/local_tests.py | head',
    "uv run --with pytest --with pyyaml python scripts/actions_minutes.py | head -5",
    'uv run --with pytest python -c "import pytest; print(pytest.__version__)"',
    "cat >> tests/test_x.py <<'EOF'\ndef test_x():\n    '''python -m pytest tests/test_a.py | tail'''\nEOF\n"
    "git status --short",
    "git commit -q -F - <<'E'\nThe hook: python3 scripts/local_tests.py --pre-push | tail\nE\ngit log --oneline -1",
    "python -m pytest tests --collect-only -q 2>&1 | tail -3",
]


@pytest.mark.parametrize("command", FALSE_POSITIVES)
def test_what_runs_no_test_or_keeps_its_output_whole_goes(command):
    assert G.refused(command) is None


@pytest.mark.parametrize("command", [
    "python3 /Users/x/openinterests/scripts/local_tests.py | tail -3",
    "nice -n 19 uv run --with pytest python -m pytest tests/test_a.py -q 2>&1 | tail -20",
    "python -m pytest tests/test_a.py -q |& head",
    "cd x && grep -c a f; python3 scripts/local_tests.py --journeys 2>&1 | tail -5",
    "PYTHONPATH=src:. ~/.cache/openinterests/venv312/bin/python -m pytest tests/test_hypotheses.py -x -q 2>&1 | tail -30",
    #: OPUS REVIEW OF #1640, C1: refused on main, let through by the n10 fixes — a heredoc a shell reads is commands, an
    #: option of uv's the list does not know is never the program
    "bash <<'EOF'\npython -m pytest tests/test_a.py | tail -5\nEOF",
    "uv run --python-preference only-managed python -m pytest tests/test_a.py | tail",
    #: ADVERSARIAL REVIEW OF #1640, F6: refused on main, let through at cfb45e22 — a parenthesis stuck to the program
    "(python3 scripts/local_tests.py 2>&1) | tail -20",
])
def test_a_real_test_run_cut_is_still_refused(command):
    assert "file" in (G.refused(command) or "")


@pytest.mark.parametrize("command", [
    "uv run --with pytest pytest tests -n 4",
    "timeout 600 python -m pytest tests",
    "env OI_X=1 nice -n 19 uv run --python 3.12 --with pytest python -m pytest -q",
    #: OPUS REVIEW OF #1640, C1: refused on main, let through by the n10 fixes
    "bash <<'EOF'\npython -m pytest tests\nEOF",
    "sh -s <<EOF\npython3 -m pytest tests -n 4\nEOF",
    "uv run bash <<'EOF'\npython -m pytest tests\nEOF",
    "cat <<EOF | bash\npython -m pytest tests\nEOF",
    "uv run --cache-dir /tmp/c python -m pytest tests",
    "uv run --exclude-newer 2026-01-01 pytest tests",
    "uv run --index-strategy unsafe-best-match --with pytest python -m pytest tests -n 4",
    'grep -c "<<EOF" f\npython -m pytest tests',
    "echo $((1<<3))\npython -m pytest tests",
    "cat > x.txt <<EOF\nnever closed\npython -m pytest tests",
    #: OPUS REVIEW OF #1640 (second reading), r1: a script written by a heredoc, run by a shell on a later line
    "cat <<'EOF' >r.sh\npython -m pytest tests\nEOF\nsh r.sh",
    #: ADVERSARIAL REVIEW OF #1640, F6: pytest run from Python's own code
    "python3 -c \"import pytest; pytest.main(['tests'])\"",
    #: security review of ad287ccd: pytest run by Python's code in any other form
    "python3 -c \"from pytest import main; main(['tests'])\"",
    "python3 -c \"import importlib; importlib.import_module('pytest').main(['tests'])\"",
    "python3 -c \"import subprocess; subprocess.run(['pytest', 'tests'])\"",
    "(python -m pytest tests)",
    #: m5, before this PR too: the option's one-token form
    "python -m pytest tests/test_a.py --numprocesses=4",
    "python -m pytest tests/test_a.py --numprocesses=auto",
    #: ADVERSARIAL REVIEW OF #1640 on 96b45ce7, R-B: refused on main, let through — `$(…)`'s parentheses dropped made
    #: its command the program
    "FOO=$(date) pytest tests",
    "FOO=$(date) BAR=$(id -u) python -m pytest tests -q",
    "out=$(python -m pytest tests)",
    "echo $(python -m pytest tests -n 4)",
])
def test_a_whole_suite_behind_launchers_and_their_values_is_still_refused(command):
    assert G.refused(command) == G.SAID


@pytest.mark.parametrize("command", [
    "echo $((1<<3))",
    "FOO=$(date) python -m pytest tests/test_a.py -q",
    "x=$(git rev-parse HEAD); echo $x",
    "(cd x && python -m pytest tests/test_a.py -q)",
])
def test_a_substitution_or_arithmetic_alone_goes(command):
    assert G.refused(command) is None


#: THE RECEIPTS ARE WRITTEN BY `scripts/local_tests.py` ALONE (Opus review of #1640, m2: a JSON written by hand under
#: `local-green` satisfied the merge guard; Vincent, 2026-12-07: « Oui, au prochain lot »). A command that names them
#: and is no reading — a redirection, tee, cp, mv, install, touch, Python's own code, a heredoc, a launcher, a shell —
#: is refused; in doubt (a program this guard does not know to only read), refused too
WRITES = [
    "echo '{}' > ~/.cache/openinterests/local-green/abc",
    "printf x >> $HOME/.cache/openinterests/local-green/abc",
    "echo x >/Users/x/.cache/openinterests/local-green/abc",
    "echo x | tee ~/.cache/openinterests/local-green/abc",
    "echo x | tee -a /Users/x/.cache/openinterests/local-green/abc > /dev/null",
    "cp /tmp/r.json ~/.cache/openinterests/local-green/abc",
    "mv r.json /Users/x/.cache/openinterests/local-green/",
    "install -m 644 r ~/.cache/openinterests/local-green/abc",
    "touch ~/.cache/openinterests/local-green/abc",
    "ln -sf /tmp/r ~/.cache/openinterests/local-green/abc",
    "rsync r ~/.cache/openinterests/local-green/",
    "sed -i '' s/a/b/ ~/.cache/openinterests/local-green/abc",
    "python3 -c \"import pathlib; pathlib.Path.home().joinpath('.cache/openinterests/local-green/a').write_text('{}')\"",
    "python3 -c \"import sys; sys.path.insert(0, 'scripts'); import local_tests as L; L.stamp('abc', receipt={})\"",
    "uv run python -c \"import local_tests; local_tests.STAMPS.joinpath('abc').write_text('{}')\"",
    "cat > ~/.cache/openinterests/local-green/abc <<'EOF'\n{}\nEOF",
    "cat <<'EOF' > ~/.cache/openinterests/local-green/abc\n{}\nEOF",
    "python3 - <<'EOF'\nopen('/Users/x/.cache/openinterests/local-green/abc', 'w').write('{}')\nEOF",
    "python3 <<'EOF'\nimport local_tests\nlocal_tests.stamp('abc', receipt={})\nEOF",
    "nice -n 19 cp r ~/.cache/openinterests/local-green/abc",
    "env X=1 sh -c 'cp r ~/.cache/openinterests/local-green/abc'",
    "bash -c \"echo {} > ~/.cache/openinterests/local-green/abc\"",
    "eval \"cp r ~/.cache/openinterests/local-green/abc\"",
    "d=~/.cache/openinterests/local-green; cp r $d/abc",
    "export D=$HOME/.cache/openinterests/local-green\ncp r $D/abc",
    "cd ~/.cache/openinterests/local-green && cp /tmp/r abc",
    "cd ~/.cache/openinterests && cp /tmp/r local-g*/abc",
    "cd ~/.cache && cp /tmp/r openinterests/local-green/abc",
    "cp r ~/.cache/openinterests/local-*/abc",
    "cp r ~/.cache/openinterests/$D/abc",
    "dd of=$(echo ~/.cache/openinterests/local-green/abc) if=r",
    "cp r `echo ~/.cache/openinterests/local-green`/abc",
    "find ~/.cache/openinterests/local-green -name abc -exec cp /tmp/r {} \\;",
    "find ~/.cache/openinterests/local-green -name abc -delete",
    "git show HEAD:r.json > ~/.cache/openinterests/local-green/abc",
    "git diff --output=/Users/x/.cache/openinterests/local-green/abc",
    "git worktree add ~/.cache/openinterests/local-green/abc",
    "xargs -I{} cp {} ~/.cache/openinterests/local-green/ < list",
    "for f in ~/.cache/openinterests/local-green/*; do cp r $f; done",
    "rm ~/.cache/openinterests/local-green/abc",
    "cat ~/.cache/openinterests/local-green/abc > /tmp/copy",            # in doubt: no writing beside a receipt named
    "sed -n 1,5p ~/.cache/openinterests/local-green/abc",                # in doubt: sed may write (`w`)
    #: security review of 30473537: a reading program made to run a command, a script of that name elsewhere, the name
    #: quoted or escaped in pieces, a relative path out of a sibling folder
    "git -c core.pager='cp r ~/.cache/openinterests/local-green/abc' log",
    "git --config-env=core.pager=X log ~/.cache/openinterests/local-green",
    "git --exec-path=/tmp/x log -- ~/.cache/openinterests/local-green",
    "rg --pre ./cp-into x ~/.cache/openinterests/local-green",
    "python3 /tmp/x/scripts/local_tests.py ~/.cache/openinterests/local-green/abc",
    "cp r ~/.cache/openinterests/local-gr\"\"een/abc",
    "cp r ~/.cache/openinterests/local-gr\\een/abc",
    "cp r ~/.cache/openinterests/'local-green'/abc",
    "cd ~/.cache/openinterests/journeys && cp r ../local-gr??n/abc",
    #: OPUS REVIEW OF 645f368e, 1: a redirection stuck to the word before it, an ordinary form of the shell
    "printf '%s' '{\"tree\":\"t\"}'>$HOME/.cache/openinterests/local-green/abc",
    "cat /tmp/r.json>~/.cache/openinterests/local-green/abc",
    "jq . r>>~/.cache/openinterests/local-green/abc",
    "cat <<'EOF'>~/.cache/openinterests/local-green/abc\n{}\nEOF",
    "cd ~/.cache/openinterests/local-green && cat /tmp/r>abc",
    #: OPUS REVIEW OF 645f368e, 5, and the security review of 645f368e: a reading program made to run another
    "GIT_PAGER='cp r ~/.cache/openinterests/local-green/abc' git log",
    "env GIT_EXTERNAL_DIFF=./x git diff ~/.cache/openinterests/local-green",
    "git grep -Ocp x -- ~/.cache/openinterests/local-green",
    "git grep --open-files-in-pager=./x a ~/.cache/openinterests/local-green",
    #: the security review of 645f368e: ANSI-C quoting, a glob of a word starting `local`, a `cd ..` out of a sibling
    "cp r ~/.cache/openinterests/$'\\x6c'ocal-green/abc",
    "cp r ~/.cache/openinterests/local*/abc",
    "cd ~/.cache/openinterests/journeys && cd .. && cp /tmp/r l*n/abc",
    #: OPUS REVIEW OF 1edc0a6d, 3: git takes a long option by any unique prefix
    "git grep --open=./x a -- ~/.cache/openinterests/local-green",
    "git diff --outp=/tmp/x -- ~/.cache/openinterests/local-green",
    "git diff --ext -- ~/.cache/openinterests/local-green",
    #: CHIEF'S OPUS REVIEW OF 8826d632, C1: APFS ignores case, `~/.cache/openinterests/LOCAL-GREEN` IS the receipts'
    #: folder (read on this Mac, 2026-12-07) — absolute, `~`, `$HOME`, relative, every spelling
    "cp r ~/.cache/openinterests/LOCAL-GREEN/abc",
    "echo x > $HOME/.CACHE/OpenInterests/Local-Green/abc",
    "cp r /Users/x/.Cache/openinterests/local-GREEN/abc",
    "cd ~/.Cache/OpenInterests && cp r Local-G*/abc",
    "cd ~/.cache/openinterests/LOCAL-GREEN && cp r abc",
    "cd ~/.CACHE && cp r openinterests/Local_Green/abc",
    "cd ~/.cache/OPENINTERESTS/journeys && cd .. && cp /tmp/r l*n/abc",
]


@pytest.mark.parametrize("command", WRITES)
def test_a_command_that_writes_a_receipt_by_hand_is_refused(command):
    assert G.refused(command) == G.RECEIPTS


@pytest.mark.parametrize("command", [
    "ls -la ~/.cache/openinterests/local-green/",
    "ls -t ~/.cache/openinterests/local-green | head -3",
    "cat ~/.cache/openinterests/local-green/abc | jq .files",
    "jq '.base' ~/.cache/openinterests/local-green/$(git rev-parse HEAD^{tree})",
    "stat -f %m ~/.cache/openinterests/local-green/abc > /dev/null 2>&1",
    "find ~/.cache/openinterests/local-green -newer x -name '*' | wc -l",
    "grep -n STAMPS scripts/local_tests.py",
    'grep -n "stamp(" scripts/local_tests.py scripts/push_guard.py',
    "git commit -qm 'Guard: the receipts under local-green, written by local_tests.py alone'",
    "git log --oneline -3 -- scripts/local_tests.py",
    "python3 scripts/local_tests.py",
    "nice -n 19 python3 scripts/local_tests.py --base origin/main > /tmp/log 2>&1",
    "cp -r ~/.cache/openinterests/journeys/last /tmp/x",
    "cat ~/.cache/openinterests/revue-1640/REVUE-OPUS.md",
    "echo ~/.cache/openinterests/local-green",
    #: a receipt read, its text given to a program on a pipe: that program names no receipt, writes none by name
    "jq . ~/.cache/openinterests/local-green/abc | python3 -c 'import sys; print(len(sys.stdin.read()))'",
    "git log --oneline -- ~/.cache/openinterests/local-green",
    #: OPUS REVIEW OF 1edc0a6d, 1: the cache folder named by a program, then a `cd ..`, never into it
    "~/.cache/openinterests/venv312/bin/python -m pytest tests/test_x.py > /tmp/log 2>&1; cd ..",
    "ls ~/.cache/openinterests/revue-1642 && cd .. && ls",
    "ls -la ~/.cache/openinterests/LOCAL-GREEN/",
    #: the script's own names stay Python's, whose case counts: a word `stamps` names no receipt
    "printf 'Stamps of the week\\n' > /tmp/x",
])
def test_a_reading_of_the_receipts_and_the_script_that_writes_them_go(command):
    assert G.refused(command) is None


def test_the_hook_refuses_a_receipt_written_by_hand_with_exit_2(capsys):
    ev = {"tool_name": "Bash", "tool_input": {"command": WRITES[0]}}
    assert G.hook(io.StringIO(json.dumps(ev))) == 2 and "local_tests.py" in capsys.readouterr().err
