"""NOTHING IS PUSHED THAT DID NOT PASS ITS TESTS ON THIS MAC FIRST (Vincent, 2026-11-29: « Moi je veux de l'assurance et
un système automatique. Je n'ai aucune confiance en toi et ta mémoire »): `scripts/push_guard.py` refuses a `git push`
of a tree `scripts/local_tests.py` has not stamped; `local_tests.py` stamps the tree it ran, green, whole."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import local_tests as lt  # noqa: E402
import push_guard as pg  # noqa: E402


def _repo(tmp_path) -> Path:
    r = tmp_path / "repo"
    (r / "scripts").mkdir(parents=True)
    (r / "scripts" / "local_tests.py").write_text("")
    for args in (["init", "-q"], ["add", "-A"], ["-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "one"]):
        subprocess.run(["git", "-C", str(r), *args], check=True)
    return r


def _tree(r, rev="HEAD"):
    return subprocess.run(["git", "-C", str(r), "rev-parse", f"{rev}^{{tree}}"], capture_output=True, text=True).stdout.strip()


def _receipt(tree: str, **changes) -> dict:
    """A receipt as `scripts/local_tests.py` writes it for `tree`, green."""
    got = {"version": 1, "tree": tree, "base": "b" * 40, "files": [], "whole": [], "journeys": False, "selector": {},
           "env": {}}
    got.update(changes)
    return got


def test_a_push_of_a_tree_not_stamped_is_refused_and_a_stamped_one_goes(tmp_path):
    r, stamps = _repo(tmp_path), tmp_path / "stamps"
    for cmd in ("git push origin HEAD:feat/x", f"git -C {r} push -q origin HEAD:integration/y",
                "cd repo && git push", "git push origin HEAD 2>&1 | tail -1"):
        cwd = str(r) if not cmd.startswith(("cd", "git -C")) else str(tmp_path)
        assert "Push refused" in (pg.refused(cmd, cwd, stamps) or ""), cmd
    lt.stamp(_tree(r), stamps, receipt=_receipt(_tree(r)))
    assert pg.refused("git push origin HEAD:feat/x", str(r), stamps) is None


@pytest.mark.parametrize("case", ["old empty stamp", "empty object", "unreadable", "another tree"])
def test_a_stamp_that_proves_nothing_is_refused_as_no_stamp(tmp_path, case):
    """Reviews of #1635 (finding 6) and of the plan (M2): the guard read only that a stamp existed — an old empty stamp,
    or any file under the tree's name, let a push go. It reads the receipt, as `local_tests.py` does before reusing it."""
    r, stamps = _repo(tmp_path), tmp_path / "stamps"
    stamps.mkdir()
    text = {"old empty stamp": "", "empty object": "{}", "unreadable": "{not json",
            "another tree": json.dumps(_receipt("e" * 40))}[case]
    (stamps / _tree(r)).write_text(text)
    why = pg.refused("git push origin HEAD:feat/x", str(r), stamps) or ""
    assert "Push refused" in why and "local_tests.py" in why


def test_a_deletion_a_repository_without_local_tests_and_other_commands_go(tmp_path):
    r, stamps = _repo(tmp_path), tmp_path / "stamps"
    assert pg.refused("git push origin --delete feat/x", str(r), stamps) is None
    assert pg.refused("git push origin :feat/x", str(r), stamps) is None
    assert pg.refused("git status && grep 'git push' notes.md", str(r), stamps) is None
    (r / "scripts" / "local_tests.py").unlink()
    assert pg.refused("git push origin HEAD:main", str(r), stamps) is None       # the reviews' repository


def test_the_hook_refuses_with_exit_2_and_never_blocks_on_its_own_failure(tmp_path):
    r = _repo(tmp_path)
    ev = {"tool_name": "Bash", "tool_input": {"command": "git push origin HEAD:feat/zz-never-stamped"}, "cwd": str(r)}
    run = [sys.executable, str(ROOT / "scripts" / "push_guard.py"), "hook"]
    got = subprocess.run(run, input=json.dumps(ev), capture_output=True, text=True)
    assert got.returncode == 2 and "local_tests.py" in got.stderr
    assert subprocess.run(run, input="not json", capture_output=True, text=True).returncode == 0


def test_local_tests_stamps_the_tree_of_the_working_tree_a_commit_of_it_carries(tmp_path):
    r, stamps = _repo(tmp_path), tmp_path / "stamps"
    (r / "a.py").write_text("x = 1\n")
    before = lt.tree(r)
    lt.stamp(before, stamps, receipt=_receipt(before))
    for args in (["add", "-A"], ["-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "two"]):
        subprocess.run(["git", "-C", str(r), *args], check=True)
    assert before == _tree(r) and pg.refused("git push origin HEAD:feat/x", str(r), stamps) is None


def test_the_browser_tests_of_the_concerned_files_run_after_the_others(monkeypatch):
    """Lot C: every concerned file without its browser tests, then the browser tests of the plan, by their ids — a
    changed test file new to the branch whole, one test of each other file."""
    ran = []
    ids = ["tests/test_a_journey.py::test_1", "tests/test_a_journey.py::test_2",
           "tests/test_c_journey.py::test_1", "tests/test_c_journey.py::test_2"]
    monkeypatch.setattr(lt, "changed", lambda base: ["src/openinterests/app/ui.py", "tests/test_a_journey.py"])
    monkeypatch.setattr(lt, "concerned", lambda paths, graph=None: ["tests/test_a_journey.py", "tests/test_b.py",
                                                                     "tests/test_c_journey.py"])
    monkeypatch.setattr(lt, "branch_test_changes", lambda files, paths, base: {"tests/test_a_journey.py": None})
    monkeypatch.setattr(lt, "inventory", lambda tests_dir=None: [])     # no inventory test in this doubled selection
    monkeypatch.setattr(lt, "pytest_collect", lambda cmd, env: (0, "\n".join(ids) + "\n"))
    monkeypatch.setattr(lt, "tree", lambda root=lt.ROOT: None)
    monkeypatch.setattr(lt, "preflight", lambda: {})            # the environment read before any test, doubled
    monkeypatch.setattr(lt, "graph_of", lambda: None)
    monkeypatch.setattr(lt, "behind", lambda base: "")             # the branch contains its base, read without git
    monkeypatch.setattr(lt.subprocess, "run", lambda cmd, **k: ran.append(cmd) or subprocess.CompletedProcess(cmd, 0))
    assert lt.main([]) == 0
    marks = {c[len(c) - 1 - c[::-1].index("-m") + 1]: [f for f in c if f.startswith("tests/")] for c in ran}
    first = marks.pop(lt.FIRST_MARKS)
    assert first == ["tests/test_a_journey.py", "tests/test_b.py", "tests/test_c_journey.py"]
    (second,) = marks.values()
    assert second[:2] == ids[:2] and len(second) == 3 and second[2] in ids[2:]


def test_a_rerun_of_a_failed_ci_job_is_refused(tmp_path):
    """Cause: 2026-11-29, a flaky test's job rerun by hand (`gh run rerun --failed`) where the skill `livraison` says a
    flaky test is made deterministic, never rerun."""
    for cmd in ("gh run rerun 46265812140 --failed", "cd x && gh run rerun 1 2>&1 | tail -1", "gh run rerun 1 --job 2"):
        assert "deterministic" in (pg.refused(cmd, str(tmp_path)) or ""), cmd
    assert pg.refused("gh run view 1 --log-failed", str(tmp_path)) is None


@pytest.mark.parametrize("cmd", [
    "GH_PAGER= gh run rerun 123", "command gh run rerun 1", "env gh run rerun 1", "gh -R o/r run rerun 123",
    "gh run --repo o/r rerun 123", "(gh run rerun 123)", "gh api -X POST repos/o/r/actions/runs/123/rerun",
    "gh api --method POST repos/o/r/actions/runs/123/rerun-failed-jobs", "gh api -X POST repos/o/r/actions/jobs/9/rerun",
    #: security review of ad287ccd: an id given by a variable, a subcommand given by one
    "gh api -X POST repos/o/r/actions/runs/$ID/rerun", 'gh api -X POST "repos/$R/actions/runs/${ID}/rerun"',
    "gh run $SUB 123", "gh run -R o/r $(echo rerun) 1",
    #: gh run by what runs another command, or in a substitution
    "echo 1 | xargs gh run rerun", "sh -c 'gh run rerun 1'", "x=`gh run rerun 1`", "gh run `echo rerun` 1",
    "x=$(gh run rerun 1)", "gh --repo=o/r run rerun 1", "bash <<'EOF'\ngh run rerun 1\nEOF",
    #: OPUS FINAL REVIEW OF #1640 (91f3bd06), m3: a launcher's option with a value hid gh — in doubt, refused
    "echo 1 | xargs -n 1 gh run rerun", "echo 1 | xargs -I {} gh run rerun {}", "sudo -u me gh run rerun 1",
    "find . -exec gh run rerun 1 \\;", "parallel gh run rerun ::: 1", "xargs -P 2 -n 1 gh -R o/r run rerun"])
def test_a_rerun_in_any_form_gh_reads_is_refused(tmp_path, cmd):
    """Adversarial review of #1640, F7: the variables, launchers and options before `rerun`, and the API's own form."""
    assert "deterministic" in (pg.refused(cmd, str(tmp_path)) or "")


@pytest.mark.parametrize("cmd", ["gh run list --limit 5", "gh api repos/o/r/actions/runs/123/jobs",
                                 "gh run view $ID --log-failed", "gh run view -R o/r 1",
                                 "gh run view 1 --json jobs", "grep rerun scripts/push_guard.py",
                                 #: OPUS REVIEW OF #1640 on 96b45ce7, t1: let through on main, refused by mistake
                                 "git commit -q -F - <<'E'\nCI: no gh run rerun by hand\nE\ngit log --oneline -1",
                                 "echo 'never gh run rerun' && gh run list", "echo gh run rerun 1 >> notes.txt",
'gh workflow run "$WF" -f sha=1',
                                 "gh workflow run $WF", "rg -n 'gh run rerun' scripts"])
def test_reading_runs_is_never_a_rerun(tmp_path, cmd):
    assert pg.refused(cmd, str(tmp_path)) is None
