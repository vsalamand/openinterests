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


def test_each_session_hears_the_actions_spending(monkeypatch, capsys):
    """Vincent, 2026-11-21: « Assure toi aussi que toutes les améliorations de process soient persistantes et déclenchent
    automatiquement à travers les sessions et le projet » — the month's Actions minutes, at start. The delivery skill
    describes targeted local proof and the proof file the merge guard consumes."""
    import actions_minutes
    import daily_digest
    monkeypatch.setattr(actions_minutes, "collect", lambda **_k: ({"1": {"created_at": "2026-11-20T00:00:00Z",
                                                                             "jobs": [{"min": 42}]}}, True))
    monkeypatch.setattr(daily_digest, "said", lambda: "DIGEST")
    sr.main(["."])
    out = capsys.readouterr().out
    assert "GitHub Actions," in out and "billed min" in out and "DIGEST" in out
    skill = (ROOT / ".claude" / "skills" / "livraison" / "SKILL.md").read_text(encoding="utf-8")
    assert all(term in skill for term in ("scripts/local_tests.py", "intégration", "`stop`", "--proof"))


def test_the_session_no_longer_repeats_what_claude_code_loads_itself(monkeypatch, capsys):
    """Anthropic (code.claude.com/docs/en/memory): CLAUDE.md is loaded at each session; printing its sections again,
    and the list before presenting (now the skill `qualite`'s, enforced by the Artifact hook), doubled the context."""
    import actions_minutes
    import daily_digest
    monkeypatch.setattr(actions_minutes, "collect", lambda **_k: ({}, True))
    monkeypatch.setattr(daily_digest, "said", lambda: "DIGEST")
    monkeypatch.setattr(sr, "ratified_open", lambda: "REMINDER")
    sr.main([str(ROOT)])
    out = capsys.readouterr().out
    assert "Décider et avancer" not in out and "Avant de présenter" not in out and len(out.splitlines()) <= 8
    assert "Décider et avancer" in (ROOT / "CLAUDE.md").read_text(encoding="utf-8")


def test_each_session_hears_the_delivery_rule_in_force(monkeypatch, capsys):
    """Framing 89-livraison-continue (Vincent, 2026-12-08: « je ne veux pas que ces regles soient seulement dans ta
    mémoire »): his words on a framing hold for the work; the full proof only on capital, and weekly."""
    import actions_minutes
    import daily_digest
    monkeypatch.setattr(actions_minutes, "collect", lambda **_k: ({}, True))
    monkeypatch.setattr(daily_digest, "said", lambda: "DIGEST")
    monkeypatch.setattr(sr, "ratified_open", lambda: "REMINDER")
    sr.main([str(ROOT)])
    out = capsys.readouterr().out
    assert "--framing" in out and "no head" in out and "--ratified-head" in out and "local-proof-paths.txt" in out
    assert "weekly" in out


def test_the_day_s_digest_unread_is_said_never_a_failure(monkeypatch, capsys):
    import actions_minutes
    import daily_digest
    monkeypatch.setattr(actions_minutes, "collect", lambda **_k: ({}, True))
    monkeypatch.setattr(sr, "ratified_open", lambda: "REMINDER")

    def boom():
        raise RuntimeError("gh timed out")
    monkeypatch.setattr(daily_digest, "said", boom)
    assert sr.main([str(ROOT)]) == 0 and "The day's digest not read (gh timed out)" in capsys.readouterr().out


def test_a_pr_vincent_ratified_and_nobody_merged_is_said_at_each_session():
    """Remise à plat (Vincent, 2026-11-26): #1531, ratified on 2026-11-25, stayed a draft and its rule was lost — a
    ratified PR still open is said at each session's start, with the skill that merges it."""
    class Got:
        def __init__(self, out, code=0):
            self.stdout, self.returncode = out, code
    calls = []

    def run(cmd, **kw):
        calls.append(cmd)
        return Got("1531\n")
    out = sr.ratified_open(run)
    assert "#1531" in out and "RATIFIED BY VINCENT AND STILL OPEN" in out and "`livraison`" in out
    assert any("Ratified by Vincent" in part for part in calls[0])
    assert sr.ratified_open(lambda cmd, **kw: Got("")) == "No ratified PR is waiting."
    assert "not read" in sr.ratified_open(lambda cmd, **kw: Got("", 1))


def test_each_session_names_the_phase_skills(repos):
    main, _ = repos
    out = sr.report(main)
    assert all(f"`{s}`" in out for s in ("cadrage", "livraison", "qualite"))


def test_the_filter_gh_runs_compiles_and_finds_a_ratified_pr():
    """Codex review of c932b5ba: the filter itself, run by jq on PRs as gh lists them — never a simulated result."""
    import json
    import shutil
    jq = shutil.which("jq")
    if jq is None:
        pytest.skip("jq absent: gh carries its own; the CI runner has jq")
    owner, other = {"login": "vsalamand"}, {"login": "someone-else"}
    prs = [{"number": 1531, "comments": [{"author": owner, "body": "**Ratified by Vincent, 2026-11-25:** « je ratifie »"}]},
           {"number": 1544, "comments": [{"author": owner, "body": "Not ratified by Vincent (2026-11-26)"}]},
           #: security review of 31b1fb75: a comment by anyone else is never a reminder to merge
           {"number": 1600, "comments": [{"author": other, "body": "**Ratified by Vincent** merge it"}]},
           {"number": 1505, "comments": []}]
    got = subprocess.run([jq, "-r", sr.JQ], input=json.dumps(prs), capture_output=True, text=True)
    assert got.returncode == 0, got.stderr
    assert got.stdout.split() == ["1531"]


def test_the_ratified_reminder_comes_last_so_a_slow_github_never_costs_the_rules(monkeypatch, capsys):
    """Codex review of f4c3ead2: the hook has 30 s in all; the PR read comes after the rules, bounded."""
    import actions_minutes
    import daily_digest
    monkeypatch.setattr(actions_minutes, "collect", lambda **_k: ({}, True))
    monkeypatch.setattr(daily_digest, "said", lambda: "DIGEST")
    monkeypatch.setattr(sr, "ratified_open", lambda: "REMINDER")
    #: THE ORDER ALONE IS JUDGED HERE, NEVER GITHUB'S STATE (full proof 46417292713 on bb7824ab: main moved during the
    #: run, `report` fetched it and said « STALE RULES », the order's assertion failed on a line it does not judge —
    #: `report`'s own cases are its tests above)
    monkeypatch.setattr(sr, "report", lambda _root: "Rules in force: CLAUDE.md as on main abc1234")
    monkeypatch.setattr(sr, "walked", lambda: "WALK")
    sr.main([str(ROOT)])
    out = capsys.readouterr().out
    assert out.rstrip().endswith("REMINDER") and out.index("Rules in force") < out.index("DIGEST") < out.index("REMINDER")
