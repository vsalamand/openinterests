"""THE REVIEWERS ARE CLAUDE AGENTS DEFINED IN THE REPOSITORY, READ-ONLY, EACH ON ITS MODEL (Vincent, 2026-11-27: after
Codex's usage limit, « Je pense que ce serait bien de continuer comme ça dorénavant » ; the models: « ok bien »).
Anthropic, best-practices: a reviewer that has not seen the code written, `tools: Read, Grep, Glob` so the limit is
enforced by Claude Code, « report only the gaps that affect correctness. Skip style. » Codex stays an optional second
opinion. A reviewer that gains a writing tool, loses its model or its correctness-only instruction fails here."""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
AGENTS = ROOT / ".claude" / "agents"
MODELS = {"relecteur": "opus", "relecteur-routine": "sonnet", "relecteur-adverse": "fable"}


def _agent(name):
    text = (AGENTS / f"{name}.md").read_text()
    _, front, body = text.split("---", 2)
    return yaml.safe_load(front), body


@pytest.mark.parametrize("name,model", sorted(MODELS.items()))
def test_each_reviewer_is_read_only_on_its_model(name, model):
    front, body = _agent(name)
    assert front["name"] == name and front["model"] == model
    assert [t.strip() for t in front["tools"].split(",")] == ["Read", "Grep", "Glob"]
    assert "Ignore le style" in body and "Aucun correctif proposé" in body


def test_the_quality_and_framing_skills_name_the_reviewers_and_keep_codex_optional():
    qualite = (ROOT / ".claude" / "skills" / "qualite" / "SKILL.md").read_text()
    cadrage = (ROOT / ".claude" / "skills" / "cadrage" / "SKILL.md").read_text()
    for name in MODELS:
        assert f"`{name}`" in qualite, name
    assert "/code-review" in qualite and "second avis facultatif" in qualite
    assert "`relecteur`" in cadrage and "`relecteur-adverse`" in cadrage
    assert "`relecteur-adverse`" in (ROOT / ".claude" / "skills" / "livraison" / "SKILL.md").read_text()


def test_no_skill_nor_rule_sends_a_review_to_codex_except_as_an_optional_second_opinion():
    """Routine review of 0868c52b: revue-produit-ux, verification-contradictoire and rules/capital.md still sent the
    review to Codex — a skill followed while Codex is at its usage limit leads nowhere. Every paragraph that names Codex
    says it is optional."""
    for p in sorted([*(ROOT / ".claude" / "skills").rglob("*.md"), *(ROOT / ".claude" / "rules").rglob("*.md")]):
        for para in p.read_text().split("\n\n"):
            if "codex" in para.lower():
                assert "facultatif" in para, (p.relative_to(ROOT), para[:160])


def test_the_cause_comes_before_any_fix_in_the_process_and_the_reviewers():
    """Vincent, 2026-11-28: « As-tu au moins cherché à comprendre le problème ? […] Il faut en tirer une leçon et ne pas
    le reproduire. À compléter dans le process » — a Binance refusal taken as final without a second read led to two
    workarounds and a proposed collector; read again the next day, Binance answered. The rule lives in the quality and
    framing skills and in each correctness reviewer's instruction."""
    qualite = (ROOT / ".claude" / "skills" / "qualite" / "SKILL.md").read_text()
    cadrage = (ROOT / ".claude" / "skills" / "cadrage" / "SKILL.md").read_text()
    assert "La cause avant le correctif" in qualite and "« cause non prouvée »" in qualite
    assert "La cause avant le correctif" in cadrage
    for name in ("relecteur", "relecteur-routine"):
        _, body = _agent(name)
        assert "dont la cause n'est pas établie par une\nlecture" in body, name
