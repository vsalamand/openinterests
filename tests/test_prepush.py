"""THE PUSH GUARD HOLDS FOR EVERY GIT CLIENT, NOT ONLY CLAUDE CODE (Vincent, 2026-12-06: the delivery rules apply
whatever the harness — Claude Code, Codex, Cursor, a human shell). `scripts/push_guard.py` is a Claude Code hook;
`.githooks/pre-push`, once `sh scripts/install_hooks.sh` has pointed `core.hooksPath` at it, hands the refs git is about
to push to `scripts/prepush.py`, which asks the same `push_guard.refused()`: a tree `scripts/local_tests.py` has not
stamped is refused (exit 1), a stamped one goes, a ref deletion goes."""
from __future__ import annotations

import io
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

ZERO = "0" * 40
SHIPPED = ("scripts/push_guard.py", "scripts/prepush.py", "scripts/install_hooks.sh", ".githooks/pre-push")


def _git(where, *args, env=None):
    return subprocess.run(["git", "-C", str(where), "-c", "user.email=t@t", "-c", "user.name=t", *args],
                          capture_output=True, text=True, env=env)


def _repo(tmp_path) -> Path:
    """A repository that carries the guard as this one ships it, with an empty `scripts/local_tests.py`."""
    r = tmp_path / "repo"
    (r / "scripts").mkdir(parents=True)
    (r / ".githooks").mkdir()
    (r / "scripts" / "local_tests.py").write_text("")
    for name in SHIPPED:
        shutil.copy2(ROOT / name, r / name)
    for args in (["init", "-q", "-b", "work"], ["add", "-A"], ["commit", "-qm", "one"]):
        assert _git(r, *args).returncode == 0, args
    return r


def _rev(r, what="HEAD"):
    return _git(r, "rev-parse", what).stdout.strip()


def _refs(r, remote_sha=ZERO):
    return io.StringIO(f"refs/heads/work {_rev(r)} refs/heads/work {remote_sha}\n")


def test_a_tree_not_stamped_is_refused_with_exit_1_and_a_stamped_one_goes(tmp_path, capsys):
    import prepush
    r, stamps = _repo(tmp_path), tmp_path / "stamps"
    assert prepush.main(_refs(r), str(r), stamps) == 1
    said = capsys.readouterr().err
    assert "Push refused" in said and "local_tests.py" in said
    stamps.mkdir()
    (stamps / _rev(r, "HEAD^{tree}")).touch()
    assert prepush.main(_refs(r), str(r), stamps) == 0


def test_a_ref_deletion_goes_and_one_refused_ref_among_several_refuses_the_push(tmp_path):
    import prepush
    r, stamps = _repo(tmp_path), tmp_path / "stamps"
    assert prepush.main(io.StringIO(f"(delete) {ZERO} refs/heads/work {_rev(r)}\n"), str(r), stamps) == 0
    assert prepush.main(io.StringIO(""), str(r), stamps) == 0
    several = f"(delete) {ZERO} refs/heads/old {_rev(r)}\nrefs/heads/work {_rev(r)} refs/heads/work {ZERO}\n"
    assert prepush.main(io.StringIO(several), str(r), stamps) == 1


def test_a_repository_without_local_tests_and_unreadable_input_go(tmp_path):
    """As the Claude Code hook: the reviews' repository has no `scripts/local_tests.py`, and the guard never blocks on
    its own failure."""
    import prepush
    r, stamps = _repo(tmp_path), tmp_path / "stamps"
    assert prepush.main(io.StringIO("not a ref line\n"), str(r), stamps) == 0
    line = _refs(r).getvalue()
    (r / "scripts" / "local_tests.py").unlink()
    assert prepush.main(io.StringIO(line), str(r), stamps) == 0


def test_git_push_itself_is_refused_once_the_hooks_are_installed_outside_claude(tmp_path):
    """The real gesture, from a bare shell: no hook before `install_hooks.sh`, a refusal after it, a push once the tree
    is stamped, and a branch deletion at any time."""
    r, home = _repo(tmp_path), tmp_path / "home"
    home.mkdir()
    remote = tmp_path / "remote.git"
    assert subprocess.run(["git", "init", "-q", "--bare", str(remote)]).returncode == 0
    env = {"HOME": str(home), "PATH": os.environ["PATH"], "GIT_CONFIG_NOSYSTEM": "1"}
    assert _git(r, "remote", "add", "origin", str(remote), env=env).returncode == 0
    assert _git(r, "push", "-q", "origin", "work:before-install", env=env).returncode == 0

    done = subprocess.run(["sh", "scripts/install_hooks.sh"], cwd=r, env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert _git(r, "config", "core.hooksPath", env=env).stdout.strip() == ".githooks"

    got = _git(r, "push", "origin", "work", env=env)
    assert got.returncode != 0 and "Push refused" in got.stderr and "local_tests.py" in got.stderr
    assert _git(remote, "rev-parse", "--verify", "-q", "refs/heads/work").returncode != 0

    assert _git(r, "push", "-q", "origin", "--delete", "before-install", env=env).returncode == 0

    stamps = home / ".cache" / "openinterests" / "local-green"
    stamps.mkdir(parents=True)
    (stamps / _rev(r, "HEAD^{tree}")).touch()
    got = _git(r, "push", "-q", "origin", "work", env=env)
    assert got.returncode == 0, got.stderr
    assert _git(remote, "rev-parse", "refs/heads/work").stdout.strip() == _rev(r)


def test_an_orca_workspace_installs_the_hooks_at_its_creation():
    """Orca runs `scripts.setup` of the repository's `orca.yaml` when it creates a workspace: the hook is installed
    without anyone remembering to. Any other clone runs `install_hooks.sh` by hand (git installs no hook by itself)."""
    import yaml
    said = yaml.safe_load((ROOT / "orca.yaml").read_text())
    assert said["scripts"]["setup"] == "sh scripts/install_hooks.sh"
    assert (ROOT / "scripts" / "install_hooks.sh").exists() and os.access(ROOT / ".githooks" / "pre-push", os.X_OK)
