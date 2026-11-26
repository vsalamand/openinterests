"""THE RULES IN FORCE AT EACH SESSION (Vincent, 2026-11-13: « la session doit retrouver les règles en vigueur et vérifier
qu'elle ne travaille pas avec des instructions périmées d'un ancien worktree »): the project's SessionStart hook runs
`scripts/session_rules.py`, which names the authority — docs/LIVRAISON.md as on main — and says when this worktree's
rules are older than main's. It never blocks a session."""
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
    (main / "docs").mkdir()
    (main / "docs" / "LIVRAISON.md").write_text("rules v1\n")
    (main / "CLAUDE.md").write_text("pointer\n")
    git(main, "add", "-A"); git(main, "commit", "-qm", "v1"); git(main, "push", "-q", "origin", "HEAD:main")
    old = tmp_path / "old"
    git(main, "worktree", "add", "-q", "-b", "feature", str(old))
    (main / "docs" / "LIVRAISON.md").write_text("rules v2\n")
    git(main, "commit", "-qam", "v2"); git(main, "push", "-q", "origin", "HEAD:main")
    return main, old


def test_a_worktree_on_main_s_rules_names_them(repos):
    main, _ = repos
    out = sr.report(main)
    assert "docs/LIVRAISON.md" in out and "as on main" in out and "STALE" not in out


def test_an_old_worktree_is_told_its_rules_are_stale_and_where_main_s_are(repos):
    _, old = repos
    out = sr.report(old)
    assert out.startswith("STALE RULES") and "docs/LIVRAISON.md" in out
    assert "git show origin/main:docs/LIVRAISON.md" in out


def test_a_branch_on_current_main_that_changes_the_rules_says_so_never_stale(repos):
    main, old = repos
    git(old, "merge", "-q", "origin/main")
    (old / "docs" / "LIVRAISON.md").write_text("rules v3, this branch's\n")
    git(old, "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qam", "v3")
    out = sr.report(old)
    assert "STALE" not in out and "this branch changes" in out and "docs/LIVRAISON.md" in out


def test_outside_git_or_without_main_it_says_so_and_never_fails(tmp_path):
    assert "not read" in sr.report(tmp_path) and sr.main([str(tmp_path)]) == 0


def test_each_session_hears_the_actions_spending_and_how_to_spare_it(monkeypatch, capsys):
    """Vincent, 2026-11-21: « Assure toi aussi que toutes les améliorations de process soient persistantes et déclenchent
    automatiquement à travers les sessions et le projet » — the month's Actions minutes and the sparing rules, at start."""
    import actions_minutes
    monkeypatch.setattr(actions_minutes, "collect", lambda budget_s: ({"1": {"created_at": "2026-11-20T00:00:00Z",
                                                                             "jobs": [{"min": 42}]}}, True))
    sr.main(["."])
    out = capsys.readouterr().out
    assert "GitHub Actions," in out and "billed min" in out
    assert "scripts/local_tests.py" in out and "one integration PR" in out and "`stop`" in out


def test_each_session_hears_how_to_decide_and_move_on_read_from_livraison(monkeypatch, capsys, tmp_path):
    """Vincent, 2026-11-23: « J'attends de toi une recommandation assumée et un résultat livré, pas une succession de
    choix à faire à ta place » ; « et que cela soit ancré automatiquement, à travers les sessions et le projet » — the
    section « Décider et avancer » of docs/LIVRAISON.md, its text itself, at each session's start and after each
    summary; read from the document, never a copy that could drift."""
    import actions_minutes
    monkeypatch.setattr(actions_minutes, "collect", lambda budget_s: ({}, True))
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "LIVRAISON.md").write_text((ROOT / "docs" / "LIVRAISON.md").read_text(encoding="utf-8"),
                                                     encoding="utf-8")
    sr.main([str(tmp_path)])
    out = capsys.readouterr().out
    body = sr.section(tmp_path, "Décider et avancer")
    assert body and "Approche retenue" in body and "geste humain réservé" in body
    assert "Décider et avancer" in out and body in out


def test_a_missing_section_is_said_never_a_failure(tmp_path, capsys):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "LIVRAISON.md").write_text("## Autre\ntexte\n")
    assert sr.section(tmp_path, "Décider et avancer") is None


def test_a_worktree_older_than_main_hears_main_s_rule_not_its_own(repos):
    """A worktree branched before the rule changed: the section printed is main's, read from origin/main."""
    main, old = repos
    (main / "docs" / "LIVRAISON.md").write_text("rules v3\n\n## Décider et avancer\n\nmain's text\n\n## Next\nx\n")
    git(main, "commit", "-qam", "v3"); git(main, "push", "-q", "origin", "HEAD:main")
    git(old, "fetch", "-q", "origin")
    assert sr.section(old, "Décider et avancer") == "main's text"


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
    """Codex review of f4c3ead2: the hook has 30 s in all; the PR read comes after the rules and the list, bounded."""
    import actions_minutes
    monkeypatch.setattr(actions_minutes, "collect", lambda budget_s: ({}, True))
    monkeypatch.setattr(sr, "ratified_open", lambda: "REMINDER")
    sr.main([str(ROOT)])
    out = capsys.readouterr().out
    assert out.rstrip().endswith("REMINDER") and out.index("Décider et avancer") < out.index("REMINDER")
