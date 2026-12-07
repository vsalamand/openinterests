"""THE PUSH RULE HOLDS FOR EVERY GIT CLIENT, NOT ONLY CLAUDE CODE (Vincent, 2026-12-06: the delivery rules apply
whatever the harness — Claude Code, Codex, Cursor, a human shell). `sh scripts/install_hooks.sh` copies a relay
(`.githooks/relay`) into the clone's own hooks folder; the relay runs the `.githooks/pre-push` of the worktree that
pushes, which hands what git gives it — the remote's name and URL as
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
SHIPPED = ("scripts/install_hooks.sh", ".githooks/pre-push", ".githooks/relay")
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
    assert _git(r, "config", "core.hooksPath", env=env).stdout.strip() == ""       # nothing relative to a caller
    assert (r / ".git" / "hooks" / "pre-push").read_text() == (ROOT / ".githooks" / "relay").read_text()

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
    """The relay lives in the clone's own hooks folder, common to its worktrees: each runs the `.githooks/pre-push`
    and the `local_tests.py` of its own checkout. A worktree whose branch has no `.githooks/pre-push` (it predates
    the hook) is not covered until it carries `main`: said in `AGENTS.md`, not hidden."""
    r, remote, env = _repo(tmp_path)
    assert subprocess.run(["sh", "scripts/install_hooks.sh"], cwd=r, env=env, capture_output=True).returncode == 0
    wt = tmp_path / "wt"
    assert _git(r, "worktree", "add", "-q", str(wt), "-b", "other", env=env).returncode == 0
    shutil.copy2(r / "scripts" / "local_tests.py", wt / "scripts" / "local_tests.py")
    _answer(wt, 1)
    assert _git(wt, "push", "origin", "other", env=env).returncode != 0
    assert _called(wt)["argv"][0] == "--pre-push" and _called(r) is None
    assert _git(remote, "rev-parse", "--verify", "-q", "refs/heads/other", env=env).returncode != 0

    (wt / ".githooks" / "pre-push").unlink()                             # a branch that predates the hook
    _answer(wt, 1)
    assert _git(wt, "push", "-q", "origin", "other", env=env).returncode == 0 and _called(wt) is None


def test_a_push_driven_from_another_folder_runs_this_repositorys_hook_never_the_callers(tmp_path):
    """Opus review of #1637: a relative `core.hooksPath` is resolved from the caller's folder. With `GIT_DIR` and
    `GIT_WORK_TREE` exported from another repository, the project's hook did not run and the caller's own
    `.githooks/pre-push` ran in its place. An earlier installation's setting is removed by the new one."""
    r, remote, env = _repo(tmp_path)
    assert _git(r, "config", "core.hooksPath", ".githooks", env=env).returncode == 0      # as installed before
    assert subprocess.run(["sh", "scripts/install_hooks.sh"], cwd=r, env=env, capture_output=True).returncode == 0
    caller = tmp_path / "caller"
    (caller / ".githooks").mkdir(parents=True)
    hook = caller / ".githooks" / "pre-push"
    hook.write_text("#!/bin/sh\ntouch \"$(dirname \"$0\")/ran\"\n")
    hook.chmod(0o755)
    _answer(r, 1)
    outside = dict(env, GIT_DIR=str(r / ".git"), GIT_WORK_TREE=str(r))
    got = subprocess.run(["git", "push", "origin", "work:refs/heads/from-outside"], cwd=caller, env=outside,
                         capture_output=True, text=True)
    assert got.returncode != 0 and _called(r)["argv"][0] == "--pre-push"
    assert not (caller / ".githooks" / "ran").exists()
    assert _git(remote, "rev-parse", "--verify", "-q", "refs/heads/from-outside", env=env).returncode != 0


def test_a_push_with_git_dir_alone_from_another_folder_is_refused_not_handed_to_the_callers_hook(tmp_path):
    """Opus reread of the delta: with `GIT_DIR` exported alone, git takes the caller's folder for the work tree; the
    relay then ran the caller's `.githooks/pre-push`, and the project's did not run. The relay refuses a work tree
    that is not one of this repository's: nothing can be controlled there."""
    r, remote, env = _repo(tmp_path)
    assert subprocess.run(["sh", "scripts/install_hooks.sh"], cwd=r, env=env, capture_output=True).returncode == 0
    other, bare = tmp_path / "other", tmp_path / "no-repository"
    for folder in (other, bare):
        (folder / ".githooks").mkdir(parents=True)
        hook = folder / ".githooks" / "pre-push"
        hook.write_text("#!/bin/sh\ntouch \"$(dirname \"$0\")/ran\"\n")
        hook.chmod(0o755)
    assert subprocess.run(["git", "init", "-q", str(other)], env=env).returncode == 0
    _answer(r, 0)
    for folder in (other, bare):
        got = subprocess.run(["git", "push", "origin", "work:refs/heads/git-dir-alone"], cwd=folder,
                             env=dict(env, GIT_DIR=str(r / ".git")), capture_output=True, text=True)
        assert got.returncode != 0 and "push refused" in got.stderr, (folder, got.stderr)
        assert not (folder / ".githooks" / "ran").exists() and _called(r) is None
    assert _git(remote, "rev-parse", "--verify", "-q", "refs/heads/git-dir-alone", env=env).returncode != 0


def test_a_push_with_git_dir_alone_from_a_subfolder_of_the_work_tree_is_refused(tmp_path):
    """Opus reread 3 of #1637, R3-1: from `src/` with `GIT_DIR` exported alone, git takes `src/` for the work tree's
    root; its repository is the right one, so the relay looked for `src/.githooks/pre-push`, found none and let an
    untested commit go. The work tree must be the real root of a checkout."""
    r, remote, env = _repo(tmp_path)
    assert subprocess.run(["sh", "scripts/install_hooks.sh"], cwd=r, env=env, capture_output=True).returncode == 0
    (r / "src").mkdir()
    _answer(r, 1)
    got = subprocess.run(["git", "push", "origin", "work:refs/heads/from-src"], cwd=r / "src",
                         env=dict(env, GIT_DIR=str(r / ".git")), capture_output=True, text=True)
    assert got.returncode != 0 and "push refused" in got.stderr, got.stderr
    assert _git(remote, "rev-parse", "--verify", "-q", "refs/heads/from-src", env=env).returncode != 0
    #: AT THE ROOT, `GIT_DIR` ALONE STAYS A PUSH OF THIS WORK TREE (reread 3, case 6): the hook runs
    got = subprocess.run(["git", "push", "origin", "work:refs/heads/from-root"], cwd=r,
                         env=dict(env, GIT_DIR=".git"), capture_output=True, text=True)
    assert got.returncode != 0 and _called(r)["argv"][0] == "--pre-push"


def test_the_installation_leaves_a_hook_that_is_not_its_own(tmp_path):
    r, _remote, env = _repo(tmp_path)
    theirs = r / ".git" / "hooks" / "pre-push"
    theirs.parent.mkdir(exist_ok=True)
    theirs.write_text("#!/bin/sh\nexit 0\n")
    done = subprocess.run(["sh", "scripts/install_hooks.sh"], cwd=r, env=env, capture_output=True, text=True)
    assert done.returncode != 0 and "pre-push" in done.stderr
    assert theirs.read_text() == "#!/bin/sh\nexit 0\n"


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
