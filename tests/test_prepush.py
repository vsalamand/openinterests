"""THE PUSH RULE HOLDS FOR EVERY GIT CLIENT, NOT ONLY CLAUDE CODE (Vincent, 2026-12-06: the delivery rules apply
whatever the harness — Claude Code, Codex, Cursor, a human shell). `sh scripts/install_hooks.sh` points
`core.hooksPath` at the versioned `.githooks/`; its `pre-push` hands what git gives it — the remote's name and URL as
arguments, the refs pushed on stdin — to `python3 scripts/local_tests.py --pre-push`, which alone decides: a stamped
tree goes, the tree checked out is controlled on the spot, any other is refused (`tests/test_local_tests.py` proves
that decision; this file proves the hook reaches it, and that its answer is git's).

No git command here inherits git's own variables: run from inside a hook, `GIT_DIR` would point every `git -C` of
these tests at the clone that is pushing."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ZERO = "0" * 40
SHIPPED = ("scripts/install_hooks.sh", ".githooks/pre-push")
#: A STAND-IN FOR `scripts/local_tests.py`: it records what the hook hands it and answers what `answer` says
STUB = """import json, sys
from pathlib import Path
here = Path(__file__).resolve().parent
(here / "called.json").write_text(json.dumps({"argv": sys.argv[1:], "stdin": sys.stdin.read()}))
sys.exit(int((here / "answer").read_text()))
"""


def _env(home: Path) -> dict:
    return {"HOME": str(home), "PATH": os.environ["PATH"], "GIT_CONFIG_NOSYSTEM": "1"}


def _git(where, *args, env):
    return subprocess.run(["git", "-C", str(where), "-c", "user.email=t@t", "-c", "user.name=t", *args],
                          capture_output=True, text=True, env=env)


def _repo(tmp_path):
    """A repository that carries the hook as this one ships it, a stand-in for `local_tests.py`, and a bare remote."""
    r, home, remote = tmp_path / "repo", tmp_path / "home", tmp_path / "remote.git"
    (r / "scripts").mkdir(parents=True)
    (r / ".githooks").mkdir()
    home.mkdir()
    env = _env(home)
    for name in SHIPPED:
        shutil.copy2(ROOT / name, r / name)
    (r / "scripts" / "local_tests.py").write_text(STUB)
    (r / ".gitignore").write_text("scripts/called.json\nscripts/answer\n")
    assert subprocess.run(["git", "init", "-q", "--bare", str(remote)], env=env).returncode == 0
    for args in (["init", "-q", "-b", "work"], ["add", "-A"], ["commit", "-qm", "one"],
                 ["remote", "add", "origin", str(remote)]):
        assert _git(r, *args, env=env).returncode == 0, args
    return r, remote, env


def _answer(r, code):
    (r / "scripts" / "answer").write_text(str(code))
    called = r / "scripts" / "called.json"
    if called.exists():
        called.unlink()


def _called(r):
    called = r / "scripts" / "called.json"
    return json.loads(called.read_text()) if called.exists() else None


def test_once_installed_the_hook_hands_the_refs_to_local_tests_pre_push_and_its_refusal_is_gits(tmp_path):
    """The real gesture, from a bare shell: no hook before `install_hooks.sh`; after it, `local_tests.py --pre-push`
    receives the remote and the refs, and what it answers decides the push."""
    r, remote, env = _repo(tmp_path)
    head = _git(r, "rev-parse", "HEAD", env=env).stdout.strip()

    _answer(r, 1)
    assert _git(r, "push", "-q", "origin", "work:before-install", env=env).returncode == 0
    assert _called(r) is None                                           # nothing is installed by a clone alone

    done = subprocess.run(["sh", "scripts/install_hooks.sh"], cwd=r, env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert _git(r, "config", "core.hooksPath", env=env).stdout.strip() == ".githooks"

    assert _git(r, "push", "origin", "work", env=env).returncode != 0
    got = _called(r)
    assert got["argv"] == ["--pre-push", "origin", str(remote)]
    assert got["stdin"].split() == ["refs/heads/work", head, "refs/heads/work", ZERO]
    assert _git(remote, "rev-parse", "--verify", "-q", "refs/heads/work", env=env).returncode != 0

    _answer(r, 0)
    pushed = _git(r, "push", "-q", "origin", "work", env=env)
    assert pushed.returncode == 0, pushed.stderr
    assert _git(remote, "rev-parse", "refs/heads/work", env=env).stdout.strip() == head


def test_the_hook_answers_the_same_from_a_linked_worktree(tmp_path):
    """`core.hooksPath` lives in the clone's configuration: one installation covers every worktree, each running the
    `local_tests.py` of its own checkout."""
    r, remote, env = _repo(tmp_path)
    assert subprocess.run(["sh", "scripts/install_hooks.sh"], cwd=r, env=env, capture_output=True).returncode == 0
    wt = tmp_path / "wt"
    assert _git(r, "worktree", "add", "-q", str(wt), "-b", "other", env=env).returncode == 0
    shutil.copy2(r / "scripts" / "local_tests.py", wt / "scripts" / "local_tests.py")
    _answer(wt, 1)
    assert _git(wt, "push", "origin", "other", env=env).returncode != 0
    assert _called(wt)["argv"][0] == "--pre-push" and _called(r) is None
    assert _git(remote, "rev-parse", "--verify", "-q", "refs/heads/other", env=env).returncode != 0


def test_the_real_local_tests_takes_what_the_hook_hands_it(tmp_path):
    """The shipped hook against the shipped script, on a push that carries nothing to control (a ref deletion): the
    script accepts the hook's arguments and lets it go, without a test run. Git's variables are dropped, as in a
    bare shell."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    line = f"(delete) {ZERO} refs/heads/gone {'1' * 40}\n"
    got = subprocess.run([str(ROOT / ".githooks" / "pre-push"), "origin", "https://example.invalid/r.git"],
                         cwd=ROOT, env=env, input=line, capture_output=True, text=True)
    assert got.returncode == 0, got.stderr
    assert "local tests:" in got.stderr                                 # the script itself answered, not a bypass


def test_an_orca_workspace_installs_the_hooks_at_its_creation():
    """Orca runs `scripts.setup` of the repository's `orca.yaml` when it creates a workspace: the hook is installed
    without anyone remembering to. Any other clone runs `install_hooks.sh` by hand (git installs no hook by itself)."""
    import yaml
    said = yaml.safe_load((ROOT / "orca.yaml").read_text())
    assert said["scripts"]["setup"] == "sh scripts/install_hooks.sh"
    assert (ROOT / "scripts" / "install_hooks.sh").exists() and os.access(ROOT / ".githooks" / "pre-push", os.X_OK)
