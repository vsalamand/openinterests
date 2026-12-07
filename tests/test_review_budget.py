"""Two reviews of a kind per pull request without capital, then merge (Vincent, 2026-12-07; `scripts/review_budget.py`)."""
import json
import subprocess
import sys
from pathlib import Path

from scripts.review_budget import judge, keep

ROOT = Path(__file__).resolve().parents[1]


def code(pr="1645"):
    return {"tool_name": "Skill", "tool_input": {"skill": "code-review", "args": f"high {pr} (delta only)"}}


def agent(prompt, kind="relecteur"):
    return {"tool_name": "Agent", "tool_input": {"subagent_type": kind, "prompt": prompt}}


def no(pr):
    return False


def test_the_third_code_review_of_a_pr_without_capital_is_refused_the_two_first_go(tmp_path):
    assert judge(code(), str(tmp_path), no) is None
    assert judge(agent("Independent correctness review of PR #1645, head abc"), str(tmp_path), no) is None
    refusal = judge(code(), str(tmp_path), no)
    assert refusal and "1645" in refusal and "limite" in refusal


import pytest


@pytest.mark.parametrize("response", [
    #: the structured result the session's transcript records for a launch
    {"isAsync": True, "status": "async_launched", "agentId": "abaec3132f3d04384"},
    {"content": [{"type": "text", "text": "agentId: abaec3132f3d04384 (internal)"}]},
])
def test_a_further_round_sent_to_a_running_reviewer_counts_as_a_review(tmp_path, response):
    launch = agent("Ergonomics review, read-only, of PR #1645 (skill revue-produit-ux §8)")
    assert judge(launch, str(tmp_path), no) is None
    keep(dict(launch, tool_response=response), str(tmp_path))
    again = {"tool_name": "SendMessage", "tool_input": {"to": "abaec3132f3d04384", "message": "Second pass, delta"}}
    assert judge(again, str(tmp_path), no) is None
    assert "ergonomics" in judge(again, str(tmp_path), no)
    assert judge(code(), str(tmp_path), no) is None  # the code reviews have their own two


def test_a_builder_s_brief_never_counts_whatever_its_words(tmp_path):
    brief = agent("Fix the review findings of PR #1645 in `.claude/worktrees/review-budget/`, then update the PR "
                  "body (Review).", kind="general-purpose")
    for _ in range(4):
        assert judge(brief, str(tmp_path), no) is None
        assert judge({"tool_name": "SendMessage", "tool_input": {"to": "builder", "message": "PR #1645 review"}},
                     str(tmp_path), no) is None
    assert judge(code(), str(tmp_path), no) is None and judge(code(), str(tmp_path), no) is None


def test_capital_the_adverse_review_and_anything_unread_always_go(tmp_path):
    for _ in range(4):
        assert judge(code("1700"), str(tmp_path), lambda pr: True) is None
        assert judge(code("1701"), str(tmp_path), lambda pr: None) is None
        assert judge(agent("Adverse review of PR #1702", "relecteur-adverse"), str(tmp_path), no) is None
    assert judge({"tool_name": "Skill", "tool_input": {"skill": "code-review", "args": "high"}}, str(tmp_path)) is None


def test_the_hooks_are_registered():
    hooks = json.loads((ROOT / ".claude/settings.json").read_text())["hooks"]
    for event, tools, mode in (("PreToolUse", ("Skill", "Agent", "SendMessage"), "hook"), ("PostToolUse", ("Agent",), "post")):
        for tool in tools:
            assert any(tool in h["matcher"].split("|") and any(f"review_budget.py\" {mode}" in c["command"]
                                                               for c in h["hooks"]) for h in hooks[event]), (event, tool)


def test_the_hook_reads_unreadable_input_as_a_go():
    for mode in ("hook", "post"):
        run = subprocess.run([sys.executable, str(ROOT / "scripts/review_budget.py"), mode], input="not json",
                             capture_output=True, text=True)
        assert run.returncode == 0
