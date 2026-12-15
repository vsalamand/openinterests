"""THE RULES IN FORCE AT EACH SESSION (Vincent, 2026-11-13: « la session doit retrouver les règles en vigueur et vérifier
qu'elle ne travaille pas avec des instructions périmées d'un ancien worktree »): the project's SessionStart hook runs
`scripts/session_rules.py`, which names the authority — CLAUDE.md as on main, with its rules and skills — and says when
this worktree's rules are older than main's. It never blocks a session."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import session_rules as sr  # noqa: E402


def git(d, *a):
    return subprocess.run(["git", "-C", str(d), *a], check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def repos(tmp_path):
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    main = tmp_path / "main"
    subprocess.run(["git", "clone", "-q", str(origin), str(main)], check=True, capture_output=True)
    for c in (["config", "user.email", "a@b"], ["config", "user.name", "a"]):
        git(main, *c)
    (main / "CLAUDE.md").write_text("rules v1\n")
    git(main, "add", "-A"); git(main, "commit", "-qm", "v1"); git(main, "push", "-q", "origin", "HEAD:main")
    old = tmp_path / "old"
    git(main, "worktree", "add", "-q", "-b", "feature", str(old))
    (main / "CLAUDE.md").write_text("rules v2\n")
    git(main, "commit", "-qam", "v2"); git(main, "push", "-q", "origin", "HEAD:main")
    return main, old


def test_a_worktree_on_main_s_rules_names_them(repos):
    main, _ = repos
    out = sr.report(main)
    assert "CLAUDE.md" in out and "as on main" in out and ".claude/rules/" in out and "STALE" not in out


def test_an_old_worktree_is_told_its_rules_are_stale_and_where_main_s_are(repos):
    _, old = repos
    out = sr.report(old)
    assert out.startswith("STALE RULES") and "CLAUDE.md" in out
    assert "git show origin/main:CLAUDE.md" in out


def test_a_branch_on_current_main_that_changes_the_rules_says_so_never_stale(repos):
    main, old = repos
    git(old, "merge", "-q", "origin/main")
    (old / "CLAUDE.md").write_text("rules v3, this branch's\n")
    git(old, "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qam", "v3")
    out = sr.report(old)
    assert "STALE" not in out and "this branch changes" in out and "CLAUDE.md" in out


def test_outside_git_or_without_main_it_says_so_and_never_fails(tmp_path):
    assert "not read" in sr.report(tmp_path) and sr.main([str(tmp_path)]) == 0


def test_the_session_says_the_digest_and_no_longer_reads_the_spending_or_the_ratified_prs(monkeypatch, capsys):
    """The lighter circuit (Vincent, 2026-12-15): the session's start says the rules, the delivery, the last walk and the
    day's digest; the month's Actions minutes (the digest says each day's) and the ratified PRs' lookup are gone."""
    import daily_digest
    monkeypatch.setattr(daily_digest, "said", lambda: "DIGEST")
    monkeypatch.setattr(sr, "report", lambda _root: "Rules in force: CLAUDE.md as on main abc1234")
    monkeypatch.setattr(sr, "walked", lambda: "WALK")
    sr.main([str(ROOT)])
    out = capsys.readouterr().out
    assert "DIGEST" in out and "GitHub Actions" not in out and "STILL OPEN" not in out and "No ratified PR" not in out
    assert out.index("Rules in force") < out.index("Delivery in force") < out.index("WALK") < out.index("DIGEST")
    assert not hasattr(sr, "ratified_open") and "actions_minutes" not in (ROOT / "scripts" / "session_rules.py").read_text()
    skill = (ROOT / ".claude" / "skills" / "livraison" / "SKILL.md").read_text(encoding="utf-8")
    assert all(term in skill for term in ("scripts/local_tests.py", "scripts/deliver.py", "--review"))


def test_the_session_no_longer_repeats_what_claude_code_loads_itself(monkeypatch, capsys):
    """Anthropic (code.claude.com/docs/en/memory): CLAUDE.md is loaded at each session; printing its sections again,
    and the list before presenting (now the skill `qualite`'s, enforced by the Artifact hook), doubled the context."""
    import daily_digest
    monkeypatch.setattr(daily_digest, "said", lambda: "DIGEST")
    sr.main([str(ROOT)])
    out = capsys.readouterr().out
    assert "Décider et avancer" not in out and "Avant de présenter" not in out and len(out.splitlines()) <= 8
    assert "Décider et avancer" in (ROOT / "CLAUDE.md").read_text(encoding="utf-8")


def test_each_session_hears_the_delivery_rule_in_force(monkeypatch, capsys):
    """The lighter circuit (Vincent, 2026-12-15): three labels, two lanes chosen by the capital paths, the guardrails'
    and the validated screens' words, quarantine, a control in and a control out."""
    import daily_digest
    monkeypatch.setattr(daily_digest, "said", lambda: "DIGEST")
    sr.main([str(ROOT)])
    out = capsys.readouterr().out
    assert all(x in out for x in ("Result, Risk, Proof", "capital-paths.txt", "--framing", "--ratified-head",
                                  "quarantine", "put", "back"))


def test_the_day_s_digest_unread_is_said_never_a_failure(monkeypatch, capsys):
    import daily_digest

    def boom():
        raise RuntimeError("gh timed out")
    monkeypatch.setattr(daily_digest, "said", boom)
    assert sr.main([str(ROOT)]) == 0 and "The day's digest not read (gh timed out)" in capsys.readouterr().out


def test_each_session_names_the_phase_skills(repos):
    main, _ = repos
    out = sr.report(main)
    assert all(f"`{s}`" in out for s in ("cadrage", "livraison", "qualite"))
