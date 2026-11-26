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


@pytest.fixture(autouse=True)
def _record(tmp_path, monkeypatch):
    """Never this Mac's own record: a test's « review obtained » would let a real Codex claim through the Stop hook."""
    monkeypatch.setattr(cr, "RECORD", tmp_path / "codex-ran.json")
    return tmp_path / "codex-ran.json"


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


def test_each_review_s_outcome_is_recorded_for_the_stop_hook(fake, capsys, _record):
    """The Stop hook lets a Codex verdict reach Vincent only after a review obtained (`scripts/message_rules.py`, rule
    `codex`): each run is recorded with its exit, a failure as a failure."""
    go, repo, _ = fake
    assert go({}) == cr.DONE and go({"rc": 1}) == cr.UNUSABLE
    runs = json.loads(_record.read_text())["runs"]
    assert [r["exit"] for r in runs] == [cr.DONE, cr.UNUSABLE] and runs[0]["cwd"] == str(repo.resolve())
    assert runs[0]["mode"] == "code" and runs[0]["epoch"] > 0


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


#: TWO EARLIER PASSES AS THE REVIEW FOLDER KEEPS THEM (the shape of reviews 65-seance-23, 2026-11-23)
PASS = """tool: Codex (codex@openai-codex, its runtime), mode: adversarial, folder: /x, head: {head}, base: b, 100 s

# Codex Adversarial Review
Verdict: needs-attention

Findings:
- [high] {title} (src/openinterests/orders/{file}:{lines})
  text

CODEX REVIEW: OK
"""


def _folder(tmp_path, passes):
    d = tmp_path / "65-x"
    d.mkdir()
    for i, (file, lines) in enumerate(passes):
        (d / f"codex-adversarial-h{i}.md").write_text(PASS.format(head=f"h{i}", title=f"t{i}", file=file, lines=lines))
    return d


def test_the_third_pass_or_a_recurring_place_says_return_to_the_framing_before_any_fix(fake, capsys, tmp_path):
    """Vincent, 2026-11-23: the rule « at the second finding on one mechanism, redesign » lived in memory and was read at
    a session's start; the decision is taken when a pass's result arrives. The script run at that moment says the
    folder's passes, where their findings fell, and — third pass, or a place found again — to return to the framing."""
    go, repo, _ = fake
    d = _folder(tmp_path, [("relay.py", "1903-1917"), ("relay.py", "1186-1189")])
    framing = d / "CADRAGE.md"
    framing.write_text("# model\n")
    import os
    os.utime(framing, (1, 1))                               # written before the passes that judged it
    assert go({}, "adversarial", "--cwd", str(repo), "--base", "main", "--focus", "g", "--framing", str(framing),
              "--out", str(d / "codex-adversarial-h2.md")) == cr.DONE
    out = capsys.readouterr().out
    assert "pass 3 in" in out and "relay.py" in out and "RETURN TO THE FRAMING" in out and str(framing) in out


def test_the_framing_is_given_to_the_reviewer_with_the_guarantees(fake, capsys, tmp_path):
    go, repo, _ = fake
    framing = tmp_path / "CADRAGE.md"
    framing.write_text("STATES: a change stopped leaves the old order whole or none\n")
    assert go({}, "adversarial", "--cwd", str(repo), "--base", "main", "--focus", "the stop always rests",
              "--framing", str(framing)) == cr.DONE
    out = capsys.readouterr().out
    assert "the stop always rests" in out and "a change stopped leaves the old order whole or none" in out


def test_the_passes_are_said_even_when_codex_fails_and_a_first_pass_says_nothing_of_it(fake, capsys, tmp_path):
    go, repo, _ = fake
    d = _folder(tmp_path, [("relay.py", "1"), ("sequences.py", "2"), ("budget.py", "3")])
    assert go({"rc": 1}, "adversarial", "--cwd", str(repo), "--base", "main",
              "--out", str(d / "codex-adversarial-h3.md")) == cr.UNUSABLE
    out = capsys.readouterr().out
    assert "pass 4 in" in out and "RETURN TO THE FRAMING" in out and "no framing given" in out
    e = tmp_path / "66-y"
    e.mkdir()
    assert go({}, "adversarial", "--cwd", str(repo), "--base", "main", "--out", str(e / "codex-adversarial-a.md")) == cr.DONE
    assert "RETURN TO THE FRAMING" not in capsys.readouterr().out


def test_the_framing_updated_since_starts_the_count_again(fake, capsys, tmp_path):
    """A redesign is written in the framing: the passes before it judged another model — they no longer count."""
    import os
    go, repo, _ = fake
    d = _folder(tmp_path, [("relay.py", "1"), ("relay.py", "2"), ("relay.py", "3")])
    for i, f in enumerate(sorted(d.glob("*.md"))):
        os.utime(f, (1000 + i, 1000 + i))
    framing = d / "CADRAGE.md"
    framing.write_text("# the model redesigned\n")
    os.utime(framing, (2000, 2000))
    assert go({}, "adversarial", "--cwd", str(repo), "--base", "main", "--framing", str(framing),
              "--out", str(d / "codex-adversarial-h9.md")) == cr.DONE
    out = capsys.readouterr().out
    assert "RETURN TO THE FRAMING" not in out


def test_a_finding_again_near_an_earlier_one_is_said_even_after_the_framing_was_touched(fake, capsys, tmp_path):
    """Reviews 65-seance-23, 2026-11-23: the framing edited after a pass (a row added) restarted the count, and the next
    pass's finding at relay.py:1774, beside the earlier one at :1780, was not said. Places found again count across
    every pass of the folder; only the number of passes starts again from the framing."""
    import os
    go, repo, _ = fake
    d = _folder(tmp_path, [("relay.py", "1780-1788")])
    os.utime(next(d.glob("*.md")), (1000, 1000))
    framing = d / "CADRAGE.md"
    framing.write_text("# a row added\n")
    os.utime(framing, (2000, 2000))
    (d / "codex-adversarial-h5.md").write_text(PASS.format(head="h5", title="t", file="relay.py", lines="1774-1775"))
    os.utime(d / "codex-adversarial-h5.md", (3000, 3000))
    assert go({}, "adversarial", "--cwd", str(repo), "--base", "main", "--framing", str(framing),
              "--out", str(d / "codex-adversarial-h6.md")) == cr.DONE
    out = capsys.readouterr().out
    assert "found again near" in out and "RETURN TO THE FRAMING" in out


def test_the_history_said_after_the_review_counts_the_pass_just_obtained(fake, capsys, tmp_path, monkeypatch):
    """Reviews 65-seance-23, a2eaeca9: the history was said before the review only, without the findings the decision
    is taken on; relay.py:1726 fell beside :1774 and nothing said it. After the review, the line counts this pass too."""
    import os
    go, repo, _ = fake
    d = _folder(tmp_path, [("relay.py", "1774-1775")])
    os.utime(next(d.glob("*.md")), (1000, 1000))
    result = PASS.format(head="h9", title="Close absorbed", file="relay.py", lines="1726-1727").split("\n\n", 1)[1]
    monkeypatch.setattr(cr, "review", lambda a: (result, "h9"))
    assert go({}, "adversarial", "--cwd", str(repo), "--base", "main", "--out", str(d / "codex-adversarial-h9.md")) \
        == cr.DONE
    after = capsys.readouterr().out.split("CODEX REVIEW: OK", 1)[1]
    assert "found again near" in after and "relay.py:1726" in after and "RETURN TO THE FRAMING" in after
