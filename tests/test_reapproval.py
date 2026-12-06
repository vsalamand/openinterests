"""A REVIEW IS RE-APPROVED WITHOUT A REREAD ONLY WHEN THE CHANGE IS THE SAME TO THE BYTE (`docs/ci-pilote.md`, « Quand
la base avance »). Opus review of #1637: `git patch-id --stable` ignores whitespace, so a rebase whose conflict
resolution moved a Python line under another block had the identifier of the change the reviewer approved. The two
commands of the procedure are read from the document and run here: they tell an indentation change apart, and still
recognise the same change carried onto a base that moved."""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "def f(x):\n    if x:\n        pass\n    return 1\n"
APPROVED = "def f(x):\n    if x:\n        pass\n        return 2\n    return 1\n"
REINDENTED = "def f(x):\n    if x:\n        pass\n    return 2\n    return 1\n"


def _commands() -> list:
    """The `git patch-id …` commands the procedure gives, as argument lists."""
    section = (ROOT / "docs" / "ci-pilote.md").read_text(encoding="utf-8").split("ré-approbation par `git patch-id`", 1)[1]
    block = section.split("```sh\n", 1)[1].split("```", 1)[0]
    found = [line.split("|", 1)[1].split() for line in block.splitlines() if "git patch-id" in line]
    assert len(found) == 2 and found[0] == found[1], found
    return found


def _git(r, *args, stdin=None):
    env = {"HOME": str(r), "PATH": os.environ["PATH"], "GIT_CONFIG_NOSYSTEM": "1"}
    got = subprocess.run(["git", "-C", str(r), "-c", "user.email=t@t", "-c", "user.name=t", *args],
                         capture_output=True, text=True, env=env, input=stdin)
    assert got.returncode == 0, (args, got.stderr)
    return got.stdout


def _commit(r, branch, start, files: dict):
    _git(r, "checkout", "-q", "-b", branch, start)
    for name, text in files.items():
        (r / name).write_text(text)
    _git(r, "add", "-A")
    _git(r, "commit", "-qm", branch)


def _identifier(r, base, head) -> str:
    command = _commands()[0]
    assert command[:2] == ["git", "patch-id"]
    return _git(r, *command[1:], stdin=_git(r, "diff", f"{base}...{head}")).split()[0]


def test_the_identifier_tells_an_indentation_change_apart_and_follows_the_same_change_onto_a_new_base(tmp_path):
    r = tmp_path / "p"
    r.mkdir()
    _git(r, "init", "-q", "-b", "main")
    (r / "a.py").write_text(BASE)
    _git(r, "add", "-A")
    _git(r, "commit", "-qm", "base")
    _commit(r, "approved", "main", {"a.py": APPROVED})
    _commit(r, "reindented", "main", {"a.py": REINDENTED})
    assert _identifier(r, "main", "approved") != _identifier(r, "main", "reindented")

    _commit(r, "moved", "main", {"other.py": "x = 1\n"})                 # main moves, elsewhere
    _commit(r, "rebased", "moved", {"a.py": APPROVED})                   # the approved change, carried onto it
    assert _identifier(r, "main", "approved") == _identifier(r, "moved", "rebased")


def test_the_procedure_names_the_byte_exact_identifier():
    assert _commands()[0] == ["git", "patch-id", "--verbatim"]
    text = (ROOT / "docs" / "ci-pilote.md").read_text(encoding="utf-8")
    assert not re.search(r"patch-id --stable", text)
