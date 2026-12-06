"""NOTHING IS PUSHED THAT DID NOT PASS ITS TESTS ON THIS MAC FIRST (Vincent, 2026-11-29: « Moi je veux de l'assurance et
un système automatique. Je n'ai aucune confiance en toi et ta mémoire »): `scripts/push_guard.py` refuses a `git push`
of a tree `scripts/local_tests.py` has not stamped; `local_tests.py` stamps the tree it ran, green, whole."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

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


def test_a_push_of_a_tree_not_stamped_is_refused_and_a_stamped_one_goes(tmp_path):
    r, stamps = _repo(tmp_path), tmp_path / "stamps"
    for cmd in ("git push origin HEAD:feat/x", f"git -C {r} push -q origin HEAD:integration/y",
                "cd repo && git push", "git push origin HEAD 2>&1 | tail -1"):
        cwd = str(r) if not cmd.startswith(("cd", "git -C")) else str(tmp_path)
        assert "Push refused" in (pg.refused(cmd, cwd, stamps) or ""), cmd
    stamps.mkdir()
    (stamps / _tree(r)).touch()
    assert pg.refused("git push origin HEAD:feat/x", str(r), stamps) is None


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
    lt.stamp(before, stamps)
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
    monkeypatch.setattr(lt, "pytest_collect", lambda cmd, env: (0, "\n".join(ids) + "\n"))
    monkeypatch.setattr(lt, "tree", lambda root=lt.ROOT: None)
    monkeypatch.setattr(lt, "preflight", lambda: {})            # the environment read before any test, doubled
    monkeypatch.setattr(lt, "graph_of", lambda: None)
    monkeypatch.setattr(lt.subprocess, "run", lambda cmd, **k: ran.append(cmd) or subprocess.CompletedProcess(cmd, 0))
    assert lt.main([]) == 0
    marks = {c[len(c) - 1 - c[::-1].index("-m") + 1]: [f for f in c if f.startswith("tests/")] for c in ran}
    first = marks.pop("not browser and not sdk_contract and not retired")
    assert first == ["tests/test_a_journey.py", "tests/test_b.py", "tests/test_c_journey.py"]
    (second,) = marks.values()
    assert second[:2] == ids[:2] and len(second) == 3 and second[2] in ids[2:]


def test_a_rerun_of_a_failed_ci_job_is_refused(tmp_path):
    """Cause: 2026-11-29, a flaky test's job rerun by hand (`gh run rerun --failed`) where the skill `livraison` says a
    flaky test is made deterministic, never rerun."""
    for cmd in ("gh run rerun 46265812140 --failed", "cd x && gh run rerun 1 2>&1 | tail -1", "gh run rerun 1 --job 2"):
        assert "deterministic" in (pg.refused(cmd, str(tmp_path)) or ""), cmd
    assert pg.refused("gh run view 1 --log-failed", str(tmp_path)) is None
