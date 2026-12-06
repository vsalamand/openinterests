"""THE REVIEWERS ARE CLAUDE AGENTS DEFINED IN THE REPOSITORY, READ-ONLY, EACH ON ITS MODEL (Vincent, 2026-11-27: after
Codex's usage limit, « Je pense que ce serait bien de continuer comme ça dorénavant » ; the models: « ok bien »).
Anthropic, best-practices: a reviewer that has not seen the code written, `tools: Read, Grep, Glob` so the limit is
enforced by Claude Code, « report only the gaps that affect correctness. Skip style. » Codex does not
review (Chief's arbitration on the Opus review of #1637, 2026-12-06): the rule is written the same way in `AGENTS.md`,
`docs/ci-pilote.md` and the quality skill. A reviewer that gains a writing tool, loses its model or its correctness-only instruction fails here."""
from __future__ import annotations

import re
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


#: THE REVIEW RULE, written the same way wherever it is said (English in `AGENTS.md`, French elsewhere)
RULE_EN = ("The independent review before a merge is done by Claude Opus.",
           "Sonnet is allowed for routine intermediate rereads during the iteration.", "Codex does not review.")
RULE_FR = ("La revue indépendante avant fusion se fait avec Claude Opus.",
           "Sonnet est permis pour les relectures intermédiaires de routine pendant l'itération.", "Codex ne relit pas.")


def _flat(path) -> str:
    return " ".join((ROOT / path).read_text().split())


def test_the_review_rule_is_written_the_same_way_in_the_three_places_that_say_it():
    assert " ".join(RULE_EN) in _flat("AGENTS.md")
    for path in ("docs/ci-pilote.md", ".claude/skills/qualite/SKILL.md"):
        assert " ".join(RULE_FR) in _flat(path).replace("’", "'"), path


def test_the_steering_document_gives_no_review_to_codex():
    """Opus reread of #1637's delta: `docs/PILOTAGE.md` §5, the document read first, still said « Codex tient les
    revues de code et les revues adverses » — an agent reading it launched Codex as the reviewer. « Qui agit » says the
    common rule, and no sentence of it hands Codex a review. Dated history above it is left as it was written."""
    who = (ROOT / "docs" / "PILOTAGE.md").read_text().split("## 5 · Qui agit", 1)[1].split("\n## ", 1)[0]
    flat = " ".join(who.split()).replace("’", "'").replace("**", "")
    assert " ".join(RULE_FR) in flat
    for sentence in re.split(r"(?<=[.;:]) ", flat):
        if "codex" in sentence.lower():
            assert sentence.startswith("Codex ne relit pas"), sentence


def test_the_quality_and_framing_skills_name_the_reviewers():
    qualite = (ROOT / ".claude" / "skills" / "qualite" / "SKILL.md").read_text()
    cadrage = (ROOT / ".claude" / "skills" / "cadrage" / "SKILL.md").read_text()
    for name in MODELS:
        assert f"`{name}`" in qualite, name
    assert "/code-review" in qualite and "second avis" not in qualite
    assert "`relecteur`" in cadrage and "`relecteur-adverse`" in cadrage
    assert "`relecteur-adverse`" in (ROOT / ".claude" / "skills" / "livraison" / "SKILL.md").read_text()


def test_no_skill_nor_rule_sends_a_review_to_codex():
    """Routine review of 0868c52b: revue-produit-ux, verification-contradictoire and rules/capital.md still sent the
    review to Codex — a skill followed while Codex is at its usage limit leads nowhere. Since 2026-12-06 Codex does not
    review at all: a paragraph of a skill or a rule that names it says so."""
    for p in sorted([*(ROOT / ".claude" / "skills").rglob("*.md"), *(ROOT / ".claude" / "rules").rglob("*.md")]):
        for para in p.read_text().split("\n\n"):
            if "codex" in para.lower():
                assert "Codex ne relit pas" in " ".join(para.split()), (p.relative_to(ROOT), para[:160])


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
