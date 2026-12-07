"""Two reviews of a kind per pull request without capital, then merge (Vincent, 2026-12-07; `scripts/review_budget.py`)."""
import json
import subprocess
import sys
from pathlib import Path

from scripts.review_budget import judge

ROOT = Path(__file__).resolve().parents[1]


def code(pr="1645"):
    return {"tool_name": "Skill", "tool_input": {"skill": "code-review", "args": f"high {pr} (delta only)"}}


def agent(prompt, kind="relecteur"):
    return {"tool_name": "Agent", "tool_input": {"subagent_type": kind, "prompt": prompt}}


def test_the_third_code_review_of_a_pr_without_capital_is_refused_the_two_first_go(tmp_path):
    no = lambda pr: False  # noqa: E731
    assert judge(code(), str(tmp_path), no) is None
    assert judge(agent("Independent correctness review of PR #1645, head abc"), str(tmp_path), no) is None
    refusal = judge(code(), str(tmp_path), no)
    assert refusal and "1645" in refusal and "limite" in refusal


def test_ergonomics_reviews_have_their_own_two(tmp_path):
    no = lambda pr: False  # noqa: E731
    judge(code(), str(tmp_path), no), judge(code(), str(tmp_path), no)
    ergo = agent("Ergonomics review, read-only, of PR #1645 (skill revue-produit-ux §8)")
    assert judge(ergo, str(tmp_path), no) is None and judge(ergo, str(tmp_path), no) is None
    assert judge(ergo, str(tmp_path), no)


def test_capital_the_adverse_review_and_anything_unread_always_go(tmp_path):
    yes = lambda pr: True  # noqa: E731
    unread = lambda pr: None  # noqa: E731
    for _ in range(4):
        assert judge(code("1700"), str(tmp_path), yes) is None
        assert judge(code("1701"), str(tmp_path), unread) is None
        assert judge(agent("Adverse review of PR #1702", "relecteur-adverse"), str(tmp_path), lambda pr: False) is None
    assert judge(agent("Build lot 2 of PR #1703"), str(tmp_path), lambda pr: False) is None
    assert judge({"tool_name": "Skill", "tool_input": {"skill": "code-review", "args": "high"}}, str(tmp_path)) is None


def test_the_hook_is_registered_on_skill_and_agent():
    hooks = json.loads((ROOT / ".claude/settings.json").read_text())["hooks"]["PreToolUse"]
    for tool in ("Skill", "Agent"):
        assert any(tool in h["matcher"].split("|") and any("review_budget.py" in c["command"] for c in h["hooks"])
                   for h in hooks), tool


def test_the_hook_reads_unreadable_input_as_a_go():
    run = subprocess.run([sys.executable, str(ROOT / "scripts/review_budget.py"), "hook"], input="not json",
                         capture_output=True, text=True)
    assert run.returncode == 0
