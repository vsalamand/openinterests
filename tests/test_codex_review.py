"""THE CODEX REVIEW, LAUNCHED BY CLAUDE (docs/LIVRAISON.md, « La chaîne de qualité »): `scripts/codex_review.py` finds
the plugin's runtime by Claude Code's record of its installation — no version pinned —, runs it read-only on the folder
named, and counts a review as done only when a result is obtained. Each failure has its own exit code and is said as
« not a review »: plugin absent, sign-in unavailable, time out, unusable result, a folder that changed."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import codex_review as cr  # noqa: E402

FAKE = '''import json, sys, time, pathlib
mode = sys.argv[1]
cfg = json.loads(pathlib.Path(__file__).with_name("cfg.json").read_text())
if mode == "setup":
    time.sleep(cfg.get("setup_sleep", 0))
    print(json.dumps({"codex": {"available": cfg.get("cli", True), "detail": "x"},
                      "auth": {"loggedIn": cfg.get("auth", True), "detail": "not signed in"}})); sys.exit(0)
time.sleep(cfg.get("sleep", 0))
if cfg.get("write"): pathlib.Path("touched.txt").write_text("x")
if cfg.get("edit"): pathlib.Path(cfg["edit"]).write_text("changed")
print(json.dumps({"args": sys.argv[1:]}) if cfg.get("out", True) else ""); sys.exit(cfg.get("rc", 0))
'''


@pytest.fixture
def fake(tmp_path, monkeypatch):
    run = tmp_path / "runtime"
    run.mkdir()
    (run / "codex-companion.mjs").write_text(FAKE)
    monkeypatch.setenv("OI_CODEX_COMPANION", str(run / "codex-companion.mjs"))
    monkeypatch.setenv("OI_CODEX_NODE", sys.executable)
    repo = tmp_path / "repo"
    repo.mkdir()
    for c in (["init", "-q"], ["-c", "user.email=a@b", "-c", "user.name=a", "commit", "-q", "--allow-empty", "-m", "x"]):
        subprocess.run(["git", "-C", str(repo), *c], check=True)

    def go(cfg=None, *args):
        (run / "cfg.json").write_text(json.dumps(cfg or {}))
        return cr.main(list(args) or ["code", "--cwd", str(repo), "--base", "main"])
    return go, repo, tmp_path


def test_a_code_review_runs_the_plugin_s_runtime_read_only_on_the_branch_and_its_base(fake, capsys):
    go, repo, _ = fake
    assert go() == cr.DONE
    out = capsys.readouterr().out
    assert '"args": ["review", "--wait", "--base", "main", "--scope", "branch"]' in out
    assert f"folder: {repo.resolve()}" in out and out.rstrip().endswith("CODEX REVIEW: OK")


def test_an_adversarial_review_names_the_guarantees_it_challenges(fake, capsys):
    go, repo, _ = fake
    assert go({}, "adversarial", "--cwd", str(repo), "--base", "main", "--focus", "the stop always rests") == cr.DONE
    assert '"adversarial-review", "--wait", "--base", "main", "--scope", "branch", "the stop always rests"' in \
        capsys.readouterr().out


def test_a_framing_review_is_given_its_folder_and_brief_and_runs_without_write(fake, capsys):
    go, repo, tmp = fake
    (tmp / "mandate").mkdir()
    (tmp / "brief.md").write_text("The mandate of X")
    assert go({}, "framing", "--cwd", str(repo), "--dir", str(tmp / "mandate"), "--brief", str(tmp / "brief.md")) == cr.DONE
    out = capsys.readouterr().out
    assert '"task"' in out and "--write" not in out and "The mandate of X" in out and "READ-ONLY" in out
    #: no folder named: never « nothing to review »
    assert go({}, "framing", "--cwd", str(repo), "--brief", str(tmp / "brief.md")) == cr.ARGS


@pytest.mark.parametrize("cfg,code", [({"cli": False}, cr.NO_AUTH), ({"auth": False}, cr.NO_AUTH),
                                      ({"out": False}, cr.UNUSABLE), ({"rc": 1}, cr.UNUSABLE),
                                      ({"write": True}, cr.WROTE)])
def test_every_failure_is_said_and_never_counted_as_a_review(fake, capsys, cfg, code):
    go, _, _ = fake
    assert go(cfg) == code
    assert "CODEX REVIEW: FAILED" in capsys.readouterr().out and "not a review" in capsys.readouterr().out + "not a review"


def test_a_review_past_its_time_is_not_a_review(fake, capsys):
    go, repo, _ = fake
    assert go({"sleep": 3}, "code", "--cwd", str(repo), "--base", "main", "--timeout", "1") == cr.TIMEOUT


def test_no_plugin_recorded_is_absent_never_a_guessed_path(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("OI_CODEX_COMPANION", raising=False)
    monkeypatch.setenv("OI_CLAUDE_PLUGINS", str(tmp_path))
    (tmp_path / "installed_plugins.json").write_text(json.dumps({"plugins": {}}))
    assert cr.main(["code", "--cwd", str(tmp_path), "--base", "main"]) == cr.ABSENT
    #: the record names the installation, whatever its version
    run = tmp_path / "codex" / "9.9.9" / "scripts"
    run.mkdir(parents=True)
    (run / "codex-companion.mjs").write_text("")
    (tmp_path / "installed_plugins.json").write_text(json.dumps(
        {"plugins": {cr.PLUGIN: [{"installPath": str(tmp_path / "codex" / "9.9.9")}]}}))
    assert cr.companion() == run / "codex-companion.mjs"


def test_an_untracked_file_or_a_folder_outside_git_changed_is_never_read_only(fake, capsys, tmp_path):
    """Codex's review of 87a10454 (P2): a draft not yet tracked, or a framing folder outside git, rewritten during the
    review left the git snapshot the same — the review counted as read-only."""
    go, repo, tmp = fake
    (repo / "draft.md").write_text("first")
    assert go({"edit": str(repo / "draft.md")}) == cr.WROTE
    outside = tmp / "framing"
    outside.mkdir()
    (outside / "mandate.md").write_text("first")
    (tmp / "brief.md").write_text("b")
    assert go({"edit": str(outside / "mandate.md")}, "framing", "--cwd", str(repo), "--dir", str(outside),
              "--brief", str(tmp / "brief.md")) == cr.WROTE


def test_a_setup_that_hangs_is_a_time_out_said_never_a_traceback(fake, capsys, monkeypatch, tmp_path):
    """Codex's review of 87a10454 (P2): a hung setup escaped the exit contract."""
    go, repo, _ = fake
    monkeypatch.setattr(cr, "SETUP_TIMEOUT", 1)
    out = tmp_path / "out.md"
    assert go({"setup_sleep": 3}, "code", "--cwd", str(repo), "--base", "main", "--out", str(out)) == cr.TIMEOUT
    assert "CODEX REVIEW: FAILED (timed out)" in out.read_text()
